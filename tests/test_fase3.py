import random
from datetime import date

import pytest

from gandeiro.motor import campo, clima, persistencia
from gandeiro.motor.consultas import semanas_de_comida, tareas_semana
from gandeiro.motor.granja import Granja


def granja_en(fecha: date, tiempo: str = "sol") -> Granja:
    g = Granja.nueva_partida()
    g.fecha_inicio, g.semana, g.tiempo = fecha, 0, tiempo
    return g


# ------------------------------------------------------------------ clima
@pytest.mark.parametrize("mes, est", [(1, "inverno"), (4, "primavera"), (7, "verán"), (10, "outono")])
def test_estacion_por_mes(mes, est):
    assert clima.estacion(date(2027, mes, 15)) == est


def test_en_galicia_llueve_mas_en_invierno_que_en_verano():
    rng = random.Random(1)
    inv = sum(clima.sortear_tiempo(date(2027, 1, 10), rng) == "chuvia" for _ in range(500))
    ver = sum(clima.sortear_tiempo(date(2027, 7, 10), rng) == "chuvia" for _ in range(500))
    assert inv > 2 * ver


def test_el_prado_crece_en_primavera_y_casi_nada_en_invierno():
    assert clima.crecimiento_prado(date(2027, 4, 1), "sol") > 5 * clima.crecimiento_prado(date(2027, 1, 10), "sol")
    # en verano, sin lluvia, el prado se seca
    assert clima.crecimiento_prado(date(2027, 7, 1), "chuvia") > clima.crecimiento_prado(date(2027, 7, 1), "sol")


def test_el_calor_baja_la_leche():
    a, b = granja_en(date(2027, 7, 5), "sol"), granja_en(date(2027, 7, 5), "calor")
    assert b.avanzar_semana().litros < a.avanzar_semana().litros


# ------------------------------------------------------------- alimentación
def test_pastoreo_ahorra_forraje():
    con, sin = granja_en(date(2027, 5, 3)), granja_en(date(2027, 5, 3))
    sin.pastoreo = False
    con.avanzar_semana()
    sin.avanzar_semana()
    assert con.ultimo_consumo["pasto"] > 0 and sin.ultimo_consumo["pasto"] == 0
    assert con.inventario.cantidad("silo") > sin.inventario.cantidad("silo")


def test_en_invierno_no_se_pasta():
    g = granja_en(date(2027, 1, 11))
    g.avanzar_semana()
    assert g.ultimo_consumo["pasto"] == 0


def test_compra_automatica_evita_la_falta_pero_con_recargo():
    g = Granja.nueva_partida()
    g.inventario.cantidades["pienso"] = 0
    r = g.avanzar_semana()
    compra = next(e for e in r.eventos if e.tipo == "compra")
    assert not any(e.tipo == "falta_recurso" for e in r.eventos)
    kg = compra.metadata["compras"][0][1]
    assert -compra.impacto_economico == pytest.approx(kg * g.params["recargo_compra_urgente"] * 0.34, rel=0.15)


def test_el_silo_no_se_compra():
    g = Granja.nueva_partida()
    assert "no se compra" in g.comprar_recurso("silo", 1000)


def test_forraje_caro_en_invierno():
    inv, ver = granja_en(date(2027, 1, 4)), granja_en(date(2027, 7, 5))
    campo.actualizar_precios(inv)
    campo.actualizar_precios(ver)
    assert inv.precios["heno"] > ver.precios["heno"] * 1.2


# ----------------------------------------------------------------- campo
def test_ensilar_hierba_llena_el_silo_y_cuesta():
    g = granja_en(date(2027, 5, 3))
    base = g.parcelas[0]
    base.biomasa = 3000
    silo, dinero = g.inventario.cantidad("silo"), g.dinero
    msg = g.ensilar("base")
    esperado = (3000 - campo.RESIDUO_PRADO) * base.superficie_ha
    assert g.inventario.cantidad("silo") == pytest.approx(silo + esperado)
    assert g.dinero < dinero and "Ensilados" in msg
    assert base.biomasa == campo.RESIDUO_PRADO


def test_con_lluvia_no_se_ensila():
    g = granja_en(date(2027, 5, 3), "chuvia")
    g.parcelas[0].biomasa = 3000
    assert "lloviendo" in g.ensilar("base")
    t = next(t for t in tareas_semana(g) if t.tipo == "ensilar")
    assert t.accion is None and "Llueve" in t.detalle


def test_lo_que_no_cabe_en_el_silo_se_pierde():
    g = granja_en(date(2027, 5, 3))
    g.parcelas[0].biomasa = 3500
    g.inventario.cantidades["silo"] = g.inventario.capacidad("silo") - 1000
    assert "se han perdido" in g.ensilar("base")
    assert g.inventario.cantidad("silo") == g.inventario.capacidad("silo")


def test_maiz_solo_en_abril_y_mayo():
    g = granja_en(date(2027, 2, 1))
    assert "abril y mayo" in g.sembrar_maiz("base")
    g = granja_en(date(2027, 4, 12))
    assert "Sembrado" in g.sembrar_maiz("base")
    assert g.parcelas[0].uso == "maiz"


def test_ciclo_completo_del_maiz():
    g = granja_en(date(2027, 4, 12))
    g.sembrar_maiz("base")
    p = g.parcelas[0]
    for _ in range(25):
        g.avanzar_semana()
    assert p.maiz_progreso == 1.0
    assert any(t.tipo == "cosecha" for t in tareas_semana(g)) or g.tiempo == "chuvia"
    g.tiempo = "sol"
    silo = g.inventario.cantidad("silo")
    g.ensilar("base")
    assert g.inventario.cantidad("silo") > silo + 10_000
    assert p.uso == "rastrojo"


def test_maiz_sin_cosechar_en_diciembre_se_estropea():
    g = granja_en(date(2027, 12, 6))
    p = g.parcelas[0]
    p.uso, p.maiz_progreso, p.maiz_calidad = "maiz", 1.0, 1.0
    avisos = campo.crecer_campo(g, g.fecha, "chuvia")
    assert p.maiz_calidad < 1.0 and any("echando a perder" in a for a in avisos)


def test_rastrojo_vuelve_a_ser_prado_en_marzo():
    g = granja_en(date(2027, 3, 1))
    p = g.parcelas[0]
    p.uso, p.biomasa = "rastrojo", 0
    campo.crecer_campo(g, date(2027, 3, 3), "sol")
    assert p.uso == "prado" and p.biomasa > 0


def test_semanas_de_comida_y_tarea_de_compra():
    g = Granja.nueva_partida()
    g.inventario.cantidades["pienso"] = 500
    assert semanas_de_comida(g)["pienso"] < 1
    assert any(t.tipo == "stock" and "pienso" in t.texto for t in tareas_semana(g))


# --------------------------------------------------------------- guardado
def test_guardado_conserva_campo_y_clima(tmp_path):
    g = granja_en(date(2027, 4, 12), "xeada")
    g.sembrar_maiz("base")
    g.pastoreo = False
    for _ in range(3):
        g.avanzar_semana()
    c = persistencia.cargar(persistencia.guardar(g, tmp_path / "p.json"))
    assert c.tiempo == g.tiempo and not c.pastoreo
    assert c.parcelas[0].uso == "maiz" and c.parcelas[0].maiz_progreso == g.parcelas[0].maiz_progreso
    assert c.precios == g.precios
    a, b = g.avanzar_semana(), c.avanzar_semana()
    assert [e.mensaje for e in a.eventos] == [e.mensaje for e in b.eventos]


def test_partida_de_la_fase_2_se_abre_sin_silo():
    d = persistencia.granja_a_dict(Granja.nueva_partida())
    d["formato"] = 2
    for k in ("tiempo", "pastoreo", "compra_automatica", "precios"):
        d.pop(k)
    d["inventario"]["cantidades"].pop("silo")
    d["inventario"]["capacidades"].pop("silo")
    for p in d["parcelas"]:
        for k in ("uso", "biomasa", "maiz_progreso", "maiz_calidad"):
            p.pop(k)
    g = persistencia.granja_desde_dict(d)
    assert g.inventario.capacidad("silo") > 0 and g.parcelas[0].uso == "prado"
    g.avanzar_semana()
