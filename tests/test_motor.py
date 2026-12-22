from gandeiro.interfaz.formateador_eventos import formatear_evento
from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca
from gandeiro.motor.eventos import EventoSimulacion
from gandeiro.motor.granja import Granja, cargar_parametros


def vaca(**kw):
    base = dict(crotal="ES0000000001", nombre="Proba", raza="Frisona", edad_dias=900)
    base.update(kw)
    return Vaca(**base)


def test_avanzar_dias_gestante():
    v = vaca(estado=EstadoReproductivo.GESTANTE)
    v.avanzar_dias(7)
    assert v.edad_dias == 907 and v.dias_gestacion == 7


def test_vacia_no_suma_gestacion():
    v = vaca()
    v.avanzar_dias(7)
    assert v.dias_gestacion == 0


def test_curva_lactacion_tiene_pico():
    v = vaca(en_lactacion=True, partos=2)
    v.dias_en_leche = 5
    inicio = v.leche_diaria(9600)
    v.dias_en_leche = 50
    pico = v.leche_diaria(9600)
    v.dias_en_leche = 280
    final = v.leche_diaria(9600)
    assert pico > inicio and pico > final


def test_supresion_impide_vender_leche():
    v = vaca(en_lactacion=True, dias_en_leche=40, partos=2,
             salud=Salud.EN_TRATAMIENTO, dias_supresion=5)
    assert not v.leche_vendible()
    v.avanzar_dias(5)
    assert v.leche_vendible() and v.salud is Salud.SANA


def test_periodo_espera_voluntario():
    v = vaca(en_lactacion=True, dias_en_leche=30, partos=1)
    assert not v.puede_inseminarse(60)
    v.dias_en_leche = 65
    assert v.puede_inseminarse(60)


def test_semana_mueve_dinero_y_calendario():
    g = Granja.nueva_partida()
    dinero = g.dinero
    r = g.avanzar_semana()
    assert g.semana == 1 and r.litros > 0
    assert round(g.dinero - dinero, 2) == round(r.balance, 2)


def test_partida_reproducible():
    a, b = Granja.nueva_partida(7), Granja.nueva_partida(7)
    for _ in range(10):
        a.avanzar_semana()
        b.avanzar_semana()
    assert a.dinero == b.dinero


def test_no_puede_inseminarse_si_esta_en_tratamiento():
    v = vaca(estado=EstadoReproductivo.VACIA, edad_dias=500, salud=Salud.EN_TRATAMIENTO)
    assert not v.puede_inseminarse(60)


def test_no_inseminar_una_vaca_enferma_por_la_granja():
    v = vaca(estado=EstadoReproductivo.VACIA, edad_dias=500, salud=Salud.MASTITIS)
    g = Granja(params=cargar_parametros(), rebano=[v])
    msg = g.inseminar(v.crotal)
    assert "no está lista" in msg
    assert v.estado is EstadoReproductivo.VACIA


def test_secado_automatico_cerca_del_parto():
    v = vaca(estado=EstadoReproductivo.GESTANTE, en_lactacion=True, dias_en_leche=200,
             dias_gestacion=245, partos=1)
    g = Granja(params=cargar_parametros(), rebano=[v])
    g.avanzar_semana()
    assert not v.en_lactacion
    assert v.estado is EstadoReproductivo.GESTANTE or v.estado is EstadoReproductivo.VACIA


def test_eventos_tienen_tipo_y_categoria():
    v = vaca(estado=EstadoReproductivo.GESTANTE, en_lactacion=True, dias_en_leche=200,
             dias_gestacion=245, partos=1)
    g = Granja(params=cargar_parametros(), rebano=[v])
    resumen = g.avanzar_semana()
    assert resumen.eventos
    assert all(hasattr(e, "tipo") and hasattr(e, "categoria") for e in resumen.eventos)


def test_formatear_evento_muestra_categoria_y_mensaje():
    evento = EventoSimulacion(
        tipo="mastitis",
        categoria="salud",
        mensaje="Mastitis en Proba.",
        vaca="Proba",
    )
    assert formatear_evento(evento) == "Salud: Mastitis en Proba."


def test_nueva_partida_tiene_tres_parcelas_comprables_y_stock():
    g = Granja.nueva_partida()
    assert len(g.parcelas) == 4
    assert sum(not parcela.comprada for parcela in g.parcelas) == 3
    assert g.inventario.cantidad("pienso") > 0
    assert {instalacion.tipo for instalacion in g.instalaciones} == {
        "corral", "pasto", "almacen", "bebedero"
    }


def test_comprar_parcela_y_construir_almacen_aumenta_capacidad():
    g = Granja.nueva_partida()
    capacidad = g.inventario.capacidad("pienso")
    assert "Comprada" in g.comprar_parcela("norte")
    assert "Construido" in g.construir("almacen", "norte")
    assert g.inventario.capacidad("pienso") == capacidad + 4_000


def test_falta_de_pienso_genera_evento_y_reduce_produccion():
    normal = Granja.nueva_partida()
    con_falta = Granja.nueva_partida()
    con_falta.inventario.cantidades["pienso"] = 0
    con_falta.compra_automatica = False   # con compra automática no llega a faltar
    resumen = con_falta.avanzar_semana()
    faltas = [evento for evento in resumen.eventos if evento.tipo == "falta_recurso"]
    assert any(evento.metadata["recurso"] == "pienso" for evento in faltas)
    assert resumen.litros < normal.avanzar_semana().litros
