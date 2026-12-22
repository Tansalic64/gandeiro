"""Panel «Granxa»: almacén de comida, parcelas con sus cultivos e instalaciones (fase 3)."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from gandeiro.interfaz import tema as T
from gandeiro.motor import campo, clima
from gandeiro.motor.consultas import semanas_de_comida
from gandeiro.motor.granja import Granja

LILA = (120, 92, 190)
VERDE_PRADO = (92, 170, 70)
AMARILLO_MAIZ = (226, 182, 40)
COLOR_USO = {"prado": VERDE_PRADO, "maiz": AMARILLO_MAIZ, "rastrojo": (170, 140, 100)}


def _kg(x: float) -> str:
    return f"{x / 1000:.1f} t".replace(".", ",") if x >= 1000 else f"{x:.0f} kg"


class GestionPanel:
    """Ventana modal de gestión que traduce clics a acciones del dominio."""

    def __init__(self) -> None:
        self.visible = False
        self._acciones: list[tuple[pygame.Rect, Callable[[], str]]] = []

    def abrir(self) -> None:
        self.visible = True

    def cerrar(self) -> None:
        self.visible = False

    def rueda(self, dy: int) -> None:
        pass

    def dibujar(self, superficie: pygame.Surface, granja: Granja, raton: tuple[int, int]) -> None:
        self._acciones = []
        velo = pygame.Surface(superficie.get_size(), pygame.SRCALPHA)
        velo.fill((20, 33, 28, 150))
        superficie.blit(velo, (0, 0))

        marco = pygame.Rect(54, 76, 1172, 654)
        pygame.draw.rect(superficie, (40, 70, 34), marco.move(0, 7), border_radius=22)
        pygame.draw.rect(superficie, T.PANEL, marco, border_radius=22)
        pygame.draw.rect(superficie, T.TINTA, marco, 2, border_radius=22)
        T.texto(superficie, "A granxa", (86, 96), 30, T.TINTA, True)
        est = clima.estacion(granja.fecha)
        T.texto(superficie, f"{clima.NOMBRE_ESTACION[est]} · {clima.NOMBRE_TIEMPO[granja.tiempo]} · "
                f"comida, terras e instalacións", (88, 134), 14, T.TINTA_SUAVE)
        cerrar = pygame.Rect(1162, 94, 36, 36)
        self._boton(superficie, cerrar, "X", T.TINTA, self._cerrar, raton)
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

    # ------------------------------------------------------------- almacén
    def _dibujar_inventario(self, s: pygame.Surface, g: Granja, raton) -> None:
        marco = pygame.Rect(86, 166, 380, 540)
        self._tarjeta(s, marco)
        T.texto(s, "Almacén", (marco.x + 20, marco.y + 16), 21, T.TINTA, True)
        duracion = semanas_de_comida(g)
        filas = (
            ("pienso", "Pienso", T.TOXO_OSCURO, f"dura {duracion['pienso']:.0f} semanas"),
            ("silo", "Silo (ensilado propio)", VERDE_PRADO, "se llena ensilando tus parcelas"),
            ("heno", "Forraje comprado", T.MADERA_CLARA,
             f"silo + forraje: {duracion['forraje']:.0f} semanas"),
        )
        y = marco.y + 54
        for recurso, nombre, color, nota in filas:
            cantidad, capacidad = g.inventario.cantidad(recurso), g.inventario.capacidad(recurso)
            T.texto(s, nombre, (marco.x + 20, y), 15, T.TINTA, True)
            T.texto(s, f"{_kg(cantidad)} / {_kg(capacidad)}", (marco.right - 20, y + 1), 13, T.TINTA_SUAVE,
                    ancla="topright")
            barra = pygame.Rect(marco.x + 20, y + 24, marco.w - 40, 12)
            pygame.draw.rect(s, (230, 235, 230), barra, border_radius=6)
            frac = cantidad / capacidad if capacidad else 0
            if frac > 0:
                pygame.draw.rect(s, color, (barra.x, barra.y, max(8, int(barra.w * min(1, frac))), barra.h),
                                 border_radius=6)
            T.texto(s, nota, (marco.x + 20, y + 42), 12, T.TINTA_SUAVE)
            if recurso != "silo":
                precio = g.precios.get(recurso, 0)
                hueco = max(0.0, capacidad - cantidad)
                b1 = pygame.Rect(marco.x + 20, y + 62, 160, 28)
                b2 = pygame.Rect(marco.x + 188, y + 62, 172, 28)
                self._boton(s, b1, f"+1 t  ({precio * 1000:.0f} €)", T.VERDE_OK,
                            lambda r=recurso: g.comprar_recurso(r, 1000), raton, activo=hueco >= 1)
                self._boton(s, b2, f"Llenar ({precio * hueco:,.0f} €)".replace(",", "."), T.AZUL,
                            lambda r=recurso, h=hueco: g.comprar_recurso(r, h), raton, activo=hueco >= 1)
                y += 106
            else:
                y += 72
        # manejo
        y = marco.bottom - 152
        pygame.draw.line(s, (220, 228, 218), (marco.x + 20, y - 12), (marco.right - 20, y - 12), 1)
        pastable = clima.se_puede_pastar(g.fecha, g.tiempo)
        self._interruptor(s, pygame.Rect(marco.x + 20, y, marco.w - 40, 32),
                          "Pastoreo", g.pastoreo,
                          "las vacas comen hierba del prado" if pastable else "hoy no se puede pastar",
                          lambda: g.cambiar_pastoreo(), raton)
        self._interruptor(s, pygame.Rect(marco.x + 20, y + 40, marco.w - 40, 32),
                          "Compra automática", g.compra_automatica, "si falta comida, +20 % de recargo",
                          lambda: g.cambiar_compra_automatica(), raton)
        c = g.ultimo_consumo
        if c:
            txt = (f"Última semana: prado {_kg(c.get('pasto', 0))} · silo {_kg(c.get('silo', 0))} · "
                   f"comprado {_kg(c.get('heno', 0) + c.get('compra', 0))}")
            T.texto(s, txt, (marco.x + 20, y + 92), 12, T.TINTA_SUAVE, ancho_max=marco.w - 40)

    def _interruptor(self, s, r, titulo, activo, nota, accion, raton) -> None:
        T.texto(s, titulo, (r.x, r.y + 1), 15, T.TINTA, True)
        T.texto(s, nota, (r.x, r.y + 19), 11, T.TINTA_SUAVE)
        pista = pygame.Rect(r.right - 54, r.y + 4, 54, 26)
        if pista.collidepoint(raton):
            pygame.draw.rect(s, T.TINTA, pista.inflate(4, 4), 2, border_radius=15)
        pygame.draw.rect(s, T.VERDE_OK if activo else (200, 206, 200), pista, border_radius=13)
        cx = pista.right - 13 if activo else pista.x + 13
        pygame.draw.circle(s, T.BLANCO, (cx, pista.centery), 10)
        self._acciones.append((pista.inflate(8, 8), accion))

    # ------------------------------------------------------------- parcelas
    def _dibujar_parcelas(self, s: pygame.Surface, g: Granja, raton) -> None:
        marco = pygame.Rect(486, 166, 708, 540)
        self._tarjeta(s, marco)
        T.texto(s, "Parcelas", (marco.x + 20, marco.y + 16), 21, T.TINTA, True)
        llueve = not clima.se_puede_ensilar(g.tiempo)
        aviso = "Esta semana llueve: no se puede segar ni cosechar" if llueve else \
            "El maíz se siembra en abril y mayo y se cosecha en otoño"
        T.texto(s, aviso, (marco.right - 20, marco.y + 22), 12, T.ROJO if llueve else T.TINTA_SUAVE, True,
                ancla="topright")
        instalaciones = {(i.parcela_id, i.tipo) for i in g.instalaciones}
        tipos = (("corral", "Corral"), ("pasto", "Pasto"), ("almacen", "Almacén"), ("bebedero", "Bebedero"))
        for indice, p in enumerate(g.parcelas):
            fila = pygame.Rect(marco.x + 14, marco.y + 58 + indice * 118, marco.w - 28, 108)
            pygame.draw.rect(s, (245, 248, 242) if p.comprada else (238, 240, 238), fila, border_radius=12)
            T.texto(s, p.nombre, (fila.x + 16, fila.y + 10), 17, T.TINTA, True)
            T.texto(s, f"{p.superficie_ha:.1f} ha".replace(".", ","), (fila.x + 16, fila.y + 34), 12,
                    T.TINTA_SUAVE, True)
            if not p.comprada:
                kg_ha = p.biomasa
                T.texto(s, f"Prado en venta · ahora con {kg_ha:,.0f} kg MS/ha".replace(",", "."),
                        (fila.x + 16, fila.y + 58), 13, T.TINTA_SUAVE)
                anual = p.superficie_ha * 10.8
                T.texto(s, f"Daría unas {anual:.0f} t de hierba al año", (fila.x + 16, fila.y + 78), 12,
                        T.TINTA_SUAVE)
                self._boton(s, pygame.Rect(fila.right - 170, fila.y + 36, 154, 36),
                            f"Comprar {p.precio / 1000:.0f} mil €", T.TOXO,
                            lambda pid=p.id: g.comprar_parcela(pid), raton, activo=g.dinero >= p.precio, tam=13)
                continue
            # uso del suelo y estado del cultivo
            pill = T.fuente(11, True).render(p.nombre_uso, True, T.BLANCO)
            pr = pill.get_rect(midleft=(fila.x + 70, fila.y + 41)).inflate(14, 6)
            pygame.draw.rect(s, COLOR_USO[p.uso], pr, border_radius=pr.h // 2)
            s.blit(pill, pill.get_rect(center=pr.center))
            barra = pygame.Rect(fila.x + 16, fila.y + 60, 300, 16)
            pygame.draw.rect(s, (224, 230, 220), barra, border_radius=8)
            if p.uso == "prado":
                frac = p.biomasa / campo.MAX_PRADO
                umbral = barra.x + int(barra.w * campo.MIN_ENSILAR / campo.MAX_PRADO)
                txt = f"{p.biomasa:,.0f} kg MS/ha".replace(",", ".")
                if p.biomasa >= campo.MIN_ENSILAR:
                    txt += f" · {(p.biomasa - campo.RESIDUO_PRADO) * p.superficie_ha / 1000:.1f} t para ensilar"
            elif p.uso == "maiz":
                frac = p.maiz_progreso
                umbral = None
                txt = "Listo para cosechar" if frac >= 1 else f"Creciendo {frac:.0%}"
            else:
                frac, umbral, txt = 0, None, "Rastrojo: en marzo vuelve a ser prado"
            if frac > 0:
                pygame.draw.rect(s, COLOR_USO[p.uso], (barra.x, barra.y, max(10, int(barra.w * min(1, frac))),
                                                       barra.h), border_radius=8)
            if umbral:
                pygame.draw.line(s, T.TINTA, (umbral, barra.y - 3), (umbral, barra.bottom + 3), 2)
            T.texto(s, txt, (barra.x + 8, barra.centery), 11, T.TINTA, True, ancla="midleft")
            # acciones de campo
            bx = fila.right - 16
            if p.uso == "maiz":
                b = pygame.Rect(bx - 140, fila.y + 12, 140, 34)
                self._boton(s, b, "Cosechar maíz", AMARILLO_MAIZ, lambda pid=p.id: g.ensilar(pid), raton,
                            activo=p.maiz_progreso >= 1 and not llueve, tam=13)
            else:
                b = pygame.Rect(bx - 140, fila.y + 12, 140, 34)
                self._boton(s, b, "Ensilar hierba", VERDE_PRADO, lambda pid=p.id: g.ensilar(pid), raton,
                            activo=campo.puede_ensilar_prado(p) and not llueve, tam=13)
                b2 = pygame.Rect(bx - 290, fila.y + 12, 140, 34)
                self._boton(s, b2, "Sembrar maíz", T.TOXO, lambda pid=p.id: g.sembrar_maiz(pid), raton,
                            activo=campo.puede_sembrar_maiz(g, p), tam=13)
            # instalaciones de la parcela
            for k, (tipo, etiqueta) in enumerate(tipos):
                r = pygame.Rect(fila.right - 16 - (4 - k) * 86 + 6, fila.y + 62, 80, 26)
                hecho = (p.id, tipo) in instalaciones
                self._boton(s, r, etiqueta if hecho else f"+ {etiqueta}", (207, 218, 207) if hecho else T.AZUL,
                            lambda t=tipo, pid=p.id: g.construir(t, pid), raton, activo=not hecho, tam=11)

    # ------------------------------------------------------------- utilidades
    def _tarjeta(self, superficie: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(superficie, (220, 230, 216), rect.move(0, 4), border_radius=16)
        pygame.draw.rect(superficie, (250, 252, 248), rect, border_radius=16)
        pygame.draw.rect(superficie, (218, 227, 215), rect, 1, border_radius=16)

    def _boton(self, superficie, rect, texto, color, accion, raton=(-1, -1), activo=True, tam=12) -> None:
        color_base = color if activo else (211, 218, 210)
        if activo and rect.collidepoint(raton):
            color_base = tuple(min(255, c + 18) for c in color_base)
        pygame.draw.rect(superficie, tuple(max(0, valor - 35) for valor in color_base), rect.move(0, 3),
                         border_radius=8)
        pygame.draw.rect(superficie, color_base, rect, border_radius=8)
        pygame.draw.rect(superficie, T.TINTA, rect, 1, border_radius=8)
        oscuro = color in (T.TOXO, AMARILLO_MAIZ, (207, 218, 207)) or not activo
        T.texto(superficie, texto, rect.center, tam, T.TINTA if oscuro else T.BLANCO, True, ancla="center")
        if activo:
            self._acciones.append((rect.copy(), accion))
