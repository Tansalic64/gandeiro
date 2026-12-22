"""Interfaz de la campaña «O Relevo»: capítulos, preguntas del temario y fin de partida."""

from __future__ import annotations

from collections.abc import Callable

import pygame

from gandeiro.interfaz import tema as T
from gandeiro.interfaz.escena import dibujar_vaca
from gandeiro.interfaz.paneles import ROSA_FUERTE, PanelModal, pastilla
from gandeiro.motor import campana as C
from gandeiro.motor.granja import Granja

MODULOS = {"MP1274": "Reproducción y cría", "MP1275": "Producción animal", "MP1278": "Maquinaria e instalaciones",
           "MP1279": "Saneamiento ganadero", "MP1281": "Bioseguridad", "MP1284": "Formación y orientación laboral",
           "MP1285": "Empresa e iniciativa emprendedora"}


def envolver(texto: str, tam: int, ancho: int, negrita: bool = False) -> list[str]:
    f = T.fuente(tam, negrita)
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if f.size(prueba)[0] <= ancho:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def parrafo(s, texto, pos, tam, ancho, color=T.TINTA, negrita=False, interlinea=1.4) -> int:
    x, y = pos
    for linea in envolver(texto, tam, ancho, negrita):
        T.texto(s, linea, (x, y), tam, color, negrita)
        y += int(tam * interlinea)
    return y


def estrellas(s, n: int, pos, tam=22, total=3):
    x, y = pos
    for i in range(total):
        color = T.TOXO if i < n else (210, 216, 210)
        cx, cy, r = x + i * (tam + 4) + tam // 2, y + tam // 2, tam // 2
        pts = []
        import math
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rr = r if k % 2 == 0 else r * 0.45
            pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
        pygame.draw.polygon(s, color, pts)
        pygame.draw.polygon(s, T.TINTA, pts, 1)


# =================================================================== CAMPAÑA
class CampanaPanel(PanelModal):
    titulo = "O Relevo"

    def subtitulo_de(self, g):
        return "Modo campaña: cuatro capítulos, tres años para asegurar el futuro de la granja"

    def contenido(self, s, g: Granja, raton):
        c = g.campana
        izq = pygame.Rect(86, 166, 330, 540)
        pygame.draw.rect(s, (250, 252, 248), izq, border_radius=16)
        pygame.draw.rect(s, (218, 227, 215), izq, 1, border_radius=16)
        for i, cap in enumerate(C.CAPITULOS):
            r = pygame.Rect(izq.x + 14, izq.y + 16 + i * 104, izq.w - 28, 92)
            actual = i == c.capitulo and not c.terminada
            pygame.draw.rect(s, (255, 246, 214) if actual else (244, 248, 242), r, border_radius=12)
            if actual:
                pygame.draw.rect(s, T.TOXO_OSCURO, r, 2, border_radius=12)
            T.texto(s, f"Capítulo {i + 1}", (r.x + 14, r.y + 10), 12, T.TINTA_SUAVE, True)
            T.texto(s, cap.titulo, (r.x + 14, r.y + 28), 17, T.TINTA, True)
            if i < len(c.estrellas):
                estrellas(s, c.estrellas[i], (r.x + 14, r.y + 56), 22)
            elif actual:
                faltan = cap.semana_fin - g.semana
                T.texto(s, f"en curso · quedan {faltan} semanas", (r.x + 14, r.y + 60), 13, T.TOXO_OSCURO, True)
            else:
                T.texto(s, f"semana {C.CAPITULOS[i - 1].semana_fin if i else 0} a {cap.semana_fin}",
                        (r.x + 14, r.y + 60), 12, T.TINTA_SUAVE)
        T.texto(s, f"Preguntas del temario: {c.correctas} acertadas de {c.respondidas}", (izq.x + 18, izq.bottom - 108),
                13, T.TINTA, True)
        T.texto(s, "Aparecen con los sucesos de la granja", (izq.x + 18, izq.bottom - 88), 12, T.TINTA_SUAVE)
        der = pygame.Rect(436, 166, 758, 540)
        pygame.draw.rect(s, (250, 252, 248), der, border_radius=16)
        pygame.draw.rect(s, (218, 227, 215), der, 1, border_radius=16)
        if c.terminada:
            self._final(s, g, der)
            return
        cap = C.CAPITULOS[c.capitulo]
        T.texto(s, f"Capítulo {c.capitulo + 1} · {cap.titulo}", (der.x + 24, der.y + 20), 24, T.TINTA, True)
        y = parrafo(s, cap.intro, (der.x + 24, der.y + 60), 15, der.w - 48, T.TINTA)
        y += 12
        T.texto(s, f"Objetivos para la semana {cap.semana_fin} (quedan {cap.semana_fin - g.semana})",
                (der.x + 24, y), 15, T.TINTA_SUAVE, True)
        y += 30
        for o in cap.objetivos:
            ok = o.cumple(g)
            fila = pygame.Rect(der.x + 20, y, der.w - 40, 46)
            pygame.draw.rect(s, (230, 245, 224) if ok else (255, 242, 238), fila, border_radius=10)
            pygame.draw.circle(s, T.VERDE_OK if ok else (220, 200, 196), (fila.x + 24, fila.centery), 12)
            if ok:
                pygame.draw.lines(s, T.BLANCO, False, [(fila.x + 18, fila.centery), (fila.x + 22, fila.centery + 5),
                                                       (fila.x + 30, fila.centery - 5)], 3)
            T.texto(s, o.texto, (fila.x + 46, fila.centery), 15, T.TINTA, True, ancla="midleft",
                    ancho_max=fila.w - 250)
            T.texto(s, o.progreso(g), (fila.right - 16, fila.centery), 14, T.VERDE_OK if ok else T.ROJO, True,
                    ancla="midright")
            y += 54
        T.texto(s, "Estrellas: 4 objetivos = 3 · 3 objetivos = 2 · 1-2 objetivos = 1", (der.x + 24, y + 6), 12,
                T.TINTA_SUAVE)
        if cap.recompensa:
            pastilla(s, cap.recompensa, (der.x + 24, y + 38), T.VERDE_OK, 12)

    def _final(self, s, g, r):
        total = sum(g.campana.estrellas)
        T.texto(s, "Campaña terminada", (r.x + 24, r.y + 20), 26, T.TINTA, True)
        estrellas(s, min(3, round(total / 4)), (r.x + 24, r.y + 70), 40)
        T.texto(s, f"{total} de 12 estrellas", (r.x + 180, r.y + 78), 28, T.TOXO_OSCURO, True)
        parrafo(s, C.veredicto(total), (r.x + 24, r.y + 140), 18, r.w - 48, T.TINTA, True)
        parrafo(s, "Puedes seguir jugando en modo libre con esta granja, o empezar una campaña nueva "
                   "desde el panel «Partida».", (r.x + 24, r.y + 210), 14, r.w - 48, T.TINTA_SUAVE)
        dibujar_vaca(s, r.centerx, r.bottom - 60, "Rubia Galega", True, 0, True, 2.4)


# ================================================================= PREGUNTA
class PreguntaPanel(PanelModal):
    titulo = "Pregunta do temario"

    def __init__(self, servicio, anotar: Callable) -> None:
        super().__init__()
        self.servicio = servicio
        self.anotar = anotar
        self.resultado: tuple[str, int, bool, str] | None = None   # (id, elegida, acierto, explicación)

    def subtitulo_de(self, g):
        pid = g.campana.pregunta_pendiente or (self.resultado[0] if self.resultado else "")
        mod = pid.split("-")[0]
        return f"SAGA03 · {mod} {MODULOS.get(mod, '')}"

    def _cerrar(self):
        if self.resultado is not None:
            self.resultado = None
            self.cerrar()

    def _responder(self, pid, opcion):
        def f():
            acierto, explicacion = self.servicio.granja.responder_pregunta(opcion)
            self.resultado = (pid, opcion, acierto, explicacion)
            self.anotar(f"Pregunta del temario: {'acertada' if acierto else 'fallada'}.")
            return "¡Correcto!" if acierto else "No era esa."
        return f

    def contenido(self, s, g: Granja, raton):
        pid = g.campana.pregunta_pendiente or (self.resultado[0] if self.resultado else None)
        if pid is None:
            self.cerrar()
            return
        p = C.banco()[pid]
        caja = pygame.Rect(140, 170, 1000, 520)
        dibujar_vaca(s, caja.right - 40, caja.y + 70, "Frisona", False, 0, False, 1.2)
        y = parrafo(s, p["pregunta"], (caja.x, caja.y), 24, caja.w - 140, T.TINTA, True)
        y += 18
        for i, texto in C.opciones_barajadas(g, pid):
            r = pygame.Rect(caja.x, y, caja.w, 58)
            if self.resultado is None:
                encima = r.collidepoint(raton)
                pygame.draw.rect(s, (255, 246, 214) if encima else (244, 248, 242), r, border_radius=14)
                pygame.draw.rect(s, T.TOXO_OSCURO if encima else (210, 220, 208), r, 2, border_radius=14)
                self.zona(r, self._responder(pid, i))
                color = T.TINTA
            else:
                _, elegida, _, _ = self.resultado
                correcta = i == p["correcta"]
                fondo = (220, 242, 214) if correcta else ((255, 228, 224) if i == elegida else (246, 248, 245))
                pygame.draw.rect(s, fondo, r, border_radius=14)
                if correcta or i == elegida:
                    pygame.draw.rect(s, T.VERDE_OK if correcta else T.ROJO, r, 3, border_radius=14)
                color = T.TINTA if (correcta or i == elegida) else T.TINTA_SUAVE
            lineas = envolver(texto, 16, r.w - 40)
            for k, linea in enumerate(lineas[:2]):
                T.texto(s, linea, (r.x + 20, r.centery + (k - (len(lineas[:2]) - 1) / 2) * 20), 16, color, False,
                        ancla="midleft")
            y += 68
        if self.resultado is not None:
            _, _, acierto, explicacion = self.resultado
            pastilla(s, "¡Correcto! +1 pregunta acertada" if acierto else "No era esa: la correcta está en verde",
                     (caja.x, y + 18), T.VERDE_OK if acierto else ROSA_FUERTE, 13)
            parrafo(s, explicacion, (caja.x, y + 44), 15, caja.w - 220, T.TINTA)
            self.boton(s, pygame.Rect(caja.right - 180, y + 20, 180, 44), "Continuar", T.TOXO, self._cerrar,
                       raton, tam=16)


# ================================================================= GAME OVER
class FinPartidaPanel(PanelModal):
    titulo = "Fin da partida"

    def __init__(self, abrir_partidas: Callable, nueva: Callable) -> None:
        super().__init__()
        self.abrir_partidas = abrir_partidas
        self.nueva = nueva

    def _cerrar(self):   # no se puede cerrar sin elegir
        pass

    def contenido(self, s, g: Granja, raton):
        dibujar_vaca(s, 640, 330, "Frisona", True, 0, True, 2.6)
        parrafo(s, g.game_over, (240, 380), 20, 800, T.ROJO, True)
        parrafo(s, "La campaña termina aquí. Puedes cargar una partida guardada (el juego se autoguarda cada "
                   "cuatro semanas) o empezar de nuevo.", (240, 450), 15, 800, T.TINTA_SUAVE)
        self.boton(s, pygame.Rect(240, 540, 260, 48), "Cargar una partida", T.AZUL, self.abrir_partidas, raton, tam=16)
        self.boton(s, pygame.Rect(520, 540, 260, 48), "Nueva campaña", T.TOXO, self.nueva, raton, tam=16)
