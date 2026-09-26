"""Paleta y tipografía: campo gallego (prado, granito, lousa, toxo)."""

import pygame

TINTA = (30, 43, 58)
TINTA_SUAVE = (90, 107, 124)
BLANCO = (255, 255, 255)
PANEL = (255, 255, 255)
SOMBRA = (30, 43, 58, 46)

CIELO_ALTO = (126, 200, 242)
CIELO_BAJO = (205, 235, 250)
MONTE_LEJOS = (140, 198, 106)
MONTE_CERCA = (116, 182, 84)
PRADO = (134, 201, 90)
PRADO_OSCURO = (104, 170, 70)
GRANITO = (185, 179, 167)
GRANITO_OSCURO = (150, 143, 131)
LOUSA = (74, 85, 104)
TEJA = (192, 83, 58)
MADERA = (139, 90, 43)
MADERA_CLARA = (176, 118, 64)
CAMINO = (217, 185, 122)
RIO = (77, 168, 218)
RIO_BORDE = (59, 143, 192)

TOXO = (245, 197, 24)        # acento: flor de toxo
TOXO_OSCURO = (196, 150, 8)
ROJO = (226, 72, 72)
ROSA = (245, 155, 176)
VERDE_OK = (63, 163, 77)
AZUL = (59, 130, 246)

FRISONA = ((248, 248, 246), (30, 34, 40))
RUBIA = ((201, 139, 60), (170, 108, 38))

_cache: dict[tuple[int, bool], pygame.font.Font] = {}


def fuente(tam: int, negrita: bool = False) -> pygame.font.Font:
    clave = (tam, negrita)
    if clave not in _cache:
        f = pygame.font.SysFont("segoeui,ubuntu,dejavusans,freesans,arial", tam, bold=negrita)
        _cache[clave] = f
    return _cache[clave]


def texto(surf, cadena, pos, tam=15, color=TINTA, negrita=False, ancla="topleft", ancho_max=None):
    f = fuente(tam, negrita)
    if ancho_max:
        while cadena and f.size(cadena)[0] > ancho_max:
            cadena = cadena[:-2] + "…"
    img = f.render(cadena, True, color)
    r = img.get_rect(**{ancla: pos})
    surf.blit(img, r)
    return r


def euros(x: float, signo: bool = False) -> str:
    s = f"{abs(x):,.0f}".replace(",", ".")
    pre = ("+" if x >= 0 else "−") if signo else ("−" if x < 0 else "")
    return f"{pre}{s} €"


MESES = ["xan", "feb", "mar", "abr", "mai", "xuñ", "xul", "ago", "set", "out", "nov", "dec"]


def fecha_gl(d) -> str:
    return f"{d.day} {MESES[d.month - 1]} {d.year}"
