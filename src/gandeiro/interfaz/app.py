"""Ventana principal de Gandeiro — O Relevo."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pygame

from gandeiro import partidas
from gandeiro.interfaz import tema as T
from gandeiro.interfaz.campana_ui import CampanaPanel, FinPartidaPanel, PreguntaPanel
from gandeiro.interfaz.escena import Escena, dibujar_vaca
from gandeiro.interfaz.formateador_eventos import formatear_evento
from gandeiro.interfaz.gestion import GestionPanel
from gandeiro.interfaz.paneles import PartidaPanel, RebanoPanel, TareasPanel, medidor_cc
from gandeiro.interfaz.sanidade import ContasPanel, SanidadePanel
from gandeiro.motor import campana as campana_motor
from gandeiro.motor.animal import EstadoReproductivo
from gandeiro.motor.consultas import Prioridad, tareas_semana
from gandeiro.motor.granja import Granja
from gandeiro.servicios import PartidaService

ANCHO, ALTO = 1280, 760
VISTA = pygame.Rect(16, 84, 820, 660)
PANEL_X, PANEL_W = 852, 412
FONDO_APP = (78, 139, 64)


def tarjeta(s, rect, color=T.PANEL, radio=18):
    pygame.draw.rect(s, (40, 70, 34), rect.move(0, 5), border_radius=radio)
    pygame.draw.rect(s, color, rect, border_radius=radio)


@dataclass
class Boton:
    rect: pygame.Rect
    etiqueta: Callable[[], str]
    accion: Callable[[], None]
    color: tuple = T.AZUL
    activo: Callable[[], bool] = lambda: True
    grande: bool = False
    pulsado: float = 0.0
    tam: int = 15
    contador: Callable[[], int] | None = None

    def dibujar(self, s, raton):
        on = self.activo()
        color = self.color if on else (190, 198, 206)
        hundido = 4 if self.pulsado > 0 else 0
        base = tuple(max(0, c - 50) for c in color)
        pygame.draw.rect(s, base, self.rect.move(0, 5), border_radius=14)
        r = self.rect.move(0, hundido)
        encima = on and self.rect.collidepoint(raton)
        pygame.draw.rect(s, tuple(min(255, c + 18) for c in color) if encima else color, r, border_radius=14)
        pygame.draw.rect(s, T.TINTA, r, 2, border_radius=14)
        txt = T.TINTA if color in (T.TOXO, (238, 242, 236)) or not on else T.BLANCO
        T.texto(s, self.etiqueta(), r.center, 22 if self.grande else self.tam, txt, True, ancla="center")
        n = self.contador() if self.contador else 0
        if n:
            c = (r.right - 4, r.top + 2)
            pygame.draw.circle(s, T.ROJO, c, 11)
            pygame.draw.circle(s, T.BLANCO, c, 11, 2)
            T.texto(s, str(n), c, 12, T.BLANCO, True, ancla="center")


class App:
    def __init__(self, granja: Granja | None = None):
        pygame.init()
        pygame.display.set_caption("Gandeiro — O Relevo")
        self.ventana = pygame.display.set_mode(self._tamano_inicial(), pygame.RESIZABLE)
        self.pantalla = pygame.Surface((ANCHO, ALTO))   # lienzo lógico fijo
        self._escala, self._margen = 1.0, (0, 0)
        pygame.display.set_icon(self._icono())
        self.reloj = pygame.time.Clock()
        self.granja = granja or Granja.nueva_partida()
        self.servicio = PartidaService(self.granja)
        self.escena = Escena(self.granja)
        self.sel = self.granja.rebano[0]
        self.parcela_sel = self.granja.parcelas[0].id
        self.diario: list[str] = ["Herdas a explotación da familia. Bo relevo!"]
        self.toast: tuple[str, float] | None = None
        self.saldo_visible = self.granja.dinero
        self.saldos = self._serie_saldos(self.granja)
        self.gestion = GestionPanel()
        self.rebano_panel = RebanoPanel(self.servicio, self._seleccionar, self._anotar)
        self.tareas_panel = TareasPanel(self.servicio, self._seleccionar, self._anotar, self.abrir_gestion)
        self.partida_panel = PartidaPanel(lambda: self.granja, self.cambiar_granja, self._anotar)
        self.sanidade_panel = SanidadePanel(self.servicio, self._seleccionar, self._anotar)
        self.contas_panel = ContasPanel(self.servicio, self._anotar)
        self.campana_panel = CampanaPanel()
        self.pregunta_panel = PreguntaPanel(self.servicio, self._anotar)
        self.fin_panel = FinPartidaPanel(lambda: self._alternar(self.partida_panel), self._nueva_campana)
        self.paneles = [self.rebano_panel, self.tareas_panel, self.partida_panel, self.gestion,
                        self.sanidade_panel, self.contas_panel, self.campana_panel, self.pregunta_panel,
                        self.fin_panel]
        self._mostrar_intro()
        self._crear_botones()

    # ------------------------------------------------------------ partida
    def cambiar_granja(self, granja: Granja, mensaje: str) -> None:
        """Sustituye la partida en curso (al cargar o empezar una nueva)."""
        self.granja = granja
        self.servicio.granja = granja
        for panel in (self.rebano_panel, self.tareas_panel, self.sanidade_panel, self.contas_panel,
                      self.pregunta_panel):
            panel.servicio = self.servicio
        self.escena = Escena(granja)
        self.sel = granja.rebano[0]
        self.parcela_sel = granja.parcelas[0].id
        self.diario = [mensaje]
        self.saldos = self._serie_saldos(granja)
        self.saldo_visible = granja.dinero
        self.toast = (mensaje, 3.5)
        self._crear_botones()
        for p in self.paneles:
            p.cerrar()
        self._mostrar_intro()

    def _mostrar_intro(self) -> None:
        """Al empezar una campaña se presenta el primer capítulo."""
        c = self.granja.campana
        if self.granja.modo == "campana" and not c.intro_vista:
            c.intro_vista = True
            self.campana_panel.abrir()

    def _nueva_campana(self):
        self.cambiar_granja(Granja.nueva_partida(self.granja.semana * 31 + 7, modo="campana"),
                            "Nueva campaña: herdas a explotación da familia.")

    def _bloqueado(self) -> bool:
        return bool(self.granja.game_over or self.granja.campana.pregunta_pendiente)

    def _chip_campana(self) -> pygame.Rect | None:
        if self.granja.modo != "campana":
            return None
        # debajo de la etiqueta del tiempo: arriba en el centro va el aviso de cada semana
        return pygame.Rect(VISTA.x + 14, VISTA.y + 56, 316, 34)

    @staticmethod
    def _serie_saldos(granja: Granja) -> list[float]:
        """Reconstruye la evolución del saldo hacia atrás a partir del historial."""
        serie = [granja.dinero]
        for r in reversed(granja.historial[-25:]):
            serie.append(serie[-1] - r.balance)
        return serie[::-1]

    def _seleccionar(self, vaca) -> None:
        self.sel = vaca

    def guardar_rapido(self, ranura: str = "1") -> None:
        try:
            partidas.guardar(self.granja, ranura)
            msg = f"Partida guardada en {partidas.NOMBRES[ranura]}."
        except OSError as exc:
            msg = f"No se pudo guardar: {exc.strerror or exc}"
        self._anotar(msg)
        self.toast = (msg, 3.0)

    def _autoguardar(self) -> None:
        try:
            partidas.guardar(self.granja, "auto")
        except OSError:
            pass  # el autoguardado nunca debe interrumpir la partida

    def _panel_visible(self):
        return next((p for p in self.paneles if p.visible), None)

    def _alternar(self, panel) -> None:
        abierto = panel.visible
        for p in self.paneles:
            p.cerrar()
        if not abierto:
            panel.abrir()

    def _pendientes(self) -> int:
        return sum(t.prioridad <= Prioridad.IMPORTANTE for t in tareas_semana(self.granja))

    # ------------------------------------------------------------ ventana
    @staticmethod
    def _tamano_inicial():
        """Ajusta la ventana a portátiles pequeños o con escalado de Windows."""
        try:
            dw, dh = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError):
            return ANCHO, ALTO
        f = min(1.0, dw * 0.94 / ANCHO, dh * 0.86 / ALTO)
        return int(ANCHO * f), int(ALTO * f)

    @staticmethod
    def _icono():
        """El mismo dibujo que lleva el .exe; si falta el fichero, se dibuja una vaca."""
        try:
            return pygame.image.load(Path(__file__).parents[1] / "datos" / "icono.png")
        except (OSError, pygame.error):
            pass
        ico = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.circle(ico, T.TOXO, (32, 32), 31)
        dibujar_vaca(ico, 31, 52, "Frisona", True, 0, False, 0.85)
        return ico

    def _presentar(self):
        ventana = pygame.display.get_surface()
        ww, wh = ventana.get_size()
        esc = min(ww / ANCHO, wh / ALTO)
        w, h = int(ANCHO * esc), int(ALTO * esc)
        self._escala, self._margen = esc, ((ww - w) // 2, (wh - h) // 2)
        ventana.fill((40, 70, 34))
        img = self.pantalla if (w, h) == (ANCHO, ALTO) else pygame.transform.smoothscale(self.pantalla, (w, h))
        ventana.blit(img, self._margen)
        pygame.display.flip()

    def _a_lienzo(self, pos):
        return (int((pos[0] - self._margen[0]) / self._escala),
                int((pos[1] - self._margen[1]) / self._escala))

    # ------------------------------------------------------------ acciones
    def _anotar(self, msg):
        self.diario.append(msg)
        self.diario = self.diario[-40:]

    def _crear_botones(self):
        g = self.granja
        y = 334
        w = (PANEL_W - 32 - 16) // 3
        x0 = PANEL_X + 16
        self.botones = [
            Boton(pygame.Rect(x0, y, w, 40), lambda: "Inseminar",
                  lambda: self._anotar(self.servicio.inseminar(self.sel.crotal)), T.ROSA and (214, 92, 132),
                  lambda: self.servicio.puede_inseminar(self.sel.crotal)),
            Boton(pygame.Rect(x0 + w + 8, y, w, 40), lambda: "Secar",
                  lambda: self._anotar(self.servicio.secar(self.sel.crotal)), T.AZUL,
                  lambda: self.sel.en_lactacion),
            Boton(pygame.Rect(x0 + 2 * (w + 8), y, w, 40), lambda: "Veterinaria",
                  lambda: self._anotar(self.servicio.llamar_veterinario(self.sel.crotal)), T.VERDE_OK),
            Boton(pygame.Rect(x0, y + 50, (PANEL_W - 40) // 2, 34),
                  lambda: "Ordeño: ración alta" if g.racion_alta else "Ordeño: estándar",
                  lambda: self._anotar(self.servicio.cambiar_racion()), (120, 92, 190), tam=13),
            Boton(pygame.Rect(x0 + (PANEL_W - 40) // 2 + 8, y + 50, (PANEL_W - 40) // 2, 34),
                  lambda: "Secas: controlada" if g.racion_secas_controlada else "Secas: libre",
                  lambda: self._anotar(self.servicio.cambiar_racion_secas()),
                  (88, 120, 160) if not g.racion_secas_controlada else (60, 140, 120), tam=13),
            Boton(pygame.Rect(758, 22, 76, 38), lambda: "Rebaño",
                  lambda: self._alternar(self.rebano_panel), (238, 242, 236), tam=13),
            Boton(pygame.Rect(840, 22, 76, 38), lambda: "Tarefas",
                  lambda: self._alternar(self.tareas_panel), (238, 242, 236), tam=13,
                  contador=self._pendientes),
            Boton(pygame.Rect(922, 22, 76, 38), lambda: "Granxa",
                  lambda: self._alternar(self.gestion), (238, 242, 236), tam=13),
            Boton(pygame.Rect(1004, 22, 76, 38), lambda: "Sanidade",
                  lambda: self._alternar(self.sanidade_panel), (238, 242, 236), tam=13),
            Boton(pygame.Rect(1086, 22, 76, 38), lambda: "Contas",
                  lambda: self._alternar(self.contas_panel), (238, 242, 236), tam=13),
            Boton(pygame.Rect(1168, 22, 76, 38), lambda: "Partida",
                  lambda: self._alternar(self.partida_panel), (238, 242, 236), tam=13),
            Boton(pygame.Rect(PANEL_X, 688, PANEL_W, 56), lambda: "Avanzar semana",
                  self.avanzar, T.TOXO, grande=True),
        ]

    def avanzar(self):
        if self._bloqueado():
            self._abrir_pendiente()
            return
        r = self.servicio.avanzar_semana()
        for e in r.eventos:
            self._anotar(formatear_evento(e))
        self.saldos.append(self.granja.dinero)
        n = len(r.eventos)
        extra = f", {n} novidade{'s' if n != 1 else ''}" if n else ""
        self.toast = (f"Semana {r.semana}: {T.euros(r.balance, True)}{extra}", 4.0)
        if r.semana % partidas.CADA_SEMANAS == 0 and not self.granja.game_over:
            self._autoguardar()
        self._abrir_pendiente()

    def _abrir_pendiente(self) -> None:
        if self.granja.game_over:
            for p in self.paneles:
                p.cerrar()
            self.fin_panel.abrir()
        elif self.granja.campana.pregunta_pendiente:
            for p in self.paneles:
                p.cerrar()
            self.pregunta_panel.abrir()

    def abrir_gestion(self):
        for p in self.paneles:
            p.cerrar()
        self.gestion.abrir()

    # --------------------------------------------------------------- bucle
    def ejecutar(self, captura: str | None = None, frames: int = 150):
        n = 0
        while True:
            dt = self.reloj.tick(60) / 1000 if not captura else 1 / 30
            for ev in pygame.event.get():
                abierto = self._panel_visible()
                if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                    if abierto and ev.type == pygame.KEYDOWN:
                        if abierto not in (self.pregunta_panel, self.fin_panel):
                            abierto.cerrar()
                        continue
                    if not captura and self.granja.semana > 0:
                        self._autoguardar()
                    pygame.quit()
                    return
                if ev.type == pygame.MOUSEWHEEL and abierto:
                    abierto.rueda(ev.y)
                    continue
                if ev.type == pygame.KEYDOWN:
                    atajos = {pygame.K_g: self.gestion, pygame.K_r: self.rebano_panel,
                              pygame.K_t: self.tareas_panel, pygame.K_F9: self.partida_panel,
                              pygame.K_o: self.campana_panel}
                    if ev.key in atajos and abierto not in (self.pregunta_panel, self.fin_panel):
                        self._alternar(atajos[ev.key])
                        continue
                    if ev.key == pygame.K_F5:
                        self.guardar_rapido("1")
                        continue
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE and not abierto:
                    self.avanzar()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_TAB:
                    i = self.granja.rebano.index(self.sel)
                    self.sel = self.granja.rebano[(i + 1) % len(self.granja.rebano)]
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    self._click(self._a_lienzo(ev.pos))
            self._actualizar(dt)
            self._dibujar()
            self._presentar()
            n += 1
            if captura and n >= frames:
                pygame.image.save(self.pantalla, captura)
                pygame.quit()
                return

    def _click(self, pos):
        abierto = self._panel_visible()
        if abierto in (self.pregunta_panel, self.fin_panel):
            mensaje = abierto.procesar_click(pos)
            if mensaje:
                self.toast = (mensaje, 2.5)
            return
        chip = self._chip_campana()
        if not abierto and chip and chip.collidepoint(pos):
            self._alternar(self.campana_panel)
            return
        if abierto and pos[1] < 72:
            # la barra superior sigue activa: permite saltar de un panel a otro
            for b in self.botones:
                if b.rect.y == 22 and b.rect.collidepoint(pos):
                    b.pulsado = 0.12
                    b.accion()
                    return
        if abierto is self.gestion:
            mensaje = self.gestion.procesar_click(pos, self.granja)
            if mensaje:
                self._anotar(mensaje)
                self.toast = (mensaje, 3.0)
            return
        if abierto:
            mensaje = abierto.procesar_click(pos)
            if mensaje:
                self.toast = (mensaje, 3.0)
            return
        for b in self.botones:
            if b.rect.collidepoint(pos) and b.activo():
                b.pulsado = 0.12
                b.accion()
                return
        if VISTA.collidepoint(pos):
            parcela = self.escena.parcela_en(pos[0] - VISTA.x, pos[1] - VISTA.y)
            if parcela is not None:
                self.parcela_sel = parcela
                return
            a = self.escena.agente_en(pos[0] - VISTA.x, pos[1] - VISTA.y)
            if a:
                self.sel = a.vaca

    def _actualizar(self, dt):
        self.escena.actualizar(dt)
        self.saldo_visible += (self.granja.dinero - self.saldo_visible) * min(1, dt * 4)
        for b in self.botones:
            b.pulsado = max(0, b.pulsado - dt)
        if self.toast:
            txt, vida = self.toast
            self.toast = (txt, vida - dt) if vida - dt > 0 else None

    # -------------------------------------------------------------- dibujo
    def _dibujar(self):
        s = self.pantalla
        s.fill(FONDO_APP)
        self._barra_superior(s)
        marco = VISTA.inflate(8, 8)
        pygame.draw.rect(s, (40, 70, 34), marco.move(0, 5), border_radius=22)
        pygame.draw.rect(s, T.TINTA, marco, border_radius=22)
        self.escena.dibujar(s, VISTA.topleft, self.sel, self.parcela_sel)
        self._esquinas_redondas(s)
        self._dibujar_chip_campana(s)
        self._toast(s)
        self._ficha(s)
        self._indicadores(s)
        self._diario(s)
        raton = self._a_lienzo(pygame.mouse.get_pos())
        for b in self.botones:
            b.dibujar(s, raton)
        abierto = self._panel_visible()
        if abierto:
            abierto.dibujar(s, self.granja, raton)
            self._toast(s)

    def _dibujar_chip_campana(self, s):
        r = self._chip_campana()
        cap = campana_motor.capitulo_actual(self.granja)
        if r is None:
            return
        raton = self._a_lienzo(pygame.mouse.get_pos())
        pygame.draw.rect(s, (255, 246, 214), r, border_radius=17)
        pygame.draw.rect(s, T.TOXO_OSCURO if r.collidepoint(raton) else T.TINTA, r, 2, border_radius=17)
        if cap is None:
            total = sum(self.granja.campana.estrellas)
            T.texto(s, f"Campaña terminada · {total}/12 estrellas", r.center, 14, T.TINTA, True, ancla="center")
            return
        hechos = sum(o.cumple(self.granja) for o in cap.objetivos)
        n = self.granja.campana.capitulo + 1
        T.texto(s, f"Cap. {n} · {cap.titulo}", (r.x + 16, r.centery), 13, T.TINTA, True, ancla="midleft",
                ancho_max=170)
        T.texto(s, f"{hechos}/4 · {cap.semana_fin - self.granja.semana} sem", (r.right - 14, r.centery), 13,
                T.VERDE_OK if hechos >= 3 else T.TOXO_OSCURO, True, ancla="midright")

    def _esquinas_redondas(self, s):
        m = pygame.Surface(VISTA.size, pygame.SRCALPHA)
        m.fill((0, 0, 0, 0))
        r = 18
        for cx, cy in ((0, 0), (VISTA.w, 0), (0, VISTA.h), (VISTA.w, VISTA.h)):
            pygame.draw.rect(m, (*T.TINTA, 255), (cx - r if cx else 0, cy - r if cy else 0, r, r))
            pygame.draw.circle(m, (0, 0, 0, 0), (r if cx == 0 else VISTA.w - r, r if cy == 0 else VISTA.h - r), r)
        s.blit(m, VISTA.topleft)

    def _barra_superior(self, s):
        g = self.granja
        barra = pygame.Rect(16, 12, ANCHO - 32, 60)
        tarjeta(s, barra, radio=20)
        T.texto(s, "Gandeiro", (36, 16), 34, T.TINTA, True)
        T.texto(s, "O Relevo", (200, 32), 16, T.TOXO_OSCURO, True)
        x = 288
        for titulo, valor, ancho in (("Semana", f"{g.semana}  ·  {T.fecha_gl(g.fecha)}", 190),
                                     ("Leite", f"{g.precio_leche:.3f} €/l".replace(".", ","), 120)):
            T.texto(s, titulo, (x, 18), 12, T.TINTA_SUAVE, True)
            T.texto(s, valor, (x, 34), 20, T.TINTA, True)
            x += ancho
        T.texto(s, "Saldo", (600, 18), 12, T.TINTA_SUAVE, True)
        color = T.TINTA if self.saldo_visible >= 0 else T.ROJO
        T.texto(s, T.euros(self.saldo_visible), (600, 32), 24, color, True)
        # la evolución del saldo está ahora en el panel «Contas»

    def _toast(self, s):
        if not self.toast:
            return
        txt, vida = self.toast
        entrada = min(1, (4.0 - vida) * 5)
        salida = min(1, vida * 3)
        y = VISTA.y + 14 - (1 - min(entrada, salida)) * 60
        if self._panel_visible():   # con un panel abierto, abajo para no tapar títulos ni pestañas
            y = ALTO - 22 + (1 - min(entrada, salida)) * 60 - 40
        img = T.fuente(18, True).render(txt, True, T.BLANCO)
        r = img.get_rect(midtop=(VISTA.centerx, int(y))).inflate(36, 18)
        pygame.draw.rect(s, T.TINTA, r, border_radius=16)
        pygame.draw.rect(s, T.TOXO, r, 3, border_radius=16)
        s.blit(img, img.get_rect(center=r.center))

    def _ficha(self, s):
        v, g = self.sel, self.granja
        p = g.params
        r = pygame.Rect(PANEL_X, 84, PANEL_W, 236)
        tarjeta(s, r)
        retrato = pygame.Rect(r.x + 16, r.y + 16, 112, 96)
        pygame.draw.rect(s, (214, 240, 196), retrato, border_radius=16)
        dibujar_vaca(s, retrato.centerx - 2, retrato.bottom - 10, v.raza, True,
                     self.escena.t * 0.3, True, 1.45)
        x = retrato.right + 14
        nom = T.texto(s, v.nombre, (x, r.y + 16), 26, T.TINTA, True)
        color = {"en ordeño": T.VERDE_OK, "seca": T.AZUL, "novilla": (120, 92, 190)}.get(v.etiqueta, T.ROJO)
        img = T.fuente(12, True).render(v.etiqueta, True, T.BLANCO)
        pill = img.get_rect(midleft=(nom.right + 18, nom.centery + 2)).inflate(16, 6)
        pygame.draw.rect(s, color, pill, border_radius=10)
        s.blit(img, img.get_rect(center=pill.center))
        T.texto(s, v.raza, (x, r.y + 50), 14, T.TINTA_SUAVE, True)
        T.texto(s, f"Crotal {v.crotal}", (x, r.y + 70), 14, T.TINTA_SUAVE)
        litros = v.leche_diaria(p["produccion_305d_kg"], g.racion_alta)
        T.texto(s, f"{litros:.1f} l/día" if v.en_lactacion else "Sin ordeñar", (x, r.y + 90), 18, T.TINTA, True)
        # datos
        filas = (("Edad", f"{v.edad_dias / 365:.1f} años"), ("Partos", str(v.partos)),
                 ("Condición corporal", None),
                 ("Días en leche", str(v.dias_en_leche) if v.en_lactacion else "—"),
                 ("Reproducción", v.estado.value),
                 ("Células (control)", "—" if v.rcs_conocida is None else f"{v.rcs_conocida} mil"))
        for i, (k, val) in enumerate(filas):
            cx = r.x + 16 + (i % 3) * 124
            cy = r.y + 124 + (i // 3) * 34
            T.texto(s, k, (cx, cy), 12, T.TINTA_SUAVE, True)
            if val is None:
                medidor_cc(s, v.cc, pygame.Rect(cx + 2, cy + 21, 92, 6))
            else:
                color = T.ROJO if k.startswith("Células") and (v.rcs_conocida or 0) >= 400 else T.TINTA
                T.texto(s, val, (cx, cy + 14), 16, color, True)
        # barra de progreso reproductivo
        barra = pygame.Rect(r.x + 16, r.y + 198, r.w - 32, 22)
        pygame.draw.rect(s, (232, 236, 241), barra, border_radius=11)
        if v.celo_detectado():
            pulso = 0.5 + 0.5 * abs(((self.escena.t * 1.5) % 2) - 1)
            col = tuple(int(c * (0.8 + 0.2 * pulso)) for c in (214, 92, 132))
            pygame.draw.rect(s, col, barra, border_radius=11)
            T.texto(s, "En celo: insemínala esta semana", barra.center, 13, T.BLANCO, True, ancla="center")
            return
        if v.estado is EstadoReproductivo.GESTANTE:
            frac, lbl, col = v.dias_gestacion / p["gestacion_dias"], f"Gestación {v.dias_gestacion}/{p['gestacion_dias']} días", T.ROSA
        elif v.estado is EstadoReproductivo.INSEMINADA:
            frac, lbl, col = v.dias_desde_ia / p["ciclo_estral_dias"], f"Diagnóstico en {max(0, p['ciclo_estral_dias'] - v.dias_desde_ia)} días", T.TOXO
        elif v.en_lactacion:
            pev = p["periodo_espera_voluntario_dias"]
            frac = min(1, v.dias_en_leche / pev)
            lbl = "Esperando celo" if frac >= 1 else f"Espera voluntaria {v.dias_en_leche}/{pev} días"
            col = T.VERDE_OK
        else:
            frac, lbl, col = min(1, v.edad_dias / 450), "Recría hasta los 15 meses", (120, 92, 190)
        if frac > 0:
            pygame.draw.rect(s, col, (barra.x, barra.y, max(22, int(barra.w * min(1, frac))), barra.h), border_radius=11)
        T.texto(s, lbl, barra.center, 13, T.TINTA, True, ancla="center")

    def _indicadores(self, s):
        ind = self.granja.indicadores()
        r = pygame.Rect(PANEL_X, 436, PANEL_W, 108)
        tarjeta(s, r)
        datos = ((f"{ind['litros_dia']:.0f}", "litros/día", T.AZUL),
                 (f"{ind['en_ordeno']}/{ind['vacas']}", "en ordeño", T.VERDE_OK),
                 (str(ind["gestantes"]), "gestantes", (214, 92, 132)),
                 (str(ind["enfermas"]), "enfermas", T.ROJO if ind["enfermas"] else T.TINTA_SUAVE))
        w = (r.w - 32) // 4
        for i, (num, lbl, col) in enumerate(datos):
            cx = r.x + 16 + i * w + w // 2
            pygame.draw.circle(s, col, (cx, r.y + 22), 5)
            T.texto(s, num, (cx, r.y + 58), 28, T.TINTA, True, ancla="center")
            T.texto(s, lbl, (cx, r.y + 86), 13, T.TINTA_SUAVE, True, ancla="center")

    def _diario(self, s):
        r = pygame.Rect(PANEL_X, 556, PANEL_W, 120)
        tarjeta(s, r)
        T.texto(s, "Diario da granxa", (r.x + 16, r.y + 12), 15, T.TINTA, True)
        for i, linea in enumerate(reversed(self.diario[-4:])):
            col = T.TINTA if i == 0 else T.TINTA_SUAVE
            y = r.y + 38 + i * 19
            pygame.draw.circle(s, T.TOXO if i == 0 else (205, 212, 220), (r.x + 20, y + 8), 4)
            T.texto(s, linea, (r.x + 32, y), 13, col, i == 0, ancho_max=r.w - 48)
