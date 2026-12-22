"""Sanidad y legalidad (fase 4): calidad de la leche, mastitis subclínica, saneamiento
oficial, brotes, bioseguridad, inspecciones y valor de la explotación (MP1279, MP1281).

Referencias: límites legales en España de 400.000 células somáticas/ml y 100.000
bacterias (UFC)/ml como media geométrica móvil; campañas anuales de saneamiento de
tuberculosis y brucelosis bovina. Los valores del juego son orientativos.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING

from gandeiro.motor import clima
from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca

if TYPE_CHECKING:
    from gandeiro.motor.granja import Granja

LIMITE_RCS = 400.0        # miles de células/ml
LIMITE_UFC = 100.0        # miles de bacterias/ml
SEMANAS_MEDIA = 13        # tres meses
SEMANAS_INMOVILIZACION = 8

BIOSEGURIDAD = {
    "vado": ("Vado sanitario", 3000.0, "desinfecta las ruedas de camiones y visitas"),
    "vestuario": ("Vestuario y registro de visitas", 2500.0, "nadie entra sin botas y ropa de la granja"),
    "cercado": ("Cercado contra fauna", 4000.0, "aleja tejones y jabalíes del prado (tuberculosis)"),
}


@dataclass
class Calidad:
    """Resultado semanal de la analítica del tanque."""

    semana: int
    rcs: float
    ufc: float
    prima: float = 0.0     # €/l sobre el precio base


@dataclass
class EstadoSanitario:
    calificacion: str = "indemne"        # indemne | suspendida
    inmovilizada_hasta: int = -1         # semana hasta la que no se pueden vender animales vivos
    proxima_campana: int = -1            # semana de la próxima prueba oficial
    retest: bool = False                 # la próxima prueba es una repetición tras un positivo
    brote_semanas: int = 0               # semanas que le quedan a un brote activo
    ultimo_control: int = -1             # semana del último control lechero
    ultima_inspeccion: dict = field(default_factory=dict)
    semanas_fuera_limite: int = 0        # semanas seguidas con la media por encima del límite
    sin_recogida: bool = False           # la industria no recoge esta semana


# ------------------------------------------------------- células somáticas
def rcs_base(v: Vaca) -> float:
    """Células de una vaca sana: suben con la edad y al final de la lactación."""
    return 70.0 + 15.0 * min(v.partos, 6) + 0.12 * min(v.dias_en_leche, 400)


def factor_higiene(g: Granja) -> float:
    return 0.6 if g.rutina_completa else 1.0


def evolucionar_ubres(g: Granja) -> list[str]:
    """Una semana de salud de la ubre en cada vaca en ordeño. Devuelve avisos."""
    avisos = []
    from gandeiro.motor.economia import factor_cansancio_ubres
    riesgo = (g.params.get("riesgo_subclinica_semana", 0.008) * factor_higiene(g)
              * clima.factor_mastitis(g.tiempo) * factor_cansancio_ubres(g))
    for v in g.rebano:
        base = rcs_base(v)
        if v.salud is Salud.MASTITIS:
            v.rcs = 2500.0
            continue
        if not v.en_lactacion:
            v.rcs = base
            continue
        if v.subclinica:
            if g.rng.random() < 0.06:              # curación espontánea
                v.subclinica = v.cronica = False
            elif g.rng.random() < 0.06 and v.salud is Salud.SANA:   # pasa a clínica
                v.salud = Salud.MASTITIS
                v.subclinica = False
                v.rcs = 2500.0
                avisos.append(f"La mastitis oculta de {v.nombre} ha dado la cara: ya es clínica.")
                continue
        elif v.salud is Salud.SANA:
            r = riesgo * (1.3 if v.cc < 2.5 else 1.0) * (1.2 if v.partos >= 4 else 1.0)
            if g.rng.random() < r:
                v.subclinica = True
                v.rcs = g.rng.uniform(600, 1500)
        if v.subclinica:
            v.rcs = min(2000.0, max(v.rcs * g.rng.uniform(0.94, 1.07), 450.0))
        else:   # tras una mastitis, las células bajan poco a poco
            v.rcs = base + (v.rcs - base) * 0.7 if v.rcs > base else base
    return avisos


def calidad_tanque(g: Granja) -> Calidad:
    """Media de células ponderada por la leche que entra en el tanque, y bacterias."""
    prod = g.params["produccion_305d_kg"]
    pesos = [(v.leche_diaria(prod, g.racion_alta), v.rcs) for v in g.rebano if v.leche_vendible()]
    litros = sum(lt for lt, _ in pesos)
    rcs = sum(lt * c for lt, c in pesos) / litros if litros else 0.0
    base_ufc = 18.0 if g.rutina_completa else 38.0
    ufc = base_ufc * {"chuvia": 1.3, "calor": 1.6}.get(g.tiempo, 1.0) * g.rng.uniform(0.7, 1.45)
    if g.rng.random() < (0.01 if g.rutina_completa else 0.025):
        ufc = g.rng.uniform(140, 260)   # fallo en la limpieza del equipo o del tanque
    c = Calidad(g.semana + 1, round(rcs, 1), round(ufc, 1))
    c.prima = prima_calidad(c.rcs, c.ufc)
    return c


def prima_calidad(rcs: float, ufc: float) -> float:
    """€/l que la industria suma o resta según la calidad (tabla tipo de contrato)."""
    if rcs < 200:
        p = 0.012
    elif rcs < 300:
        p = 0.005
    elif rcs < LIMITE_RCS:
        p = 0.0
    else:
        p = -0.02
    if ufc < 30:
        p += 0.008
    elif ufc < 50:
        p += 0.004
    elif ufc >= LIMITE_UFC:
        p -= 0.02
    return p


def media_geometrica(valores: list[float]) -> float:
    vals = [max(1.0, x) for x in valores]
    return math.exp(sum(math.log(x) for x in vals) / len(vals)) if vals else 0.0


def medias_movil(g: Granja) -> tuple[float, float]:
    ult = g.calidad[-SEMANAS_MEDIA:]
    if not ult:
        return 0.0, 0.0
    return media_geometrica([c.rcs for c in ult]), media_geometrica([c.ufc for c in ult])


# ---------------------------------------------------------------- control
def control_lechero(g: Granja) -> str:
    vacas = [v for v in g.rebano if v.en_lactacion]
    coste = g.params.get("coste_control_lechero_vaca", 3.0) * len(vacas)
    if g.dinero < coste:
        return "No hay dinero para el control lechero."
    g.dinero -= coste
    for v in vacas:
        v.rcs_conocida = round(v.rcs)
    g.sanidad.ultimo_control = g.semana
    altas = sorted((v for v in vacas if v.rcs >= LIMITE_RCS), key=lambda v: -v.rcs)
    if not altas:
        return f"Control lechero ({coste:.0f} €): todas las vacas por debajo de 400.000 células."
    nombres = ", ".join(v.nombre for v in altas[:4]) + ("…" if len(altas) > 4 else "")
    return f"Control lechero ({coste:.0f} €): {len(altas)} con células altas ({nombres})."


def tratar_subclinica(g: Granja, v: Vaca) -> str:
    """Tratamiento en lactación: funciona 7 de cada 10 veces y obliga a tirar la leche."""
    v.salud = Salud.EN_TRATAMIENTO
    v.dias_supresion = g.params["supresion_antibiotico_dias"]
    if g.rng.random() < 0.7:
        v.subclinica = False
        v.rcs = min(v.rcs, 500.0)
        v.rcs_conocida = None
        return (f"Tratada la mastitis oculta de {v.nombre}: leche retirada {v.dias_supresion} días. "
                "Haz otro control para comprobarlo.")
    v.cronica = True
    return f"{v.nombre} tratada, pero la infección es crónica: piensa en secarla o venderla."


def tratamiento_secado(g: Granja, v: Vaca) -> str:
    """Al secar se aplica tratamiento de secado: cura la mayoría de las subclínicas."""
    if v.subclinica and g.rng.random() < 0.8:
        v.subclinica = v.cronica = False
        v.rcs_conocida = None
        return " El tratamiento de secado ha curado su mastitis oculta."
    return ""


# ------------------------------------------------------------ saneamiento
def primera_campana(g: Granja) -> int:
    """Primera semana de marzo posterior al inicio de la partida."""
    s = g.semana
    while True:
        s += 1
        f = g.fecha_inicio + timedelta(weeks=s)
        if f.month == 3:
            return s


def campana_saneamiento(g: Granja) -> tuple[list[str], float]:
    """Prueba oficial de tuberculosis y brucelosis a los animales de más de 6 semanas."""
    p = g.params
    probados = [v for v in g.rebano if v.edad_dias > 42]
    coste = p.get("coste_manejo_saneamiento", 4.0) * len(probados)
    riesgo = p.get("riesgo_positivo_saneamiento", 0.004)
    riesgo *= 1.5 if g.pastoreo and "cercado" not in g.bioseguridad else 1.0
    riesgo *= 0.6 ** sum(b in g.bioseguridad for b in ("vado", "vestuario"))
    if g.sanidad.retest:
        riesgo *= 0.5
    positivos = [v for v in probados if g.rng.random() < riesgo]
    avisos = []
    ingresos = 0.0
    if positivos:
        for v in positivos:
            indemnizacion = valor_vaca(v) * 0.6
            ingresos += indemnizacion
            g.rebano.remove(v)
        nombres = ", ".join(v.nombre for v in positivos)
        g.sanidad.calificacion = "suspendida"
        g.sanidad.inmovilizada_hasta = g.semana + SEMANAS_INMOVILIZACION
        g.sanidad.proxima_campana = g.semana + SEMANAS_INMOVILIZACION
        g.sanidad.retest = True
        avisos.append(f"Saneamiento: positivo a tuberculosis en {nombres}. Sacrificio obligatorio "
                      f"(indemnización {ingresos:.0f} €) y explotación inmovilizada "
                      f"{SEMANAS_INMOVILIZACION} semanas.")
    else:
        avisos.append(f"Saneamiento: {len(probados)} animales negativos. Calificación sanitaria "
                      f"mantenida ({coste:.0f} € de manejo).")
        g.sanidad.calificacion = "indemne"
        g.sanidad.retest = False
        g.sanidad.inmovilizada_hasta = -1
        g.sanidad.proxima_campana = g.semana + 52
    return avisos, ingresos - coste


def inmovilizada(g: Granja) -> bool:
    return g.semana < g.sanidad.inmovilizada_hasta


# ------------------------------------------------------------------ brotes
def riesgo_brote(g: Granja) -> float:
    r = g.params.get("riesgo_brote_semana", 0.0015)
    if g.plan_vacunal:
        r *= 0.4
    return r * 0.6 ** sum(b in g.bioseguridad for b in ("vado", "vestuario"))


def iniciar_brote(g: Granja) -> list[str]:
    g.sanidad.brote_semanas = 6
    abortos = []
    for v in g.rebano:
        if v.estado is EstadoReproductivo.GESTANTE and v.dias_gestacion < 150 and g.rng.random() < 0.15:
            v.estado, v.dias_gestacion = EstadoReproductivo.VACIA if v.partos else EstadoReproductivo.NOVILLA, 0
            abortos.append(v.nombre)
    txt = "Brote de diarrea vírica bovina (BVD): baja la leche varias semanas."
    if abortos:
        txt += f" Abortos en {', '.join(abortos)}."
    return [txt]


# -------------------------------------------------------------- inspección
def inspeccion(g: Granja, hubo_falta_comida: bool) -> tuple[str, float]:
    """Inspección por sorpresa de bienestar animal y registros. Devuelve (resumen, multa)."""
    leves, graves = [], []
    if len(g.rebano) > g.capacidad_corrales():
        graves.append("más animales que plazas en los corrales")
    flacas = [v.nombre for v in g.rebano if v.cc < 2.0]
    if flacas:
        graves.append(f"vacas desnutridas ({', '.join(flacas[:3])})")
    agua_max = g.inventario.capacidad("agua") * g.params.get("agua_renovacion_semanal", 1.5)
    if len(g.rebano) * 25 * 7 > agua_max:
        graves.append("agua insuficiente para el rebaño")
    enfermas = [v.nombre for v in g.rebano if v.salud is Salud.MASTITIS]
    if enfermas:
        leves.append(f"animales enfermos sin tratar ({', '.join(enfermas[:3])})")
    if hubo_falta_comida:
        leves.append("el rebaño pasó hambre esta semana")
    multa = 600.0 * len(leves) + 3000.0 * len(graves)
    if not leves and not graves:
        texto = "Inspección de la Consellería: todo correcto (bienestar animal, registros y tratamientos)."
    else:
        partes = [f"grave: {x}" for x in graves] + [f"leve: {x}" for x in leves]
        texto = f"Inspección de la Consellería: multa de {multa:.0f} € ({'; '.join(partes)})."
    g.sanidad.ultima_inspeccion = {"semana": g.semana + 1, "multa": multa,
                                   "faltas": graves + leves, "texto": texto}
    return texto, multa


# ----------------------------------------------------------------- valores
def valor_vaca(v: Vaca) -> float:
    """Valor de mercado orientativo: vida para novillas y vacas jóvenes, matadero para el resto."""
    if v.partos == 0:
        return min(1500.0, 140.0 + v.edad_dias * 1.8)
    vida = 1700.0 - 180.0 * max(0, v.partos - 2)
    matadero = 450.0 + 150.0 * v.cc
    if v.subclinica or v.rcs >= LIMITE_RCS:
        vida *= 0.6
    return max(matadero, vida)


def precio_venta(g: Granja, v: Vaca) -> float:
    """Si la explotación está inmovilizada, solo se puede vender a matadero."""
    if inmovilizada(g):
        return 450.0 + 150.0 * v.cc if v.partos else 60.0 + v.edad_dias * 0.4
    return valor_vaca(v)


VALOR_INSTALACION = {"corral": 8_000.0, "pasto": 4_000.0, "almacen": 6_000.0, "bebedero": 1_500.0}


def patrimonio(g: Granja) -> dict[str, float]:
    """Lo que vale la explotación: caja, animales, tierra, almacén e instalaciones."""
    tierras = sum(p.precio if p.precio else 12_000.0 * p.superficie_ha for p in g.parcelas if p.comprada)
    almacen = sum(g.inventario.cantidad(r) * g.precios.get(r, 0.06) for r in ("pienso", "heno"))
    almacen += g.inventario.cantidad("silo") * 0.08
    instalaciones = sum(VALOR_INSTALACION.get(i.tipo, 0) for i in g.instalaciones) * 0.7
    instalaciones += sum(BIOSEGURIDAD[b][1] for b in g.bioseguridad) * 0.7
    from gandeiro.motor.economia import INVERSIONES, deuda
    instalaciones += sum(INVERSIONES[i]["coste"] for i in getattr(g, "inversiones", [])) * 0.7
    d = {"caixa": g.dinero, "rebano": sum(valor_vaca(v) for v in g.rebano), "terras": tierras,
         "almacen": almacen, "instalacions": instalaciones}
    d["debeda"] = -deuda(g) if hasattr(g, "prestamos") else 0.0
    d["total"] = sum(d.values())
    return d
