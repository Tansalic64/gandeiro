"""Modelo de un animal individual del rebaño (MP1274: reproducción, lactación)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum


class EstadoReproductivo(Enum):
    NOVILLA = "novilla"
    VACIA = "vacía"
    INSEMINADA = "inseminada"
    GESTANTE = "gestante"


class Salud(Enum):
    SANA = "sana"
    MASTITIS = "mastitis"
    EN_TRATAMIENTO = "en tratamiento"


# Curva de lactación de Wood: y(t) = a · t^b · e^(-c·t)
WOOD_B = 0.20
WOOD_C = 0.0040


def _wood_area_305() -> float:
    return sum(t**WOOD_B * math.exp(-WOOD_C * t) for t in range(1, 306))


@dataclass
class Vaca:
    crotal: str
    nombre: str
    raza: str
    edad_dias: int
    estado: EstadoReproductivo = EstadoReproductivo.VACIA
    dias_gestacion: int = 0
    dias_desde_ia: int = 0
    en_lactacion: bool = False
    dias_en_leche: int = 0
    partos: int = 0
    salud: Salud = Salud.SANA
    dias_supresion: int = 0
    historial: list[str] = field(default_factory=list)
    # fase 2: condición corporal (escala 1-5) y ciclo estral
    cc: float = 3.0
    dias_ciclo: int = 0          # días desde el último celo (cuenta solo si cicla)
    en_celo: bool = False        # está en celo durante la semana en curso
    celo_visible: bool = False   # el celo se ha detectado (los silentes no se ven)
    # fase 4: salud de la ubre
    rcs: float = 150.0               # células somáticas (miles/ml) en su leche
    subclinica: bool = False         # mastitis oculta: sin síntomas, células altas
    rcs_conocida: int | None = None  # valor medido en el último control lechero
    cronica: bool = False            # no respondió al tratamiento: secar o vender

    # ---- reloj biológico -------------------------------------------------
    def avanzar_dias(self, dias: int) -> None:
        self.edad_dias += dias
        if self.estado is EstadoReproductivo.GESTANTE:
            self.dias_gestacion += dias
        if self.estado is EstadoReproductivo.INSEMINADA:
            self.dias_desde_ia += dias
        if self.en_lactacion:
            self.dias_en_leche += dias
        if self.dias_supresion > 0:
            self.dias_supresion = max(0, self.dias_supresion - dias)
            if self.dias_supresion == 0 and self.salud is Salud.EN_TRATAMIENTO:
                self.salud = Salud.SANA

    # ---- producción ------------------------------------------------------
    def leche_diaria(self, produccion_305d: float, racion_alta: bool = False) -> float:
        """Litros/día según la curva de Wood, penalizada por mastitis."""
        if not self.en_lactacion:
            return 0.0
        t = max(1, self.dias_en_leche)
        a = produccion_305d / _wood_area_305()
        litros = a * t**WOOD_B * math.exp(-WOOD_C * t)
        if self.partos == 1:
            litros *= 0.85  # primíparas producen menos
        if racion_alta:
            litros *= 1.08
        if self.salud is Salud.MASTITIS:
            litros *= 0.6
        if self.cc < 2.25:
            litros *= 0.92  # demasiado delgada: no tiene reservas para producir
        return litros

    def leche_vendible(self) -> bool:
        """Durante el periodo de supresión la leche se descarta (MP1274, preg. 19)."""
        return self.dias_supresion == 0 and self.salud is not Salud.MASTITIS

    # ---- manejo reproductivo --------------------------------------------
    def puede_inseminarse(self, pev: int) -> bool:
        if self.salud is not Salud.SANA:
            return False
        if self.estado is EstadoReproductivo.NOVILLA:
            return self.edad_dias >= 15 * 30
        return self.estado is EstadoReproductivo.VACIA and (
            not self.en_lactacion or self.dias_en_leche >= pev
        )

    def celo_detectado(self) -> bool:
        return self.en_celo and self.celo_visible

    def inseminar(self) -> None:
        self.estado = EstadoReproductivo.INSEMINADA
        self.dias_desde_ia = 0
        self.en_celo = self.celo_visible = False

    def secar(self) -> None:
        self.en_lactacion = False
        self.dias_en_leche = 0

    def parir(self) -> None:
        self.estado = EstadoReproductivo.VACIA
        self.dias_gestacion = 0
        self.en_lactacion = True
        self.dias_en_leche = 1
        self.partos += 1
        self.en_celo = self.celo_visible = False

    @property
    def cc_texto(self) -> str:
        return f"{self.cc:.2f}".rstrip("0").rstrip(".").replace(".", ",")

    @property
    def etiqueta(self) -> str:
        if self.salud is not Salud.SANA:
            return self.salud.value
        if self.estado is EstadoReproductivo.NOVILLA or self.partos == 0:
            return "novilla"
        if self.en_lactacion:
            return "en ordeño"
        return "seca"
