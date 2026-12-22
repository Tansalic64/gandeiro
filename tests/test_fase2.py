import random

from gandeiro.motor import biologia as bio
from gandeiro.motor import persistencia
from gandeiro.motor.animal import EstadoReproductivo, Vaca
from gandeiro.motor.consultas import tareas_semana
from gandeiro.motor.granja import Granja, cargar_parametros

P = cargar_parametros()


def vaca(**kw):
    base = dict(crotal="ES0000000001", nombre="Proba", raza="Frisona", edad_dias=1200, partos=2,
                en_lactacion=True, dias_en_leche=90)
    base.update(kw)
    return Vaca(**base)


# ------------------------------------------------------------------ celo
def test_celo_cada_21_dias():
    v = vaca(dias_ciclo=0, cc=3.0)
    rng = random.Random(1)
    semanas_con_celo = [s for s in range(12) if bio.avanzar_ciclo(v, P, rng)]
    assert semanas_con_celo == [2, 5, 8, 11]   # 21 días = cada 3 semanas


def test_no_cicla_antes_de_la_espera_voluntaria():
    v = vaca(dias_en_leche=20, dias_ciclo=20)
    assert bio.avanzar_ciclo(v, P, random.Random(1)) is None and not v.en_celo


def test_vaca_muy_delgada_no_sale_en_celo():
    v = vaca(dias_ciclo=20, cc=2.0)
    assert bio.avanzar_ciclo(v, P, random.Random(1)) == "anestro"
    assert not v.en_celo


def test_hay_celos_silentes():
    rng = random.Random(3)
    resultados = []
    for _ in range(300):
        v = vaca(dias_ciclo=20, cc=3.0)
        resultados.append(bio.avanzar_ciclo(v, P, rng))
    visibles = resultados.count("visible") / len(resultados)
    assert 0.6 < visibles < 0.8 and "silente" in resultados


def test_solo_se_insemina_en_celo_detectado():
    g = Granja.nueva_partida()
    v = next(v for v in g.rebano if v.puede_inseminarse(60) and not v.celo_detectado())
    assert not g.puede_inseminar(v.crotal)
    assert "no está en celo" in g.inseminar(v.crotal)
    v.en_celo = v.celo_visible = True
    assert g.puede_inseminar(v.crotal)
    g.inseminar(v.crotal)
    assert v.estado is EstadoReproductivo.INSEMINADA and not v.en_celo


def test_celo_no_aprovechado_se_avisa():
    g = Granja.nueva_partida()
    v = next(v for v in g.rebano if v.puede_inseminarse(60))
    v.en_celo = v.celo_visible = True
    r = g.avanzar_semana()
    assert any("Se pasó el celo" in e.mensaje and e.vaca == v.nombre for e in r.eventos)


# ---------------------------------------------------- condición corporal
def test_inicio_de_lactacion_pierde_condicion_y_la_racion_alta_lo_suaviza():
    v = vaca(dias_en_leche=20)
    assert bio.variacion_cc(v, False, False, False) < bio.variacion_cc(v, True, False, False) < 0


def test_secas_engordan_si_no_se_controla_la_racion():
    v = vaca(en_lactacion=False, dias_en_leche=0)
    assert bio.variacion_cc(v, False, False, False) > bio.variacion_cc(v, False, True, False)


def test_condicion_afecta_fertilidad_y_parto():
    assert bio.factor_fertilidad(2.25) < bio.factor_fertilidad(3.0)
    assert bio.riesgo_distocia(4.25, P) > bio.riesgo_distocia(3.25, P)


def test_cc_se_mantiene_entre_1_y_5():
    v = vaca(cc=1.05)
    bio.aplicar_cc(v, -0.5)
    assert v.cc == 1.0
    v.cc = 4.95
    bio.aplicar_cc(v, 0.5)
    assert v.cc == 5.0


# --------------------------------------------------------------- terneras
def _forzar_parto_hembra(g):
    v = g.rebano[0]
    v.estado, v.en_lactacion = EstadoReproductivo.GESTANTE, False
    v.dias_gestacion = g.params["gestacion_dias"] - 1
    for semilla in range(50):   # buscar una semilla en que nazca hembra
        g.rng.seed(semilla)
        copia = persistencia.granja_desde_dict(persistencia.granja_a_dict(g))
        copia.avanzar_semana()
        if copia.crias_pendientes:
            return copia
    raise AssertionError("no nació ninguna hembra")


def test_ternera_se_puede_criar_y_entra_en_recria():
    g = _forzar_parto_hembra(Granja.nueva_partida())
    cria = g.crias_pendientes[0]
    assert any(t.tipo == "ternera" for t in tareas_semana(g))
    n = len(g.rebano)
    g.criar_ternera(cria.id)
    assert len(g.rebano) == n + 1 and not g.crias_pendientes
    nueva = g.rebano[-1]
    assert nueva.partos == 0 and nueva.estado is EstadoReproductivo.NOVILLA
    assert nueva.raza == cria.raza and nueva.crotal not in {v.crotal for v in g.rebano[:-1]}


def test_ternera_sin_decidir_se_vende_sola():
    g = _forzar_parto_hembra(Granja.nueva_partida())
    r = g.avanzar_semana()
    assert not g.crias_pendientes
    assert any("se ha vendido" in e.mensaje for e in r.eventos)


def test_sin_plazas_no_se_puede_criar():
    g = _forzar_parto_hembra(Granja.nueva_partida())
    for i in g.instalaciones:
        if i.tipo == "corral":
            i.capacidad = len(g.rebano)
    cria = g.crias_pendientes[0]
    assert "No hay plazas" in g.criar_ternera(cria.id)
    t = next(t for t in tareas_semana(g) if t.tipo == "ternera")
    assert t.accion is None and t.alternativa == "vender_ternera"


# ------------------------------------------------------------- agua y guardado
def test_el_agua_ya_no_se_agota_con_20_vacas():
    g = Granja.nueva_partida()
    for _ in range(52):
        r = g.avanzar_semana()
        assert not any(e.tipo == "falta_recurso" and e.metadata.get("recurso") == "agua" for e in r.eventos)


def test_demasiadas_vacas_para_los_bebederos_se_avisa():
    g = Granja.nueva_partida()
    g.inventario.capacidades["agua"] = 1000
    assert any(t.tipo == "agua" for t in tareas_semana(g))


def test_guardado_conserva_cc_celo_y_crias(tmp_path):
    g = _forzar_parto_hembra(Granja.nueva_partida())
    g.rebano[3].cc = 2.25
    g.racion_secas_controlada = True
    c = persistencia.cargar(persistencia.guardar(g, tmp_path / "p.json"))
    assert c.rebano[3].cc == 2.25 and c.racion_secas_controlada
    assert [x.id for x in c.crias_pendientes] == [x.id for x in g.crias_pendientes]
    assert [v.en_celo for v in c.rebano] == [v.en_celo for v in g.rebano]


def test_partida_de_la_fase_1_se_abre(tmp_path):
    d = persistencia.granja_a_dict(Granja.nueva_partida())
    d["formato"] = 1
    for clave in ("racion_secas_controlada", "crias_pendientes"):
        d.pop(clave)
    for v in d["rebano"]:
        for clave in ("cc", "dias_ciclo", "en_celo", "celo_visible"):
            v.pop(clave)
    for clave in ("probabilidad_celo_visible", "precio_ternera", "precio_recursos"):
        d["params"].pop(clave)
    g = persistencia.granja_desde_dict(d)
    assert g.rebano[0].cc == 3.0 and g.params["precio_ternera"] == 140.0
    g.avanzar_semana()
