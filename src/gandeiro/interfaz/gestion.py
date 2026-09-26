"""Panel visual para gestionar terrenos, instalaciones e inventario."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from gandeiro.interfaz import tema as T
from gandeiro.motor.granja import Granja


class GestionPanel:
    """Ventana modal de gestión que traduce clics a acciones del dominio."""

    def __init__(self) -> None:
        self.visible = False
        self._acciones: list[tuple[pygame.Rect, Callable[[], str]]] = []

    def abrir(self) -> None:
        self.visible = True

    def cerrar(self) -> None:
        self.visible = False

    def dibujar(self, superficie: pygame.Surface, granja: Granja, raton: tuple[int, int]) -> None:
        self._acciones = []
        velo = pygame.Surface(superficie.get_size(), pygame.SRCALPHA)
        velo.fill((20, 33, 28, 145))
        superficie.blit(velo, (0, 0))

        marco = pygame.Rect(54, 76, 1172, 654)
        pygame.draw.rect(superficie, (40, 70, 34), marco.move(0, 7), border_radius=22)
        pygame.draw.rect(superficie, T.PANEL, marco, border_radius=22)
        pygame.draw.rect(superficie, T.TINTA, marco, 2, border_radius=22)
        T.texto(superficie, "Gestión da granxa", (86, 98), 30, T.TINTA, True)
        T.texto(superficie, "Terras, capacidade e recursos", (88, 136), 14, T.TINTA_SUAVE)

        cerrar = pygame.Rect(1162, 94, 36, 36)
        self._boton(superficie, cerrar, "×", T.TINTA, lambda: self._cerrar())
        self._dibujar_inventario(superficie, granja, raton)
        self._dibujar_parcelas(superficie, granja, raton)

    def procesar_click(self, posicion: tuple[int, int], granja: Granja) -> str | None:
        if not self.visible:
            return None
        for rect, accion in reversed(self._acciones):
            if rect.collidepoint(posicion):
                return accion()
        return None

    def _cerrar(self) -> str:
        self.cerrar()
        return ""

    def _dibujar_inventario(self, superficie: pygame.Surface, granja: Granja, raton: tuple[int, int]) -> None:
        marco = pygame.Rect(86, 176, 344, 492)
        self._tarjeta(superficie, marco)
        T.texto(superficie, "Inventario", (marco.x + 20, marco.y + 18), 21, T.TINTA, True)
        T.texto(superficie, "Stock disponible", (marco.x + 20, marco.y + 48), 13, T.TINTA_SUAVE)

        etiquetas = {"pienso": "Pienso", "heno": "Heno", "agua": "Agua"}
        colores = {"pienso": T.TOXO_OSCURO, "heno": T.MADERA_CLARA, "agua": T.RIO}
        for indice, recurso in enumerate(("pienso", "heno", "agua")):
            y = marco.y + 94 + indice * 108
            cantidad = granja.inventario.cantidad(recurso)
            capacidad = granja.inventario.capacidad(recurso)
            T.texto(superficie, etiquetas[recurso], (marco.x + 20, y), 16, T.TINTA, True)
            T.texto(superficie, f"{cantidad:.0f} / {capacidad:.0f}", (marco.right - 20, y), 15,
                    T.TINTA_SUAVE, ancla="topright")
            barra = pygame.Rect(marco.x + 20, y + 30, marco.w - 40, 12)
            pygame.draw.rect(superficie, (230, 235, 230), barra, border_radius=6)
            fraccion = cantidad / capacidad if capacidad else 0
            relleno = barra.copy()
            relleno.w = int(barra.w * min(1.0, fraccion))
            pygame.draw.rect(superficie, colores[recurso], relleno, border_radius=6)
            comprar = pygame.Rect(marco.x + 20, y + 54, marco.w - 40, 28)
            self._boton(superficie, comprar, "+ 100", T.VERDE_OK,
                        lambda recurso=recurso: granja.comprar_recurso(recurso, 100))

    def _dibujar_parcelas(self, superficie: pygame.Surface, granja: Granja, raton: tuple[int, int]) -> None:
        marco = pygame.Rect(454, 176, 742, 492)
        self._tarjeta(superficie, marco)
        T.texto(superficie, "Parcelas e instalaciones", (marco.x + 20, marco.y + 18), 21, T.TINTA, True)
        T.texto(superficie, "Compra terreno y construye lo que necesita el rebaño", (marco.x + 20, marco.y + 48), 13,
                T.TINTA_SUAVE)

        instalaciones = {(instalacion.parcela_id, instalacion.tipo) for instalacion in granja.instalaciones}
        tipos = (("corral", "Corral"), ("pasto", "Pasto"), ("almacen", "Almacén"), ("bebedero", "Bebedero"))
        for indice, parcela in enumerate(granja.parcelas):
            y = marco.y + 88 + indice * 94
            fila = pygame.Rect(marco.x + 16, y, marco.w - 32, 80)
            pygame.draw.rect(superficie, (245, 248, 242) if indice % 2 == 0 else (237, 243, 235), fila,
                             border_radius=10)
            T.texto(superficie, parcela.nombre, (fila.x + 14, y + 10), 16, T.TINTA, True)
            T.texto(superficie, f"{parcela.superficie_ha:.1f} ha", (fila.x + 14, y + 36), 13, T.TINTA_SUAVE)
            if not parcela.comprada:
                accion = pygame.Rect(fila.right - 124, y + 22, 108, 34)
                self._boton(superficie, accion, f"{parcela.precio / 1000:.0f} mil €", T.TOXO,
                            lambda parcela_id=parcela.id: granja.comprar_parcela(parcela_id))
                continue
            T.texto(superficie, "Comprada", (fila.right - 14, y + 10), 12, T.VERDE_OK, True, ancla="topright")
            for tipo, etiqueta in tipos:
                x = fila.x + 14 + tipos.index((tipo, etiqueta)) * 164
                accion = pygame.Rect(x, y + 43, 150, 27)
                construido = (parcela.id, tipo) in instalaciones
                color = (207, 218, 207) if construido else T.AZUL
                texto = f"✓ {etiqueta}" if construido else f"+ {etiqueta}"
                self._boton(superficie, accion, texto, color,
                            lambda tipo=tipo, parcela_id=parcela.id: granja.construir(tipo, parcela_id),
                            activo=not construido)

    def _tarjeta(self, superficie: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(superficie, (220, 230, 216), rect.move(0, 4), border_radius=16)
        pygame.draw.rect(superficie, (250, 252, 248), rect, border_radius=16)
        pygame.draw.rect(superficie, (218, 227, 215), rect, 1, border_radius=16)

    def _boton(self, superficie: pygame.Surface, rect: pygame.Rect, texto: str, color: tuple[int, int, int],
               accion: Callable[[], str], activo: bool = True) -> None:
        color_base = color if activo else (211, 218, 210)
        pygame.draw.rect(superficie, tuple(max(0, valor - 35) for valor in color_base), rect.move(0, 3), border_radius=8)
        pygame.draw.rect(superficie, color_base, rect, border_radius=8)
        pygame.draw.rect(superficie, T.TINTA, rect, 1, border_radius=8)
        T.texto(superficie, texto, rect.center, 12, T.TINTA if color_base == T.TOXO else T.BLANCO,
                True, ancla="center")
        if activo:
            self._acciones.append((rect.copy(), accion))
