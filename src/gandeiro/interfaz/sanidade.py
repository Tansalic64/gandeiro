"""Paneles de la fase 4: Sanidade (calidad, saneamiento, prevención) y Contas (patrimonio)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pygame

from gandeiro.interfaz import tema as T
from gandeiro.interfaz.paneles import ROSA_FUERTE, PanelModal, pastilla
from gandeiro.motor import sanidad as S
from gandeiro.motor.granja import Granja

VERDE_SUAVE = (226, 242, 220)
ROJO_SUAVE = (255, 232, 230)


def tarjeta(s, r, titulo=None):
    pygame.draw.rect(s, (220, 230, 216), r.move(0, 4), border_radius=16)
    pygame.draw.rect(s, (250, 252, 248), r, border_radius=16)
    pygame.draw.rect(s, (218, 227, 215), r, 1, border_radius=16)
    if titulo:
        T.texto(s, titulo, (r.x + 20, r.y + 16), 20, T.TINTA, True)


def grafica(s, r, series, limite=None, etiqueta_limite="", minimo=0.0):
    """Líneas sencillas: series = [(valores, color, grosor)]. Marca una línea de límite."""
    pygame.draw.rect(s, (244, 248, 242), r, border_radius=10)
    todos = [x for vals, _, _ in series for x in vals] + ([limite] if limite else [])
    if not todos or max(len(v) for v, _, _ in series) < 2:
        T.texto(s, "Aún no hay datos: avanza unas semanas", r.center, 12, T.TINTA_SUAVE, ancla="center")
        return
    lo = min(minimo, min(todos))
    hi = max(todos) * 1.08
    rango = (hi - lo) or 1.0

    def y(v):
        return r.bottom - 8 - (v - lo) / rango * (r.h - 16)

    if limite is not None:
        yl = y(limite)
        for x in range(r.x + 6, r.right - 6, 10):
            pygame.draw.line(s, T.ROJO, (x, yl), (x + 5, yl), 2)
        T.texto(s, etiqueta_limite, (r.right - 8, yl - 3), 11, T.ROJO, True, ancla="bottomright")
    for vals, color, grosor in series:
        if len(vals) < 2:
            continue
        paso = (r.w - 16) / (len(vals) - 1)
        pts = [(r.x + 8 + i * paso, y(v)) for i, v in enumerate(vals)]
        pygame.draw.lines(s, color, False, pts, grosor)
        pygame.draw.circle(s, color, pts[-1], grosor + 2)


def interruptor(panel: PanelModal, s, r, titulo, nota, activo, accion, raton):
    T.texto(s, titulo, (r.x, r.y), 15, T.TINTA, True)
    T.texto(s, nota, (r.x, r.y + 19), 11, T.TINTA_SUAVE)
    pista = pygame.Rect(r.right - 54, r.y + 4, 54, 26)
    if pista.collidepoint(raton):
        pygame.draw.rect(s, T.TINTA, pista.inflate(4, 4), 2, border_radius=15)
    pygame.draw.rect(s, T.VERDE_OK if activo else (200, 206, 200), pista, border_radius=13)
    pygame.draw.circle(s, T.BLANCO, (pista.right - 13 if activo else pista.x + 13, pista.centery), 10)
    panel.zona(pista.inflate(8, 8), accion)


# ================================================================== SANIDADE
class SanidadePanel(PanelModal):
    titulo = "Sanidade"

    def __init__(self, servicio, seleccionar: Callable, anotar: Callable) -> None:
        super().__init__()
        self.servicio = servicio
        self.seleccionar = seleccionar
        self.anotar = anotar

    def subtitulo_de(self, g):
        return "Calidad de la leche, saneamiento oficial, prevención e inspecciones"

    def _accion(self, metodo, ref=None):
        def f():
            msg = getattr(self.servicio, metodo)(ref)
            self.anotar(msg)
            return msg
        return f

    def contenido(self, s, g: Granja, raton):
        self._calidad(s, g, pygame.Rect(86, 166, 540, 330))
        self._estado(s, g, pygame.Rect(86, 510, 540, 196))
        self._prevencion(s, g, pygame.Rect(646, 166, 548, 290), raton)
        self._control(s, g, pygame.Rect(646, 470, 548, 236), raton)

    def _calidad(self, s, g, r):
        tarjeta(s, r, "Calidade do leite")
        if not g.calidad:
            T.texto(s, "La primera analítica del tanque llegará al avanzar la semana.", (r.x + 20, r.y + 60), 13,
                    T.TINTA_SUAVE)
            return
        c = g.calidad[-1]
        media_rcs, media_ufc = S.medias_movil(g)
        for i, (nombre, valor, media, limite, unidad) in enumerate((
                ("Células somáticas", c.rcs, media_rcs, S.LIMITE_RCS, "mil/ml"),
                ("Bacterias (UFC)", c.ufc, media_ufc, S.LIMITE_UFC, "mil/ml"))):
            x = r.x + 20 + i * 260
            color = T.ROJO if media >= limite else (T.TOXO_OSCURO if valor >= limite * 0.75 else T.VERDE_OK)
            T.texto(s, nombre, (x, r.y + 52), 13, T.TINTA_SUAVE, True)
            n = T.texto(s, f"{valor:.0f}", (x, r.y + 70), 34, color, True)
            T.texto(s, unidad, (n.right + 6, n.bottom - 18), 12, T.TINTA_SUAVE)
            T.texto(s, f"media 3 meses {media:.0f} · límite {limite:.0f}", (x, r.y + 112), 12, T.TINTA_SUAVE)
        signo = "+" if c.prima >= 0 else "−"
        pastilla(s, f"Prima de calidad {signo}{abs(c.prima) * 100:.1f} céntimos/l".replace(".", ","),
                 (r.x + 20, r.y + 148), T.VERDE_OK if c.prima > 0 else (T.ROJO if c.prima < 0 else T.TINTA_SUAVE),
                 12)
        if g.sanidad.semanas_fuera_limite:
            T.texto(s, f"Fuera del límite legal {g.sanidad.semanas_fuera_limite}/4 semanas: a la cuarta no recogen",
                    (r.x + 250, r.y + 148), 12, T.ROJO, True, ancla="midleft")
        ult = g.calidad[-26:]
        grafica(s, pygame.Rect(r.x + 20, r.y + 172, r.w - 40, 140),
                [([x.rcs for x in ult], ROSA_FUERTE, 3)], S.LIMITE_RCS, "límite 400")
        T.texto(s, "células del tanque, últimas 26 semanas", (r.x + 28, r.y + 178), 11, T.TINTA_SUAVE)

    def _estado(self, s, g, r):
        tarjeta(s, r, "Estado sanitario")
        est = g.sanidad
        ok = est.calificacion == "indemne"
        pastilla(s, "Indemne de tuberculosis y brucelosis" if ok else "Calificación suspendida",
                 (r.x + 210, r.y + 28), T.VERDE_OK if ok else T.ROJO, 12)
        faltan = est.proxima_campana - g.semana
        fecha = g.fecha + timedelta(weeks=max(0, faltan))
        que = "Repetición del saneamiento" if est.retest else "Próxima campaña de saneamiento"
        T.texto(s, f"{que}: en {faltan} semanas ({T.fecha_gl(fecha)})", (r.x + 20, r.y + 58), 14, T.TINTA, True)
        y = r.y + 84
        if S.inmovilizada(g):
            T.texto(s, f"Inmovilizada {est.inmovilizada_hasta - g.semana} semanas: solo venta a matadero",
                    (r.x + 20, y), 13, T.ROJO, True)
            y += 24
        if est.brote_semanas:
            T.texto(s, f"Brote de BVD activo: {est.brote_semanas} semanas con menos leche", (r.x + 20, y), 13,
                    T.ROJO, True)
            y += 24
        insp = est.ultima_inspeccion
        T.texto(s, "Última inspección", (r.x + 20, y + 6), 13, T.TINTA_SUAVE, True)
        if insp:
            color = T.VERDE_OK if not insp.get("multa") else T.ROJO
            txt = "sin faltas" if not insp.get("multa") else f"multa de {insp['multa']:.0f} €"
            T.texto(s, f"semana {insp['semana']}: {txt}", (r.x + 150, y + 6), 13, color, True)
            if insp.get("faltas"):
                T.texto(s, "; ".join(insp["faltas"]), (r.x + 20, y + 28), 12, T.TINTA_SUAVE, ancho_max=r.w - 40)
        else:
            T.texto(s, "ninguna todavía (llegan sin avisar)", (r.x + 150, y + 6), 13, T.TINTA_SUAVE)

    def _prevencion(self, s, g, r, raton):
        tarjeta(s, r, "Prevención")
        interruptor(self, s, pygame.Rect(r.x + 20, r.y + 54, r.w - 40, 34), "Rutina de ordeño completa",
                    "predipping, papel individual y postdipping · 0,12 € por vaca y día",
                    g.rutina_completa, self._accion("cambiar_rutina"), raton)
        interruptor(self, s, pygame.Rect(r.x + 20, r.y + 98, r.w - 40, 34), "Plan vacunal IBR/BVD",
                    "reduce mucho el riesgo de brotes · 12 € por animal y año",
                    g.plan_vacunal, self._accion("cambiar_plan_vacunal"), raton)
        y = r.y + 146
        for clave, (nombre, coste, nota) in S.BIOSEGURIDAD.items():
            hecho = clave in g.bioseguridad
            T.texto(s, nombre, (r.x + 20, y), 14, T.TINTA, True)
            T.texto(s, nota, (r.x + 20, y + 18), 11, T.TINTA_SUAVE)
            b = pygame.Rect(r.right - 150, y + 2, 130, 30)
            self.boton(s, b, "Instalado" if hecho else f"{coste:,.0f} €".replace(",", "."),
                       (207, 218, 207) if hecho else T.TOXO, self._accion("comprar_bioseguridad", clave), raton,
                       activo=not hecho and g.dinero >= coste)
            y += 44

    def _control(self, s, g, r, raton):
        tarjeta(s, r, "Control lechero")
        est = g.sanidad
        hace = g.semana - est.ultimo_control if est.ultimo_control >= 0 else None
        T.texto(s, "nunca hecho" if hace is None else f"hace {hace} semanas", (r.x + 190, r.y + 21), 12,
                T.TINTA_SUAVE, True)
        coste = g.params.get("coste_control_lechero_vaca", 3.0) * sum(v.en_lactacion for v in g.rebano)
        self.boton(s, pygame.Rect(r.right - 190, r.y + 14, 170, 32), f"Hacer control ({coste:.0f} €)", T.AZUL,
                   self._accion("control_lechero"), raton)
        altas = sorted((v for v in g.rebano if (v.rcs_conocida or 0) >= S.LIMITE_RCS and v.en_lactacion),
                       key=lambda v: -(v.rcs_conocida or 0))
        if not altas:
            msg = ("Haz un control para medir las células de cada vaca." if hace is None
                   else "Ninguna vaca por encima de 400.000 células en el último control.")
            T.texto(s, msg, (r.x + 20, r.y + 70), 13, T.TINTA_SUAVE)
            return
        for i, v in enumerate(altas[:4]):
            fila = pygame.Rect(r.x + 14, r.y + 58 + i * 42, r.w - 28, 36)
            pygame.draw.rect(s, ROJO_SUAVE, fila, border_radius=10)
            T.texto(s, v.nombre, (fila.x + 12, fila.centery), 14, T.TINTA, True, ancla="midleft")
            T.texto(s, f"{v.rcs_conocida} mil/ml", (fila.x + 130, fila.centery), 13, T.ROJO, True, ancla="midleft")
            T.texto(s, "crónica" if v.cronica else ("en tratamiento" if v.salud.name != "SANA" else ""),
                    (fila.x + 230, fila.centery), 11, T.TINTA_SUAVE, True, ancla="midleft")
            bx = fila.right - 8
            for etiqueta, metodo, color in (("Vender", "vender_vaca", T.TOXO), ("Secar", "secar", T.AZUL),
                                            ("Tratar", "llamar_veterinario", T.VERDE_OK)):
                b = pygame.Rect(bx - 66, fila.y + 5, 62, 26)
                armado = metodo == "vender_vaca" and self.armado("v" + v.crotal)
                activo = not (metodo == "llamar_veterinario" and (v.cronica or v.salud.name != "SANA"))
                self.boton(s, b, "¿Seguro?" if armado else etiqueta, T.ROJO if armado else color,
                           self._con_confirmacion(v, metodo), raton, activo=activo, tam=11)
                bx -= 70

    def _con_confirmacion(self, v, metodo):
        def f():
            if metodo == "vender_vaca" and not self.confirmar("v" + v.crotal):
                return None
            msg = getattr(self.servicio, metodo)(v.crotal)
            self.anotar(msg)
            return msg
        return f


# ===================================================================== CONTAS
class ContasPanel(PanelModal):
    titulo = "Contas"

    def subtitulo_de(self, g):
        return "Lo que vale la explotación y cómo evoluciona"

    def contenido(self, s, g: Granja, raton):
        pat = S.patrimonio(g)
        r = pygame.Rect(86, 166, 380, 540)
        tarjeta(s, r, "Patrimonio")
        T.texto(s, T.euros(pat["total"]), (r.x + 20, r.y + 52), 36, T.TINTA, True)
        T.texto(s, "caja + animales + tierra + almacén + instalaciones", (r.x + 20, r.y + 96), 12, T.TINTA_SUAVE)
        partes = (("caixa", "Caja", T.AZUL), ("rebano", "Rebaño", ROSA_FUERTE), ("terras", "Tierras", (92, 170, 70)),
                  ("almacen", "Almacén", T.TOXO_OSCURO), ("instalacions", "Instalaciones", T.MADERA_CLARA))
        maximo = max(abs(pat[k]) for k, _, _ in partes) or 1
        for i, (k, nombre, color) in enumerate(partes):
            y = r.y + 130 + i * 62
            T.texto(s, nombre, (r.x + 20, y), 14, T.TINTA, True)
            T.texto(s, T.euros(pat[k]), (r.right - 20, y), 14, T.ROJO if pat[k] < 0 else T.TINTA, True,
                    ancla="topright")
            barra = pygame.Rect(r.x + 20, y + 24, r.w - 40, 14)
            pygame.draw.rect(s, (232, 236, 230), barra, border_radius=7)
            w = int(barra.w * min(1, abs(pat[k]) / maximo))
            if w:
                pygame.draw.rect(s, color, (barra.x, barra.y, max(8, w), barra.h), border_radius=7)
        n = len(g.rebano)
        T.texto(s, f"{n} animales · valor medio {pat['rebano'] / max(1, n):,.0f} €".replace(",", "."),
                (r.x + 20, r.bottom - 38), 12, T.TINTA_SUAVE)

        r2 = pygame.Rect(486, 166, 708, 330)
        tarjeta(s, r2, "Evolución")
        hist = g.historial[-104:]
        caja, pats, c = [], [], g.dinero
        for h in reversed(hist):
            caja.append(c)
            c -= h.balance
        caja.reverse()
        pats = [h.patrimonio for h in hist if h.patrimonio]
        grafica(s, pygame.Rect(r2.x + 20, r2.y + 56, r2.w - 40, r2.h - 76),
                [(caja, T.AZUL, 3), (pats, ROSA_FUERTE, 3)] if pats else [(caja, T.AZUL, 3)])
        x = r2.x + 200
        for nombre, color in (("caja", T.AZUL), ("patrimonio", ROSA_FUERTE)):
            pygame.draw.circle(s, color, (x, r2.y + 28), 6)
            x = T.texto(s, nombre, (x + 12, r2.y + 21), 13, T.TINTA_SUAVE, True).right + 22
        T.texto(s, f"últimas {len(hist)} semanas", (r2.right - 20, r2.y + 21), 12, T.TINTA_SUAVE, ancla="topright")

        r3 = pygame.Rect(486, 510, 708, 196)
        tarjeta(s, r3, "Últimas semanas")
        cab = ("Semana", "Leche vendida", "Ingresos", "Gastos", "Balance")
        xs = (r3.x + 20, r3.x + 130, r3.x + 300, r3.x + 440, r3.x + 580)
        for x, t in zip(xs, cab):
            T.texto(s, t, (x, r3.y + 52), 12, T.TINTA_SUAVE, True)
        for i, h in enumerate(reversed(g.historial[-4:])):
            y = r3.y + 76 + i * 27
            vals = (str(h.semana), f"{h.litros:,.0f} l".replace(",", "."), T.euros(h.ingresos), T.euros(h.gastos),
                    T.euros(h.balance, True))
            for j, (x, t) in enumerate(zip(xs, vals)):
                color = (T.VERDE_OK if h.balance >= 0 else T.ROJO) if j == 4 else T.TINTA
                T.texto(s, t, (x, y), 14, color, j in (0, 4))
        if not g.historial:
            T.texto(s, "Avanza una semana para ver las cuentas.", (r3.x + 20, r3.y + 80), 13, T.TINTA_SUAVE)
