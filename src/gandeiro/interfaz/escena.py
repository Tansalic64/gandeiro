"""Vista animada de la explotación: fondo, edificios, río, tractor y vacas."""

from __future__ import annotations

import math
import random

import pygame

from gandeiro.interfaz import tema as T
from gandeiro.motor.animal import EstadoReproductivo, Salud, Vaca

ANCHO, ALTO = 820, 660

# Zonas de la finca (coordenadas locales de la vista)
ZONAS = {
    "prado": pygame.Rect(24, 372, 510, 196),
    "secas": pygame.Rect(566, 372, 226, 100),
    "recria": pygame.Rect(196, 594, 300, 56),
    "lazareto": pygame.Rect(650, 300, 150, 52),
}
ROTULOS = {
    "prado": "Prado de ordeño",
    "secas": "Secas",
    "recria": "Recría",
    "lazareto": "Lazareto",
}


def zona_de(v: Vaca) -> str:
    if v.salud is not Salud.SANA:
        return "lazareto"
    if v.partos == 0:
        return "recria"
    return "prado" if v.en_lactacion else "secas"


# --------------------------------------------------------------------- dibujo
def _contorno_elipse(s, color, rect, grosor=2):
    pygame.draw.ellipse(s, color, rect)
    pygame.draw.ellipse(s, T.TINTA, rect, grosor)


def dibujar_vaca(s, x, y, raza, mira_dcha=True, fase=0.0, pastando=False, escala=1.0):
    """Vaca cartoon centrada en (x, y) = punto de apoyo de las patas."""
    capa, manchas = T.RUBIA if raza == "Rubia Galega" else T.FRISONA
    w, h = int(64 * escala), int(52 * escala)
    tmp = pygame.Surface((w, h), pygame.SRCALPHA)
    k = escala
    paso = math.sin(fase * 8) * 3 * k if not pastando else 0
    # patas
    for px, off in ((14, paso), (22, -paso), (34, -paso), (42, paso)):
        pygame.draw.rect(tmp, T.TINTA, (int(px * k), int(32 * k), int(5 * k), int(14 * k + off * 0.3)),
                         border_radius=2)
    # rabo
    pygame.draw.line(tmp, T.TINTA, (int(9 * k), int(24 * k)), (int(4 * k), int(36 * k + math.sin(fase * 3) * 3)), 2)
    # cuerpo
    cuerpo = pygame.Rect(int(6 * k), int(14 * k), int(44 * k), int(26 * k))
    _contorno_elipse(tmp, capa, cuerpo)
    if raza != "Rubia Galega":
        pygame.draw.ellipse(tmp, manchas, (int(14 * k), int(17 * k), int(13 * k), int(10 * k)))
        pygame.draw.ellipse(tmp, manchas, (int(30 * k), int(25 * k), int(10 * k), int(8 * k)))
    # ubre
    pygame.draw.ellipse(tmp, T.ROSA, (int(26 * k), int(35 * k), int(10 * k), int(6 * k)))
    # cabeza (baja al pastar)
    cy = (30 if pastando else 16) + (math.sin(fase * 5) * 1.5 if pastando else 0)
    cab = pygame.Rect(int(44 * k), int(cy * k), int(16 * k), int(14 * k))
    _contorno_elipse(tmp, capa, cab)
    pygame.draw.ellipse(tmp, T.ROSA, (int(51 * k), int((cy + 7) * k), int(10 * k), int(7 * k)))
    pygame.draw.ellipse(tmp, T.TINTA, (int(51 * k), int((cy + 7) * k), int(10 * k), int(7 * k)), 1)
    pygame.draw.circle(tmp, T.TINTA, (int(50 * k), int((cy + 4) * k)), max(1, int(1.6 * k)))
    cuerno = (240, 230, 200)
    pygame.draw.line(tmp, cuerno, (int(47 * k), int(cy * k)), (int(44 * k), int((cy - 4) * k)), max(2, int(2 * k)))
    pygame.draw.line(tmp, cuerno, (int(55 * k), int(cy * k)), (int(58 * k), int((cy - 4) * k)), max(2, int(2 * k)))
    if not mira_dcha:
        tmp = pygame.transform.flip(tmp, True, False)
    s.blit(tmp, (x - w // 2, y - h + int(6 * k)))


def _burbuja(s, x, y, tipo, t):
    y += math.sin(t * 3) * 2
    pygame.draw.circle(s, T.BLANCO, (x, int(y)), 11)
    pygame.draw.circle(s, T.TINTA, (x, int(y)), 11, 2)
    if tipo == "mastitis":
        pygame.draw.rect(s, T.ROJO, (x - 2, y - 6, 4, 12))
        pygame.draw.rect(s, T.ROJO, (x - 6, y - 2, 12, 4))
    elif tipo == "celo":
        pygame.draw.circle(s, T.ROSA, (x - 3, int(y) - 2), 4)
        pygame.draw.circle(s, T.ROSA, (x + 3, int(y) - 2), 4)
        pygame.draw.polygon(s, T.ROSA, [(x - 7, y - 1), (x + 7, y - 1), (x, y + 6)])
    elif tipo == "parto":
        texto_img = T.fuente(15, True).render("!", True, T.TOXO_OSCURO)
        s.blit(texto_img, texto_img.get_rect(center=(x, int(y))))


def _valla(s, rect):
    for yy in (rect.top, rect.bottom):
        pygame.draw.line(s, T.MADERA, (rect.left, yy - 6), (rect.right, yy - 6), 3)
        pygame.draw.line(s, T.MADERA, (rect.left, yy - 12), (rect.right, yy - 12), 3)
    for xx in range(rect.left, rect.right + 1, 26):
        for yy in (rect.top, rect.bottom):
            pygame.draw.rect(s, T.MADERA, (xx - 2, yy - 18, 5, 18), border_radius=1)
    for yy in range(rect.top, rect.bottom, 24):
        for xx in (rect.left, rect.right):
            pygame.draw.rect(s, T.MADERA, (xx - 2, yy - 4, 5, 14), border_radius=1)


def _arbol(s, x, y, r=22):
    pygame.draw.rect(s, T.MADERA, (x - 4, y - 6, 8, 22), border_radius=2)
    for dx, dy, rr, c in ((-10, -12, r * 0.7, (63, 143, 58)), (10, -14, r * 0.75, (63, 143, 58)),
                          (0, -24, r * 0.8, (79, 163, 74))):
        pygame.draw.circle(s, c, (x + dx, y + dy), int(rr))
        pygame.draw.circle(s, T.TINTA, (x + dx, y + dy), int(rr), 2)


def _nave(s, x, y, rng):
    muro = pygame.Rect(x, y, 240, 110)
    pygame.draw.rect(s, T.GRANITO, muro)
    for _ in range(40):  # sillares
        bx, by = rng.randint(x + 4, x + 220), rng.randint(y + 4, y + 96)
        pygame.draw.rect(s, T.GRANITO_OSCURO, (bx, by, rng.randint(10, 20), 7), 1, border_radius=2)
    pygame.draw.rect(s, T.TINTA, muro, 3)
    pygame.draw.polygon(s, T.LOUSA, [(x - 14, y + 4), (x + 30, y - 46), (x + 210, y - 46), (x + 254, y + 4)])
    pygame.draw.polygon(s, T.TINTA, [(x - 14, y + 4), (x + 30, y - 46), (x + 210, y - 46), (x + 254, y + 4)], 3)
    for i in range(1, 5):
        yy = y - 46 + i * 10
        pygame.draw.line(s, (60, 70, 88), (x + 30 - i * 8, yy), (x + 210 + i * 8, yy), 1)
    pygame.draw.rect(s, (120, 120, 120), (x + 190, y - 66, 16, 26))
    pygame.draw.rect(s, T.TINTA, (x + 190, y - 66, 16, 26), 2)
    puerta = pygame.Rect(x + 86, y + 36, 68, 74)
    pygame.draw.rect(s, T.MADERA, puerta)
    pygame.draw.line(s, T.MADERA_CLARA, puerta.topleft, puerta.bottomright, 4)
    pygame.draw.line(s, T.MADERA_CLARA, puerta.topright, puerta.bottomleft, 4)
    pygame.draw.rect(s, T.TINTA, puerta, 3)
    for wx in (x + 22, x + 184):
        pygame.draw.rect(s, (180, 220, 240), (wx, y + 30, 34, 24))
        pygame.draw.rect(s, T.TINTA, (wx, y + 30, 34, 24), 2)


def _sala_ordeno(s, x, y):
    muro = pygame.Rect(x, y, 120, 84)
    pygame.draw.rect(s, (242, 244, 247), muro)
    pygame.draw.rect(s, T.TINTA, muro, 3)
    pygame.draw.polygon(s, T.LOUSA, [(x - 8, y + 4), (x + 60, y - 28), (x + 128, y + 4)])
    pygame.draw.polygon(s, T.TINTA, [(x - 8, y + 4), (x + 60, y - 28), (x + 128, y + 4)], 3)
    pygame.draw.rect(s, T.AZUL, (x + 44, y + 40, 32, 44))
    pygame.draw.rect(s, T.TINTA, (x + 44, y + 40, 32, 44), 2)
    # tanque de frío
    pygame.draw.rect(s, (201, 211, 221), (x + 128, y + 30, 40, 54), border_radius=10)
    pygame.draw.rect(s, T.TINTA, (x + 128, y + 30, 40, 54), 2, border_radius=10)
    pygame.draw.line(s, (240, 244, 248), (x + 136, y + 38), (x + 136, y + 76), 3)


def _horreo(s, x, y):
    """Hórreo gallego: pés, tornarratos, caixa de madeira e tellado."""
    for px in (x + 8, x + 55, x + 102):
        pygame.draw.rect(s, T.GRANITO, (px, y + 64, 12, 30))
        pygame.draw.rect(s, T.TINTA, (px, y + 64, 12, 30), 2)
    pygame.draw.rect(s, T.GRANITO, (x - 6, y + 56, 134, 10), border_radius=3)
    pygame.draw.rect(s, T.TINTA, (x - 6, y + 56, 134, 10), 2, border_radius=3)
    caja = pygame.Rect(x, y + 6, 122, 50)
    pygame.draw.rect(s, T.MADERA_CLARA, caja)
    for sx in range(x + 8, x + 120, 9):
        pygame.draw.line(s, T.MADERA, (sx, y + 8), (sx, y + 54), 3)
    pygame.draw.rect(s, T.GRANITO, (x, y + 6, 10, 50))
    pygame.draw.rect(s, T.GRANITO, (x + 112, y + 6, 10, 50))
    pygame.draw.rect(s, T.TINTA, caja, 3)
    pygame.draw.polygon(s, T.TEJA, [(x - 10, y + 8), (x + 8, y - 16), (x + 114, y - 16), (x + 132, y + 8)])
    pygame.draw.polygon(s, T.TINTA, [(x - 10, y + 8), (x + 8, y - 16), (x + 114, y - 16), (x + 132, y + 8)], 3)
    pygame.draw.line(s, T.GRANITO, (x + 6, y - 16), (x + 6, y - 34), 4)       # cruz
    pygame.draw.line(s, T.GRANITO, (x - 1, y - 28), (x + 13, y - 28), 4)
    pygame.draw.polygon(s, T.GRANITO, [(x + 110, y - 16), (x + 116, y - 34), (x + 122, y - 16)])  # pináculo


def _lazareto(s, x, y):
    pygame.draw.rect(s, (156, 107, 62), (x, y, 96, 62))
    for sx in range(x + 8, x + 96, 12):
        pygame.draw.line(s, (130, 86, 46), (sx, y + 2), (sx, y + 60), 2)
    pygame.draw.rect(s, T.TINTA, (x, y, 96, 62), 3)
    pygame.draw.polygon(s, T.TEJA, [(x - 8, y + 2), (x + 48, y - 24), (x + 104, y + 2)])
    pygame.draw.polygon(s, T.TINTA, [(x - 8, y + 2), (x + 48, y - 24), (x + 104, y + 2)], 3)
    pygame.draw.circle(s, T.BLANCO, (x + 48, y + 28), 12)
    pygame.draw.rect(s, T.ROJO, (x + 45, y + 20, 6, 16))
    pygame.draw.rect(s, T.ROJO, (x + 40, y + 25, 16, 6))


def _curva_rio(t):
    return 548 + 280 * t, 664 - 196 * t + 26 * math.sin(math.pi * t)


def construir_fondo() -> pygame.Surface:
    rng = random.Random(7)
    s = pygame.Surface((ANCHO, ALTO))
    for yy in range(0, 200):
        f = yy / 200
        c = [int(T.CIELO_ALTO[i] * (1 - f) + T.CIELO_BAJO[i] * f) for i in range(3)]
        pygame.draw.line(s, c, (0, yy), (ANCHO, yy))
    lejos = [(0, ALTO)] + [(x, 150 - 34 * math.sin(x / 130) - 14 * math.sin(x / 47)) for x in range(0, ANCHO + 10, 10)] + [(ANCHO, ALTO)]
    pygame.draw.polygon(s, T.MONTE_LEJOS, lejos)
    cerca = [(0, ALTO)] + [(x, 190 - 22 * math.sin(x / 90 + 1.3) - 8 * math.sin(x / 31)) for x in range(0, ANCHO + 10, 10)] + [(ANCHO, ALTO)]
    pygame.draw.polygon(s, T.MONTE_CERCA, cerca)
    for _ in range(60):  # toxo en flor
        x = rng.randint(0, ANCHO)
        y = int(196 - 22 * math.sin(x / 90 + 1.3)) + rng.randint(-8, 14)
        pygame.draw.circle(s, T.TOXO, (x, y), rng.randint(2, 4))
    pygame.draw.rect(s, T.PRADO, (0, 230, ANCHO, ALTO - 230))
    for _ in range(420):
        x, y = rng.randint(0, ANCHO), rng.randint(236, ALTO)
        pygame.draw.line(s, T.PRADO_OSCURO, (x, y), (x + rng.randint(-2, 2), y - rng.randint(3, 6)), 2)
    for x, y in ((24, 212), (330, 196), (792, 206), (628, 188)):
        _arbol(s, x, y, 24)
    # camino
    pygame.draw.rect(s, T.CAMINO, (0, 332, ANCHO, 24))
    for x in range(0, ANCHO, 38):
        pygame.draw.line(s, (196, 163, 100), (x, 339), (x + 18, 339), 2)
        pygame.draw.line(s, (196, 163, 100), (x + 12, 349), (x + 30, 349), 2)
    # parcelas
    for clave, color in (("prado", (143, 209, 96)), ("secas", (154, 203, 99)),
                         ("recria", (149, 207, 94)), ("lazareto", (170, 196, 110))):
        pygame.draw.rect(s, color, ZONAS[clave].inflate(8, 8), border_radius=6)
    # río
    pts_i, pts_d = [], []
    for i in range(41):
        t = i / 40
        x, y = _curva_rio(t)
        pts_i.append((x - 20, y - 8))
        pts_d.append((x + 20, y + 8))
    pygame.draw.polygon(s, T.RIO_BORDE, pts_i + pts_d[::-1])
    pts_i2 = [(x + 4, y + 2) for x, y in pts_i]
    pts_d2 = [(x - 4, y - 2) for x, y in pts_d]
    pygame.draw.polygon(s, T.RIO, pts_i2 + pts_d2[::-1])
    # estercolero
    pygame.draw.ellipse(s, (120, 84, 52), (22, 596, 150, 52))
    pygame.draw.ellipse(s, (98, 66, 40), (40, 588, 110, 38))
    pygame.draw.ellipse(s, T.TINTA, (22, 596, 150, 52), 2)
    # edificios
    _nave(s, 36, 214, rng)
    _sala_ordeno(s, 296, 244)
    _horreo(s, 490, 234)
    _lazareto(s, 668, 226)
    for clave in ZONAS:
        _valla(s, ZONAS[clave].inflate(8, 8))
    return s


# ------------------------------------------------------------------ agentes
class AgenteVaca:
    def __init__(self, vaca: Vaca, rng: random.Random):
        self.vaca = vaca
        self.rng = rng
        self.zona = zona_de(vaca)
        r = ZONAS[self.zona]
        self.x, self.y = rng.uniform(r.left + 26, r.right - 26), rng.uniform(r.top + 34, r.bottom - 4)
        self.tx, self.ty = self.x, self.y
        self.pausa = rng.uniform(0, 3)
        self.fase = rng.uniform(0, 10)
        self.dcha = rng.random() < 0.5

    def _nuevo_destino(self):
        r = ZONAS[self.zona]
        self.tx = self.rng.uniform(r.left + 26, r.right - 26)
        self.ty = self.rng.uniform(r.top + 34, r.bottom - 2)

    def actualizar(self, dt):
        nueva = zona_de(self.vaca)
        if nueva != self.zona:
            self.zona = nueva
            self._nuevo_destino()
            self.pausa = 0
        dx, dy = self.tx - self.x, self.ty - self.y
        d = math.hypot(dx, dy)
        lejos = not ZONAS[self.zona].inflate(20, 40).collidepoint(self.x, self.y)
        vel = 120 if lejos else 20
        if self.pausa > 0:
            self.pausa -= dt
            self.fase += dt * 0.6
        elif d > 2:
            paso = min(d, vel * dt)
            self.x += dx / d * paso
            self.y += dy / d * paso
            self.dcha = dx > 0
            self.fase += dt
        else:
            self.pausa = self.rng.uniform(1.5, 5)
            self._nuevo_destino()

    @property
    def pastando(self):
        return self.pausa > 0

    def contiene(self, px, py):
        return abs(px - self.x) < 30 and -46 < py - self.y < 8


def burbuja_de(v: Vaca, pev: int, gest: int) -> str | None:
    if v.salud is Salud.MASTITIS:
        return "mastitis"
    if v.estado is EstadoReproductivo.GESTANTE and gest - v.dias_gestacion <= 14:
        return "parto"
    if v.celo_detectado():
        return "celo"
    return None


def _dibujar_plano_parcelas(s, granja, parcela_seleccionada: str | None = None):
    """Dibuja una lectura compacta del terreno comprado sobre la vista."""
    panel = pygame.Rect(548, 478, 252, 166)
    capa = pygame.Surface(panel.size, pygame.SRCALPHA)
    pygame.draw.rect(capa, (255, 255, 255, 232), capa.get_rect(), border_radius=12)
    pygame.draw.rect(capa, (*T.TINTA, 255), capa.get_rect(), 2, border_radius=12)
    s.blit(capa, panel.topleft)
    T.texto(s, "Plano da granxa", (panel.x + 12, panel.y + 9), 14, T.TINTA, True)
    T.texto(s, "parcelas e instalacións", (panel.x + 12, panel.y + 27), 10, T.TINTA_SUAVE)
    seleccionada = next((p for p in granja.parcelas if p.id == parcela_seleccionada), None)
    if seleccionada:
        estado = "comprada" if seleccionada.comprada else "disponible"
        T.texto(s, f"{seleccionada.nombre} ({estado})", (panel.right - 12, panel.y + 27), 10,
                T.TOXO_OSCURO, True, ancla="topright")

    for indice, parcela in enumerate(granja.parcelas):
        y = panel.y + 48 + indice * 27
        fila = pygame.Rect(panel.x + 10, y, panel.w - 20, 23)
        pygame.draw.rect(s, (226, 240, 220) if parcela.comprada else (238, 240, 238), fila, border_radius=5)
        if parcela.id == parcela_seleccionada:
            pygame.draw.rect(s, T.TOXO, fila, 2, border_radius=5)
        estado = "•" if parcela.comprada else "—"
        color = T.VERDE_OK if parcela.comprada else T.TINTA_SUAVE
        T.texto(s, estado, (panel.x + 18, y + 4), 13, color, True)
        T.texto(s, parcela.nombre, (panel.x + 36, y + 4), 11, T.TINTA, True)
        if parcela.comprada:
            # cultivo de la parcela: hierba disponible o avance del maíz
            barra = pygame.Rect(panel.right - 96, y + 7, 84, 9)
            pygame.draw.rect(s, (214, 222, 210), barra, border_radius=4)
            if parcela.uso == "prado":
                frac, col, txt = parcela.biomasa / 3500, (92, 170, 70), "prado"
            elif parcela.uso == "maiz":
                frac, col, txt = parcela.maiz_progreso, (226, 182, 40), "maíz"
            else:
                frac, col, txt = 0, (180, 150, 110), "rastrojo"
            if frac > 0:
                pygame.draw.rect(s, col, (barra.x, barra.y, max(6, int(barra.w * min(1, frac))), barra.h),
                                 border_radius=4)
            T.texto(s, txt, (barra.x - 6, y + 4), 10, T.TINTA_SUAVE, True, ancla="topright")
        else:
            T.texto(s, f"{parcela.precio / 1000:.0f} mil €", (panel.right - 12, y + 4), 10,
                    T.TINTA_SUAVE, ancla="topright")


# ------------------------------------------------------- estaciones y tiempo
TINTE_ESTACION = {"inverno": (120, 140, 170, 70), "primavera": None,
                  "verán": (255, 214, 110, 46), "outono": (205, 130, 50, 56)}
_capas: dict[str, pygame.Surface] = {}


def _capa_estacion(est: str) -> pygame.Surface | None:
    """Tinte del paisaje por estación (el cielo queda sin teñir)."""
    if TINTE_ESTACION[est] is None:
        return None
    if est not in _capas:
        capa = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        capa.fill(TINTE_ESTACION[est], pygame.Rect(0, 140, ANCHO, ALTO - 140))
        for y in range(110, 140):   # transición suave con el cielo
            a = TINTE_ESTACION[est][3] * (y - 110) / 30
            pygame.draw.line(capa, (*TINTE_ESTACION[est][:3], int(a)), (0, y), (ANCHO, y))
        _capas[est] = capa
    return _capas[est]


def _icono_tiempo(s, tiempo: str, x: int, y: int, t: float = 0.0, r: int = 10) -> None:
    if tiempo in ("sol", "calor"):
        col = (255, 196, 40) if tiempo == "sol" else (250, 120, 40)
        for i in range(8):
            ang = i * math.pi / 4 + t * 0.4
            pygame.draw.line(s, col, (x + math.cos(ang) * r * 1.2, y + math.sin(ang) * r * 1.2),
                             (x + math.cos(ang) * r * 1.6, y + math.sin(ang) * r * 1.6), 2)
        pygame.draw.circle(s, col, (x, y), r)
        return
    gris = (150, 160, 175) if tiempo == "chuvia" else (200, 208, 218)
    for dx, dy, rr in ((-r * 0.6, 0, r * 0.65), (r * 0.3, -r * 0.3, r * 0.8), (r * 0.9, r * 0.15, r * 0.55)):
        pygame.draw.circle(s, gris, (int(x + dx), int(y + dy)), int(rr))
    if tiempo == "chuvia":
        for i in range(3):
            xx = x - r * 0.6 + i * r * 0.6
            pygame.draw.line(s, (59, 130, 246), (xx, y + r * 0.7), (xx - 3, y + r * 1.4), 2)
    elif tiempo == "xeada":
        for i in range(3):
            xx, yy = int(x - r * 0.6 + i * r * 0.6), int(y + r * 1.1)
            pygame.draw.line(s, (120, 170, 220), (xx - 3, yy), (xx + 3, yy), 2)
            pygame.draw.line(s, (120, 170, 220), (xx, yy - 3), (xx, yy + 3), 2)


def _efectos_tiempo(s, tiempo: str, t: float, rng_semilla: int = 11) -> None:
    """Partículas animadas encima de la escena: lluvia, escarcha o reverberación del calor."""
    if tiempo == "chuvia":
        velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        velo.fill((60, 80, 110, 34))
        s.blit(velo, (0, 0))
        for i in range(140):
            x = (i * 53.7 + t * 60) % (ANCHO + 40) - 20
            y = (i * 97.3 + t * 520) % ALTO
            pygame.draw.line(s, (200, 220, 245), (x, y), (x - 4, y + 13), 1)
    elif tiempo == "xeada":
        rnd = random.Random(rng_semilla)
        for _ in range(260):
            x, y = rnd.randint(0, ANCHO), rnd.randint(240, ALTO)
            pygame.draw.circle(s, (244, 248, 255), (x, y), rnd.choice((1, 1, 2)))
    elif tiempo == "calor":
        velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        velo.fill((255, 170, 60, 26))
        s.blit(velo, (0, 0))


def _chip_clima(s, granja, t: float) -> None:
    from gandeiro.motor import clima
    est = clima.estacion(granja.fecha)
    txt = f"{clima.NOMBRE_ESTACION[est]} · {clima.NOMBRE_TIEMPO[granja.tiempo]}"
    img = T.fuente(14, True).render(txt, True, T.TINTA)
    r = pygame.Rect(14, 14, img.get_width() + 52, 34)
    pygame.draw.rect(s, (255, 255, 255), r, border_radius=17)
    pygame.draw.rect(s, T.TINTA, r, 2, border_radius=17)
    _icono_tiempo(s, granja.tiempo, r.x + 22, r.centery - (2 if granja.tiempo in ("chuvia", "xeada") else 0), t, 8)
    s.blit(img, img.get_rect(midleft=(r.x + 40, r.centery)))


def escala_animal(v: Vaca) -> float:
    """Las terneras crecen de verdad: 0,4 al nacer hasta 0,78 de adulta."""
    if v.partos:
        return 0.78
    return 0.4 + 0.3 * min(1.0, v.edad_dias / 600)


class Escena:
    """Todo lo que se mueve en la vista de la granja."""

    def __init__(self, granja):
        self.granja = granja
        self.fondo = construir_fondo()
        self.rng = random.Random(3)
        self.agentes = [AgenteVaca(v, self.rng) for v in granja.rebano]
        self.t = 0.0
        self.nubes = [[self.rng.uniform(0, ANCHO), self.rng.uniform(22, 110), self.rng.uniform(0.7, 1.3)] for _ in range(5)]
        self.humo: list[list[float]] = []

    def _sincronizar(self):
        """Añade agentes para las terneras que se quedan y quita los de vacas que ya no están."""
        presentes = {id(v) for v in self.granja.rebano}
        con_agente = {id(a.vaca) for a in self.agentes}
        if presentes == con_agente:
            return
        self.agentes = [a for a in self.agentes if id(a.vaca) in presentes]
        for v in self.granja.rebano:
            if id(v) not in con_agente:
                self.agentes.append(AgenteVaca(v, self.rng))

    def actualizar(self, dt):
        self.t += dt
        self._sincronizar()
        for a in self.agentes:
            a.actualizar(dt)
        for n in self.nubes:
            n[0] += 9 * n[2] * dt
            if n[0] > ANCHO + 90:
                n[0] = -90
        if self.rng.random() < dt * 3:
            self.humo.append([234, 142, 0.0])
        for h in self.humo:
            h[2] += dt
            h[1] -= 14 * dt
            h[0] += 6 * dt
        self.humo = [h for h in self.humo if h[2] < 3]

    def agente_en(self, px, py):
        for a in sorted(self.agentes, key=lambda a: -a.y):
            if a.contiene(px, py):
                return a
        return None

    def parcela_en(self, px, py) -> str | None:
        """Devuelve la parcela del plano pulsada, si la hay."""
        panel = pygame.Rect(548, 478, 252, 166)
        if not panel.collidepoint(px, py):
            return None
        indice = (py - panel.y - 48) // 27
        if 0 <= indice < len(self.granja.parcelas):
            fila_y = panel.y + 48 + indice * 27
            if pygame.Rect(panel.x + 10, fila_y, panel.w - 20, 23).collidepoint(px, py):
                return self.granja.parcelas[indice].id
        return None

    def dibujar(self, destino: pygame.Surface, pos, seleccionada: Vaca | None,
                parcela_seleccionada: str | None = None):
        from gandeiro.motor import clima
        s = self.fondo.copy()
        t = self.t
        capa = _capa_estacion(clima.estacion(self.granja.fecha))
        if capa is not None:
            s.blit(capa, (0, 0))
        tiempo = self.granja.tiempo
        if tiempo in ("sol", "calor"):
            _icono_tiempo(s, tiempo, ANCHO - 70, 60, t, 22)
        # nubes
        for x, y, k in self.nubes:
            color_nube = (196, 204, 214) if tiempo == "chuvia" else T.BLANCO
            for dx, dy, r in ((0, 0, 20), (22, -8, 24), (46, 0, 18), (22, 6, 20)):
                pygame.draw.circle(s, color_nube, (int(x + dx * k), int(y + dy * k)), int(r * k))
        # pájaros
        for i in range(3):
            bx = (t * 40 + i * 70) % (ANCHO + 200) - 100
            by = 70 + i * 14 + math.sin(t * 2 + i) * 6
            ala = 5 + math.sin(t * 10 + i) * 3
            pygame.draw.lines(s, T.TINTA, False, [(bx - 7, by - ala), (bx, by), (bx + 7, by - ala)], 2)
        # humo de la chimenea
        for x, y, edad in self.humo:
            c = int(200 + edad * 15)
            pygame.draw.circle(s, (min(c, 250),) * 3, (int(x), int(y)), int(5 + edad * 5))
        # brillos del río
        for i in range(10):
            u = ((t * 0.08) + i / 10) % 1
            x, y = _curva_rio(u)
            pygame.draw.line(s, (190, 230, 250), (x - 6, y - 1), (x + 6, y + 1), 2)
        _dibujar_plano_parcelas(s, self.granja, parcela_seleccionada)
        # tractor por el camino
        tx = (t * 46) % (ANCHO + 160) - 80
        self._tractor(s, tx, 352)
        # vacas ordenadas por profundidad
        p = self.granja.params
        for a in sorted(self.agentes, key=lambda a: a.y):
            sel = a.vaca is seleccionada
            if sel:
                pulso = 4 + math.sin(t * 5) * 3
                pygame.draw.ellipse(s, T.TOXO, (a.x - 30 - pulso, a.y - 6 - pulso / 3, 60 + 2 * pulso, 14 + pulso), 4)
            else:
                sombra = pygame.Surface((52, 12), pygame.SRCALPHA)
                pygame.draw.ellipse(sombra, (0, 0, 0, 40), sombra.get_rect())
                s.blit(sombra, (a.x - 26, a.y - 5))
            dibujar_vaca(s, int(a.x), int(a.y), a.vaca.raza, a.dcha, a.fase, a.pastando,
                         escala_animal(a.vaca))
            b = burbuja_de(a.vaca, p["periodo_espera_voluntario_dias"], p["gestacion_dias"])
            if b:
                _burbuja(s, int(a.x), a.y - 50, b, t + a.fase)
            if sel:
                T.texto(s, a.vaca.nombre, (int(a.x), int(a.y) - 66 if b else int(a.y) - 50), 13,
                        T.TINTA, True, ancla="midbottom")
        # rótulos de zona
        for clave, r in ZONAS.items():
            img = T.fuente(12, True).render(ROTULOS[clave], True, T.TINTA)
            fondo = img.get_rect(topleft=(r.left + 6, r.top - 4)).inflate(12, 4)
            pygame.draw.rect(s, (255, 255, 255), fondo, border_radius=9)
            s.blit(img, img.get_rect(center=fondo.center))
        _efectos_tiempo(s, tiempo, t, self.granja.semana)
        _chip_clima(s, self.granja, t)
        destino.blit(s, pos)

    def _tractor(self, s, x, y):
        x = int(x)
        pygame.draw.rect(s, T.VERDE_OK, (x - 26, y - 30, 40, 20), border_radius=4)
        pygame.draw.rect(s, T.TINTA, (x - 26, y - 30, 40, 20), 2, border_radius=4)
        pygame.draw.rect(s, (200, 235, 250), (x - 22, y - 44, 18, 16))
        pygame.draw.rect(s, T.TINTA, (x - 22, y - 44, 18, 16), 2)
        pygame.draw.rect(s, T.TINTA, (x + 6, y - 42, 4, 12))
        pygame.draw.circle(s, T.TINTA, (x - 16, y - 8), 12)
        pygame.draw.circle(s, (120, 120, 120), (x - 16, y - 8), 5)
        pygame.draw.circle(s, T.TINTA, (x + 12, y - 5), 8)
        pygame.draw.circle(s, (120, 120, 120), (x + 12, y - 5), 3)
