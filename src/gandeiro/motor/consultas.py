"""Consultas de gestión: filtros del rebaño, tareas de la semana y calendario."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from gandeiro.motor import biologia as bio
from gandeiro.motor import campana, campo, clima, economia, sanidad
from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca
from gandeiro.motor.granja import Granja

# Días antes del parto en los que conviene secar (periodo seco + margen de una semana)
MARGEN_SECADO = 7


# ------------------------------------------------------------------ filtros
def para_secar(g: Granja, v: Vaca) -> bool:
    if not (v.en_lactacion and v.estado is EstadoReproductivo.GESTANTE):
        return False
    restante = g.params["gestacion_dias"] - v.dias_gestacion
    return restante <= g.params["periodo_seco_dias"] + MARGEN_SECADO


FILTROS: dict[str, tuple[str, callable]] = {
    "todas": ("Todas", lambda g, v: True),
    "ordeno": ("En ordeño", lambda g, v: v.en_lactacion),
    "inseminar": ("En celo", lambda g, v: g.puede_inseminar(v.crotal)),
    "gestantes": ("Gestantes", lambda g, v: v.estado is EstadoReproductivo.GESTANTE),
    "secar": ("Para secar", para_secar),
    "secas": ("Secas", lambda g, v: not v.en_lactacion and v.partos > 0),
    "novillas": ("Novillas", lambda g, v: v.partos == 0),
    "cc": ("Condición mala", lambda g, v: v.cc < bio.CC_BAJA or (v.cc >= bio.CC_GORDA and v.partos > 0)),
    "rcs": ("Células altas", lambda g, v: (v.rcs_conocida or 0) >= sanidad.LIMITE_RCS),
    "enfermas": ("Enfermas", lambda g, v: v.salud is not Salud.SANA),
}


def filtrar_rebano(g: Granja, filtro: str = "todas") -> list[Vaca]:
    _, cond = FILTROS[filtro]
    return [v for v in g.rebano if cond(g, v)]


def contar_filtros(g: Granja) -> dict[str, int]:
    return {clave: len(filtrar_rebano(g, clave)) for clave in FILTROS}


COLUMNAS_ORDEN = {
    "nombre": lambda g, v: v.nombre,
    "estado": lambda g, v: v.etiqueta,
    "leche": lambda g, v: -v.leche_diaria(g.params["produccion_305d_kg"], g.racion_alta),
    "del": lambda g, v: -v.dias_en_leche,
    "partos": lambda g, v: -v.partos,
    "cc": lambda g, v: v.cc,
    "rcs": lambda g, v: -(v.rcs_conocida or 0),
    "reproduccion": lambda g, v: (v.estado.value, -v.dias_gestacion),
}


def ordenar(g: Granja, vacas: list[Vaca], columna: str, invertir: bool = False) -> list[Vaca]:
    return sorted(vacas, key=lambda v: COLUMNAS_ORDEN[columna](g, v), reverse=invertir)


# ------------------------------------------------------------------- tareas
class Prioridad(IntEnum):
    URGENTE = 0
    IMPORTANTE = 1
    AVISO = 2


@dataclass(frozen=True)
class Tarea:
    prioridad: Prioridad
    tipo: str          # tratar | secar | inseminar | ternera | parto | diagnostico | stock | cc | secas
    texto: str
    detalle: str
    crotal: str | None = None   # vaca afectada (o id de la cría en las terneras)
    accion: str | None = None   # nombre del método de Granja que la resuelve
    alternativa: str | None = None   # segunda acción posible (p. ej. vender en vez de criar)


def tareas_semana(g: Granja) -> list[Tarea]:
    """Lo que el jugador debería atender antes de avanzar la semana."""
    p = g.params
    tareas: list[Tarea] = []
    for c in g.crias_pendientes:
        plazas = g.plazas_libres()
        det = (f"Hija de {c.madre} · {plazas} plazas libres · si no decides, se vende"
               if plazas > 0 else f"Hija de {c.madre} · corrales llenos: solo se puede vender")
        tareas.append(Tarea(Prioridad.URGENTE, "ternera", f"Ternera de {c.madre}", det, c.id,
                            "criar_ternera" if plazas > 0 else None, "vender_ternera"))
    gordas = 0
    for v in g.rebano:
        if v.salud is Salud.MASTITIS:
            tareas.append(Tarea(Prioridad.URGENTE, "tratar", f"Tratar a {v.nombre}",
                                "Mastitis: su leche se está tirando", v.crotal, "llamar_veterinario"))
        if para_secar(g, v):
            dias = p["gestacion_dias"] - v.dias_gestacion
            prio = Prioridad.URGENTE if dias <= p["periodo_seco_dias"] else Prioridad.IMPORTANTE
            tareas.append(Tarea(prio, "secar", f"Secar a {v.nombre}",
                                f"Pare en {dias} días; el periodo seco es de {p['periodo_seco_dias']}",
                                v.crotal, "secar"))
        if g.puede_inseminar(v.crotal):
            det = "Celo detectado: solo dura esta semana"
            if v.cc < bio.CC_BAJA:
                det += f" (CC {v.cc_texto}: fertilidad baja)"
            tareas.append(Tarea(Prioridad.URGENTE, "inseminar", f"Inseminar a {v.nombre}",
                                det, v.crotal, "inseminar"))
        if v.cc < bio.CC_BAJA and v.partos > 0:
            motivo = "no sale en celo" if v.cc < bio.CC_ANESTRO else "le cuesta quedar gestante"
            tareas.append(Tarea(Prioridad.AVISO, "cc", f"{v.nombre} está delgada",
                                f"CC {v.cc_texto}: {motivo}. Prueba la ración de alta producción", v.crotal))
        if not v.en_lactacion and v.partos > 0 and v.cc >= bio.CC_GORDA - 0.25:
            gordas += 1
        if v.estado is EstadoReproductivo.GESTANTE:
            dias = p["gestacion_dias"] - v.dias_gestacion
            if 0 <= dias <= 14:
                tareas.append(Tarea(Prioridad.AVISO, "parto", f"Parto de {v.nombre}",
                                    f"Previsto en {dias} días: prepara la paridera", v.crotal))
        if v.estado is EstadoReproductivo.INSEMINADA:
            dias = p["ciclo_estral_dias"] - v.dias_desde_ia
            if dias <= 7:
                tareas.append(Tarea(Prioridad.AVISO, "diagnostico", f"Diagnóstico de {v.nombre}",
                                    f"Se sabrá si está gestante en {max(0, dias)} días", v.crotal))

    if gordas and not g.racion_secas_controlada:
        tareas.append(Tarea(Prioridad.IMPORTANTE, "secas", "Controlar la ración de las secas",
                            f"{gordas} seca{'s' if gordas > 1 else ''} con CC alta: más partos difíciles",
                            None, "cambiar_racion_secas"))
    agua_max = g.inventario.capacidad("agua") * p.get("agua_renovacion_semanal", 1.5)
    if len(g.rebano) * 25 * 7 > agua_max:
        tareas.append(Tarea(Prioridad.URGENTE, "agua", "Faltan bebederos",
                            f"El rebaño bebe más de {agua_max:.0f} l/semana: construye otro bebedero"))
    tareas.extend(_tareas_comida(g))
    tareas.extend(_tareas_campo(g))
    tareas.extend(_tareas_sanidad(g))
    tareas.extend(_tareas_economia(g))
    return sorted(tareas, key=lambda t: (t.prioridad, t.tipo, t.texto))


def semanas_de_comida(g: Granja) -> dict[str, float]:
    """Cuántas semanas duran el pienso y el forraje almacenados al ritmo actual."""
    nec = campo.necesidades_semana(g)
    pasto = 0.0
    if g.pastoreo and clima.se_puede_pastar(g.fecha, g.tiempo):
        pasto = min(nec.forraje_pastable, campo.pasto_disponible(g))
    forraje_neto = max(1.0, nec.forraje - pasto)
    forraje = g.inventario.cantidad("silo") + g.inventario.cantidad("heno")
    return {"pienso": g.inventario.cantidad("pienso") / max(1.0, nec.pienso),
            "forraje": forraje / forraje_neto}


def _tareas_comida(g: Granja) -> list[Tarea]:
    tareas = []
    recargo = "se comprará con un 20 % de recargo" if g.compra_automatica else "el rebaño pasará hambre"
    for recurso, nombre, minimo in (("pienso", "pienso", 2), ("forraje", "forraje", 3)):
        sem = semanas_de_comida(g)[recurso]
        if sem < minimo:
            prio = Prioridad.URGENTE if sem < 1 and not g.compra_automatica else Prioridad.IMPORTANTE
            comprar = "pienso" if recurso == "pienso" else "heno"
            precio = g.precios.get(comprar, 0)
            tareas.append(Tarea(prio, "stock", f"Comprar {nombre}",
                                f"Queda para {sem:.1f} semanas; si se acaba, {recargo}. "
                                f"Hoy: {precio:.2f} €/kg".replace(".", ",", 1)))
    return tareas


def _tareas_campo(g: Granja) -> list[Tarea]:
    tareas = []
    llueve = not clima.se_puede_ensilar(g.tiempo)
    for parcela in g.parcelas:
        if not parcela.comprada:
            continue
        if parcela.uso == "maiz" and parcela.maiz_progreso >= 1.0:
            tareas.append(Tarea(
                Prioridad.URGENTE, "cosecha", f"Cosechar el maíz de {parcela.nombre}",
                "Llueve: espera a una semana seca" if llueve else
                f"Unas {campo.RENDIMIENTO_MAIZ * parcela.superficie_ha * parcela.maiz_calidad / 1000:.0f} t "
                "para el silo; en diciembre se estropea",
                parcela.id, None if llueve else "ensilar"))
        elif parcela.uso == "prado" and parcela.biomasa >= 2600 and clima.estacion(g.fecha) != "inverno":
            kg = (parcela.biomasa - campo.RESIDUO_PRADO) * parcela.superficie_ha
            tareas.append(Tarea(
                Prioridad.IMPORTANTE, "ensilar", f"Ensilar la hierba de {parcela.nombre}",
                "Llueve: espera a una semana seca" if llueve else
                f"{kg / 1000:.1f} t de hierba en su punto; si esperas, deja de crecer",
                parcela.id, None if llueve else "ensilar"))
        if campo.puede_sembrar_maiz(g, parcela) and parcela.uso == "rastrojo":
            tareas.append(Tarea(Prioridad.AVISO, "siembra", f"Sembrar maíz en {parcela.nombre}",
                                "Abril y mayo son los meses de siembra", parcela.id, "sembrar_maiz"))
    return tareas


def _tareas_sanidad(g: Granja) -> list[Tarea]:
    S, est = sanidad, g.sanidad
    tareas = []
    sin_control = g.semana - est.ultimo_control if est.ultimo_control >= 0 else 999
    if g.calidad:
        ult = g.calidad[-1]
        media_rcs, media_ufc = S.medias_movil(g)
        if ult.rcs >= S.LIMITE_RCS or media_rcs >= S.LIMITE_RCS * 0.9:
            tareas.append(Tarea(
                Prioridad.URGENTE, "calidad", "Células altas en el tanque",
                f"{ult.rcs:.0f} mil/ml esta semana, media {media_rcs:.0f} (límite 400): busca las vacas con un control",
                None, "control_lechero" if sin_control > 2 else None))
        if ult.ufc >= S.LIMITE_UFC or media_ufc >= S.LIMITE_UFC * 0.8:
            tareas.append(Tarea(
                Prioridad.IMPORTANTE, "calidad", "Bacterias altas en la leche",
                f"{ult.ufc:.0f} mil/ml (límite 100): mejora la higiene del ordeño",
                None, None if g.rutina_completa else "cambiar_rutina"))
    if sin_control >= 8 and not any(t.accion == "control_lechero" for t in tareas):
        tareas.append(Tarea(Prioridad.AVISO, "control", "Hacer un control lechero",
                            "Mide las células de cada vaca y destapa las mastitis ocultas"
                            if est.ultimo_control < 0 else f"El último fue hace {sin_control} semanas",
                            None, "control_lechero"))
    for v in g.rebano:
        if (v.rcs_conocida or 0) >= S.LIMITE_RCS and v.en_lactacion and v.salud is Salud.SANA:
            if v.cronica:
                tareas.append(Tarea(Prioridad.IMPORTANTE, "celulas", f"Mastitis crónica en {v.nombre}",
                                    "No respondió al tratamiento: sécala (el secado suele curarla) o véndela",
                                    v.crotal, "secar", "vender_vaca"))
            else:
                tareas.append(Tarea(Prioridad.IMPORTANTE, "celulas", f"Células altas en {v.nombre}",
                                    f"{v.rcs_conocida} mil/ml en el control: trátala, sécala o véndela",
                                    v.crotal, "llamar_veterinario", "vender_vaca"))
    faltan = est.proxima_campana - g.semana
    if 0 < faltan <= 3:
        tareas.append(Tarea(Prioridad.AVISO, "saneamiento",
                            "Repetición del saneamiento" if est.retest else "Campaña de saneamiento",
                            f"La veterinaria oficial viene en {faltan} semana{'s' if faltan > 1 else ''}: "
                            "tuberculosis y brucelosis a todo el rebaño", None))
    if S.inmovilizada(g):
        tareas.append(Tarea(Prioridad.IMPORTANTE, "inmovilizada", "Explotación inmovilizada",
                            f"{est.inmovilizada_hasta - g.semana} semanas sin vender animales para vida", None))
    return tareas


def _tareas_economia(g: Granja) -> list[Tarea]:
    tareas = []
    h, disp = economia.horas_necesarias(g)["total"], economia.horas_disponibles(g)
    if h > disp:
        tareas.append(Tarea(Prioridad.IMPORTANTE, "trabajo", "Demasiado trabajo",
                            f"{h:.0f} h de {disp:.0f} posibles: contrata ayuda o invierte en maquinaria", None))
    if g.dinero < 0:
        tareas.append(Tarea(Prioridad.URGENTE, "banco", "Caja en números rojos",
                            f"Pagas intereses; por debajo de -{economia.LIMITE_DESCUBIERTO:,.0f} € llega la bancarrota"
                            .replace(",", "."), None))
    cap = campana.capitulo_actual(g) if g.modo == "campana" else None
    if cap:
        faltan = cap.semana_fin - g.semana
        pendientes = [o.texto for o in cap.objetivos if not o.cumple(g)]
        if faltan <= 6 and pendientes:
            tareas.append(Tarea(Prioridad.AVISO, "campana", f"Capítulo «{cap.titulo}»: quedan {faltan} semanas",
                                f"Falta: {pendientes[0].lower()}" + (f" y {len(pendientes) - 1} más" if len(pendientes) > 1
                                                                     else ""), None))
    return tareas


# ---------------------------------------------------------------- calendario
@dataclass(frozen=True)
class Previsto:
    semana: int        # semanas desde hoy (0 = esta semana)
    tipo: str          # parto | secado | diagnostico | celo
    vaca: str
    crotal: str


def calendario(g: Granja, semanas: int = 8) -> list[Previsto]:
    """Hitos previstos con el estado actual (sin contar decisiones futuras)."""
    p = g.params
    seco, gest = p["periodo_seco_dias"], p["gestacion_dias"]
    out: list[Previsto] = []

    def añadir(dias: int, tipo: str, v: Vaca):
        s = max(0, dias) // 7
        if s < semanas:
            out.append(Previsto(s, tipo, v.nombre, v.crotal))

    for v in g.rebano:
        if v.estado is EstadoReproductivo.GESTANTE:
            restante = gest - v.dias_gestacion
            añadir(restante, "parto", v)
            if v.en_lactacion:
                añadir(restante - seco, "secado", v)
        elif v.estado is EstadoReproductivo.INSEMINADA:
            añadir(p["ciclo_estral_dias"] - v.dias_desde_ia, "diagnostico", v)
        else:
            dias = bio.dias_hasta_celo(v, p)
            if v.celo_detectado():
                añadir(0, "celo", v)
            elif dias is not None:
                añadir(dias if dias > 0 else p["ciclo_estral_dias"], "celo", v)
    return sorted(out, key=lambda x: (x.semana, x.tipo, x.vaca))
