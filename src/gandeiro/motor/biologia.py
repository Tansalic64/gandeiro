"""Reglas biológicas de la fase 2: condición corporal, ciclo estral y crías (MP1274, MP1275).

Funciones puras sobre una vaca y los parámetros técnicos; el azar se pasa como
argumento para que la simulación siga siendo reproducible.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca

CC_MIN, CC_MAX = 1.0, 5.0
CC_ANESTRO = 2.25      # por debajo no sale en celo
CC_BAJA = 2.5          # por debajo la fertilidad cae y los celos se ven peor
CC_GORDA = 4.0         # al parto: más riesgo de distocia


# ------------------------------------------------------- condición corporal
def variacion_cc(v: Vaca, racion_alta: bool, secas_controladas: bool, falta_comida: bool) -> float:
    """Cambio semanal de la condición corporal según la fase productiva y la ración.

    Al inicio de la lactación la vaca produce más de lo que come (balance energético
    negativo) y pierde condición; al final la recupera; en el periodo seco engorda
    si la ración no se controla.
    """
    if v.partos == 0:
        delta = 0.02 if v.cc < 3.25 else 0.0
    elif v.en_lactacion:
        if v.dias_en_leche <= 70:
            delta = -0.04 if racion_alta else -0.07
        elif v.dias_en_leche <= 200:
            delta = 0.03 if racion_alta else 0.0
        else:
            delta = 0.06 if racion_alta else 0.03
    else:
        delta = 0.01 if secas_controladas else 0.06
    if falta_comida:
        delta -= 0.10
    return delta


def aplicar_cc(v: Vaca, delta: float) -> None:
    v.cc = round(min(CC_MAX, max(CC_MIN, v.cc + delta)), 3)


def factor_fertilidad(cc: float) -> float:
    if cc < CC_BAJA:
        return 0.55
    if cc > 3.75:
        return 0.8
    return 1.0


def riesgo_distocia(cc: float, p: dict) -> float:
    return p.get("riesgo_distocia_cc_alta", 0.18) if cc >= CC_GORDA else p.get("riesgo_distocia", 0.05)


# ------------------------------------------------------------- ciclo estral
def cicla(v: Vaca, p: dict) -> bool:
    """¿Está la vaca en edad/fase de salir en celo y ser inseminada?

    Una vaca enferma no cicla: la enfermedad retrasa el celo hasta que se cura.
    """
    if v.salud is not Salud.SANA:
        return False
    if v.estado is EstadoReproductivo.NOVILLA:
        return v.edad_dias >= p.get("edad_primera_ia_dias", 450)
    return v.estado is EstadoReproductivo.VACIA and (
        not v.en_lactacion or v.dias_en_leche >= p["periodo_espera_voluntario_dias"]
    )


def avanzar_ciclo(v: Vaca, p: dict, rng: random.Random, dias: int = 7, vigilancia: float = 1.0) -> str | None:
    """Avanza el ciclo una semana. Devuelve 'visible', 'silente', 'anestro' o None."""
    v.en_celo = v.celo_visible = False
    if not cicla(v, p):
        return None
    v.dias_ciclo += dias
    if v.dias_ciclo < p["ciclo_estral_dias"]:
        return None
    v.dias_ciclo -= p["ciclo_estral_dias"]
    if v.cc < CC_ANESTRO:
        return "anestro"
    v.en_celo = True
    prob = p.get("probabilidad_celo_visible", 0.7) * (0.6 if v.cc < CC_BAJA else 1.0) * vigilancia
    v.celo_visible = rng.random() < prob
    return "visible" if v.celo_visible else "silente"


def dias_hasta_celo(v: Vaca, p: dict) -> int | None:
    """Previsión del próximo celo para el calendario (None si no aplica aún)."""
    ciclo = p["ciclo_estral_dias"]
    if cicla(v, p):
        return max(0, ciclo - v.dias_ciclo)
    if v.estado is EstadoReproductivo.NOVILLA:
        return p.get("edad_primera_ia_dias", 450) - v.edad_dias + max(0, ciclo - v.dias_ciclo)
    if v.estado is EstadoReproductivo.VACIA and v.en_lactacion:
        return p["periodo_espera_voluntario_dias"] - v.dias_en_leche + max(0, ciclo - v.dias_ciclo)
    return None


# -------------------------------------------------------------------- crías
NOMBRES_CRIAS = ["Xeada", "Brétema", "Orballo", "Uxía", "Sabela", "Iria", "Antía", "Noa", "Maruxa",
                 "Carmiña", "Pomba", "Nube", "Raíña", "Faísca", "Mimosa", "Graciña", "Morena",
                 "Branca", "Castaña", "Roxa", "Lilaina", "Tola", "Xiana", "Ánxela", "Fía",
                 "Mariña", "Saleta", "Teixa", "Silveira", "Folla"]


@dataclass
class Cria:
    """Ternera recién nacida a la espera de que el jugador decida criarla o venderla."""

    id: str
    madre: str           # nombre de la madre
    madre_crotal: str
    raza: str
    semana: int          # semana de nacimiento


def nombre_libre(usados: set[str], rng: random.Random) -> str:
    libres = [n for n in NOMBRES_CRIAS if n not in usados]
    if libres:
        return rng.choice(libres)
    i = 2
    while True:
        for n in NOMBRES_CRIAS:
            if f"{n} {i}" not in usados:
                return f"{n} {i}"
        i += 1


def crotal_libre(usados: set[str], rng: random.Random) -> str:
    while True:
        c = f"ES0310{rng.randint(10_000_000, 99_999_999)}"
        if c not in usados:
            return c


def nueva_novilla(cria: Cria, nombre: str, crotal: str, rng: random.Random, edad_dias: int) -> Vaca:
    return Vaca(crotal=crotal, nombre=nombre, raza=cria.raza, edad_dias=edad_dias,
                estado=EstadoReproductivo.NOVILLA, cc=3.0, dias_ciclo=rng.randint(0, 20))
