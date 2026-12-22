import pytest

from gandeiro.motor import persistencia
from gandeiro.motor import sanidad as S
from gandeiro.motor.animal import EstadoReproductivo, Salud
from gandeiro.motor.consultas import tareas_semana
from gandeiro.motor.granja import Granja


def lactantes(g):
    return [v for v in g.rebano if v.en_lactacion]


# ---------------------------------------------------------- calidad de la leche
def test_prima_por_calidad():
    assert S.prima_calidad(150, 20) > S.prima_calidad(350, 60) > S.prima_calidad(450, 120)
    assert S.prima_calidad(450, 40) < 0


def test_rcs_del_tanque_pondera_por_leche_y_excluye_la_leche_retirada():
    g = Granja.nueva_partida()
    for v in g.rebano:
        v.subclinica, v.rcs = False, 150
    base = S.calidad_tanque(g).rcs
    v = lactantes(g)[0]
    v.rcs = 2000
    assert S.calidad_tanque(g).rcs > base + 50
    v.dias_supresion, v.salud = 5, Salud.EN_TRATAMIENTO   # su leche no va al tanque
    assert S.calidad_tanque(g).rcs == pytest.approx(base, abs=1)


def test_media_geometrica():
    assert S.media_geometrica([100, 400]) == pytest.approx(200)


def test_cuatro_semanas_fuera_de_limite_sin_recogida():
    g = Granja.nueva_partida()
    for v in lactantes(g):
        v.subclinica, v.rcs = True, 1800
    mensajes = []
    for _ in range(9):
        r = g.avanzar_semana()
        mensajes += [e.mensaje for e in r.eventos]
        if any("no ha recogido" in m for m in mensajes):
            assert r.litros == 0
            break
    assert any(m.startswith("Aviso de la industria") for m in mensajes)
    assert any("no ha recogido" in m for m in mensajes)


# ------------------------------------------------------------- subclínicas
def test_control_lechero_destapa_las_mastitis_ocultas():
    g = Granja.nueva_partida()
    ocultas = [v for v in g.rebano if v.subclinica]
    assert len(ocultas) == 2 and all(v.rcs_conocida is None for v in ocultas)
    g.control_lechero()
    assert all(v.rcs_conocida >= 400 for v in ocultas)
    assert sum(t.tipo == "celulas" for t in tareas_semana(g)) == 2


def test_veterinaria_sin_control_no_ve_la_subclinica():
    g = Granja.nueva_partida()
    v = next(v for v in g.rebano if v.subclinica)
    assert "control lechero" in g.llamar_veterinario(v.crotal)
    assert v.subclinica


def test_tratamiento_fallido_marca_cronica_y_no_se_repite():
    g = Granja.nueva_partida()
    g.control_lechero()
    v = next(v for v in g.rebano if v.subclinica)
    g.rng.random = lambda: 0.99   # fuerza el fallo del tratamiento
    assert "crónica" in g.llamar_veterinario(v.crotal)
    assert v.cronica
    v.salud, v.dias_supresion = Salud.SANA, 0
    assert "ya se trató" in g.llamar_veterinario(v.crotal)
    t = next(t for t in tareas_semana(g) if t.crotal == v.crotal and t.tipo == "celulas")
    assert t.accion == "secar" and t.alternativa == "vender_vaca"


def test_secado_cura_casi_siempre():
    g = Granja.nueva_partida()
    v = next(v for v in g.rebano if v.subclinica)
    g.rng.random = lambda: 0.1
    assert "curado" in g.secar(v.crotal)
    assert not v.subclinica


# ---------------------------------------------------------- saneamiento
def test_primera_campana_en_marzo():
    g = Granja.nueva_partida()
    assert (g.fecha_inicio.month, g.semana) == (10, 0)
    from datetime import timedelta
    assert (g.fecha_inicio + timedelta(weeks=g.sanidad.proxima_campana)).month == 3


def test_positivo_supone_sacrificio_e_inmovilizacion():
    g = Granja.nueva_partida()
    g.params["riesgo_positivo_saneamiento"] = 1.0
    n = len(g.rebano)
    g.sanidad.proxima_campana = 1
    r = g.avanzar_semana()
    assert len(g.rebano) < n and g.sanidad.calificacion == "suspendida"
    assert S.inmovilizada(g)
    assert any("positivo a tuberculosis" in e.mensaje for e in r.eventos)
    assert any(t.tipo == "inmovilizada" for t in tareas_semana(g))


def test_negativo_mantiene_calificacion_y_programa_la_siguiente():
    g = Granja.nueva_partida()
    g.params["riesgo_positivo_saneamiento"] = 0.0
    g.sanidad.proxima_campana = 1
    g.avanzar_semana()
    assert g.sanidad.calificacion == "indemne" and g.sanidad.proxima_campana == g.semana - 1 + 52


def test_inmovilizada_solo_vende_a_matadero():
    g = Granja.nueva_partida()
    v = next(v for v in g.rebano if v.partos == 1 and v.cc >= 3)
    libre = S.precio_venta(g, v)
    g.sanidad.inmovilizada_hasta = g.semana + 5
    assert S.precio_venta(g, v) < libre


# ------------------------------------------------------- prevención y brotes
def test_vacunas_y_bioseguridad_reducen_el_riesgo_de_brote():
    g = Granja.nueva_partida()
    r0 = S.riesgo_brote(g)
    g.plan_vacunal = True
    g.dinero = 1e6
    g.comprar_bioseguridad("vado")
    assert S.riesgo_brote(g) < r0 * 0.3


def test_brote_puede_hacer_abortar():
    g = Granja.nueva_partida()
    v = next(v for v in g.rebano if v.estado is EstadoReproductivo.GESTANTE)
    v.dias_gestacion = 60
    g.rng.random = lambda: 0.01
    txt = S.iniciar_brote(g)[0]
    assert v.estado is not EstadoReproductivo.GESTANTE and v.nombre in txt


def test_rutina_completa_baja_bacterias():
    a, b = Granja.nueva_partida(3), Granja.nueva_partida(3)
    b.rutina_completa = True
    ua = sum(S.calidad_tanque(a).ufc for _ in range(200))
    ub = sum(S.calidad_tanque(b).ufc for _ in range(200))
    assert ub < ua * 0.7


# --------------------------------------------------------------- inspección
def test_inspeccion_sin_faltas_y_con_faltas():
    g = Granja.nueva_partida()
    texto, multa = S.inspeccion(g, False)
    assert multa == 0 and "todo correcto" in texto
    g.rebano[0].cc = 1.75
    g.rebano[1].salud = Salud.MASTITIS
    texto, multa = S.inspeccion(g, True)
    assert multa == 3000 + 600 + 600 and "desnutridas" in texto


# ---------------------------------------------------------- venta y patrimonio
def test_vender_vaca_suma_dinero():
    g = Granja.nueva_partida()
    v, dinero = g.rebano[0], g.dinero
    g.vender_vaca(v.crotal)
    assert v not in g.rebano and g.dinero > dinero


def test_patrimonio_incluye_tierra_comprada():
    g = Granja.nueva_partida()
    antes = S.patrimonio(g)
    g.comprar_parcela("norte")
    despues = S.patrimonio(g)
    assert despues["caixa"] == antes["caixa"] - 12_000
    assert despues["total"] == pytest.approx(antes["total"], abs=1)


def test_historial_guarda_patrimonio(tmp_path):
    g = Granja.nueva_partida()
    g.avanzar_semana()
    assert g.historial[-1].patrimonio > g.dinero
    c = persistencia.cargar(persistencia.guardar(g, tmp_path / "p.json"))
    assert c.historial[-1].patrimonio == g.historial[-1].patrimonio


# ------------------------------------------------------------------ guardado
def test_guardado_conserva_sanidad(tmp_path):
    g = Granja.nueva_partida()
    g.control_lechero()
    g.rutina_completa = True
    g.dinero = 1e6
    g.comprar_bioseguridad("cercado")
    for _ in range(3):
        g.avanzar_semana()
    c = persistencia.cargar(persistencia.guardar(g, tmp_path / "p.json"))
    assert c.rutina_completa and c.bioseguridad == ["cercado"]
    assert c.sanidad == g.sanidad and c.calidad == g.calidad
    assert [v.rcs for v in c.rebano] == [v.rcs for v in g.rebano]
    a, b = g.avanzar_semana(), c.avanzar_semana()
    assert [e.mensaje for e in a.eventos] == [e.mensaje for e in b.eventos]


def test_partida_de_la_fase_3_se_abre():
    d = persistencia.granja_a_dict(Granja.nueva_partida())
    d["formato"] = 3
    for k in ("rutina_completa", "plan_vacunal", "bioseguridad", "sanidad", "calidad"):
        d.pop(k)
    for v in d["rebano"]:
        for k in ("rcs", "subclinica", "rcs_conocida", "cronica"):
            v.pop(k)
    g = persistencia.granja_desde_dict(d)
    assert g.sanidad.proxima_campana > 0 and g.rebano[0].rcs == 150
    g.avanzar_semana()
