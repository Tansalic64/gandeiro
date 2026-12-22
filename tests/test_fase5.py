import pytest

from gandeiro.motor import campana as C
from gandeiro.motor import economia as E
from gandeiro.motor import persistencia, sanidad
from gandeiro.motor.consultas import tareas_semana
from gandeiro.motor.granja import Granja


# ----------------------------------------------------------------- banco
def test_cuota_semanal_devuelve_capital_e_intereses():
    cuota = E.cuota_semanal(20_000, 5)
    total = cuota * 5 * 52
    assert 20_000 < total < 20_000 * 1.15


def test_prestamo_suma_caja_y_cuenta_como_deuda():
    g = Granja.nueva_partida()
    pat = sanidad.patrimonio(g)["total"]
    dinero = g.dinero
    g.pedir_prestamo("0")
    assert g.dinero == dinero + 20_000 and E.deuda(g) == 20_000
    assert sanidad.patrimonio(g)["total"] == pytest.approx(pat, abs=1)


def test_las_cuotas_amortizan_el_prestamo():
    g = Granja.nueva_partida()
    g.pedir_prestamo("0")
    for _ in range(10):
        g.avanzar_semana()
    assert 0 < E.deuda(g) < 20_000


def test_el_banco_tiene_limite():
    g = Granja.nueva_partida()
    assert "no presta" in E.pedir_prestamo(g, 10_000_000, 10)


def test_cancelar_prestamo():
    g = Granja.nueva_partida()
    g.pedir_prestamo("0")
    g.amortizar_prestamo("0")
    assert not g.prestamos


def test_bancarrota_termina_la_partida():
    g = Granja.nueva_partida(modo="campana")
    g.dinero = -E.LIMITE_DESCUBIERTO - 5000
    r = g.avanzar_semana()
    assert g.game_over and any("Bancarrota" in e.mensaje for e in r.eventos)


def test_descubierto_cobra_intereses():
    a, b = Granja.nueva_partida(3), Granja.nueva_partida(3)
    b.dinero = -10_000
    a.dinero = 0
    ga, gb = a.avanzar_semana().gastos, b.avanzar_semana().gastos
    assert gb > ga


# ------------------------------------------------------------- inversiones
def test_robot_ahorra_horas_y_da_mas_leche():
    a, b = Granja.nueva_partida(5), Granja.nueva_partida(5)
    b.dinero = 1e6
    assert "Instalado" in b.comprar_inversion("robot")
    assert E.horas_necesarias(b)["ordeno"] < E.horas_necesarias(a)["ordeno"] * 0.4
    assert b.avanzar_semana().litros > a.avanzar_semana().litros


def test_sin_dinero_no_se_invierte():
    g = Granja.nueva_partida()
    assert "Faltan" in g.comprar_inversion("robot") and not g.inversiones


def test_placas_bajan_costes_fijos():
    g = Granja.nueva_partida()
    g.dinero = 1e6
    g.comprar_inversion("solar")
    assert E.costes_fijos_semana(g) < 0


# ------------------------------------------------------------------ trabajo
def test_granja_inicial_cabe_en_la_jornada_familiar_y_al_crecer_no():
    g = Granja.nueva_partida()
    assert E.sobrecarga(g) == 0
    for v in g.rebano[:12]:
        v.en_lactacion = True
    g.rebano.extend(Granja.nueva_partida(9).rebano[:8])
    assert E.sobrecarga(g) > 0
    assert any(t.tipo == "trabajo" for t in tareas_semana(g))
    g.contratar("completa")
    assert E.horas_disponibles(g) == E.CAPACIDAD_FAMILIA + 40


def test_cansancio_reduce_celos_vistos_y_sube_mastitis():
    g = Granja.nueva_partida()
    g.horas_extra = 60
    assert E.factor_cansancio_celo(g) < 1 and E.factor_cansancio_ubres(g) > 1


# ------------------------------------------------------------------- PAC
def test_pac_en_diciembre_por_hectarea():
    g = Granja.nueva_partida()
    while not E.toca_pac(g):
        g.avanzar_semana()
    importe, texto = E.cobrar_pac(g)
    assert importe == 2.0 * (E.PAC_BASICO_HA + E.PAC_ECORREGIMEN_HA) and "PAC" in texto
    r = g.avanzar_semana()
    assert any("Cobrada la PAC" in e.mensaje for e in r.eventos)


# ---------------------------------------------------------------- campaña
def test_banco_de_preguntas_valido():
    banco = C.banco()
    assert len(banco) >= 50
    for p in banco.values():
        assert len(p["opciones"]) == 4 and 0 <= p["correcta"] < 4 and p["explicacion"]


def test_opciones_barajadas_no_siempre_en_el_mismo_sitio():
    g = Granja.nueva_partida()
    posiciones = {[i for i, _ in C.opciones_barajadas(g, pid)].index(0) for pid in C.banco()}
    assert len(posiciones) >= 3


def test_responder_pregunta():
    g = Granja.nueva_partida(modo="campana")
    pid = next(iter(C.banco()))
    g.campana.pregunta_pendiente = pid
    ok, explicacion = g.responder_pregunta(C.banco()[pid]["correcta"])
    assert ok and explicacion and g.campana.correctas == 1 and g.campana.pregunta_pendiente is None
    assert pid in g.campana.preguntas_hechas


def test_las_preguntas_salen_con_sucesos_y_no_se_repiten():
    g = Granja.nueva_partida(modo="campana")
    vistas = []
    for _ in range(80):
        g.avanzar_semana()
        if g.campana.pregunta_pendiente:
            vistas.append(g.campana.pregunta_pendiente)
            g.responder_pregunta(0)
    assert len(vistas) >= 5 and len(vistas) == len(set(vistas))


def test_en_modo_libre_no_hay_preguntas():
    g = Granja.nueva_partida()
    for _ in range(40):
        g.avanzar_semana()
    assert g.campana.pregunta_pendiente is None and g.campana.respondidas == 0


def test_primer_capitulo_da_la_ayuda_si_se_cumple():
    g = Granja.nueva_partida(modo="campana")
    g.campana.correctas = 5
    while g.campana.capitulo == 0:
        g.dinero = max(g.dinero, 40_000)
        for v in g.rebano[:12]:
            v.estado = v.estado.__class__.GESTANTE
        g.avanzar_semana()
        g.campana.pregunta_pendiente = None
    assert g.campana.estrellas[0] >= 2 and g.campana.resultados[0][0]
    assert any("Xunta aprueba" in e.mensaje for h in g.historial[-1:] for e in h.eventos)


def test_estrellas():
    assert [C.estrellas_por_objetivos(n) for n in range(5)] == [0, 1, 1, 2, 3]


def test_campana_completa_termina():
    g = Granja.nueva_partida(modo="campana")
    g.campana.capitulo = 3
    g.semana = 155
    g.avanzar_semana()
    assert g.campana.terminada and len(g.campana.estrellas) == 1


# ---------------------------------------------------------------- guardado
def test_guardado_conserva_economia_y_campana(tmp_path):
    g = Granja.nueva_partida(modo="campana")
    g.dinero = 1e6
    g.comprar_inversion("unifeed")
    g.pedir_prestamo("1")
    g.contratar("media")
    g.campana.correctas = 4
    g.campana.pregunta_pendiente = next(iter(C.banco()))
    c = persistencia.cargar(persistencia.guardar(g, tmp_path / "p.json"))
    assert c.modo == "campana" and c.inversiones == ["unifeed"] and c.persoal == ["media"]
    assert c.prestamos == g.prestamos and c.campana == g.campana
    assert persistencia.resumen(tmp_path / "p.json")["modo"] == "campana"


def test_partida_de_la_fase_4_se_abre_en_modo_libre():
    d = persistencia.granja_a_dict(Granja.nueva_partida())
    d["formato"] = 4
    for k in ("modo", "inversiones", "prestamos", "persoal", "horas_extra", "campana", "game_over"):
        d.pop(k)
    g = persistencia.granja_desde_dict(d)
    assert g.modo == "libre" and not g.prestamos
    g.avanzar_semana()
