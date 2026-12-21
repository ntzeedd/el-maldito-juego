"""ICONOS de TODOS los objetos (regla: ningun objeto sin icono).

Todos los iconos son pixel art de 16x16 "pixeles de arte", con el mismo acabado que el resto del juego
(core.pixel_enhance: contorno de 1 pixel de arte, luz arriba-izquierda, sombra, brillos) y ampliados por un
factor ENTERO (x2, x3...) para que se vean nitidos a cualquier tamano.

Orden de busqueda de icon(iid, h):
  1) DIBUJOS[id]  -> icono procedural dibujado a mano con primitivas (objetos que no tenian PNG o lo tenian pobre)
  2) PNG en assets/sprites/objetos (128x128 = 16x16 celdas de 8 px -> se reduce EXACTO a 16x16)
  3) variantes "_r" (Raro) / "_e" (Epico): el icono del objeto base + gema de rareza y destellos
  4) GENERICO por tipo (arma, armadura, anillo, pocion, comida, material...): nunca queda un hueco.
Para un objeto nuevo: agregalo a items.json y, si queres un dibujo propio, una funcion en DIBUJOS.
"""
import math
import os
import pygame
from .core import res, pixel_enhance, clean_sprite
from . import data as D

_cache = {}
_base = {}
OUT = (20, 12, 26)


# ------------------------------------------------------------------ primitivas en la grilla 16x16
def _new():
    return pygame.Surface((16, 16), pygame.SRCALPHA)


def P(s, x, y, c):
    if 0 <= x < 16 and 0 <= y < 16:
        s.set_at((x, y), c)


def R(s, x, y, w, h, c):
    pygame.draw.rect(s, c, (x, y, w, h))


def line(s, pts, c):
    for x, y in pts:
        P(s, x, y, c)


def diag(s, x0, y0, n, c, dx=1, dy=-1):
    for i in range(n):
        P(s, x0 + i * dx, y0 + i * dy, c)


def shade(c, k):
    if k > 0:
        return tuple(min(255, int(v + (255 - v) * k)) for v in c)
    return tuple(max(0, int(v * (1 + k))) for v in c)


# ------------------------------------------------------------------ dibujos genericos reutilizables
def sword(col=(206, 214, 222), hilt=(201, 162, 39), grip=(110, 70, 36), glow=None):
    s = _new()
    for i in range(10):                                   # hoja en diagonal
        P(s, 5 + i, 10 - i, col); P(s, 6 + i, 10 - i, shade(col, -0.25)); P(s, 5 + i, 9 - i, shade(col, 0.35))
    P(s, 15, 0, shade(col, 0.4))
    line(s, [(2, 9), (3, 10), (4, 11), (5, 12), (6, 13)], hilt)  # guarda
    line(s, [(3, 12), (2, 13)], grip); P(s, 1, 14, hilt)
    if glow:
        for x, y in ((9, 2), (12, 4), (7, 6), (13, 1)):
            P(s, x, y, glow)
    return s


def dagger(col=(204, 204, 221), hilt=(85, 85, 85), grip=(58, 42, 20)):
    s = _new()
    for i in range(6):
        P(s, 7 + i, 8 - i, col); P(s, 8 + i, 8 - i, shade(col, -0.3))
    line(s, [(5, 7), (6, 8), (7, 9), (8, 10)], hilt)
    line(s, [(5, 10), (4, 11), (3, 12)], grip)
    return s


def staff(wood=(122, 84, 44), gem=(150, 110, 255)):
    s = _new()
    for i in range(12):
        P(s, 2 + i, 14 - i, wood); P(s, 3 + i, 14 - i, shade(wood, -0.3))
    R(s, 11, 1, 4, 4, gem); P(s, 12, 2, shade(gem, 0.6)); P(s, 14, 4, shade(gem, -0.35))
    return s


def bow(wood=(150, 104, 56), string=(230, 230, 230)):
    s = _new()
    for y, x in ((1, 9), (2, 11), (3, 12), (4, 13), (5, 13), (6, 14), (7, 14), (8, 14), (9, 13), (10, 13), (11, 12), (12, 11), (13, 9)):
        P(s, x, y, wood); P(s, x - 1, y, shade(wood, -0.25))
    for y in range(2, 13):
        P(s, 7, y, string)
    line(s, [(3, 7), (4, 7), (5, 7), (6, 7), (8, 7), (9, 7), (10, 7), (11, 7)], (220, 196, 150))
    line(s, [(2, 6), (2, 8)], (220, 60, 60)); P(s, 12, 7, (235, 235, 245))
    return s


def chest_armor(col=(120, 120, 130)):
    s = _new()
    R(s, 3, 3, 10, 10, col)
    R(s, 1, 3, 3, 4, col); R(s, 12, 3, 3, 4, col)        # hombreras
    R(s, 6, 3, 4, 2, (0, 0, 0, 0))                         # cuello
    R(s, 5, 6, 6, 1, shade(col, -0.3)); R(s, 7, 5, 2, 8, shade(col, 0.25))
    R(s, 4, 12, 8, 1, shade(col, -0.35))
    return s


def ring(gem=(220, 40, 60), band=(232, 180, 40)):
    s = _new()
    pygame.draw.circle(s, band, (8, 9), 5, 2)
    P(s, 5, 6, shade(band, 0.5)); P(s, 11, 12, shade(band, -0.4))
    R(s, 6, 1, 4, 4, gem); P(s, 7, 2, shade(gem, 0.6)); P(s, 9, 4, shade(gem, -0.4))
    return s


def potion(liquid=(220, 40, 50), big=False, cork=(140, 96, 52), glass=(200, 230, 245)):
    s = _new()
    if big:
        pygame.draw.circle(s, glass, (8, 10), 6)
        pygame.draw.circle(s, liquid, (8, 10), 5)
        R(s, 6, 2, 4, 3, glass); R(s, 6, 1, 4, 2, cork)
    else:
        R(s, 4, 6, 8, 8, glass); R(s, 5, 7, 6, 6, liquid); R(s, 6, 3, 4, 3, glass); R(s, 6, 2, 4, 2, cork)
    P(s, 6, 8 if not big else 7, (255, 255, 255)); P(s, 6, 9 if not big else 8, shade(liquid, 0.5))
    return s


def fish(body=(150, 170, 190), belly=(220, 230, 235), fin=None, spots=None):
    s = _new()
    pygame.draw.ellipse(s, body, (2, 5, 11, 7))
    pygame.draw.ellipse(s, belly, (4, 8, 7, 3))
    pygame.draw.polygon(s, fin or shade(body, -0.2), [(12, 8), (15, 5), (15, 11)])
    line(s, [(6, 4), (7, 4), (8, 4)], fin or shade(body, -0.2))
    P(s, 4, 7, (20, 20, 30)); P(s, 4, 6, (255, 255, 255))
    for x, y in spots or ():
        P(s, x, y, shade(body, -0.4))
    return s


def coin(col=(200, 140, 60)):
    s = _new()
    pygame.draw.circle(s, shade(col, -0.35), (8, 8), 6)
    pygame.draw.circle(s, col, (8, 8), 5)
    pygame.draw.circle(s, shade(col, -0.2), (8, 8), 3, 1)
    P(s, 6, 5, shade(col, 0.6)); P(s, 8, 8, shade(col, 0.3))
    return s


# ---- CAÑAS DE PESCAR (pixel art real, #2): mango de corcho, carrete de metal con manivela, vara con anillas,
# puntera de color, tanza y boya roja/blanca. Una paleta por caña (madera / bambu / caña del Viejo Pescador).
ROD_PAL = {
    "zr1": dict(wood=(156, 106, 58), dark=(104, 66, 36), hi=(204, 156, 96), tip=(230, 60, 50), line=(236, 236, 236)),
    "zr2": dict(wood=(132, 176, 72), dark=(82, 120, 44), hi=(186, 220, 120), tip=(250, 210, 70), line=(236, 236, 236)),
    "zr3": dict(wood=(104, 64, 140), dark=(66, 38, 96), hi=(170, 120, 210), tip=(214, 150, 255), line=(214, 196, 255)),
}
CORK, CORK_D = (214, 170, 112), (160, 118, 72)
REEL, REEL_HI, REEL_D = (150, 156, 170), (214, 220, 230), (84, 88, 102)
BOB_R, BOB_W = (226, 52, 48), (246, 244, 236)


def rod(kind="zr1"):
    """Icono 16x16 de la caña (inventario): vara en diagonal, tanza que cuelga de la puntera y la boya."""
    c = ROD_PAL.get(kind, ROD_PAL["zr1"])
    s = _new()
    for x, y in ((1, 14), (2, 13), (3, 12), (4, 11)):                  # mango de corcho (2 de ancho)
        P(s, x, y, CORK); P(s, x + 1, y, CORK_D)
    R(s, 4, 13, 3, 2, REEL); P(s, 4, 13, REEL_HI); P(s, 7, 14, REEL_D); P(s, 7, 13, REEL_D)   # carrete + manivela
    for i in range(5, 14):                                             # vara: gruesa abajo, fina arriba
        y = 15 - i
        P(s, i, y, c["wood"])
        if i < 9:
            P(s, i + 1, y, c["dark"])
        if i % 2 == 0:
            P(s, i, y - 1, c["hi"]) if i < 8 else None
    P(s, 8, 8, REEL_HI); P(s, 11, 5, REEL_HI)                          # anillas
    P(s, 14, 1, c["tip"]); P(s, 13, 2, c["tip"])                       # puntera
    for y in range(2, 10):                                             # tanza
        P(s, 15, y, c["line"])
    R(s, 14, 10, 2, 2, BOB_R); R(s, 14, 12, 2, 1, BOB_W); P(s, 15, 10, (255, 140, 130))   # boya
    return s


_held_cache = {}


def rod_held(kind="zr1", flip=False):
    """Caña EN LA MANO del heroe mientras pesca (reemplaza al arma: nunca se ven las dos). Arte 26x28 ampliado x2.
    Devuelve (superficie, mano(x, y), puntera(x, y)) en pixeles de pantalla relativos a la superficie."""
    key = (kind, flip)
    if key in _held_cache:
        return _held_cache[key]
    from .core import px_up, outline_art
    c = ROD_PAL.get(kind, ROD_PAL["zr1"])
    a = pygame.Surface((26, 28), pygame.SRCALPHA)
    bx, by = 3, 25                                                     # culata
    dx, dy = 0.6, -0.8
    n = 30
    tip = (bx, by)
    for i in range(n):
        x, y = int(round(bx + dx * i)), int(round(by + dy * i))
        if not (0 <= x < 26 and 0 <= y < 28):
            break
        tip = (x, y)
        if i < 6:
            col, col2 = CORK, CORK_D                                   # mango de corcho
        else:
            col, col2 = c["wood"], c["dark"]
        a.set_at((x, y), col)
        if i < 14:                                                     # vara gruesa abajo (2 px), fina arriba
            if 0 <= x + 1 < 26:
                a.set_at((x + 1, y), col2)
        if i in (12, 19, 25):                                          # anillas
            if 0 <= x + 1 < 26:
                a.set_at((x + 1, y), REEL_HI)
    tx, ty = tip
    a.set_at((tx, ty), c["tip"])
    if ty + 1 < 28:
        a.set_at((tx - 1, ty + 1), c["tip"])
    # carrete con manivela, colgando debajo de la vara a la altura del mango
    rx, ry = bx + 5, by - 4
    pygame.draw.rect(a, REEL, (rx, ry, 3, 3))
    a.set_at((rx, ry), REEL_HI)
    a.set_at((rx + 3, ry + 1), REEL_D); a.set_at((rx + 4, ry + 1), REEL_D); a.set_at((rx + 4, ry + 2), (60, 40, 30))
    # puño que la agarra
    hx, hy = bx + 1, by - 2
    from .gear import SKIN, SKIN_D
    pygame.draw.rect(a, SKIN, (hx - 1, hy - 1, 3, 3))
    a.set_at((hx + 1, hy + 1), SKIN_D); a.set_at((hx - 1, hy + 1), SKIN_D)
    outline_art(a, (20, 12, 16))
    spr = px_up(a)
    k = spr.get_width() // 26
    hand, tp = (hx * k + k // 2, hy * k + k // 2), (tx * k + k // 2, ty * k)
    if flip:
        spr = pygame.transform.flip(spr, True, False)
        hand, tp = (spr.get_width() - hand[0], hand[1]), (spr.get_width() - tp[0], tp[1])
    _held_cache[key] = (spr, hand, tp)
    return _held_cache[key]


def bobber_sprite(sink=0):
    """Boya de pixel art (5x7 de arte x2). sink=1: medio hundida (picó)."""
    key = ("bob", sink)
    if key in _held_cache:
        return _held_cache[key]
    from .core import px_up
    a = pygame.Surface((5, 7), pygame.SRCALPHA)
    O_ = (20, 12, 16)
    rows = [".ooo.", "oRrRo", "oRRRo", "oWWWo", "oWwWo", ".ooo.", "..o.."]
    pal = {"o": O_, "R": BOB_R, "r": (255, 150, 140), "W": BOB_W, "w": (200, 196, 190)}
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != ".":
                a.set_at((x, y), pal[ch])
    if sink:
        a = a.subsurface((0, 0, 5, 4)).copy()
    spr = px_up(a)
    _held_cache[key] = spr
    return spr


def generic(t):
    """Icono de respaldo por TIPO: ningun objeto puede quedar sin dibujo."""
    if t == "w":
        return sword()
    if t == "a":
        return chest_armor()
    if t == "r":
        return ring()
    if t == "p":
        return potion()
    if t == "f":
        return drum()
    if t == "k":
        return shirt((160, 60, 70))
    if t == "m":
        return paw()
    if t == "t":
        return chest_armor((150, 110, 70))
    if t == "q":
        return scroll()
    return ore((150, 150, 170))


def drum():
    s = _new()
    pygame.draw.ellipse(s, (196, 116, 52), (2, 3, 10, 9))
    pygame.draw.ellipse(s, (226, 150, 80), (3, 4, 6, 5))
    line(s, [(11, 10), (12, 11), (13, 12)], (240, 230, 210)); R(s, 13, 12, 2, 2, (240, 230, 210))
    return s


def shirt(col):
    s = _new()
    R(s, 4, 4, 8, 10, col); R(s, 1, 4, 3, 5, col); R(s, 12, 4, 3, 5, col); R(s, 6, 4, 4, 2, (0, 0, 0, 0))
    R(s, 7, 6, 2, 8, shade(col, 0.3))
    return s


def paw():
    s = _new()
    pygame.draw.circle(s, (230, 160, 90), (8, 10), 4)
    for x, y in ((3, 5), (6, 3), (10, 3), (13, 5)):
        pygame.draw.circle(s, (230, 160, 90), (x, y), 2)
    return s


def scroll():
    s = _new()
    R(s, 3, 3, 10, 10, (236, 220, 180)); R(s, 2, 2, 12, 2, (190, 160, 110)); R(s, 2, 12, 12, 2, (190, 160, 110))
    for y in (6, 8, 10):
        R(s, 5, y, 6, 1, (150, 120, 90))
    return s


def ore(col):
    s = _new()
    pygame.draw.polygon(s, col, [(3, 12), (5, 4), (11, 2), (14, 9), (10, 14)])
    pygame.draw.polygon(s, shade(col, 0.4), [(5, 5), (10, 3), (9, 7)])
    return s


# ------------------------------------------------------------------ dibujos especificos (sin PNG o PNG pobre)
def _bone():
    s = _new()
    for i in range(8):
        P(s, 4 + i, 11 - i, (236, 228, 206)); P(s, 5 + i, 11 - i, (200, 190, 168))
    for cx, cy in ((3, 12), (4, 13), (12, 3), (13, 4)):
        pygame.draw.circle(s, (236, 228, 206), (cx, cy), 2)
    return s


def _leather():
    s = _new()
    pygame.draw.polygon(s, (140, 84, 44), [(2, 4), (13, 2), (14, 12), (3, 13)])
    for x in range(4, 13, 2):
        P(s, x, 4, (176, 116, 64))
    line(s, [(4, 11), (6, 11), (8, 11), (10, 11), (12, 10)], (96, 56, 30))
    return s


def _crystal():
    s = _new()
    pygame.draw.polygon(s, (110, 200, 255), [(8, 1), (13, 7), (8, 15), (3, 7)])
    pygame.draw.polygon(s, (190, 240, 255), [(8, 1), (8, 15), (3, 7)])
    P(s, 6, 5, (255, 255, 255)); P(s, 7, 4, (255, 255, 255))
    return s


def _eye():
    s = _new()
    pygame.draw.circle(s, (240, 236, 230), (8, 8), 6)
    pygame.draw.circle(s, (60, 140, 220), (8, 8), 3)
    pygame.draw.circle(s, (10, 10, 20), (8, 8), 1)
    P(s, 7, 6, (255, 255, 255))
    for x, y in ((3, 7), (4, 10), (12, 5), (13, 9)):
        P(s, x, y, (210, 40, 40))
    return s


def _puffer():
    s = fish((236, 206, 70), (250, 236, 160), (210, 160, 40))
    pygame.draw.circle(s, (236, 206, 70), (7, 8), 5)
    for x, y in ((7, 2), (2, 8), (7, 14), (11, 4), (3, 4), (3, 12), (11, 12)):
        P(s, x, y, (150, 110, 30))
    P(s, 5, 7, (20, 20, 30)); P(s, 5, 6, (255, 255, 255))
    return s


def _moonfish():
    s = fish((190, 170, 230), (230, 220, 250), (150, 120, 210))
    pygame.draw.circle(s, (190, 170, 230), (7, 8), 5)
    P(s, 5, 7, (20, 20, 30)); P(s, 6, 5, (255, 255, 255))
    return s


def _pearl():
    s = _new()
    pygame.draw.ellipse(s, (120, 100, 140), (2, 10, 12, 4))
    pygame.draw.circle(s, (240, 236, 245), (8, 8), 5)
    P(s, 6, 6, (255, 255, 255)); P(s, 7, 6, (255, 255, 255)); P(s, 10, 10, (200, 190, 215))
    return s


def _shell():
    s = _new()
    pygame.draw.polygon(s, (250, 160, 180), [(8, 2), (15, 10), (11, 14), (5, 14), (1, 10)])
    for x in (4, 6, 8, 10, 12):
        line(s, [(8, 3), (x, 13)][0:1], (210, 110, 140))
        pygame.draw.line(s, (220, 120, 150), (8, 3), (x, 13))
    R(s, 6, 13, 4, 2, (220, 120, 150))
    return s


def _bottle():
    s = _new()
    pygame.draw.polygon(s, (120, 200, 160), [(2, 10), (10, 4), (14, 8), (6, 14)])
    pygame.draw.polygon(s, (236, 220, 180), [(5, 10), (9, 7), (11, 9), (7, 12)])
    R(s, 11, 2, 3, 3, (140, 96, 52))
    P(s, 4, 10, (220, 255, 240))
    return s


def _sunk_chest():
    s = _new()
    R(s, 2, 6, 12, 8, (120, 80, 44)); R(s, 2, 4, 12, 3, (146, 100, 56))
    R(s, 2, 8, 12, 1, (201, 162, 39)); R(s, 7, 8, 2, 3, (232, 200, 80))
    line(s, [(3, 13), (3, 12), (4, 11), (4, 10)], (60, 160, 90)); line(s, [(12, 13), (13, 12), (13, 11)], (60, 160, 90))
    return s


def _coral_crown():
    s = _new()
    R(s, 2, 10, 12, 4, (240, 120, 130))
    for x in (2, 6, 10, 13):
        R(s, x, 5, 2, 5, (250, 140, 150)); P(s, x, 4, (255, 210, 120))
    for x in (4, 8, 12):
        R(s, x, 7, 1, 3, (230, 100, 120))
    P(s, 7, 11, (120, 220, 255))
    return s


def _churu():
    s = _new()
    R(s, 4, 2, 8, 12, (250, 196, 60)); R(s, 4, 2, 8, 2, (230, 120, 40)); R(s, 4, 12, 8, 2, (230, 120, 40))
    pygame.draw.circle(s, (255, 255, 255), (8, 8), 2)                       # carita de gato
    P(s, 7, 8, (40, 30, 30)); P(s, 9, 8, (40, 30, 30)); P(s, 6, 5, (255, 255, 255)); P(s, 10, 5, (255, 255, 255))
    return s


def _glow_sword(c):
    s = sword((220, 220, 230), (90, 90, 100), (60, 40, 30), glow=c)
    for i in range(10):
        P(s, 4 + i, 10 - i, c)
    return s


DIBUJOS = {
    "x1": _bone, "x2": _leather, "x3": _crystal, "zey": _eye, "ch": _churu,
    "zbb": lambda: potion((110, 200, 60), big=True, cork=(90, 60, 40)),        # botella con baba venenosa (BaBouss)
    "r5": lambda: ring((60, 200, 90)), "r6": lambda: ring((90, 220, 255)), "r7": lambda: ring((120, 20, 30), (150, 150, 160)),
    "p5": lambda: potion((235, 30, 50), big=True), "p6": lambda: potion((255, 200, 60), big=True, cork=(201, 162, 39)),
    "p7": lambda: potion((255, 110, 30)),
    "zr1": lambda: rod("zr1"), "zr2": lambda: rod("zr2"), "zr3": lambda: rod("zr3"),
    "zf1": lambda: fish((140, 170, 200), (225, 235, 245)),
    "zf2": lambda: fish((120, 140, 80), (220, 220, 170), spots=((6, 6), (9, 7), (8, 9))),
    "zf3": lambda: fish((220, 70, 60), (250, 190, 170)),
    "zf4": lambda: fish((230, 190, 60), (250, 240, 170), (200, 140, 30)),
    "zf5": _puffer, "zf6": _moonfish,
    "zt1": _pearl, "zt2": _shell, "zt3": lambda: coin((200, 140, 60)), "zt4": _bottle, "zt5": _sunk_chest, "zt6": _coral_crown,
    "w1": lambda: _glow_sword((255, 60, 70)), "w2": lambda: _glow_sword((70, 240, 120)), "w3": lambda: _glow_sword((110, 200, 255)),
}
RARITY_GEM = {"raro": (110, 170, 255), "epico": (200, 120, 255), "legendario": (255, 170, 40)}


def _from_png(name):
    try:
        raw = pygame.image.load(res(os.path.join("assets", "sprites", "objetos", name))).convert_alpha()
    except Exception:
        return None
    if name.startswith("pt"):
        raw = clean_sprite(raw, "sprites/mascotas/x")     # los iconos de mascotas traian el nombre pintado
    w, h = raw.get_size()
    return pygame.transform.scale(raw, (16, 16)) if (w, h) != (16, 16) else raw   # 128 px / 8 = 16 celdas exactas


def base16(iid):
    """Arte de 16x16 del objeto (sin acabado)."""
    if iid in _base:
        return _base[iid]
    it = D.item(iid)
    s = None
    if iid in DIBUJOS:
        s = DIBUJOS[iid]()
    elif it.get("icon"):
        s = _from_png(it["icon"])
    if s is None and iid[-2:] in ("_r", "_e") and iid[:-2] in D.ITEMS:            # variante de rareza: base + gema
        s = base16(iid[:-2]).copy()
        gem = RARITY_GEM.get(it.get("r"), (110, 170, 255))
        R(s, 12, 12, 3, 3, gem); P(s, 12, 12, (255, 255, 255)); P(s, 14, 14, tuple(int(v * 0.6) for v in gem))
        P(s, 1, 1, gem); P(s, 2, 0, (255, 255, 255))
        if iid.endswith("_e"):
            P(s, 0, 4, gem); P(s, 14, 2, (255, 255, 255))
    if s is None:
        s = generic(it.get("t", "x"))
    _base[iid] = s
    return s


def icon(iid, h=40):
    """Icono final del objeto, de ~h px: arte 16x16 + acabado (contorno y sombreado) ampliado por un ENTERO."""
    if not iid:
        return None
    k = max(1, int(round(h / 18.0)))
    key = (iid, k)
    s = _cache.get(key)
    if s is None:
        art = pixel_enhance(base16(iid))                                    # 18x18 con contorno
        s = pygame.transform.scale(art, (art.get_width() * k, art.get_height() * k))
        _cache[key] = s
    return s


# ------------------------------------------------------------------ ICONOS DE HABILIDADES (barra inferior)
# Mismo acabado que los objetos (16x16 + contorno + luz). Uno por habilidad de cada clase.
def _sk_shield(col=(170, 176, 190), trim=(201, 162, 39)):
    s = _new()
    for y in range(2, 14):
        half = 6 if y < 9 else max(1, 6 - (y - 8))
        for x in range(8 - half, 8 + half):
            P(s, x, y, col if x < 8 else shade(col, -0.25))
    for y in range(2, 14):
        half = 6 if y < 9 else max(1, 6 - (y - 8))
        P(s, 8 - half, y, trim); P(s, 7 + half, y, shade(trim, -0.3))
    R(s, 2, 2, 12, 1, trim)
    R(s, 7, 4, 2, 7, (150, 40, 40)); R(s, 5, 6, 6, 2, (150, 40, 40))         # cruz roja
    return s


def _sk_guard():
    s = _sk_shield((110, 118, 140), (150, 160, 180))
    for i, y in enumerate((3, 6, 9)):                                          # chevrones de hierro
        c = (230, 236, 250) if i == 0 else (196, 204, 222)
        line(s, [(5, y + 1), (6, y), (7, y - 1), (8, y - 1), (9, y), (10, y + 1)], c)
    return s


def _sk_fireball():
    s = _new()
    for y in range(16):
        for x in range(16):
            d = ((x - 9) ** 2 + (y - 9) ** 2) ** 0.5
            if d < 4.5:
                P(s, x, y, (255, 240, 170) if d < 2 else (255, 170, 50))
            elif d < 6 and (x + y) % 2 == 0:
                P(s, x, y, (230, 80, 30))
    for i in range(5):                                                         # estela
        P(s, 3 - i // 2 + i, 3 + i, (255, 120, 40)); P(s, 2 + i, 5 + i, (200, 60, 30))
    return s


def _sk_buda():
    s = _new()
    for y in range(16):
        for x in range(16):
            d = ((x - 8) ** 2 + (y - 8) ** 2) ** 0.5
            if 6 <= d < 7.2:
                P(s, x, y, (120, 170, 255))                                    # aura de mana
    R(s, 7, 3, 3, 3, (240, 200, 160))                                          # cabeza
    R(s, 6, 6, 5, 4, (150, 90, 210))                                           # tunica
    R(s, 4, 10, 9, 2, (120, 70, 180))                                          # piernas cruzadas
    P(s, 5, 8, (240, 200, 160)); P(s, 11, 8, (240, 200, 160))
    return s


def _sk_rhino():
    s = _new()
    R(s, 3, 7, 10, 5, (140, 140, 150)); R(s, 2, 8, 2, 3, (120, 120, 130))      # cuerpo
    R(s, 11, 6, 4, 4, (150, 150, 160))                                         # cabeza
    line(s, [(14, 5), (15, 4), (15, 3)], (236, 230, 210))                      # cuerno
    R(s, 4, 12, 2, 2, (100, 100, 110)); R(s, 10, 12, 2, 2, (100, 100, 110))    # patas
    P(s, 13, 7, (20, 20, 20))
    line(s, [(0, 5), (1, 5), (0, 9), (1, 9)], (220, 220, 230))                 # lineas de velocidad
    return s


def _sk_snake():
    s = _new()
    pts = [(3, 13), (4, 13), (5, 12), (6, 11), (6, 10), (5, 9), (4, 8), (4, 7), (5, 6), (6, 5), (7, 5), (8, 5),
           (9, 6), (10, 7), (10, 8), (9, 9), (9, 10), (10, 11), (11, 12), (12, 12)]
    for x, y in pts:
        R(s, x, y, 2, 2, (80, 170, 70))
    R(s, 12, 11, 3, 3, (100, 190, 80)); P(s, 14, 11, (20, 20, 20)); P(s, 15, 13, (220, 60, 60))
    return s


def _sk_smoke():
    s = _new()
    for cx, cy, r in ((5, 6, 3), (10, 5, 3), (8, 9, 4)):
        for y in range(16):
            for x in range(16):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    P(s, x, y, (150, 150, 170) if y < cy else (110, 110, 130))
    R(s, 6, 11, 5, 4, (40, 40, 50)); P(s, 8, 10, (200, 150, 60))               # bomba con mecha
    return s


def _sk_shuriken():
    s = _new()
    c, d = (210, 214, 228), (140, 146, 165)
    line(s, [(8, 1), (8, 2), (7, 3), (8, 3), (7, 4), (8, 4)], c)
    line(s, [(8, 14), (8, 13), (9, 12), (8, 12), (9, 11), (8, 11)], d)
    line(s, [(1, 8), (2, 8), (3, 9), (3, 8), (4, 9), (4, 8)], c)
    line(s, [(14, 7), (13, 7), (12, 6), (12, 7), (11, 6), (11, 7)], d)
    R(s, 6, 6, 4, 4, c); P(s, 7, 7, (40, 40, 50)); P(s, 8, 8, (40, 40, 50))
    return s


def _sk_rain():
    s = _new()
    for i, x in enumerate((2, 6, 10, 14)):
        y0 = 1 + (i % 2) * 3
        line(s, [(x, y0), (x, y0 + 1), (x, y0 + 2), (x, y0 + 3), (x, y0 + 4), (x, y0 + 5)], (150, 104, 56))
        P(s, x - 1, y0 + 6, (230, 230, 240)); P(s, x, y0 + 6, (230, 230, 240)); P(s, x + 1, y0 + 6, (230, 230, 240))
        P(s, x, y0 + 7, (230, 230, 240))
        P(s, x - 1, y0, (220, 60, 60)); P(s, x + 1, y0, (220, 60, 60))
    R(s, 0, 14, 16, 2, (70, 110, 50))
    return s


SKILL_ART = {("guerrero", 1): _sk_shield, ("guerrero", 2): _sk_guard, ("mago", 1): _sk_fireball, ("mago", 2): _sk_buda,
             ("druida", 1): _sk_rhino, ("druida", 2): _sk_snake, ("asesino", 1): _sk_smoke,
             ("asesino", 2): _sk_shuriken, ("tirador", 1): _sk_rain}


def skill_icon(cls, n, h=36):
    """Icono de la habilidad n (1 = Q, 2 = X) de la clase, con el mismo acabado que los objetos."""
    fn = SKILL_ART.get((cls, n))
    if fn is None:
        return None
    k = max(1, int(round(h / 18.0)))
    key = ("skill", cls, n, k)
    s = _cache.get(key)
    if s is None:
        art = pixel_enhance(fn())
        s = _cache[key] = pygame.transform.scale(art, (art.get_width() * k, art.get_height() * k))
    return s

# =====================================================================  ICONOS DE LAS CARTAS DE NIVEL (PIXEL ART)
# Pixel art REAL, igual que los objetos y el HUD: cada icono es una grilla de 16x16 "pixeles de arte" sombreada a mano
# (luz arriba-izquierda, sombra abajo-derecha, brillo puntual), pasa por el MISMO acabado del juego
# (core.pixel_enhance: contorno coloreado de 1 pixel de arte) y se amplia por un factor ENTERO (nitido, sin suavizar).
# Letras de las plantillas:
#   tema de la carta:  H brillo, L luz, M color tema, D sombra, K sombra profunda
#   fijos:             W blanco, S/s/g acero (luz/medio/sombra), Y/y/u oro (luz/medio/sombra), b/n madera,
#                      C/c agua (luz/sombra), R/O/F fuego (rojo/naranja/amarillo), E brasa, P pluma roja
from .core import _ramp

_FIXED = {"W": (250, 250, 255), "S": (214, 222, 236), "s": (168, 178, 198), "g": (104, 112, 134),
          "Y": (255, 228, 124), "y": (222, 166, 48), "u": (138, 90, 30), "b": (134, 86, 46), "n": (82, 50, 26),
          "C": (140, 226, 255), "c": (52, 140, 212), "R": (214, 46, 22), "O": (255, 142, 40), "F": (255, 226, 96),
          "E": (112, 26, 12), "P": (226, 56, 56)}

T_HEART = (
    "................",
    "................",
    "...LLM...LMD....",
    "..LHHMM.LMMMD...",
    ".LHWHMMMMMMMMD..",
    ".LHHMMMMMMMMMD..",
    ".LMMMMMMMMMMDD..",
    "..MMMMMMMMMDD...",
    "...MMMMMMMDD....",
    "....DMMMMDK.....",
    ".....DMMDK......",
    "......DKK.......",
    ".......K........",
    "................",
    "................",
    "................",
)
T_SWORD = (
    "................",
    "..........L..WS.",
    "............WSg.",
    "...........WSg..",
    "..........WSg.L.",
    ".........WSg....",
    "........WSg.....",
    "....Y..WSg......",
    "....uYWSg.......",
    ".....uM.........",
    ".....buY........",
    "....bn.uY.......",
    "...bn...u.......",
    ".Yy.............",
    ".yu.............",
    "................",
)
T_SHIELD = (
    "................",
    ".uyyyyyyyyyyyyu.",
    ".yHLLLLLMMMMMDy.",
    ".yHLLLLLMMMMMDy.",
    ".yLLLLLLMMMMMDy.",
    ".yLLLLLYyMMMMDy.",
    ".yLLLLYWYyMMMDy.",
    ".yLLLLyYyuMMMDy.",
    ".yLLLLLyuMMMMDy.",
    "..yLLLLLMMMMDy..",
    "..yLLLLLMMMDDy..",
    "...yLLLLMMMDy...",
    "....yLLLMMDy....",
    ".....yyLMDy.....",
    "......yyyu......",
    "................",
)
T_LEAF = (
    "................",
    "...........LLMD.",
    "........LLHHMMD.",
    "......LHHMMMMDD.",
    ".....LHMMMMMDMD.",
    "....LHMMMMMDMMD.",
    "....LMMMMMDMMD..",
    "...LMMMMMDMMMD..",
    "...LMMMMDMMMD...",
    "...LMMMDMMMDD...",
    "...LMMDMMMDD.C..",
    "...MMDMMDDD.CWC.",
    "..bDDDD.....CCc.",
    ".bn.........ccc.",
    "bn..............",
    "................",
)
T_FLAME = (
    "................",
    ".......R........",
    "......RR........",
    "......ROR.......",
    ".....ROOR...R...",
    "..R..ROFOR.RR...",
    "..RR.ROFFORRR...",
    ".RRORROFFOORR...",
    ".ROOROFFFFOOR...",
    ".ROOOFFWWFFOR...",
    ".ROOFFWWWWFOR...",
    "..ROFFWWWFFOR...",
    "..RROFFFFFORR...",
    "...RROOOOORR....",
    ".....EEEEEE.....",
    "................",
)
T_BOLT = (
    "..........HHY...",
    ".........HYYu...",
    "........HYYu....",
    ".......HYYu.....",
    "......HYYu......",
    ".....HYYYYYYY...",
    "....HYYYYYYYu...",
    "........YYu.....",
    ".......YYu......",
    "......YYu.......",
    ".....YYu........",
    "....YYu.........",
    "...YYu..........",
    "..Yu............",
    "................",
    "................",
)
T_FANG = (
    "......D.........",
    ".....DMD........",
    ".....LMD........",
    "....LMMMD.......",
    "....LHMMD.......",
    "...LHMMMMD......",
    "..LHHMMMMMD.....",
    "..LHMMMMMMD.....",
    ".LHMMMMMMMMD....",
    ".LMMMMMMMMMD....",
    ".LMMMMMMMMMD....",
    ".DMWWMMMWWMD....",
    "..DWWDMDWWD.....",
    "...DWDDDWD......",
    "....W...W.......",
    "................",
)
T_AXE = (            # DAÑO FISICO: hacha de guerra (filo de acero, mango de madera con empuñadura del color tema)
    "......uy........",
    "......bn.SSSW...",
    "......bnSSSSSW..",
    "....gsbnSSSSSSW.",
    "...gssbnsSSSSSW.",
    "....gsbnssSSSSW.",
    "......bnsssSSSW.",
    "......bngssssW..",
    "......bn.gggs...",
    "......LM........",
    "......MD........",
    "......LM........",
    "......MD........",
    "......bn........",
    "......bn........",
    "......yu........",
)
T_REGEN = (          # REGENERACION: corazon del color tema con una cruz blanca de curacion y un destello
    "................",
    ".............W..",
    "............WHW.",
    "...LLM...LMD.W..",
    "..LHHMM.LMMMD...",
    ".LHHHMMWMMMMMD..",
    ".LHHMMMWMMMMMD..",
    ".LMMMWWWWWMMDD..",
    "..MMMMMWMMMDD...",
    "...MMMMWMMDD....",
    "....DMMMMDK.....",
    ".....DMMDK......",
    "......DKK.......",
    ".......K........",
    "................",
    "................",
)
T_DROP = (           # MANA MAXIMO: gota grande del color tema con un "+" de capacidad
    "................",
    ".......L....W...",
    "......LMD..WWW..",
    "......HMD...W...",
    ".....LHMMD......",
    ".....HMMMD......",
    "....LHMMMMD.....",
    "...LHWMMMMMD....",
    "...LHHMMMMMD....",
    "..LHMMMMMMMMD...",
    "..LMMMMMMMMMD...",
    "..LMMMMMMMMDD...",
    "...MMMMMMMDDK...",
    "....DMMMMDDK....",
    ".....KDDDKK.....",
    "................",
)
T_MREGEN = (         # RECARGA DE MANA: gota del color tema y flecha de recarga hacia arriba
    "................",
    "...........W....",
    "..........WSs...",
    ".........WSSSs..",
    "...........Sg...",
    "....L......Sg...",
    "....LD.....Sg...",
    "...LMD.....Sg...",
    "...HMMD....Sg...",
    "..LHMMD....Sg...",
    "..LWMMMD........",
    ".LHMMMMD........",
    ".LMMMMMDD.......",
    "..MMMMDDK.......",
    "...DDDKK........",
    "................",
)
_BOLT_PAL = {"Y": (255, 226, 80), "H": (255, 252, 200), "u": (214, 136, 30)}


def _grid():
    return [["."] * 16 for _ in range(16)]


def _put(g, x, y, ch):
    if 0 <= x < 16 and 0 <= y < 16:
        g[y][x] = ch


def _g_target():
    """Diana: anillos tema / blanco con volumen (luz arriba-izq.) y una flecha clavada en el centro."""
    g = _grid()
    for y in range(16):
        for x in range(16):
            dx, dy = x - 7, y - 7
            d = math.hypot(dx, dy)
            if d > 7.2:
                continue
            ring = 0 if d > 5.5 else 1 if d > 3.9 else 2 if d > 2.2 else 3
            lit = -(dx + dy) / (d + 0.01)
            if ring in (0, 2):
                ch = "L" if lit > 0.55 else "D" if lit < -0.55 else "M"
                if ring == 0 and lit > 0.9 and d > 6.4:
                    ch = "H"
            elif ring == 1:
                ch = "W" if lit > -0.4 else "s"
            else:
                ch = "P" if lit > -0.5 else "E"
            g[y][x] = ch
    for i in range(7):                                             # flecha: astil de madera hacia arriba-der.
        _put(g, 8 + i, 6 - i, "b" if i % 2 == 0 else "n")
    _put(g, 7, 7, "g")
    for x, y in ((13, 0), (12, 1), (15, 1), (14, 2)):              # plumas
        _put(g, x, y, "P")
    return g


def _g_speed():
    """Celeridad: tres chevrones que avanzan (el de adelante mas brillante), cada uno con cara de luz y de sombra."""
    g = _grid()
    ramp = "KDMLH"
    for r in range(9):
        off = 4 - abs(r - 4)
        for j, base in enumerate((1, 2, 3)):
            for c in range(3):
                lv = base + (1 if r < 4 else -1 if r > 4 else 0) - (1 if c == 2 and r != 4 else 0)
                _put(g, 1 + j * 4 + off + c, 3 + r, ramp[max(0, min(4, lv))])
    for x in range(0, 3):                                          # estela de velocidad
        _put(g, x, 2, "L" if x else "M"); _put(g, x, 12, "D" if x else "K")
    return g


def _g_frost():
    """Copo de nieve de 8 brazos con ramitas y cristal central."""
    g = _grid()
    cx, cy = 7, 7
    for dx, dy, n in ((0, -1, 7), (0, 1, 7), (-1, 0, 7), (1, 0, 7), (-1, -1, 5), (1, -1, 5), (-1, 1, 5), (1, 1, 5)):
        for k in range(1, n + 1):
            lit = -(dx + dy) >= 0
            _put(g, cx + dx * k, cy + dy * k, "W" if k == n else ("L" if lit else "M"))
    for (ax, ay) in ((0, -1), (0, 1), (-1, 0), (1, 0)):            # ramitas en los brazos rectos
        bx, by = cx + ax * 4, cy + ay * 4
        px_, py_ = ay, ax                                            # perpendicular
        for s_ in (-1, 1):
            _put(g, bx + px_ * s_ + ax, by + py_ * s_ + ay, "D" if (ax + ay) > 0 else "L")
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            _put(g, cx + dx, cy + dy, "H" if dx + dy < 0 else "L" if dx + dy == 0 else "M")
    _put(g, cx, cy, "W")
    return g


def _g_frenzy():
    """Frenesi: dos espadas cruzadas (gema del color tema en cada guarda)."""
    g = _grid()
    for y, row in enumerate(T_SWORD):                              # la de atras: espejada
        for x, ch in enumerate(row):
            if ch != ".":
                g[y][15 - x] = ch
    for y, row in enumerate(T_SWORD):
        for x, ch in enumerate(row):
            if ch != ".":
                g[y][x] = ch
    return g


def _g_orb():
    """DAÑO MAGICO: orbe arcano del color tema, sombreado por bloques (luz arriba-izq.), brillo blanco y 3 destellos."""
    g = _grid()
    cx, cy, r = 7.5, 8.5, 5.6
    for y in range(16):
        for x in range(16):
            dx, dy = x - cx, y - cy
            if math.hypot(dx, dy) > r:
                continue
            v = -(dx + dy) / (r * 1.414)                            # -1 (abajo-der.) .. 1 (arriba-izq.)
            g[y][x] = "H" if v > 0.5 else "L" if v > 0.18 else "M" if v > -0.3 else "D" if v > -0.62 else "K"
    _put(g, 5, 6, "W"); _put(g, 6, 6, "W"); _put(g, 5, 7, "W")
    for sx, sy in ((2, 2), (13, 2)):                                 # destellos en cruz
        _put(g, sx, sy, "W")
        for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            _put(g, sx + ax, sy + ay, "H")
    _put(g, 14, 13, "W")
    return g


def _g_burst():
    """DAÑO CRITICO: estallido de 8 puntas del color tema (centro blanco-caliente) con un "!" oscuro."""
    g = _grid()
    cx, cy = 7.5, 7.5
    for y in range(16):
        for x in range(16):
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            spike = abs(math.cos(4 * math.atan2(dy, dx))) ** 3
            rmax = 3.6 + 4.3 * spike
            if d > rmax:
                continue
            k = d / rmax
            lit = -(dx + dy) / (d + 0.01)
            if k < 0.42:
                ch = "W" if d < 1.6 else "H"
            elif k < 0.75:
                ch = "L" if lit > -0.3 else "M"
            else:
                ch = "M" if lit > 0.2 else "D" if lit > -0.6 else "K"
            g[y][x] = ch
    for y in (4, 5, 6, 7, 8):                                       # "!" del golpe critico
        _put(g, 7, y, "K"); _put(g, 8, y, "K")
    _put(g, 7, 10, "K"); _put(g, 8, 10, "K")
    return g


def _from_rows(rows):
    for r in rows:
        assert len(r) == 16 and len(rows) == 16, r                 # grilla nativa 16x16 exacta
    return [list(r) for r in rows]


CARD_ART = {"hp": lambda: _from_rows(T_HEART), "dmg": lambda: _from_rows(T_SWORD), "crit": _g_target,
            "phys": lambda: _from_rows(T_AXE), "mag": _g_orb, "critx": _g_burst,
            "regen": lambda: _from_rows(T_REGEN), "mana": lambda: _from_rows(T_DROP), "mregen": lambda: _from_rows(T_MREGEN),
            "spd": _g_speed, "aspd": _g_frenzy, "res": lambda: _from_rows(T_LEAF), "arm": lambda: _from_rows(T_SHIELD),
            "ignite": lambda: _from_rows(T_FLAME), "frost": _g_frost, "storm": lambda: _from_rows(T_BOLT),
            "vamp": lambda: _from_rows(T_FANG)}
CARD_ICONS = CARD_ART                    # (nombre viejo, por compatibilidad)


def _grey(c):
    v = int(c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11)
    return (v * 3 // 4 + 20, v * 3 // 4 + 22, v * 3 // 4 + 30)


def card_art16(k, col):
    """Arte 16x16 (sin acabado) de la carta k con su color tema."""
    pal = dict(_FIXED)
    pal.update({"H": _ramp(col, 0.62), "L": _ramp(col, 0.30), "M": tuple(col), "D": _ramp(col, -0.38),
                "K": _ramp(col, -0.62)})
    if k == "storm":
        pal.update(_BOLT_PAL)
    a = _new()
    for y, row in enumerate(CARD_ART[k]()):
        for x, ch in enumerate(row):
            if ch in pal:
                a.set_at((x, y), pal[ch])
    return a


def card_px(k, col, scale=4, grey=False):
    """Icono FINAL de la carta: arte 16x16 + acabado del juego (contorno de 1 pixel de arte) + sombra de pixel en el
    piso, ampliado x scale (ENTERO). grey = apagado (carta sin subir). Cacheado."""
    key = ("card", k, tuple(col), scale, grey)
    s = _cache.get(key)
    if s is not None:
        return s
    art = pixel_enhance(card_art16(k, col), outline=True, shade=False)      # 18x18
    w, h = art.get_size()
    out = pygame.Surface((w, h + 2), pygame.SRCALPHA)
    bb = art.get_bounding_rect()
    sw = max(4, int(bb.w * 0.6))                                             # sombra proyectada (1 pixel de arte)
    out.fill((0, 0, 0, 80), (bb.x + (bb.w - sw) // 2, bb.bottom, sw, 1))
    out.fill((0, 0, 0, 45), (bb.x + (bb.w - sw) // 2 - 1, bb.bottom + 1, sw + 2, 1))
    out.blit(art, (0, 0))
    if grey:
        px = pygame.PixelArray(out)
        for x in range(w):
            for y in range(h + 2):
                c = out.unmap_rgb(px[x, y])
                if c.a > 0:
                    g_ = _grey((c.r, c.g, c.b))
                    px[x, y] = (g_[0], g_[1], g_[2], c.a)
        del px
    s = _cache[key] = pygame.transform.scale(out, (out.get_width() * scale, out.get_height() * scale))
    return s


def blit_card(surf, k, col, cx, cy, scale=4, grey=False):
    """Dibuja el icono de la carta CENTRADO (por su contenido real) en (cx, cy), alineado a la grilla de pixeles."""
    ic = card_px(k, col, scale, grey)
    surf.blit(ic, (int(cx) - ic.get_width() // 2, int(cy) - ic.get_height() // 2))
