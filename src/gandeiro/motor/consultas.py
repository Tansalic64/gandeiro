"""Consultas de gestión: filtros del rebaño, tareas de la semana y calendario."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from gandeiro.motor import biologia as bio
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
    consumo = consumo_semanal(g)
    agua_max = g.inventario.capacidad("agua") * p.get("agua_renovacion_semanal", 1.5)
    if consumo.pop("agua") > agua_max:
        tareas.append(Tarea(Prioridad.URGENTE, "agua", "Faltan bebederos",
                            f"El rebaño bebe más de {agua_max:.0f} l/semana: construye otro bebedero"))
    for recurso, necesidad in consumo.items():
        hay = g.inventario.cantidad(recurso)
        if hay < necesidad:
            prio = Prioridad.URGENTE if hay < necesidad * 0.5 else Prioridad.IMPORTANTE
            tareas.append(Tarea(prio, "stock", f"Reponer {recurso}",
                                f"Hay {hay:.0f} y el rebaño necesita {necesidad:.0f} esta semana"))
    return sorted(tareas, key=lambda t: (t.prioridad, t.tipo, t.texto))


def consumo_semanal(g: Granja) -> dict[str, float]:
    """Misma fórmula que Granja._fase_ordenanza_y_produccion."""
    c = {"pienso": 0.0, "heno": 0.0, "agua": float(len(g.rebano) * 25 * 7)}
    for v in g.rebano:
        c["pienso"] += 7 * (1.0 if v.en_lactacion else 0.7 if v.partos else 0.6)
        c["heno"] += 7 * (0.5 if v.en_lactacion else 1.0 if v.partos else 0.8)
    return c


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
