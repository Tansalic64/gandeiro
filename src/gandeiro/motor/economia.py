"""Economía de la explotación (fase 5): inversiones, banco, ayudas y trabajo (MP1285, MP1284).

Cifras orientativas para el juego, no asesoramiento financiero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from gandeiro.motor import clima

if TYPE_CHECKING:
    from gandeiro.motor.granja import Granja

# ---------------------------------------------------------------- inversiones
INVERSIONES = {
    "robot": {"nombre": "Robot de ordeño", "coste": 110_000.0, "mantenimiento": 70.0,
              "nota": "ordeña solo: -70 % de horas de ordeño y +6 % de leche (más ordeños al día)"},
    "unifeed": {"nombre": "Carro mezclador (unifeed)", "coste": 28_000.0, "mantenimiento": 15.0,
                "nota": "ración homogénea: -5 % de pienso, +2 % de leche y menos horas de alimentación"},
    "solar": {"nombre": "Placas solares", "coste": 22_000.0, "mantenimiento": 0.0,
              "nota": "producen la electricidad del ordeño y del tanque: ahorran unos 75 € por semana"},
}
AHORRO_SOLAR_SEMANA = 75.0

# ----------------------------------------------------------------------- banco
INTERES_PRESTAMO = 0.045        # anual
INTERES_DESCUBIERTO = 0.09      # anual, sobre saldo negativo
LIMITE_DESCUBIERTO = 30_000.0   # más allá, el banco embarga: bancarrota
OFERTAS_PRESTAMO = ((20_000.0, 5), (50_000.0, 8), (100_000.0, 12))   # (capital, años)


@dataclass
class Prestamo:
    capital: float
    semanas: int
    cuota: float          # semanal
    pendiente: float      # capital por devolver
    semana_inicio: int


def cuota_semanal(capital: float, anos: int, interes: float = INTERES_PRESTAMO) -> float:
    """Sistema francés con pagos semanales."""
    i = interes / 52
    n = anos * 52
    return capital * i / (1 - (1 + i) ** -n)


def deuda(g: Granja) -> float:
    return sum(p.pendiente for p in g.prestamos)


def capacidad_endeudamiento(g: Granja) -> float:
    """El banco presta hasta la mitad del patrimonio neto."""
    from gandeiro.motor import sanidad
    return max(0.0, sanidad.patrimonio(g)["total"] * 0.5 - deuda(g))


def pedir_prestamo(g: Granja, capital: float, anos: int) -> str:
    if capital > capacidad_endeudamiento(g):
        return f"El banco no presta {capital:,.0f} €: tu límite ahora es {capacidad_endeudamiento(g):,.0f} €.".replace(",", ".")
    cuota = cuota_semanal(capital, anos)
    g.prestamos.append(Prestamo(capital, anos * 52, round(cuota, 2), capital, g.semana))
    g.dinero += capital
    return (f"Préstamo de {capital:,.0f} € a {anos} años: cuota de {cuota:,.0f} € por semana.").replace(",", ".")


def amortizar(g: Granja, indice: int) -> str:
    p = g.prestamos[indice]
    if g.dinero < p.pendiente:
        return f"Hace falta {p.pendiente:,.0f} € en caja para cancelarlo.".replace(",", ".")
    g.dinero -= p.pendiente
    g.prestamos.pop(indice)
    return f"Préstamo cancelado ({p.pendiente:,.0f} €). Sin comisión.".replace(",", ".")


def pagar_banco(g: Granja) -> tuple[float, list[str]]:
    """Cuotas de la semana (intereses + capital) e intereses del descubierto."""
    total, avisos = 0.0, []
    for p in list(g.prestamos):
        interes = p.pendiente * INTERES_PRESTAMO / 52
        amort = min(p.pendiente, p.cuota - interes)
        p.pendiente = round(p.pendiente - amort, 2)
        total += interes + amort
        if p.pendiente <= 0.5:
            g.prestamos.remove(p)
            avisos.append(f"Último pago: préstamo de {p.capital:,.0f} € devuelto.".replace(",", "."))
    if g.dinero < 0:
        total += -g.dinero * INTERES_DESCUBIERTO / 52
    return total, avisos


# --------------------------------------------------------------------- ayudas
PAC_BASICO_HA = 180.0
PAC_ECORREGIMEN_HA = 50.0


def toca_pac(g: Granja) -> bool:
    """El pago se cobra en la primera semana de diciembre."""
    f = g.fecha
    return f.month == 12 and f.day <= 7


def cobrar_pac(g: Granja) -> tuple[float, str]:
    ha = sum(p.superficie_ha for p in g.parcelas if p.comprada)
    importe = ha * PAC_BASICO_HA
    texto = f"Cobrada la PAC: {ha:.1f} ha × {PAC_BASICO_HA:.0f} €".replace(".", ",", 1)
    if g.pastoreo:
        importe += ha * PAC_ECORREGIMEN_HA
        texto += f" + ecorrégimen de pastoreo ({PAC_ECORREGIMEN_HA:.0f} €/ha)"
    return importe, f"{texto} = {importe:,.0f} €.".replace(",", ".")


# --------------------------------------------------------------------- trabajo
CAPACIDAD_FAMILIA = 72.0   # horas por semana entre tú y tu familia
PERSONAL = {
    "media": {"nombre": "Trabajador a media jornada", "horas": 20.0, "coste": 231.0},
    "completa": {"nombre": "Trabajador a jornada completa", "horas": 40.0, "coste": 462.0},
}


def horas_necesarias(g: Granja) -> dict[str, float]:
    lact = sum(v.en_lactacion for v in g.rebano)
    otras = len(g.rebano) - lact
    ordeno = 3.0 * lact * (0.3 if "robot" in g.inversiones else 1.0)
    animales = 0.8 * otras + (0.6 if "unifeed" not in g.inversiones else 0.35) * len(g.rebano)
    campo = 6.0 if clima.estacion(g.fecha) in ("primavera", "verán") and \
        any(p.comprada and p.uso == "maiz" for p in g.parcelas) else 0.0
    d = {"ordeno": ordeno, "animales": animales, "gestion": 10.0, "campo": campo + g.horas_extra}
    d["total"] = sum(d.values())
    return d


def horas_disponibles(g: Granja) -> float:
    return CAPACIDAD_FAMILIA + sum(PERSONAL[p]["horas"] for p in g.persoal)


def sobrecarga(g: Granja) -> float:
    """0 si se llega; 0,25 = un 25 % más de trabajo del que se puede hacer."""
    return max(0.0, horas_necesarias(g)["total"] / horas_disponibles(g) - 1.0)


def factor_cansancio_celo(g: Granja) -> float:
    """Con exceso de trabajo se vigila menos el rebaño: se ven menos celos."""
    return max(0.4, 1.0 - 1.2 * sobrecarga(g))


def factor_cansancio_ubres(g: Granja) -> float:
    """Ordeños con prisa: más mastitis."""
    return 1.0 + 1.5 * sobrecarga(g)


def coste_personal(g: Granja) -> float:
    return sum(PERSONAL[p]["coste"] for p in g.persoal)


def contratar(g: Granja, tipo: str) -> str:
    if len(g.persoal) >= 3:
        return "Con tres personas contratadas ya es suficiente para esta granja."
    g.persoal.append(tipo)
    datos = PERSONAL[tipo]
    return f"Contratado: {datos['nombre'].lower()} ({datos['horas']:.0f} h, {datos['coste']:.0f} €/semana)."


def despedir(g: Granja, tipo: str) -> str:
    if tipo not in g.persoal:
        return "No hay nadie con ese contrato."
    g.persoal.remove(tipo)
    return f"Fin del contrato: {PERSONAL[tipo]['nombre'].lower()}."


def comprar_inversion(g: Granja, clave: str) -> str:
    datos = INVERSIONES[clave]
    if clave in g.inversiones:
        return f"Ya tienes {datos['nombre'].lower()}."
    if g.dinero < datos["coste"]:
        return f"Faltan {datos['coste'] - g.dinero:,.0f} € para {datos['nombre'].lower()}: mira el banco.".replace(",", ".")
    g.dinero -= datos["coste"]
    g.inversiones.append(clave)
    return f"Instalado: {datos['nombre']} ({datos['coste']:,.0f} €).".replace(",", ".")


def costes_fijos_semana(g: Granja) -> float:
    total = coste_personal(g)
    total += sum(INVERSIONES[i]["mantenimiento"] for i in g.inversiones)
    if "solar" in g.inversiones:
        total -= AHORRO_SOLAR_SEMANA
    return total


def factor_leche(g: Granja) -> float:
    f = 1.0
    if "robot" in g.inversiones:
        f *= 1.06
    if "unifeed" in g.inversiones:
        f *= 1.02
    return f


def factor_pienso(g: Granja) -> float:
    return 0.95 if "unifeed" in g.inversiones else 1.0


def en_bancarrota(g: Granja) -> bool:
    return g.dinero < -LIMITE_DESCUBIERTO
