"""Eventos de la simulación del dominio."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

CategoriaEvento = Literal["reproduccion", "salud", "produccion", "financiero", "sistema"]
TipoEvento = Literal[
    "parto", "mastitis", "secado", "gestacion", "celo", "veterinaria", "racion", "falta_recurso",
    "compra", "construccion", "general", "ternera", "condicion", "campo", "clima", "trabajo", "campana",
]


@dataclass(frozen=True)
class EventoSimulacion:
    """Acontecimiento estructurado de la simulación."""

    tipo: TipoEvento
    categoria: CategoriaEvento
    mensaje: str
    vaca: str | None = None
    impacto_economico: float = 0.0
    metadata: dict[str, object] = field(default_factory=dict)

    @property
    def texto(self) -> str:
        return self.mensaje

    def __str__(self) -> str:
        return self.mensaje
