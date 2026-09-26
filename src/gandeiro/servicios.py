"""Servicios de dominio para la partida y la interacción del usuario."""

from __future__ import annotations

from gandeiro.motor.granja import Granja, ResumenSemana


class PartidaService:
    """Capa de aplicación que encapsula decisiones del jugador."""

    def __init__(self, granja: Granja) -> None:
        self.granja = granja

    def indicadores(self) -> dict:
        return self.granja.indicadores()

    def puede_inseminar(self, crotal: str) -> bool:
        return self.granja.puede_inseminar(crotal)

    def inseminar(self, crotal: str) -> str:
        return self.granja.inseminar(crotal)

    def secar(self, crotal: str) -> str:
        return self.granja.secar(crotal)

    def llamar_veterinario(self, crotal: str) -> str:
        return self.granja.llamar_veterinario(crotal)

    def cambiar_racion(self) -> str:
        return self.granja.cambiar_racion()

    def comprar_parcela(self, parcela_id: str) -> str:
        return self.granja.comprar_parcela(parcela_id)

    def construir(self, tipo: str, parcela_id: str) -> str:
        return self.granja.construir(tipo, parcela_id)

    def comprar_recurso(self, recurso: str, cantidad: float) -> str:
        return self.granja.comprar_recurso(recurso, cantidad)

    def avanzar_semana(self) -> ResumenSemana:
        return self.granja.avanzar_semana()
