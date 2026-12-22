"""Estaciones y tiempo semanal de Galicia, y sus efectos en el campo y el rebaño."""

from __future__ import annotations

import random
from datetime import date

ESTACIONES = ("inverno", "primavera", "verán", "outono")
NOMBRE_ESTACION = {"inverno": "Inverno", "primavera": "Primavera", "verán": "Verán", "outono": "Outono"}
TIEMPOS = ("sol", "nubes", "chuvia", "calor", "xeada")
NOMBRE_TIEMPO = {"sol": "Sol", "nubes": "Nubrado", "chuvia": "Chuvia", "calor": "Onda de calor",
                 "xeada": "Xeada"}

# Probabilidad de cada tiempo por estación (clima atlántico: llueve mucho, veranos suaves)
PROB_TIEMPO = {
    "inverno":   {"chuvia": 0.48, "nubes": 0.27, "xeada": 0.15, "sol": 0.10},
    "primavera": {"chuvia": 0.33, "nubes": 0.30, "sol": 0.37},
    "verán":     {"sol": 0.55, "nubes": 0.18, "calor": 0.15, "chuvia": 0.12},
    "outono":    {"chuvia": 0.45, "nubes": 0.30, "sol": 0.25},
}

# Crecimiento del prado en kg de materia seca por hectárea y semana
CRECIMIENTO_PRADO = {"inverno": 40.0, "primavera": 420.0, "verán": 170.0, "outono": 230.0}
FACTOR_TIEMPO_PRADO = {"sol": 1.0, "nubes": 1.0, "chuvia": 1.2, "calor": 0.3, "xeada": 0.2}


def estacion(d: date) -> str:
    m = d.month
    if m in (12, 1, 2):
        return "inverno"
    if m in (3, 4, 5):
        return "primavera"
    if m in (6, 7, 8):
        return "verán"
    return "outono"


def sortear_tiempo(d: date, rng: random.Random) -> str:
    probs = PROB_TIEMPO[estacion(d)]
    r, acumulado = rng.random(), 0.0
    for tiempo, p in probs.items():
        acumulado += p
        if r < acumulado:
            return tiempo
    return next(iter(probs))


def crecimiento_prado(d: date, tiempo: str) -> float:
    """kg MS/ha que crece el prado esta semana. En verano, sin lluvia, el prado se seca."""
    est = estacion(d)
    factor = FACTOR_TIEMPO_PRADO[tiempo]
    if est == "verán":
        factor = {"chuvia": 1.7, "sol": 0.6}.get(tiempo, factor)
    return CRECIMIENTO_PRADO[est] * factor


def factor_maiz(tiempo: str) -> float:
    """Avance del maíz respecto a una semana normal de crecimiento."""
    return {"calor": 0.7, "xeada": 0.0, "chuvia": 1.1}.get(tiempo, 1.0)


def factor_leche(tiempo: str) -> float:
    """El estrés por calor baja la producción."""
    return 0.9 if tiempo == "calor" else 1.0


def factor_mastitis(tiempo: str) -> float:
    """Con lluvia hay barro en los accesos y más mastitis ambiental."""
    return {"chuvia": 1.3, "calor": 1.2}.get(tiempo, 1.0)


def se_puede_pastar(d: date, tiempo: str) -> bool:
    return estacion(d) != "inverno" and tiempo not in ("xeada",)


def se_puede_ensilar(tiempo: str) -> bool:
    """Con lluvia no se puede segar ni ensilar: la hierba se estropea."""
    return tiempo != "chuvia"
