"""Terrenos, instalaciones e inventario de la explotación."""

from __future__ import annotations

from dataclasses import dataclass, field

RECURSOS = ("pienso", "heno", "silo", "agua")   # kg de pienso, kg MS de forraje, litros de agua
TIPOS_INSTALACION = ("corral", "pasto", "almacen", "bebedero")


@dataclass
class Parcela:
    id: str
    nombre: str
    precio: float
    superficie_ha: float
    comprada: bool = False
    instalaciones: list[str] = field(default_factory=list)
    # fase 3: uso del terreno
    uso: str = "prado"            # prado | maiz | rastrojo
    biomasa: float = 1500.0       # kg de materia seca por hectárea disponibles en el prado
    maiz_progreso: float = 0.0    # 0 = recién sembrado, 1 = listo para cosechar
    maiz_calidad: float = 1.0     # baja con calor o si se cosecha tarde

    @property
    def nombre_uso(self) -> str:
        return {"prado": "Prado", "maiz": "Maíz", "rastrojo": "Rastrojo"}[self.uso]


@dataclass
class Instalacion:
    tipo: str
    nombre: str
    parcela_id: str
    capacidad: float
    coste_mantenimiento: float = 0.0


@dataclass
class Inventario:
    cantidades: dict[str, float] = field(default_factory=dict)
    capacidades: dict[str, float] = field(default_factory=dict)

    def cantidad(self, recurso: str) -> float:
        return self.cantidades.get(recurso, 0.0)

    def capacidad(self, recurso: str) -> float:
        return self.capacidades.get(recurso, 0.0)

    def almacenar(self, recurso: str, cantidad: float) -> float:
        """Añade stock y devuelve la cantidad que no pudo almacenarse."""
        if recurso not in RECURSOS or cantidad < 0:
            raise ValueError("Recurso o cantidad no válidos")
        espacio = max(0.0, self.capacidad(recurso) - self.cantidad(recurso))
        almacenado = min(cantidad, espacio)
        self.cantidades[recurso] = self.cantidad(recurso) + almacenado
        return cantidad - almacenado

    def consumir(self, recurso: str, cantidad: float) -> float:
        """Consume stock y devuelve la cantidad que faltó."""
        if recurso not in RECURSOS or cantidad < 0:
            raise ValueError("Recurso o cantidad no válidos")
        consumido = min(self.cantidad(recurso), cantidad)
        self.cantidades[recurso] = self.cantidad(recurso) - consumido
        return cantidad - consumido


def parcelas_iniciales() -> list[Parcela]:
    return [
        Parcela("base", "A Casa", 0.0, 2.0, comprada=True,
                instalaciones=["corral", "pasto", "almacen", "bebedero"], biomasa=2200.0),
        Parcela("norte", "O Agro do Norte", 12_000.0, 1.5),
        Parcela("leste", "A Veiga", 18_000.0, 2.0),
        Parcela("sur", "O Souto", 25_000.0, 3.0),
    ]


def instalaciones_iniciales() -> list[Instalacion]:
    return [
        Instalacion("corral", "Corral principal", "base", 30.0),
        Instalacion("pasto", "Prado principal", "base", 30.0),
        Instalacion("almacen", "Almacén da casa", "base", 2_000.0),
        Instalacion("bebedero", "Bebedero principal", "base", 5_000.0),
    ]


def inventario_inicial() -> Inventario:
    """Pienso en kg, heno y silo en kg de materia seca, agua en litros."""
    return Inventario(
        cantidades={"pienso": 4_000.0, "heno": 6_000.0, "silo": 30_000.0, "agua": 5_000.0},
        capacidades={"pienso": 8_000.0, "heno": 20_000.0, "silo": 60_000.0, "agua": 5_000.0},
    )
