import json

import pytest

from gandeiro import partidas
from gandeiro.motor import persistencia
from gandeiro.motor.animal import EstadoReproductivo, Salud
from gandeiro.motor.consultas import (
    FILTROS,
    Prioridad,
    calendario,
    contar_filtros,
    filtrar_rebano,
    ordenar,
    tareas_semana,
)
from gandeiro.motor.granja import Granja


# ------------------------------------------------------------ persistencia
def test_guardar_y_cargar_conserva_el_estado(tmp_path):
    g = Granja.nueva_partida(11)
    for _ in range(6):
        g.avanzar_semana()
    g.comprar_parcela("norte")
    ruta = persistencia.guardar(g, tmp_path / "p.json")
    c = persistencia.cargar(ruta)
    assert c.semana == g.semana and c.dinero == g.dinero
    assert [v.crotal for v in c.rebano] == [v.crotal for v in g.rebano]
    assert c.rebano[0].estado is g.rebano[0].estado
    assert c.parcelas[1].comprada
    assert c.inventario.cantidades == g.inventario.cantidades
    assert len(c.historial) == 6 and c.historial[-1].eventos == g.historial[-1].eventos


def test_partida_cargada_continua_identica(tmp_path):
    """El estado del azar se guarda: cargar no cambia lo que va a pasar."""
    a = Granja.nueva_partida(5)
    for _ in range(10):
        a.avanzar_semana()
    a.inseminar(next(v.crotal for v in a.rebano if a.puede_inseminar(v.crotal)))
    b = persistencia.cargar(persistencia.guardar(a, tmp_path / "x.json"))
    for _ in range(20):
        ra, rb = a.avanzar_semana(), b.avanzar_semana()
        assert [e.mensaje for e in ra.eventos] == [e.mensaje for e in rb.eventos]
    assert a.dinero == pytest.approx(b.dinero)


def test_archivo_danado_da_error_claro(tmp_path):
    malo = tmp_path / "malo.json"
    malo.write_text("{esto no es json", encoding="utf-8")
    with pytest.raises(persistencia.ErrorPartida):
        persistencia.cargar(malo)
    malo.write_text(json.dumps({"hola": 1}), encoding="utf-8")
    with pytest.raises(persistencia.ErrorPartida):
        persistencia.cargar(malo)


def test_partida_de_version_futura_se_rechaza(tmp_path):
    d = persistencia.granja_a_dict(Granja.nueva_partida())
    d["formato"] = 99
    with pytest.raises(persistencia.ErrorPartida, match="más nueva"):
        persistencia.granja_desde_dict(d)


def test_ranuras_en_carpeta_configurable(tmp_path, monkeypatch):
    monkeypatch.setenv("GANDEIRO_PARTIDAS", str(tmp_path))
    assert partidas.listar()["1"] is None
    g = Granja.nueva_partida()
    g.avanzar_semana()
    partidas.guardar(g, "1")
    info = partidas.listar()["1"]
    assert info["semana"] == 1 and info["vacas"] == 20
    assert partidas.cargar("1").semana == 1
    assert not list(tmp_path.glob(".guardando-*"))   # no quedan temporales


# -------------------------------------------------------- filtros y tareas
def test_filtros_cuadran_con_el_rebano():
    g = Granja.nueva_partida()
    n = contar_filtros(g)
    assert n["todas"] == 20
    assert n["novillas"] == 3
    assert n["ordeno"] + n["secas"] + n["novillas"] == 20
    assert all(v.en_lactacion for v in filtrar_rebano(g, "ordeno"))
    assert set(FILTROS) >= {"inseminar", "secar", "enfermas"}


def test_ordenar_por_leche_de_mayor_a_menor():
    g = Granja.nueva_partida()
    vacas = ordenar(g, filtrar_rebano(g, "ordeno"), "leche")
    litros = [v.leche_diaria(9600) for v in vacas]
    assert litros == sorted(litros, reverse=True)


def test_mastitis_es_tarea_urgente_y_se_resuelve():
    g = Granja.nueva_partida()
    v = filtrar_rebano(g, "ordeno")[0]
    v.salud = Salud.MASTITIS
    t = next(t for t in tareas_semana(g) if t.crotal == v.crotal and t.tipo == "tratar")
    assert t.prioridad is Prioridad.URGENTE
    getattr(g, t.accion)(t.crotal)
    assert not any(t.tipo == "tratar" and t.crotal == v.crotal for t in tareas_semana(g))


def test_vaca_cerca_del_parto_pide_secado():
    g = Granja.nueva_partida()
    v = filtrar_rebano(g, "ordeno")[0]
    v.estado = EstadoReproductivo.GESTANTE
    v.dias_gestacion = g.params["gestacion_dias"] - 62
    assert any(t.tipo == "secar" and t.crotal == v.crotal for t in tareas_semana(g))
    g.secar(v.crotal)
    assert not any(t.tipo == "secar" and t.crotal == v.crotal for t in tareas_semana(g))


def test_falta_de_stock_aparece_como_tarea():
    g = Granja.nueva_partida()
    g.inventario.cantidades["pienso"] = 10
    assert any(t.tipo == "stock" and "pienso" in t.texto for t in tareas_semana(g))


def test_calendario_preve_partos_en_su_semana():
    g = Granja.nueva_partida()
    v = g.rebano[0]
    v.estado, v.en_lactacion = EstadoReproductivo.GESTANTE, False
    v.dias_gestacion = g.params["gestacion_dias"] - 20
    hitos = [h for h in calendario(g) if h.crotal == v.crotal and h.tipo == "parto"]
    assert hitos and hitos[0].semana == 2
