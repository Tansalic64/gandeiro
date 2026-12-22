"""Paneles de gestión de la fase 1: rebaño, tareas/calendario y partidas."""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timedelta

import pygame

from gandeiro import partidas
from gandeiro.interfaz import tema as T
from gandeiro.interfaz.escena import dibujar_vaca
from gandeiro.motor.animal import EstadoReproductivo
from gandeiro.motor.consultas import (
    FILTROS,
    Prioridad,
    calendario,
    contar_filtros,
    filtrar_rebano,
    ordenar,
    tareas_semana,
)
from gandeiro.motor.granja import Granja

MARCO = pygame.Rect(54, 76, 1172, 654)
ROSA_FUERTE = (214, 92, 132)
LILA = (120, 92, 190)
FILA_A, FILA_B = (247, 250, 244), (238, 244, 236)
COLOR_ESTADO = {"en ordeño": T.VERDE_OK, "seca": T.AZUL, "novilla": LILA}
COLOR_PRIORIDAD = {Prioridad.URGENTE: T.ROJO, Prioridad.IMPORTANTE: T.TOXO_OSCURO,
                   Prioridad.AVISO: T.AZUL}
NOMBRE_PRIORIDAD = {Prioridad.URGENTE: "Urxente", Prioridad.IMPORTANTE: "Esta semana",
                    Prioridad.AVISO: "Aviso"}
COLOR_HITO = {"parto": ROSA_FUERTE, "secado": T.AZUL, "diagnostico": T.TOXO_OSCURO,
              "celo": T.VERDE_OK}
NOMBRE_HITO = {"parto": "Parto", "secado": "Secar", "diagnostico": "Diagnóstico",
               "celo": "Celo"}


def color_cc(cc: float):
    if cc < 2.5:
        return T.ROJO
    if cc >= 4.0:
        return T.TOXO_OSCURO
    return T.VERDE_OK


def medidor_cc(s, cc: float, r: pygame.Rect, texto: bool = True) -> None:
    """Barra 1-5 con la zona ideal (2,75-3,5) marcada y un punto en el valor."""
    pygame.draw.rect(s, (226, 232, 224), r, border_radius=r.h // 2)
    a = r.x + int((2.75 - 1) / 4 * r.w)
    b = r.x + int((3.5 - 1) / 4 * r.w)
    pygame.draw.rect(s, (190, 228, 180), (a, r.y, b - a, r.h))
    x = r.x + int((min(5, max(1, cc)) - 1) / 4 * r.w)
    pygame.draw.circle(s, color_cc(cc), (x, r.centery), r.h // 2 + 3)
    pygame.draw.circle(s, T.TINTA, (x, r.centery), r.h // 2 + 3, 1)
    if texto:
        T.texto(s, f"{cc:.2f}".replace(".", ","), (r.right + 8, r.centery), 12, color_cc(cc), True,
                ancla="midleft")


class PanelModal:
    """Ventana superpuesta con título, botón de cierre y registro de zonas clicables."""

    titulo = ""
    subtitulo = ""

    def __init__(self) -> None:
        self.visible = False
        self._acciones: list[tuple[pygame.Rect, Callable[[], str | None]]] = []

    def abrir(self) -> None:
        self.visible = True

    def cerrar(self) -> None:
        self.visible = False

    # acciones irreversibles: el primer clic arma, el segundo (antes de 3 s) ejecuta
    def armado(self, clave: str) -> bool:
        marca = getattr(self, "_armado", None)
        return bool(marca and marca[0] == clave and time.monotonic() - marca[1] < 3)

    def confirmar(self, clave: str) -> bool:
        if self.armado(clave):
            self._armado = None
            return True
        self._armado = (clave, time.monotonic())
        return False

    def rueda(self, dy: int) -> None:  # noqa: B027 - opcional en subclases
        pass

    def procesar_click(self, pos) -> str | None:
        for rect, accion in reversed(self._acciones):
            if rect.collidepoint(pos):
                return accion()
        return None

    # ------------------------------------------------------------ dibujo
    def dibujar(self, s: pygame.Surface, granja: Granja, raton) -> None:
        self._acciones = []
        velo = pygame.Surface(s.get_size(), pygame.SRCALPHA)
        velo.fill((20, 33, 28, 150))
        s.blit(velo, (0, 0))
        pygame.draw.rect(s, (40, 70, 34), MARCO.move(0, 7), border_radius=22)
        pygame.draw.rect(s, T.PANEL, MARCO, border_radius=22)
        pygame.draw.rect(s, T.TINTA, MARCO, 2, border_radius=22)
        T.texto(s, self.titulo, (86, 96), 30, T.TINTA, True)
        T.texto(s, self.subtitulo_de(granja), (88, 134), 14, T.TINTA_SUAVE)
        self.boton(s, pygame.Rect(1162, 94, 36, 36), "X", T.TINTA, self._cerrar, raton)
        self.contenido(s, granja, raton)

    def subtitulo_de(self, granja: Granja) -> str:
        return self.subtitulo

    def contenido(self, s, granja, raton) -> None:
        raise NotImplementedError

    def _cerrar(self) -> None:
        self.cerrar()

    def boton(self, s, rect, texto, color, accion, raton, activo=True, tam=13):
        base = color if activo else (211, 218, 210)
        encima = activo and rect.collidepoint(raton)
        if encima:
            base = tuple(min(255, c + 18) for c in base)
        pygame.draw.rect(s, tuple(max(0, c - 40) for c in base), rect.move(0, 3), border_radius=9)
        pygame.draw.rect(s, base, rect, border_radius=9)
        pygame.draw.rect(s, T.TINTA, rect, 1, border_radius=9)
        claro = color in (T.TOXO, (238, 242, 236)) or not activo
        T.texto(s, texto, rect.center, tam, T.TINTA if claro else T.BLANCO, True, ancla="center")
        if activo:
            self._acciones.append((rect.copy(), accion))

    def zona(self, rect, accion) -> None:
        self._acciones.append((rect.copy(), accion))


def pastilla(s, texto, pos, color, tam=11, ancla="midleft") -> pygame.Rect:
    img = T.fuente(tam, True).render(texto, True, T.BLANCO)
    r = img.get_rect(**{ancla: pos}).inflate(14, 6)
    pygame.draw.rect(s, color, r, border_radius=r.h // 2)
    s.blit(img, img.get_rect(center=r.center))
    return r


# ====================================================================== REBAÑO
class RebanoPanel(PanelModal):
    titulo = "O rebaño"
    COLS = (  # clave de orden, título, x relativa, ancho
        ("nombre", "Vaca", 0, 170),
        ("estado", "Estado", 170, 98),
        ("leche", "Litros", 268, 66),
        ("del", "Días leche", 334, 76),
        ("partos", "Partos", 410, 50),
        ("cc", "Condición", 460, 100),
        ("rcs", "Células", 560, 76),
        ("reproduccion", "Reproducción", 640, 200),
        (None, "Acciones", 852, 230),
    )
    ALTO_FILA = 30

    def __init__(self, servicio, seleccionar: Callable, anotar: Callable) -> None:
        super().__init__()
        self.servicio = servicio
        self.seleccionar = seleccionar
        self.anotar = anotar
        self.filtro = "todas"
        self.orden = "nombre"
        self.invertir = False
        self.scroll = 0
        self.crotal_sel: str | None = None

    def subtitulo_de(self, g):
        return f"{len(g.rebano)} animais · clic en una fila para verla en la granja, en la cabecera para ordenar"

    def rueda(self, dy):
        self.scroll = max(0, self.scroll - dy)

    def _accion(self, metodo: str, crotal: str):
        def f():
            if metodo == "vender_vaca" and not self.confirmar("v" + crotal):
                return None
            msg = getattr(self.servicio, metodo)(crotal)
            self.anotar(msg)
            return msg
        return f

    def _poner_filtro(self, clave):
        def f():
            self.filtro, self.scroll = clave, 0
        return f

    def _poner_orden(self, clave):
        def f():
            if self.orden == clave:
                self.invertir = not self.invertir
            else:
                self.orden, self.invertir = clave, False
        return f

    def _elegir(self, vaca):
        def f():
            self.crotal_sel = vaca.crotal
            self.seleccionar(vaca)
        return f

    def contenido(self, s, g, raton):
        # chips de filtro
        cuentas = contar_filtros(g)
        x, y = 86, 166
        for clave, (nombre, _) in FILTROS.items():
            n = cuentas[clave]
            txt = f"{nombre}  {n}"
            w = T.fuente(13, True).size(txt)[0] + 26
            r = pygame.Rect(x, y, w, 32)
            activo = clave == self.filtro
            fondo = T.TINTA if activo else ((255, 236, 236) if clave == "enfermas" and n else (238, 242, 236))
            pygame.draw.rect(s, fondo, r, border_radius=16)
            if not activo and r.collidepoint(raton):
                pygame.draw.rect(s, T.TINTA, r, 2, border_radius=16)
            color_txt = T.BLANCO if activo else (T.ROJO if clave == "enfermas" and n else T.TINTA)
            T.texto(s, txt, r.center, 13, color_txt, True, ancla="center")
            self.zona(r, self._poner_filtro(clave))
            x += w + 8

        tabla = pygame.Rect(86, 214, 1108, 490)
        pygame.draw.rect(s, (250, 252, 248), tabla, border_radius=14)
        pygame.draw.rect(s, (218, 227, 215), tabla, 1, border_radius=14)
        # cabecera
        cab = pygame.Rect(tabla.x, tabla.y, tabla.w, 36)
        pygame.draw.rect(s, (230, 238, 226), cab, border_top_left_radius=14, border_top_right_radius=14)
        for clave, titulo, cx, w in self.COLS:
            r = pygame.Rect(tabla.x + 14 + cx, cab.y, w, cab.h)
            flecha = ""
            if clave and clave == self.orden:
                flecha = "  ^" if self.invertir else "  v"
            T.texto(s, titulo + flecha, (r.x, r.centery), 12, T.TINTA if clave == self.orden else T.TINTA_SUAVE,
                    True, ancla="midleft")
            if clave:
                self.zona(r, self._poner_orden(clave))

        vacas = ordenar(g, filtrar_rebano(g, self.filtro), self.orden, self.invertir)
        caben = (tabla.h - cab.h - 8) // self.ALTO_FILA
        self.scroll = min(self.scroll, max(0, len(vacas) - caben))
        if not vacas:
            T.texto(s, "Ninguna vaca cumple este filtro.", (tabla.centerx, tabla.y + 120), 17,
                    T.TINTA_SUAVE, True, ancla="center")
            T.texto(s, "Prueba con «Todas» o avanza una semana.", (tabla.centerx, tabla.y + 146), 14,
                    T.TINTA_SUAVE, ancla="center")
        p = g.params
        clip = s.get_clip()
        s.set_clip(pygame.Rect(tabla.x, cab.bottom, tabla.w, tabla.h - cab.h - 4))
        for i, v in enumerate(vacas[self.scroll:self.scroll + caben]):
            y = cab.bottom + 4 + i * self.ALTO_FILA
            fila = pygame.Rect(tabla.x + 6, y, tabla.w - 12, self.ALTO_FILA - 2)
            sel = v.crotal == self.crotal_sel
            pygame.draw.rect(s, (255, 244, 200) if sel else (FILA_A if i % 2 == 0 else FILA_B), fila, border_radius=8)
            if sel:
                pygame.draw.rect(s, T.TOXO_OSCURO, fila, 2, border_radius=8)
            elif fila.collidepoint(raton):
                pygame.draw.rect(s, (190, 205, 190), fila, 1, border_radius=8)
            self.zona(fila, self._elegir(v))
            x0, cy = tabla.x + 14, fila.centery
            dibujar_vaca(s, x0 + 14, cy + 11, v.raza, True, 0, False, 0.38)
            T.texto(s, v.nombre, (x0 + 34, cy), 14, T.TINTA, True, ancla="midleft")
            T.texto(s, "RG" if v.raza == "Rubia Galega" else "Fr", (x0 + 140, cy), 11, T.TINTA_SUAVE, True,
                    ancla="midleft")
            pastilla(s, v.etiqueta, (x0 + 170, cy), COLOR_ESTADO.get(v.etiqueta, T.ROJO))
            litros = v.leche_diaria(p["produccion_305d_kg"], g.racion_alta)
            T.texto(s, f"{litros:.1f}" if v.en_lactacion else "—", (x0 + 268, cy), 14, T.TINTA, True,
                    ancla="midleft")
            T.texto(s, str(v.dias_en_leche) if v.en_lactacion else "—", (x0 + 334, cy), 14, T.TINTA,
                    ancla="midleft")
            T.texto(s, str(v.partos), (x0 + 410, cy), 14, T.TINTA, ancla="midleft")
            medidor_cc(s, v.cc, pygame.Rect(x0 + 460, cy - 3, 54, 6))
            if v.rcs_conocida is None:
                T.texto(s, "—", (x0 + 560, cy), 13, (170, 180, 170), ancla="midleft")
            else:
                alto = v.rcs_conocida >= 400
                T.texto(s, f"{v.rcs_conocida}", (x0 + 560, cy), 13, T.ROJO if alto else T.TINTA, alto,
                        ancla="midleft")
            self._reproduccion(s, g, v, pygame.Rect(x0 + 640, cy - 9, 196, 18))
            bx = x0 + 852
            for etiqueta, metodo, color, activo, w in (
                ("IA", "inseminar", ROSA_FUERTE, g.puede_inseminar(v.crotal), 40),
                ("Secar", "secar", T.AZUL, v.en_lactacion, 54),
                ("Vet", "llamar_veterinario", T.VERDE_OK, True, 40),
                ("Vender", "vender_vaca", T.TOXO, True, 72),
            ):
                armado = metodo == "vender_vaca" and self.armado("v" + v.crotal)
                self.boton(s, pygame.Rect(bx, cy - 11, w, 22), "¿Seguro?" if armado else etiqueta,
                           T.ROJO if armado else color, self._accion(metodo, v.crotal), raton, activo, tam=11)
                bx += w + 6
        s.set_clip(clip)
        # indicador de desplazamiento
        if len(vacas) > caben:
            T.texto(s, f"{self.scroll + 1}-{min(len(vacas), self.scroll + caben)} de {len(vacas)}  ·  rueda del ratón",
                    (tabla.right - 12, tabla.bottom + 10), 12, T.TINTA_SUAVE, ancla="topright")

    @staticmethod
    def _reproduccion(s, g, v, r):
        p = g.params
        pygame.draw.rect(s, (226, 232, 224), r, border_radius=9)
        if v.celo_detectado():
            pygame.draw.rect(s, ROSA_FUERTE, r, border_radius=9)
            T.texto(s, "EN CELO esta semana", r.center, 11, T.BLANCO, True, ancla="center")
            return
        if v.estado is EstadoReproductivo.GESTANTE:
            frac, txt, col = v.dias_gestacion / p["gestacion_dias"], f"Gestante {v.dias_gestacion} d", T.ROSA
        elif v.estado is EstadoReproductivo.INSEMINADA:
            frac, txt, col = v.dias_desde_ia / p["ciclo_estral_dias"], f"IA hace {v.dias_desde_ia} d", T.TOXO
        elif v.partos == 0:
            frac, txt, col = min(1, v.edad_dias / 450), f"Recría {v.edad_dias // 30} meses", (190, 176, 230)
        elif v.en_lactacion:
            pev = p["periodo_espera_voluntario_dias"]
            frac = min(1, v.dias_en_leche / pev)
            txt, col = ("Vacía, lista" if frac >= 1 else f"Espera {v.dias_en_leche}/{pev} d"), (150, 214, 150)
        else:
            frac, txt, col = 0, "Vacía", (226, 232, 224)
        if frac > 0:
            pygame.draw.rect(s, col, (r.x, r.y, max(18, int(r.w * min(1, frac))), r.h), border_radius=9)
        T.texto(s, txt, r.center, 11, T.TINTA, True, ancla="center")


# ============================================================ TAREAS/CALENDARIO
class TareasPanel(PanelModal):
    titulo = "Tarefas e calendario"

    def __init__(self, servicio, seleccionar: Callable, anotar: Callable, abrir_gestion: Callable) -> None:
        super().__init__()
        self.servicio = servicio
        self.seleccionar = seleccionar
        self.anotar = anotar
        self.abrir_gestion = abrir_gestion
        self.scroll = 0

    def subtitulo_de(self, g):
        return f"Semana {g.semana} · {T.fecha_gl(g.fecha)} · lo que conviene hacer antes de avanzar"

    def rueda(self, dy):
        self.scroll = max(0, self.scroll - dy)

    def _hacer(self, tarea, metodo=None):
        def f():
            msg = getattr(self.servicio, metodo or tarea.accion)(tarea.crotal)
            self.anotar(msg)
            return msg
        return f

    def _vender(self, crotal):
        def f():
            if not self.confirmar("v" + crotal):
                return None
            msg = self.servicio.vender_vaca(crotal)
            self.anotar(msg)
            return msg
        return f

    def _ver(self, g, crotal):
        def f():
            self.seleccionar(g.buscar(crotal))
            self.cerrar()
        return f

    def _stock(self):
        self.cerrar()
        self.abrir_gestion()

    def contenido(self, s, g, raton):
        tareas = tareas_semana(g)
        crotales = {v.crotal for v in g.rebano}
        izq = pygame.Rect(86, 166, 520, 540)
        pygame.draw.rect(s, (250, 252, 248), izq, border_radius=16)
        pygame.draw.rect(s, (218, 227, 215), izq, 1, border_radius=16)
        titulo = T.texto(s, "Esta semana", (izq.x + 20, izq.y + 16), 20, T.TINTA, True)
        urg = sum(t.prioridad is Prioridad.URGENTE for t in tareas)
        if urg:
            pastilla(s, f"{urg} urxente{'s' if urg > 1 else ''}", (titulo.right + 12, titulo.centery), T.ROJO, 12)
        alto = 62
        caben = (izq.h - 70) // alto
        self.scroll = min(self.scroll, max(0, len(tareas) - caben))
        if not tareas:
            dibujar_vaca(s, izq.centerx, izq.y + 230, "Frisona", True, 0, True, 1.6)
            T.texto(s, "Todo en orden.", (izq.centerx, izq.y + 270), 20, T.TINTA, True, ancla="center")
            T.texto(s, "Nada pendiente: puedes avanzar la semana.", (izq.centerx, izq.y + 298), 14,
                    T.TINTA_SUAVE, ancla="center")
        for i, t in enumerate(tareas[self.scroll:self.scroll + caben]):
            r = pygame.Rect(izq.x + 14, izq.y + 58 + i * alto, izq.w - 28, alto - 8)
            pygame.draw.rect(s, T.BLANCO, r, border_radius=12)
            pygame.draw.rect(s, (222, 230, 220), r, 1, border_radius=12)
            pygame.draw.rect(s, COLOR_PRIORIDAD[t.prioridad], (r.x, r.y, 7, r.h),
                             border_top_left_radius=12, border_bottom_left_radius=12)
            T.texto(s, t.texto, (r.x + 20, r.y + 8), 15, T.TINTA, True)
            T.texto(s, t.detalle, (r.x + 20, r.y + 30), 12, T.TINTA_SUAVE, ancho_max=r.w - 180)
            T.texto(s, NOMBRE_PRIORIDAD[t.prioridad], (r.right - 168, r.y + 9), 11,
                    COLOR_PRIORIDAD[t.prioridad], True, ancla="topright")
            b1 = pygame.Rect(r.right - 158, r.y + 12, 88, 30)
            if t.tipo == "ternera":
                self.boton(s, b1, "Criar", LILA, self._hacer(t), raton, activo=bool(t.accion))
                self.boton(s, pygame.Rect(r.right - 62, r.y + 12, 50, 30), "Vender", T.TOXO,
                           self._hacer(t, t.alternativa), raton, tam=11)
                continue
            if t.accion:
                verbo = {"llamar_veterinario": "Tratar", "secar": "Secar", "inseminar": "Inseminar",
                         "cambiar_racion_secas": "Controlar", "sembrar_maiz": "Sembrar",
                         "control_lechero": "Control", "cambiar_rutina": "Mejorar",
                         "ensilar": "Cosechar" if t.tipo == "cosecha" else "Ensilar"}[t.accion]
                self.boton(s, b1, verbo,
                           {"secar": T.AZUL, "inseminar": ROSA_FUERTE, "sembrar_maiz": T.TOXO,
                            "ensilar": (92, 170, 70)}.get(t.accion, T.VERDE_OK),
                           self._hacer(t), raton)
            elif t.tipo == "stock":
                self.boton(s, b1, "Comprar", T.TOXO, self._stock, raton)
            elif t.tipo == "agua":
                self.boton(s, b1, "Construir", T.TOXO, self._stock, raton)
            if t.alternativa == "vender_vaca":
                armado = self.armado("v" + t.crotal)
                self.boton(s, pygame.Rect(r.right - 62, r.y + 12, 50, 30), "¿Sí?" if armado else "Vender",
                           T.ROJO if armado else T.TOXO, self._vender(t.crotal), raton, tam=11)
            elif t.crotal in crotales:
                self.boton(s, pygame.Rect(r.right - 62, r.y + 12, 50, 30), "Ver", (238, 242, 236),
                           self._ver(g, t.crotal), raton)
        if len(tareas) > caben:
            T.texto(s, f"{len(tareas) - caben} más · rueda del ratón", (izq.right - 16, izq.y + 22), 12,
                    T.TINTA_SUAVE, ancla="topright")

        self._calendario(s, g, pygame.Rect(626, 166, 568, 540))

    def _calendario(self, s, g, r):
        pygame.draw.rect(s, (250, 252, 248), r, border_radius=16)
        pygame.draw.rect(s, (218, 227, 215), r, 1, border_radius=16)
        T.texto(s, "Próximas 8 semanas", (r.x + 20, r.y + 16), 20, T.TINTA, True)
        x = r.x + 20
        for tipo in ("parto", "secado", "celo", "diagnostico"):
            pygame.draw.circle(s, COLOR_HITO[tipo], (x + 5, r.y + 56), 5)
            x = T.texto(s, NOMBRE_HITO[tipo], (x + 14, r.y + 49), 12, T.TINTA_SUAVE, True).right + 16
        hitos = calendario(g, 8)
        por_semana: dict[int, list] = {}
        for h in hitos:
            por_semana.setdefault(h.semana, []).append(h)
        for sem in range(8):
            y = r.y + 76 + sem * 57
            fila = pygame.Rect(r.x + 12, y, r.w - 24, 52)
            pygame.draw.rect(s, (255, 248, 222) if sem == 0 else (FILA_A if sem % 2 else FILA_B), fila,
                             border_radius=10)
            ini = g.fecha + timedelta(weeks=sem)
            T.texto(s, "Esta semana" if sem == 0 else f"Semana {g.semana + sem}", (fila.x + 12, fila.y + 8), 13,
                    T.TINTA, True)
            T.texto(s, T.fecha_gl(ini), (fila.x + 12, fila.y + 28), 11, T.TINTA_SUAVE)
            cx, cy = fila.x + 118, fila.y + 8
            elementos = por_semana.get(sem, [])
            if not elementos:
                T.texto(s, "—", (cx, fila.centery), 13, (180, 190, 180), ancla="midleft")
            for j, h in enumerate(elementos):
                txt = f"{NOMBRE_HITO[h.tipo]} {h.vaca}"
                w = T.fuente(11, True).size(txt)[0] + 14
                if cx + w > fila.right - 8:
                    if cy > fila.y + 20:
                        T.texto(s, f"+{len(elementos) - j}", (fila.right - 10, cy + 9), 11, T.TINTA_SUAVE,
                                True, ancla="midright")
                        break
                    cx, cy = fila.x + 118, cy + 22
                chip = pygame.Rect(cx, cy, w, 19)
                pygame.draw.rect(s, COLOR_HITO[h.tipo], chip, border_radius=9)
                T.texto(s, txt, chip.center, 11, T.BLANCO, True, ancla="center")
                cx += w + 5


# ==================================================================== PARTIDAS
class PartidaPanel(PanelModal):
    titulo = "Partidas"
    subtitulo = "Se autoguarda cada 4 semanas y al salir del juego"

    def __init__(self, obtener_granja: Callable, cambiar_granja: Callable, anotar: Callable) -> None:
        super().__init__()
        self.obtener_granja = obtener_granja
        self.cambiar_granja = cambiar_granja
        self.anotar = anotar
        self._confirmar: tuple[str, float] | None = None
        self._info: dict | None = None
        self._info_t = 0.0

    def abrir(self):
        super().abrir()
        self._info = None

    def _listado(self):
        if self._info is None or time.monotonic() - self._info_t > 1.0:
            self._info, self._info_t = partidas.listar(), time.monotonic()
        return self._info

    def _pide_confirmacion(self, clave: str) -> bool:
        """Primer clic arma la acción; el segundo (antes de 3 s) la ejecuta."""
        ahora = time.monotonic()
        if self._confirmar and self._confirmar[0] == clave and ahora - self._confirmar[1] < 3:
            self._confirmar = None
            return False
        self._confirmar = (clave, ahora)
        return True

    def _armado(self, clave):
        return bool(self._confirmar and self._confirmar[0] == clave and time.monotonic() - self._confirmar[1] < 3)

    def _guardar(self, ranura, ocupada):
        def f():
            if ocupada and self._pide_confirmacion("g" + ranura):
                return None
            try:
                partidas.guardar(self.obtener_granja(), ranura)
            except OSError as exc:
                return f"No se pudo guardar: {exc.strerror or exc}"
            self._info = None
            msg = f"Partida guardada en {partidas.NOMBRES[ranura]}."
            self.anotar(msg)
            return msg
        return f

    def _cargar(self, ranura):
        def f():
            if self._pide_confirmacion("c" + ranura):
                return None
            try:
                g = partidas.cargar(ranura)
            except (OSError, partidas.persistencia.ErrorPartida) as exc:
                return f"No se pudo cargar: {exc}"
            self.cambiar_granja(g, f"Cargada {partidas.NOMBRES[ranura]} (semana {g.semana}).")
            self.cerrar()
            return f"Cargada {partidas.NOMBRES[ranura]}."
        return f

    def _nueva(self, modo: str):
        def f():
            if self._pide_confirmacion("nueva" + modo):
                return None
            self.cambiar_granja(Granja.nueva_partida(int(time.time()) % 100_000, modo=modo),
                                "Nueva campaña: herdas a explotación da familia." if modo == "campana"
                                else "Nueva partida libre: herdas outra explotación.")
            self.cerrar()
            return "Nueva partida."
        return f

    def contenido(self, s, g, raton):
        info = self._listado()
        for i, ranura in enumerate(partidas.RANURAS):
            r = pygame.Rect(86 + (i % 2) * 560, 170 + (i // 2) * 214, 548, 200)
            datos = info.get(ranura)
            auto = ranura == "auto"
            pygame.draw.rect(s, (220, 230, 216), r.move(0, 4), border_radius=18)
            pygame.draw.rect(s, (255, 250, 232) if auto else (250, 252, 248), r, border_radius=18)
            pygame.draw.rect(s, (218, 227, 215), r, 1, border_radius=18)
            T.texto(s, partidas.NOMBRES[ranura], (r.x + 22, r.y + 18), 21, T.TINTA, True)
            if auto:
                pastilla(s, "automática", (r.x + 186, r.y + 32), T.TOXO_OSCURO, 11)
            if datos and datos.get("modo") == "campana":
                pastilla(s, "campaña", (r.right - 22, r.y + 32), (120, 92, 190), 11, ancla="midright")
            if datos:
                inicio = datetime.fromisoformat(datos["fecha_inicio"]).date()
                fecha = inicio + timedelta(weeks=datos["semana"])
                T.texto(s, f"Semana {datos['semana']}", (r.x + 22, r.y + 62), 30, T.TINTA, True)
                T.texto(s, T.fecha_gl(fecha), (r.x + 24, r.y + 100), 14, T.TINTA_SUAVE, True)
                T.texto(s, T.euros(datos["dinero"]), (r.right - 22, r.y + 62), 24,
                        T.TINTA if datos["dinero"] >= 0 else T.ROJO, True, ancla="topright")
                T.texto(s, f"{datos['vacas']} vacas", (r.right - 22, r.y + 96), 14, T.TINTA_SUAVE, True,
                        ancla="topright")
                if datos["guardada"]:
                    cuando = datetime.fromisoformat(datos["guardada"]).strftime("%d/%m/%Y %H:%M")
                    T.texto(s, f"Guardada el {cuando}", (r.x + 24, r.y + 124), 12, T.TINTA_SUAVE)
            else:
                T.texto(s, "Ranura vacía", (r.x + 22, r.y + 70), 18, (170, 180, 170), True)
                T.texto(s, "Guarda aquí para poder volver a este punto." if not auto
                        else "Se llenará sola al jugar 4 semanas.", (r.x + 22, r.y + 98), 13, T.TINTA_SUAVE)
            by = r.bottom - 50
            if not auto:
                armado = self._armado("g" + ranura)
                self.boton(s, pygame.Rect(r.x + 22, by, 160, 34),
                           "¿Sobrescribir?" if armado else "Guardar aquí",
                           T.ROJO if armado else T.VERDE_OK, self._guardar(ranura, bool(datos)), raton)
            armado = self._armado("c" + ranura)
            self.boton(s, pygame.Rect(r.right - 182, by, 160, 34),
                       "¿Perder la actual?" if armado else "Cargar",
                       T.ROJO if armado else T.AZUL, self._cargar(ranura), raton, activo=bool(datos))
        for k, (modo, nombre) in enumerate((("campana", "Nueva campaña"), ("libre", "Modo libre"))):
            armado = self._armado("nueva" + modo)
            self.boton(s, pygame.Rect(86 + k * 210, 612, 200, 38), "¿Seguro? Pulsa otra vez" if armado else nombre,
                       T.ROJO if armado else (T.TOXO if modo == "campana" else (238, 242, 236)),
                       self._nueva(modo), raton, tam=14)
        T.texto(s, "Carpeta de partidas:", (520, 614), 12, T.TINTA_SUAVE, True)
        T.texto(s, str(partidas.carpeta()), (520, 632), 12, T.TINTA_SUAVE, ancho_max=660)
        T.texto(s, "F5 guarda en Partida 1 · F9 abre este panel", (1194, 690), 12, T.TINTA_SUAVE,
                ancla="topright")
