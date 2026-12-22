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

    def cambiar_racion_secas(self, _ref: str | None = None) -> str:
        return self.granja.cambiar_racion_secas()

    def criar_ternera(self, cria_id: str) -> str:
        return self.granja.criar_ternera(cria_id)

    def vender_ternera(self, cria_id: str) -> str:
        return self.granja.vender_ternera(cria_id)

    def ensilar(self, parcela_id: str) -> str:
        return self.granja.ensilar(parcela_id)

    def sembrar_maiz(self, parcela_id: str) -> str:
        return self.granja.sembrar_maiz(parcela_id)

    def cambiar_pastoreo(self, _ref: str | None = None) -> str:
        return self.granja.cambiar_pastoreo()

    def cambiar_compra_automatica(self, _ref: str | None = None) -> str:
        return self.granja.cambiar_compra_automatica()

    def control_lechero(self, _ref: str | None = None) -> str:
        return self.granja.control_lechero()

    def cambiar_rutina(self, _ref: str | None = None) -> str:
        return self.granja.cambiar_rutina()

    def cambiar_plan_vacunal(self, _ref: str | None = None) -> str:
        return self.granja.cambiar_plan_vacunal()

    def comprar_bioseguridad(self, clave: str) -> str:
        return self.granja.comprar_bioseguridad(clave)

    def vender_vaca(self, crotal: str) -> str:
        return self.granja.vender_vaca(crotal)

    def comprar_inversion(self, clave: str) -> str:
        return self.granja.comprar_inversion(clave)

    def pedir_prestamo(self, oferta: str) -> str:
        return self.granja.pedir_prestamo(oferta)

    def amortizar_prestamo(self, indice: str) -> str:
        return self.granja.amortizar_prestamo(indice)

    def contratar(self, tipo: str) -> str:
        return self.granja.contratar(tipo)

    def despedir(self, tipo: str) -> str:
        return self.granja.despedir(tipo)

    def comprar_parcela(self, parcela_id: str) -> str:
        return self.granja.comprar_parcela(parcela_id)

    def construir(self, tipo: str, parcela_id: str) -> str:
        return self.granja.construir(tipo, parcela_id)

    def comprar_recurso(self, recurso: str, cantidad: float) -> str:
        return self.granja.comprar_recurso(recurso, cantidad)

    def avanzar_semana(self) -> ResumenSemana:
        return self.granja.avanzar_semana()
