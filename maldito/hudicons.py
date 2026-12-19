"""ICONOS DEL HUD (vida, maná, aguante, furia, flechas) en pixel art.

Ley Suprema del pixel: cada icono se dibuja en su grilla de ARTE (9x9 como los corazones de Minecraft,
3x10 la flecha) y se amplía SOLO por core.PX (x2), el mismo factor que el mundo. Así un "píxel de arte"
del HUD mide exactamente lo mismo que uno de un orco o un árbol: nada se estira ni se suaviza.

Cada icono es una plantilla de texto:
    '.' transparente   'o' contorno oscuro (siempre visible)   otras letras = colores del relleno
El relleno se "vacía" a nivel de píxel de arte (nunca a medio píxel):
    - corazón: de izquierda a derecha (columnas), como en Minecraft
    - gota / rayo / llama / flecha: de abajo hacia arriba (como un líquido)
Los píxeles vacíos usan una versión oscura del mismo color (se lee "recipiente vacío").
La parte recién perdida ("fantasma") parpadea en blanco para que el golpe se vea.

Todo queda en caché por estado (tipo, nivel de llenado, fantasma, brillo): dibujar el HUD cuesta solo blits.
"""
import math
import random
import pygame
from .core import PX, shade

OUT = (18, 10, 20)

# ------------------------------------------------------------------ plantillas (grilla de arte)
HEART = (
    ".oo...oo.",
    "oHRo.oRRo",
    "oHRRoRRRo",
    "oRRRRRRRo",
    "oRRRRRRDo",
    ".oRRRRDo.",
    "..oRRDo..",
    "...oDo...",
    "....o....",
)
DROP = (
    "....o....",
    "...oBo...",
    "...oBo...",
    "..oHBBo..",
    ".oHBBBBo.",
    ".oHBBBBo.",
    ".oBBBBDo.",
    "..oBBDo..",
    "...ooo...",
)
BOLT = (
    ".....ooo.",
    "....oHYo.",
    "...oHYo..",
    "..oHYYooo",
    ".oYYYYYYo",
    ".oooYYYo.",
    "...oYYo..",
    "..oYOo...",
    "..ooo....",
)
FLAME = (
    "....o....",
    "...oRo...",
    "...oRRo..",
    "..oRRRRo.",
    ".oRROYRRo",
    ".oROYYORo",
    ".oRYYYYRo",
    "..oRYYRo.",
    "...oooo..",
)
ARROW = (
    "..o..",
    ".oSo.",
    "oSHSo",
    "oowoo",
    ".owo.",
    ".owo.",
    ".owo.",
    "ofwfo",
    "ofofo",
    "oo.oo",
)

# paletas: letra -> color lleno
PAL = {
    "heart": {"R": (222, 38, 50), "H": (255, 150, 150), "D": (150, 18, 34)},
    "drop": {"B": (60, 120, 255), "H": (170, 220, 255), "D": (30, 60, 170)},
    "bolt": {"Y": (255, 214, 60), "H": (255, 250, 190), "O": (240, 140, 30)},
    "flame": {"R": (220, 50, 30), "O": (255, 130, 30), "Y": (255, 225, 90)},
    "arrow": {"S": (190, 200, 220), "H": (250, 252, 255), "w": (176, 124, 70), "f": (230, 70, 60)},
}
SHAPE = {"heart": HEART, "drop": DROP, "bolt": BOLT, "flame": FLAME, "arrow": ARROW}
HORIZ = {"heart"}                # se vacia por columnas; el resto de abajo hacia arriba

_cache = {}


def _empty(c):
    """Color 'vacío': el mismo tono muy oscuro (recipiente vacío, no gris genérico)."""
    return (c[0] // 5 + 14, c[1] // 5 + 10, c[2] // 5 + 16)


def steps(kind):
    """Cuántos niveles de llenado distintos tiene un icono (= píxeles de arte del interior)."""
    g = SHAPE[kind]
    if kind in HORIZ:
        return len(g[0]) - 2
    return len(g) - 2


def icon(kind, fill, ghost=0, glow=False, alt=None):
    """Superficie del icono ya ampliada x PX.
    fill / ghost: cuántos 'pasos' (columnas o filas de arte) están llenos y cuántos más se ven en blanco.
    glow: contorno encendido (habilidad lista). alt: paleta alternativa (ej. corazones envenenados)."""
    key = (kind, fill, ghost, glow, alt)
    s = _cache.get(key)
    if s is not None:
        return s
    g = SHAPE[kind]
    pal = alt or PAL[kind]
    h, w = len(g), len(g[0])
    n = steps(kind)
    art = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(g):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch == "o":
                art.set_at((x, y), (255, 205, 90) if glow else OUT)
                continue
            # posicion del pixel en la escala de llenado (1..n)
            pos = x if kind in HORIZ else (h - 1 - y)
            col = pal[ch]
            if pos <= fill:
                c = col
            elif pos <= fill + ghost:
                c = (255, 244, 244)                       # parte recién perdida: destello blanco
            else:
                c = _empty(col)
            art.set_at((x, y), c)
    s = pygame.transform.scale(art, (w * PX, h * PX))      # factor ENTERO: nítido
    _cache[key] = s
    return s


def size(kind):
    g = SHAPE[kind]
    return len(g[0]) * PX, len(g) * PX


def fill_of(frac, i, kind):
    """Para una fila de iconos: cuántos pasos llena el icono i si el total es 'frac' (0..1) del recurso.
    frac ya viene multiplicado por la cantidad de iconos (ej. 10 corazones -> frac*10)."""
    n = steps(kind)
    f = max(0.0, min(1.0, frac - i))
    return int(round(f * n))


def xp_bar(s, x, y, w_art, frac, col=(120, 230, 70), hi=(200, 255, 150), bg=(24, 44, 18), segs=18):
    """Barra segmentada estilo Minecraft (XP; tambien el tamaño de Lucky), en la grilla de arte (alto 4 px de arte)."""
    w_art = max(4, w_art)
    pygame.draw.rect(s, OUT, (x, y, w_art * PX, 4 * PX))
    pygame.draw.rect(s, bg, (x + PX, y + PX, (w_art - 2) * PX, 2 * PX))
    fw = int((w_art - 2) * max(0.0, min(1.0, frac)))
    if fw > 0:
        pygame.draw.rect(s, col, (x + PX, y + PX, fw * PX, 2 * PX))
        pygame.draw.rect(s, hi, (x + PX, y + PX, fw * PX, PX))       # brillo superior
    seg = (w_art - 2) / float(segs)
    for k in range(1, segs):
        sx = x + PX + int(k * seg) * PX
        pygame.draw.rect(s, OUT, (sx, y + PX, PX, 2 * PX))


# =====================================================================  BARRA DEL JEFE (gotica, terrorifica)
"""Marco de hierro negro desgastado con pinchos, una calavera a la izquierda (ojos que laten en rojo), una garra
a la derecha, grietas y remaches. Adentro: sangre en 3 tonos con brillo arriba, gotas que cuelgan del borde,
'herida' anaranjada que baja despacio (daño reciente), colmillos que marcan las fases (66% / 33%) y latido
cuando le queda poca vida. Todo en grilla de arte (x PX) y cacheado: por frame solo rectangulos."""
BB_W, BB_H = 214, 26          # arte
BB_X0, BB_Y0, BB_IW, BB_IH = 22, 11, 176, 7     # interior de la barra (arte)
_bb = {}


def _boss_frame():
    if "frame" in _bb:
        return _bb["frame"]
    rnd = random.Random(666)
    a = pygame.Surface((BB_W, BB_H), pygame.SRCALPHA)
    IRON, IRON_L, IRON_D = (52, 44, 50), (86, 74, 80), (24, 18, 24)
    # cuerpo del marco
    for y in range(7, 21):
        for x in range(16, 204):
            c = IRON
            if y == 7 or x == 16:
                c = IRON_L
            elif y == 20 or x == 203:
                c = IRON_D
            elif rnd.random() < 0.08:
                c = shade(IRON, rnd.choice((-10, 8)))
            a.set_at((x, y), c)
    # pinchos arriba y abajo (desparejos: desgastados)
    for x in range(22, 200, 9):
        hgt = rnd.choice((3, 4, 4, 5))
        for k in range(hgt):
            for dx in range(-(hgt - 1 - k) // 2, (hgt - 1 - k) // 2 + 1):
                a.set_at((x + dx, 6 - k), IRON_L if dx < 0 else IRON)
        if rnd.random() < 0.5:
            a.set_at((x, 21), IRON); a.set_at((x, 22), IRON_D)
    # remaches
    for x in range(26, 200, 18):
        a.set_at((x, 9), (140, 124, 120)); a.set_at((x, 18), (140, 124, 120))
    # calavera (izquierda) 18x20
    SK = ("....oooooooo......",
          "..ooBBBBBBBBoo....",
          ".oBBBBBBBBBBBBo...",
          "oBBBBBBBBBBBBBBo..",
          "oBBEEEBBBBEEEBBo..",
          "oBBEEEBBBBEEEBBo..",
          "oBBEEEBBBBEEEBBo..",
          "oBBBBBBBNNBBBBBo..",
          ".oBBBBBBNNBBBBo...",
          "..oBBBBBBBBBBo....",
          "..oBToToToToBo....",
          "...oToToToToo.....",
          "....oooooooo......")
    for y, r in enumerate(SK):
        for x, ch in enumerate(r):
            if ch == ".":
                continue
            c = {"o": (14, 8, 12), "B": (214, 200, 176), "E": (10, 4, 6), "N": (40, 26, 26), "T": (236, 226, 204)}[ch]
            if ch == "B" and x < 6 and y < 6:
                c = (240, 230, 210)
            a.set_at((x, y + 6), c)
    # garra (derecha)
    for i in range(7):
        for k in range(3):
            a.set_at((204 + i, 8 + k + i // 2), (70, 60, 64) if k else (110, 96, 100))
            a.set_at((204 + i, 14 + k + i // 3), (70, 60, 64) if k else (110, 96, 100))
    # grietas
    for _ in range(9):
        x, y = rnd.randrange(30, 195), rnd.choice((8, 19))
        for k in range(rnd.randint(2, 4)):
            a.set_at((x + k, y + (k % 2) * (1 if y == 8 else -1)), IRON_D)
    # hueco del interior (fondo de la barra)
    for y in range(BB_Y0 - 1, BB_Y0 + BB_IH + 1):
        for x in range(BB_X0 - 1, BB_X0 + BB_IW + 1):
            a.set_at((x, y), (8, 2, 4))
    from .core import outline_art
    outline_art(a, (6, 2, 4))
    spr = pygame.transform.scale(a, (BB_W * PX, BB_H * PX))
    _bb["frame"] = spr
    return spr


def boss_bar(s, e, label, t):
    """Dibuja la barra del jefe e (usa e.hp / e.maxhp). Guarda en e el valor 'herida' que baja despacio."""
    frac = max(0.0, min(1.0, e.hp / max(1.0, e.maxhp)))
    ghost = getattr(e, "_bb_ghost", frac)
    ghost = frac if ghost < frac else max(frac, ghost - 0.6 / 60.0)
    e._bb_ghost = ghost
    hit = ghost - frac > 0.01
    shake = (PX if int(t * 40) % 2 else -PX) if (ghost - frac) > 0.04 else 0
    x0 = 560 - BB_W * PX // 2 + shake            # centrada en el hueco entre el HUD (izq.) y los botones (der.)
    y0 = 6
    s.blit(_boss_frame(), (x0, y0))
    ix, iy = x0 + BB_X0 * PX, y0 + BB_Y0 * PX
    iw = BB_IW
    fw = int(iw * frac)
    gw = int(iw * ghost)
    if gw > fw:                                                   # herida reciente (naranja que se apaga)
        pygame.draw.rect(s, (255, 150, 60) if int(t * 12) % 2 else (230, 110, 50), (ix + fw * PX, iy, (gw - fw) * PX, BB_IH * PX))
    low = frac < 0.25
    beat = low and (t * 2.2) % 1.0 < 0.18
    top, mid, bot = ((255, 70, 60), (200, 22, 30), (120, 8, 16)) if not beat else ((255, 140, 120), (240, 50, 50), (160, 20, 26))
    if fw > 0:
        pygame.draw.rect(s, mid, (ix, iy, fw * PX, BB_IH * PX))
        pygame.draw.rect(s, top, (ix, iy, fw * PX, PX))
        pygame.draw.rect(s, (255, 170, 150), (ix, iy, fw * PX, PX // 2 or 1))
        pygame.draw.rect(s, bot, (ix, iy + (BB_IH - 2) * PX, fw * PX, 2 * PX))
        for k in range(0, fw, 11):                                 # gotas que cuelgan
            ln = 1 + (k * 7) % 3 + (1 if int(t * 1.5 + k) % 4 == 0 else 0)
            pygame.draw.rect(s, bot, (ix + k * PX, iy + BB_IH * PX, PX, ln * PX))
    for f in (0.66, 0.33):                                         # colmillos de fase
        fx = ix + int(iw * f) * PX
        for k in range(3):
            pygame.draw.rect(s, (236, 226, 204), (fx - (2 - k) * PX + PX, iy + k * PX, (5 - 2 * k) * PX - 2 * PX + PX, PX))
        pygame.draw.rect(s, (14, 8, 12), (fx, iy + 3 * PX, PX, PX))
    # ojos de la calavera que laten
    glow = 120 + int(120 * (0.5 + 0.5 * math.sin(t * (6 if low else 3))))
    for ex in (3, 10):
        pygame.draw.rect(s, (glow, 20, 20), (x0 + (ex + 1) * PX, y0 + 11 * PX, PX, PX))
    return x0, y0 + BB_H * PX


# =====================================================================  FLECHA GUIA DE MISION (pixel art)
"""Flecha dorada de pixel en 8 direcciones: 2 dibujos (recta y diagonal) y el resto por giros de 90° y espejos,
que en pixel art son EXACTOS (no hay rotaciones intermedias que deformen la grilla). Va en el borde de la pantalla
con una insignia redonda del objetivo y la distancia; si el objetivo esta a la vista, un marcador rebota encima."""
ARROW_R = (
    ".......oo....",
    ".......oHo...",
    "ooooooooHYo..",
    "oHHHHHHHHYYo.",
    "oYYYYYYYYYYYo",
    "oDDDDDDDDYYo.",
    "ooooooooDYo..",
    ".......oDo...",
    ".......oo....",
)
ARROW_D = (
    "...ooooooo",
    "...oHHHHYo",
    "....oYYYYo",
    "...oHYYYYo",
    "..oHYYoYYo",
    ".oHYYo.oDo",
    "oHYYo...oo",
    "oYYo......",
    "oDo.......",
    "oo........",
)
CHEVRON = (
    "oo.....oo",
    "oHo...oHo",
    "oYHo.oHYo",
    ".oYHoHYo.",
    "..oYYYo..",
    "...oDo...",
    "....o....",
)
_GPAL = {"o": (40, 24, 10), "H": (255, 238, 160), "Y": (240, 190, 60), "D": (168, 108, 30)}
_guide = {}


def _gart(rows):
    a = pygame.Surface((len(rows[0]), len(rows)), pygame.SRCALPHA)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != ".":
                a.set_at((x, y), _GPAL[ch])
    return a


def guide_arrow(i):
    """i = 0..7 (0 = derecha, 2 = abajo, 4 = izquierda, 6 = arriba; impares = diagonales). x PX."""
    if i not in _guide:
        if i % 2 == 0:
            a = _gart(ARROW_R)
            a = pygame.transform.rotate(a, -90 * (i // 2))                # giros de 90°: exactos
        else:
            a = _gart(ARROW_D)                                            # apunta arriba-derecha (i = 7)
            a = {7: a, 1: pygame.transform.flip(a, False, True), 3: pygame.transform.flip(a, True, True),
                 5: pygame.transform.flip(a, True, False)}[i]
        _guide[i] = pygame.transform.scale(a, (a.get_width() * PX, a.get_height() * PX))
    return _guide[i]


def chevron():
    if "chev" not in _guide:
        a = _gart(CHEVRON)
        _guide["chev"] = pygame.transform.scale(a, (a.get_width() * PX, a.get_height() * PX))
    return _guide["chev"]
