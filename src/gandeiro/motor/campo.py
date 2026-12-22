"""Alimentación y trabajo en el campo (fase 3): raciones en kg, pastoreo, ensilado y maíz.

Unidades: pienso en kg; forraje (prado, silo, heno) en kg de materia seca (MS).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from gandeiro.motor import clima
from gandeiro.motor.animal import Vaca

if TYPE_CHECKING:
    from gandeiro.motor.granja import Granja
    from gandeiro.motor.infraestructura import Parcela

RESIDUO_PRADO = 700.0        # kg MS/ha que hay que dejar para que el prado rebrote
MAX_PRADO = 3500.0           # kg MS/ha como máximo
MIN_ENSILAR = 1800.0         # kg MS/ha para que compense segar
FRACCION_PASTO = 0.4         # parte del forraje que pueden comer pastando
RENDIMIENTO_MAIZ = 15000.0   # kg MS/ha de una buena cosecha de maíz
SEMANAS_MAIZ = 20            # de la siembra a la cosecha
MESES_SIEMBRA_MAIZ = (4, 5)
PRECIO_BASE = {"pienso": 0.34, "heno": 0.19, "agua": 0.0006}
FACTOR_HENO_ESTACION = {"inverno": 1.25, "primavera": 1.0, "verán": 0.85, "outono": 1.05}


# ----------------------------------------------------------------- raciones
def racion_dia(v: Vaca, racion_alta: bool, secas_controladas: bool) -> tuple[float, float]:
    """(kg de pienso, kg MS de forraje) que come una vaca al día."""
    if v.partos == 0:
        crecimiento = min(1.0, v.edad_dias / 600)
        return 1.5 + 1.0 * crecimiento, 2.0 + 6.0 * crecimiento
    if v.en_lactacion:
        return (10.0 if racion_alta else 8.0), 14.0
    return (2.0, 9.0) if secas_controladas else (2.5, 11.0)


@dataclass
class Necesidades:
    pienso: float          # kg para toda la semana
    forraje: float         # kg MS para toda la semana
    forraje_pastable: float  # parte del forraje de vacas adultas que podría venir del prado


def necesidades_semana(g: Granja) -> Necesidades:
    pienso = forraje = pastable = 0.0
    eficiencia = 0.95 if "unifeed" in getattr(g, "inversiones", []) else 1.0   # carro mezclador
    for v in g.rebano:
        c, f = racion_dia(v, g.racion_alta, g.racion_secas_controlada)
        pienso += 7 * c * eficiencia
        forraje += 7 * f
        if v.partos > 0:
            pastable += 7 * f * FRACCION_PASTO
    return Necesidades(pienso, forraje, pastable)


# ------------------------------------------------------------------ precios
def actualizar_precios(g: Granja) -> None:
    """Precios de mercado de la semana: el forraje es caro en invierno y barato en verano."""
    est = clima.estacion(g.fecha)
    ruido_pienso = g.precios.get("ruido_pienso", 0.0) + g.rng.uniform(-0.004, 0.004)
    g.precios["ruido_pienso"] = max(-0.04, min(0.04, ruido_pienso))
    g.precios["pienso"] = round(PRECIO_BASE["pienso"] + g.precios["ruido_pienso"], 4)
    g.precios["heno"] = round(PRECIO_BASE["heno"] * FACTOR_HENO_ESTACION[est] * g.rng.uniform(0.97, 1.03), 4)
    g.precios["agua"] = PRECIO_BASE["agua"]


# ------------------------------------------------------------------ prados
def prados_pastables(g: Granja) -> list[Parcela]:
    return [p for p in g.parcelas if p.comprada and p.uso == "prado"]


def pasto_disponible(g: Granja) -> float:
    return sum(max(0.0, p.biomasa - RESIDUO_PRADO) * p.superficie_ha for p in prados_pastables(g))


def pastar(g: Granja, cantidad: float) -> float:
    """Las vacas comen hasta `cantidad` kg MS del prado; devuelve lo que han comido."""
    disponible = pasto_disponible(g)
    comido = min(cantidad, disponible)
    if comido <= 0:
        return 0.0
    for p in prados_pastables(g):
        parte = max(0.0, p.biomasa - RESIDUO_PRADO) * p.superficie_ha / disponible
        p.biomasa -= comido * parte / p.superficie_ha
    return comido


def crecer_campo(g: Granja, d: date, tiempo: str) -> list[str]:
    """Una semana de crecimiento. Devuelve avisos para el diario."""
    avisos = []
    for p in g.parcelas:
        if not p.comprada:
            # el prado ajeno también crece: al comprarlo llega con hierba
            p.biomasa = min(MAX_PRADO, p.biomasa + clima.crecimiento_prado(d, tiempo) * 0.6)
            continue
        if p.uso == "prado":
            p.biomasa = min(MAX_PRADO, p.biomasa + clima.crecimiento_prado(d, tiempo))
        elif p.uso == "maiz":
            if p.maiz_progreso < 1.0:
                p.maiz_progreso = min(1.0, p.maiz_progreso + clima.factor_maiz(tiempo) / SEMANAS_MAIZ)
                if tiempo == "calor":
                    p.maiz_calidad *= 0.97
                if p.maiz_progreso >= 1.0:
                    avisos.append(f"El maíz de {p.nombre} está listo: cosecha antes de diciembre.")
            elif d.month in (12, 1, 2):
                p.maiz_calidad *= 0.85
                avisos.append(f"El maíz de {p.nombre} se está echando a perder en el campo.")
        elif p.uso == "rastrojo" and d.month == 3 and d.day <= 7:
            p.uso, p.biomasa = "prado", 300.0
            avisos.append(f"{p.nombre} se ha vuelto a sembrar de prado.")
    return avisos


# ---------------------------------------------------------- acciones de campo
def puede_ensilar_prado(p: Parcela) -> bool:
    return p.comprada and p.uso == "prado" and p.biomasa >= MIN_ENSILAR


def ensilar(g: Granja, parcela_id: str) -> str:
    p = next(x for x in g.parcelas if x.id == parcela_id)
    par = g.params
    if not p.comprada:
        return f"{p.nombre} no es tuya."
    if not clima.se_puede_ensilar(g.tiempo):
        return "Está lloviendo: no se puede segar ni ensilar esta semana."
    if p.uso == "prado":
        if p.biomasa < MIN_ENSILAR:
            return f"En {p.nombre} aún hay poca hierba ({p.biomasa:.0f} kg MS/ha)."
        kg = (p.biomasa - RESIDUO_PRADO) * p.superficie_ha
        coste_kg = par.get("coste_ensilado_kg", 0.025)
        p.biomasa = RESIDUO_PRADO
        que = "hierba"
    elif p.uso == "maiz":
        if p.maiz_progreso < 1.0:
            return f"El maíz de {p.nombre} no está maduro ({p.maiz_progreso:.0%})."
        kg = RENDIMIENTO_MAIZ * p.superficie_ha * p.maiz_calidad
        coste_kg = par.get("coste_cosecha_maiz_kg", 0.02)
        p.uso, p.maiz_progreso, p.maiz_calidad, p.biomasa = "rastrojo", 0.0, 1.0, 0.0
        que = "maíz"
    else:
        return f"En {p.nombre} no hay nada que cosechar hasta que vuelva a ser prado."
    sobra = g.inventario.almacenar("silo", kg)
    guardado = kg - sobra
    g.horas_extra += 8.0
    g.campana.ensilado_kg += guardado
    coste = kg * coste_kg
    g.dinero -= coste
    msg = f"Ensilados {guardado / 1000:.1f} t de {que} de {p.nombre} ({coste:.0f} €)."
    if sobra > 0:
        msg += f" No cabían {sobra / 1000:.1f} t en el silo y se han perdido."
    return msg


def puede_sembrar_maiz(g: Granja, p: Parcela) -> bool:
    return p.comprada and p.uso in ("prado", "rastrojo") and g.fecha.month in MESES_SIEMBRA_MAIZ


def sembrar_maiz(g: Granja, parcela_id: str) -> str:
    p = next(x for x in g.parcelas if x.id == parcela_id)
    if not p.comprada:
        return f"{p.nombre} no es tuya."
    if g.fecha.month not in MESES_SIEMBRA_MAIZ:
        return "El maíz se siembra en abril y mayo."
    if p.uso == "maiz":
        return f"{p.nombre} ya está sembrada de maíz."
    coste = g.params.get("coste_siembra_maiz_ha", 650.0) * p.superficie_ha
    if g.dinero < coste:
        return f"No hay dinero para sembrar ({coste:.0f} €)."
    g.dinero -= coste
    g.horas_extra += 6.0
    p.uso, p.maiz_progreso, p.maiz_calidad, p.biomasa = "maiz", 0.0, 1.0, 0.0
    return f"Sembrado maíz en {p.nombre} ({coste:.0f} €). Estará listo en unas {SEMANAS_MAIZ} semanas."
