"""CUEVA DEL BOSQUE: la PRIMERA MAZMORRA del juego (detras de la alcaldia, siguiendo el sendero hacia el bosque).

Recorrido (de la entrada al pozo):
  A  Boca de la cueva .......... murcielagos + cofre
  B  Nido de arañas ............ arañas mutantes + telarañas + cofre
  C  Gruta del lago ............ murcielagos y una araña + cofre
  D  Foso de las serpientes .... serpientes + cofre
  E  Cripta .................... esqueletos (pegan y tiran huesos) + 2 cofres
  F  Arena de BaBOUSS .......... babosa gigante rodeada de gnomos (jefe)
  G  Pasillo de salida -> sala circular con la CUERDA que sube al POZO del pueblo gnomo.

Todo es pixel art propio (sin PNG): enemigos, jefe, cofres, cuerda y el mapa (celdas de 16 px = 8x8 de arte).
Persistencia (G.flags): "cave_chests" (cofres abiertos), "babouss_dead". Mision: "cueva" (la da el Viejo Pescador
al decirte que no tenes nivel para el barco) y "baba" (llevarle la Botella con baba venenosa, item "zbb").

MOCO PEGAJOSO: si un escupitajo de BaBouss te pega, quedas PEGADO (Player.goo): moco verde en la pantalla y hay que
apretar ESPACIO muchas veces: cada salto es un poco mas alto hasta despegarte. BaBouss se rie cada vez que te ve
atrapado.
"""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G
from .settings import S
from .entities import (Proj, Drop, DmgText, Spark, Ring, Puff, Banner, Warn, Shatter, Debris, burst, hit_enemy,
                       Boss, AIM_H)
from .world import World, Obj

CELL = 16
W_, H_ = 2600, 1600
GW, GH = W_ // CELL, H_ // CELL

# (id, cx, cy, rx, ry)
ROOMS = (("A", 300, 1360, 210, 150), ("B", 880, 1300, 220, 160), ("C", 880, 680, 260, 190),
         ("D", 1560, 660, 230, 180), ("E", 1640, 1260, 280, 170), ("F", 2180, 680, 300, 250),
         ("G", 2380, 180, 100, 90))
# pasillos (x0, y0, x1, y1, ancho)
CORRS = ((300, 1360, 300, 1548, 84), (480, 1330, 700, 1330, 72), (880, 1140, 880, 860, 72),
         (1130, 640, 1360, 640, 72), (1560, 830, 1560, 1100, 72), (1900, 1250, 2120, 1250, 76),
         (2120, 1250, 2120, 920, 76), (2380, 520, 2380, 250, 64))
ENTRY = (300, 1440)                       # donde aparecés al entrar desde el bosque
EXIT_MOUTH = (300, 1520)                  # boca de la cueva (E: salir al bosque)
ARENA = (2180, 680)
ARENA_GATE = (2078, 928, 84, 34)          # derrumbe que cierra la arena al empezar la pelea
EXIT_GATE = (2344, 430, 72, 44)           # roca que tapa el pasillo de salida hasta vencer a BaBouss
ROPE = (2380, 150)
ARENA_SAFE = (2130, 800)
BOSS_TEST = (2120, 1010)                  # consola /ir babouss: en el pasillo, justo antes de la entrada a la arena                  # punto seguro dentro de la arena (por si hay que acomodar al heroe)


def in_arena(x, y):
    """True si (x, y) esta BIEN ADENTRO de la arena de BaBouss: dentro del 75 % del ovalo y al menos 90 px por
    encima del derrumbe de la entrada (asi la pelea y el cierre nunca arrancan con el heroe en el pasillo)."""
    cx, cy = ARENA
    return ((x - cx) / 300.0) ** 2 + ((y - cy) / 250.0) ** 2 < 0.75 and y < ARENA_GATE[1] - 90

PAL = dict(rock=(46, 40, 52), rock_d=(30, 26, 36), rock_l=(78, 68, 86), face=(70, 60, 74), face_l=(104, 92, 106),
           face_d=(48, 40, 52), floor=(84, 70, 60), floor_d=(68, 56, 50), floor_l=(102, 88, 74), moss=(70, 96, 58))

# ---------------------------------------------------------------- MAPA (celdas)
_grid = []


def grid():
    """bytearray GW x GH: 1 = piso (caminable), 0 = roca. Bordes organicos (ruido determinista)."""
    if _grid:
        return _grid[0]
    rnd = random.Random(1311)
    g = bytearray(GW * GH)
    jit = [rnd.uniform(-0.09, 0.09) for _ in range(GW * GH)]
    for gy in range(GH):
        for gx in range(GW):
            x, y = gx * CELL + 8, gy * CELL + 8
            j = jit[gy * GW + gx]
            ok = False
            for _id, cx, cy, rx, ry in ROOMS:
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0 + j:
                    ok = True
                    break
            if not ok:
                for x0, y0, x1, y1, wd in CORRS:
                    dx, dy = x1 - x0, y1 - y0
                    L2 = dx * dx + dy * dy or 1
                    k = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2))
                    qx, qy = x0 + dx * k, y0 + dy * k
                    if (x - qx) ** 2 + (y - qy) ** 2 <= (wd / 2.0 * (1 + j)) ** 2:
                        ok = True
                        break
            g[gy * GW + gx] = 1 if ok else 0
    _grid.append(g)
    return g


def floor_at(x, y):
    gx, gy = int(x // CELL), int(y // CELL)
    if not (0 <= gx < GW and 0 <= gy < GH):
        return False
    return grid()[gy * GW + gx] == 1


_map = {}


def _tile(kind, v):
    """Baldosa de 8x8 de arte. kind: floor | wall | face | shade."""
    key = (kind, v)
    t = _map.get(key)
    if t is not None:
        return t
    rnd = random.Random(hash(key) & 0xffff)
    a = pygame.Surface((8, 8))
    if kind == "wall":
        a.fill(PAL["rock_d"])
        for _ in range(5):
            a.set_at((rnd.randrange(8), rnd.randrange(8)), PAL["rock"])
        a.set_at((rnd.randrange(8), rnd.randrange(8)), PAL["rock_l"])
    elif kind == "face":                                                 # cara de la roca vista de frente (3/4)
        a.fill(PAL["face"])
        pygame.draw.line(a, PAL["face_l"], (0, 0), (7, 0))
        for _ in range(4):
            x0 = rnd.randrange(7)
            y0 = rnd.randrange(2, 7)
            a.set_at((x0, y0), PAL["face_d"])
            a.set_at((x0 + 1, y0), PAL["face_d"])
        a.set_at((rnd.randrange(8), rnd.randrange(1, 4)), PAL["face_l"])
        pygame.draw.line(a, PAL["face_d"], (0, 7), (7, 7))
    else:
        a.fill(PAL["floor"])
        for _ in range(6):
            a.set_at((rnd.randrange(8), rnd.randrange(8)), PAL["floor_d"])
        for _ in range(2):
            a.set_at((rnd.randrange(8), rnd.randrange(8)), PAL["floor_l"])
        if v == 3:
            a.set_at((rnd.randrange(8), rnd.randrange(8)), PAL["moss"])
        if kind == "shade":                                               # piso al pie de una pared: sombra
            sh = pygame.Surface((8, 3), pygame.SRCALPHA)
            sh.fill((10, 6, 14, 120))
            a.blit(sh, (0, 0))
    _map[key] = a
    return a


def cave_map():
    """Mapa entero (W_ x H_), pre-armado UNA vez: piso, paredes de roca con su cara frontal, decorados de suelo."""
    m = _map.get("full")
    if m is not None:
        return m
    g = grid()
    art = pygame.Surface((W_ // 2, H_ // 2))
    rnd = random.Random(77)
    for gy in range(GH):
        for gx in range(GW):
            fl = g[gy * GW + gx]
            below = g[(gy + 1) * GW + gx] if gy + 1 < GH else 0
            above = g[(gy - 1) * GW + gx] if gy > 0 else 0
            if fl:
                kind = "shade" if not above else "floor"
                art.blit(_tile(kind, rnd.randrange(4)), (gx * 8, gy * 8))
            elif below:
                art.blit(_tile("face", rnd.randrange(3)), (gx * 8, gy * 8))
            else:
                art.blit(_tile("wall", rnd.randrange(3)), (gx * 8, gy * 8))
                if gx > 0 and g[gy * GW + gx - 1]:                               # canto de la roca junto al piso
                    pygame.draw.line(art, PAL["rock_l"], (gx * 8, gy * 8), (gx * 8, gy * 8 + 7))
                if gx + 1 < GW and g[gy * GW + gx + 1]:
                    pygame.draw.line(art, PAL["rock"], (gx * 8 + 7, gy * 8), (gx * 8 + 7, gy * 8 + 7))
    # decorados de suelo (en el arte)
    for cx, cy in ((800, 1260), (960, 1340), (1010, 1240), (760, 1350)):           # telarañas (nido)
        _web(art, cx // 2, cy // 2, rnd)
    pygame.draw.ellipse(art, (34, 58, 76), (780 // 2, 600 // 2, 200 // 2, 90 // 2))   # lago de la gruta
    pygame.draw.ellipse(art, (52, 92, 112), (790 // 2, 606 // 2, 180 // 2, 70 // 2))
    pygame.draw.line(art, (120, 170, 190), (820 // 2, 624 // 2), (880 // 2, 624 // 2))
    for _ in range(26):                                                            # huesos sueltos (cripta y arena)
        x, y = (rnd.uniform(1400, 1900), rnd.uniform(1150, 1380)) if rnd.random() < 0.6 else \
            (rnd.uniform(1940, 2420), rnd.uniform(500, 880))
        if floor_at(x, y):
            _bone_decal(art, int(x // 2), int(y // 2), rnd)
    for _ in range(40):                                                            # baba seca en la arena
        x, y = rnd.uniform(1940, 2420), rnd.uniform(470, 900)
        if floor_at(x, y):
            pygame.draw.ellipse(art, (76, 104, 56), (int(x // 2), int(y // 2), rnd.randint(4, 9), rnd.randint(2, 4)))
    m = _map["full"] = px_up(art).convert()
    return m


def _web(a, x, y, rnd):
    """TELARAÑA de piso en la grilla de arte: 8 rayos y 3 anillos de hilo claro, cada hilo con su pixel de sombra
    debajo (luz arriba-izquierda, como todo). Sin lineas de pantalla."""
    hi, lo = (206, 202, 212), (96, 88, 104)
    rays = [(round(math.cos(k * math.pi / 4) * 16), round(math.sin(k * math.pi / 4) * 10)) for k in range(8)]
    for dx, dy in rays:
        pygame.draw.line(a, lo, (x, y + 1), (x + dx, y + dy + 1))
    for r_ in (5, 10, 15):
        pygame.draw.lines(a, lo, True, [(x + round(dx * r_ / 16.0), y + round(dy * r_ / 16.0) + 1) for dx, dy in rays])
    for dx, dy in rays:
        pygame.draw.line(a, hi, (x, y), (x + dx, y + dy))
    for r_ in (5, 10, 15):
        pygame.draw.lines(a, hi, True, [(x + round(dx * r_ / 16.0), y + round(dy * r_ / 16.0)) for dx, dy in rays])
    a.set_at((x, y), (236, 232, 240))


def _bone_decal(a, x, y, rnd):
    c, d = (214, 206, 182), (150, 142, 120)
    if rnd.random() < 0.3:                                                 # calavera
        pygame.draw.rect(a, c, (x, y, 4, 3))
        a.set_at((x + 1, y + 1), d); a.set_at((x + 2, y + 1), d)
        pygame.draw.line(a, d, (x, y + 3), (x + 3, y + 3))
    else:
        L = rnd.randint(4, 7)
        pygame.draw.line(a, c, (x, y), (x + L, y))
        a.set_at((x, y - 1), c); a.set_at((x + L, y - 1), c); a.set_at((x, y + 1), d); a.set_at((x + L, y + 1), d)


# ---------------------------------------------------------------- ARTE de los bichos (8x de arte -> x PX)
OUT = (18, 16, 21)
_art = {}


def _finish(a, key, flip, skip=()):
    """Cierre COMUN de todo el arte de la cueva: margen de 1 px, contorno oscuro de 1 px de arte (como los mobs del
    juego) y escala entera x PX (vecino mas cercano). Asi todo comparte grosor de contorno y tamaño de pixel."""
    b = pygame.Surface((a.get_width() + 2, a.get_height() + 2), pygame.SRCALPHA)
    b.blit(a, (1, 1))
    outline_art(b, OUT, skip)
    sp = px_up(b)
    if flip:
        sp = pygame.transform.flip(sp, True, False)
    _art[key] = sp
    return sp


def spider_art(f, flip=False, atk=False):
    """ARAÑA MUTANTE de perfil 3/4 (mismo estilo que orcos y gnomos: 3 tonos y contorno oscuro de 1 px de arte).
    Silueta clara de araña: 8 patas articuladas que ARQUEAN por encima del cuerpo (rodilla arriba, pata fina que
    baja al piso), las del lado de atras mas oscuras; abdomen grande atras con franjas verdes TOXICAS y brillo;
    cabeza adelante con 2 pares de ojos rojos y colmillos. Las patas alternan en 2 cuadros. atk = se encabrita:
    levanta el par de adelante antes de saltar. Mira a la derecha."""
    key = ("spider", f % 2, flip, atk)
    if key in _art:
        return _art[key]
    a = pygame.Surface((30, 19), pygame.SRCALPHA)
    LB, LBk = (74, 54, 86), (96, 72, 108)                     # patas de atras: pata / rodilla
    LF, LFk = (132, 104, 146), (176, 150, 186)                # patas de adelante: pata / rodilla
    B, BL, BD = (100, 58, 122), (146, 100, 166), (64, 34, 80)
    TX, TXL = (120, 210, 60), (196, 252, 126)
    bx0, by0 = 3, 8                                           # abdomen
    hx0 = 15                                                  # cabeza
    # (cadera x, rodilla x, pie x) para cada pata; el par 3 es el de adelante
    legs = ((12, 8, 3), (13, 11, 8), (15, 18, 20), (16, 22, 27))

    def leg(i, back):
        hipx, kx, fx_ = legs[i]
        step = (i + f + (0 if back else 1)) % 2
        ky = 2 + step + (1 if back else 0)
        fy = 18 - step
        if atk and i == 3 and not back:
            ky, fx_, fy = 0, 25, 8                            # se encabrita
        col, kc = (LB, LBk) if back else (LF, LFk)
        if back:
            kx, fx_ = kx + 1, fx_ + 1
        pygame.draw.line(a, col, (hipx, 11), (kx, ky))
        pygame.draw.line(a, col, (kx, ky), (fx_, fy))
        a.set_at((kx, ky), kc)

    for i in range(4):
        leg(i, True)
    pygame.draw.ellipse(a, BD, (bx0, by0, 13, 10))            # abdomen
    pygame.draw.ellipse(a, B, (bx0, by0, 12, 8))
    pygame.draw.ellipse(a, BL, (bx0 + 2, by0 + 1, 5, 2))
    for x in (bx0 + 3, bx0 + 6, bx0 + 9):
        pygame.draw.line(a, TX, (x, by0 + 3), (x - 1, by0 + 6))
    a.set_at((bx0 + 3, by0 + 3), TXL)
    pygame.draw.ellipse(a, BD, (hx0 - 1, 10, 8, 7))           # cabeza
    pygame.draw.ellipse(a, B, (hx0 - 1, 10, 7, 6))
    pygame.draw.line(a, BL, (hx0, 11), (hx0 + 3, 11))
    for ex, ey in ((hx0 + 3, 12), (hx0 + 5, 12), (hx0 + 4, 13), (hx0 + 6, 13)):
        a.set_at((ex, ey), (255, 64, 52))
    a.set_at((hx0 + 3, 12), (255, 206, 190))
    a.set_at((hx0 + 5, 16), (236, 228, 210)); a.set_at((hx0 + 6, 17), (236, 228, 210))    # colmillos
    for i in range(4):
        leg(i, False)
    return _finish(a, key, flip)


def bat_art(f, flip=False):
    """MURCIELAGO: cuerpito marron, orejas, ojos rojos; alas arriba / abajo (2 cuadros)."""
    key = ("bat", f % 2, flip)
    if key in _art:
        return _art[key]
    a = pygame.Surface((22, 12), pygame.SRCALPHA)
    WG, WD, BD = (70, 52, 66), (48, 34, 46), (96, 70, 60)
    if f % 2 == 0:
        pygame.draw.polygon(a, WG, ((10, 5), (1, 1), (3, 5), (1, 7)))
        pygame.draw.polygon(a, WG, ((12, 5), (21, 1), (19, 5), (21, 7)))
        pygame.draw.line(a, WD, (2, 2), (9, 5)); pygame.draw.line(a, WD, (20, 2), (13, 5))
    else:
        pygame.draw.polygon(a, WG, ((10, 5), (1, 10), (4, 7), (2, 6)))
        pygame.draw.polygon(a, WG, ((12, 5), (21, 10), (18, 7), (20, 6)))
        pygame.draw.line(a, WD, (2, 9), (9, 6)); pygame.draw.line(a, WD, (20, 9), (13, 6))
    pygame.draw.ellipse(a, BD, (8, 3, 6, 7))
    a.set_at((9, 2), BD); a.set_at((12, 2), BD)                                 # orejas
    a.set_at((10, 5), (255, 60, 60)); a.set_at((12, 5), (255, 60, 60))
    a.set_at((10, 8), (230, 220, 210))
    return _finish(a, key, flip)


def snake_art(f, flip=False):
    """SERPIENTE: cuerpo verde oliva con panza amarilla en S (ondula en 2 cuadros), cabeza con ojo y lengua."""
    key = ("snake", f % 2, flip)
    if key in _art:
        return _art[key]
    a = pygame.Surface((28, 12), pygame.SRCALPHA)
    G_, GL, Y = (88, 128, 52), (130, 170, 70), (214, 196, 90)
    ph = f % 2 * math.pi
    for x in range(2, 21):
        y = 6 + round(math.sin(x * 0.55 + ph) * 2.2)
        r = 1 if x < 6 else 2
        pygame.draw.circle(a, G_, (x, y), r)
        if x % 3 == 0:
            a.set_at((x, y - 1), GL)
        if x % 4 == 1 and r > 1:
            a.set_at((x, y + 1), Y)
    hy = 6 + round(math.sin(21 * 0.55 + ph) * 2.2)
    pygame.draw.ellipse(a, G_, (20, hy - 3, 6, 5))
    a.set_at((22, hy - 2), GL)
    a.set_at((23, hy - 1), (250, 230, 80))
    a.set_at((26, hy), (210, 40, 60)); a.set_at((27, hy - 1), (210, 40, 60)); a.set_at((27, hy + 1), (210, 40, 60))
    return _finish(a, key, flip)


def skeleton_art(f, atk=False, flip=False):
    """ESQUELETO con espada oxidada: craneo, costillas, pelvis y piernas que caminan (2 cuadros); atk = brazo con
    la espada hacia adelante."""
    key = ("skel", f % 2, atk, flip)
    if key in _art:
        return _art[key]
    a = pygame.Surface((16, 24), pygame.SRCALPHA)
    BN, BD, EY = (230, 224, 202), (168, 160, 136), (30, 20, 26)
    pygame.draw.rect(a, BN, (5, 0, 6, 5))                                       # craneo
    a.set_at((6, 2), EY); a.set_at((9, 2), EY); a.set_at((7, 2), EY); a.set_at((10, 2), (200, 40, 40))
    pygame.draw.line(a, BD, (6, 5), (9, 5))
    pygame.draw.line(a, BN, (7, 6), (7, 13))                                    # columna
    for y in (8, 10, 12):                                                       # costillas
        pygame.draw.line(a, BN, (5, y), (10, y))
    pygame.draw.line(a, BD, (5, 14), (10, 14))                                  # pelvis
    st = 1 if f % 2 else -1
    pygame.draw.line(a, BN, (6, 15), (6 + st, 21)); pygame.draw.line(a, BN, (9, 15), (9 - st, 21))
    a.set_at((6 + st, 22), BD); a.set_at((9 - st, 22), BD)
    pygame.draw.line(a, BN, (5, 8), (4, 13))                                    # brazo de atras
    if atk:
        pygame.draw.line(a, BN, (10, 8), (13, 9))
        pygame.draw.line(a, (150, 96, 60), (13, 7), (15, 4))                    # espada hacia adelante
        pygame.draw.line(a, (176, 170, 160), (13, 9), (15, 9))
        pygame.draw.line(a, (176, 170, 160), (14, 8), (15, 7))
    else:
        pygame.draw.line(a, BN, (10, 8), (11, 13))
        pygame.draw.line(a, (176, 170, 160), (12, 4), (12, 13))                 # espada en reposo
        pygame.draw.line(a, (120, 82, 50), (11, 13), (13, 13))
    return _finish(a, key, flip)


def white_of(sp):
    w_ = sp.copy()
    w_.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    return w_


# ---------------------------------------------------------------- ENEMIGOS de la cueva
TYPES = {
    "arana": dict(n="Araña mutante", hp=48, dmg=11, spd=118, r=12, xp=16, gold=(2, 6), h=30),
    "murcielago": dict(n="Murciélago", hp=24, dmg=8, spd=150, r=10, xp=10, gold=(1, 4), h=40),
    "serpiente": dict(n="Serpiente", hp=58, dmg=13, spd=92, r=12, xp=18, gold=(3, 7), h=22),
    "esqueleto": dict(n="Esqueleto", hp=85, dmg=16, spd=72, r=12, xp=26, gold=(4, 9), h=46),
}


class BoneShot(Proj):
    """Hueso revoleado por un esqueleto (gira, pixel art)."""

    def draw(self, s, ox, oy):
        sp = bone_art(int(self.spin / (math.pi / 4)) % 4)
        shadow(s, self.x - ox - 6, self.y - oy - 3, 12, 5, 80)
        s.blit(sp, (int(self.x - ox - sp.get_width() / 2) // 2 * 2, int(self.y - oy - self.h - sp.get_height() / 2) // 2 * 2))


def bone_art(o):
    """Hueso girando (arte 9x9, 4 orientaciones de 45 grados): cana de 2 tonos y nudos en las puntas."""
    key = ("bone", o)
    if key in _art:
        return _art[key]
    a = pygame.Surface((9, 9), pygame.SRCALPHA)
    BN, BD = (234, 228, 206), (168, 160, 136)
    ends = (((1, 4), (7, 4)), ((2, 6), (6, 2)), ((4, 1), (4, 7)), ((2, 2), (6, 6)))[o]
    pygame.draw.line(a, BN, ends[0], ends[1])
    for ex, ey in ends:
        pygame.draw.rect(a, BN, (ex - 1, ey - 1, 2, 2))
        a.set_at((ex, ey), BD)
    return _finish(a, key, False)


class CaveMob:
    """Bicho de la cueva (contrato de enemigo: kind, x, y, r, hp/maxhp, alive, hurt, ignite, stun, slow_t, root_t,
    facing, vis_h, frame). IA: deambula cerca de su sala; si te ve (vision 260 px) te persigue por el GPS de la
    zona (World.nav_dir) y ataca con un aviso claro."""
    minion = False

    def __init__(self, kind, x, y):
        t = TYPES[kind]
        self.kind, self.x, self.y, self.t = kind, x, y, dict(t, sprite=None)
        self.home = (x, y)
        self.hp = self.maxhp = float(t["hp"])
        self.dmg, self.spd, self.r = t["dmg"], t["spd"], t["r"]
        self.vis_h = t["h"]
        self.alive = True
        self.stun = self.slow_t = self.root_t = self.burn = self.burn_dps = 0.0
        self.flash = 0.0
        self.vx = self.vy = 0.0
        self.facing = 1
        self.anim = random.uniform(0, 4)
        self.aggro = False
        self.cd = random.uniform(0.6, 1.4)
        self.state, self.st = "move", 0.0
        self.dir = (0.0, 0.0)
        self.wander_a = random.uniform(0, math.tau)
        self.frame = None
        self.ghost = 1.0
        self.hit_done = False
        self.fly = random.uniform(0, 6)

    # --- contrato con el combate del jugador
    def ignite(self, dps, secs):
        self.burn_dps, self.burn = dps, secs

    def hurt(self, w, amount, crit, dx, dy):
        if not self.alive:
            return
        self.hp -= amount
        self.flash = 0.14
        self.aggro = True
        self.stun = 0.16
        self.vx, self.vy = dx * 240, dy * 240
        if self.state in ("wind", "pounce"):
            self.state, self.st = "move", 0.0
        if self.hp <= 0:
            self.die(w)

    def die(self, w):
        if not self.alive:
            return
        self.alive = False
        sfx("kill")
        w.on_kill(self)

    # --- bucle
    def update(self, dt, w):
        p = w.player
        self.flash -= dt
        self.anim += dt * (7 if self.kind != "murcielago" else 12)
        self.fly += dt
        if self.burn > 0:
            self.burn -= dt
            self.hp -= self.burn_dps * dt
            if self.hp <= 0:
                self.die(w)
                return
        self.slow_t -= dt
        self.root_t -= dt
        self.cd -= dt
        if self.stun > 0:
            self.stun -= dt
            w.move(self, self.vx * dt, self.vy * dt)
            k_ = math.exp(-dt * 10)
            self.vx *= k_
            self.vy *= k_
            return
        d = dist(self.x, self.y, p.x, p.y)
        if not self.aggro and p.alive and d < 260 and p.invis <= 0 and w.los(self.x, self.y, p.x, p.y, 4):
            self.aggro = True
            w.fx.append(DmgText(self.x, self.y - self.vis_h - 10, "!", False, (255, 220, 120)))
        spd = self.spd * (0.5 if self.slow_t > 0 else 1.0) * (0 if self.root_t > 0 else 1)
        nx, ny = norm(p.x - self.x, p.y - self.y)
        if self.aggro and p.alive:
            fd = None
            if not w.los(self.x, self.y, p.x, p.y, self.r):
                fd = w.nav_dir(self.x, self.y, self.r)
            cx, cy = fd if fd else (nx, ny)
        else:                                                          # deambula cerca de su casa
            self.wander_a += random.uniform(-1.5, 1.5) * dt
            hx, hy = self.home
            cx, cy = norm(math.cos(self.wander_a) + (hx - self.x) / 160.0, math.sin(self.wander_a) + (hy - self.y) / 160.0)
            spd *= 0.35
        getattr(self, "ai_" + self.kind)(dt, w, p, d, cx, cy, nx, ny, spd)

    def _go(self, w, cx, cy, spd, dt):
        if cx:
            self.facing = 1 if cx > 0 else -1
        w.move(self, cx * spd * dt, cy * spd * dt)

    def ai_arana(self, dt, w, p, d, cx, cy, nx, ny, spd):
        """ARAÑA: corre en zigzag y SALTA encima (aviso: se agacha temblando, despues el salto)."""
        if self.state == "wind":
            self.st -= dt
            if self.st <= 0:
                self.state, self.st = "pounce", 0.28
                self.dir = (nx, ny)
                self.hit_done = False
                sfx("swing")
            return
        if self.state == "pounce":
            self.st -= dt
            self._go(w, self.dir[0], self.dir[1], 380, dt)
            if not self.hit_done and dist(self.x, self.y, p.x, p.y) < self.r + p.r + 6:
                self.hit_done = True
                p.hurt(w, self.dmg, self.dir[0], self.dir[1], src=self)
            if self.st <= 0:
                self.state, self.cd = "move", random.uniform(1.0, 1.6)
            return
        if self.aggro and 40 < d < 170 and self.cd <= 0:
            self.state, self.st = "wind", 0.38
            self.dir = (nx, ny)
            w.fx.append(Warn(self.x, self.y, 22, 0.38))
            return
        zig = math.sin(self.anim * 0.6) * 0.5 if self.aggro else 0
        self._go(w, cx - cy * zig, cy + cx * zig, spd, dt)

    def ai_murcielago(self, dt, w, p, d, cx, cy, nx, ny, spd):
        """MURCIELAGO: aleteo erratico; se lanza en picada y se aleja."""
        if self.state == "pounce":
            self.st -= dt
            self._go(w, self.dir[0], self.dir[1], 330, dt)
            if not self.hit_done and dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8:
                self.hit_done = True
                p.hurt(w, self.dmg, self.dir[0], self.dir[1], src=self)
            if self.st <= 0:
                self.state, self.st = "flee", 0.6
            return
        if self.state == "flee":
            self.st -= dt
            self._go(w, -nx + math.sin(self.fly * 5) * 0.6, -ny + math.cos(self.fly * 5) * 0.6, spd * 0.9, dt)
            if self.st <= 0:
                self.state, self.cd = "move", random.uniform(0.8, 1.6)
            return
        if self.aggro and d < 190 and self.cd <= 0:
            self.state, self.st = "pounce", 0.42
            self.dir = (nx, ny)
            self.hit_done = False
            return
        self._go(w, cx + math.sin(self.fly * 6) * 0.7, cy + math.cos(self.fly * 4.3) * 0.7, spd, dt)

    def ai_serpiente(self, dt, w, p, d, cx, cy, nx, ny, spd):
        """SERPIENTE: repta ondulando; se enrosca (aviso) y lanza un mordisco largo."""
        if self.state == "wind":
            self.st -= dt
            if self.st <= 0:
                self.state, self.st = "pounce", 0.2
                self.dir = (nx, ny)
                self.hit_done = False
                sfx("swing")
            return
        if self.state == "pounce":
            self.st -= dt
            self._go(w, self.dir[0], self.dir[1], 300, dt)
            if not self.hit_done and dist(self.x, self.y, p.x, p.y) < self.r + p.r + 10:
                self.hit_done = True
                p.hurt(w, self.dmg, self.dir[0], self.dir[1], src=self)
                p.wet_t = max(getattr(p, "wet_t", 0.0), 1.2)              # veneno: te deja lento un rato
                w.fx.append(DmgText(p.x, p.y - 60, "¡Veneno!", False, (150, 240, 90)))
            if self.st <= 0:
                self.state, self.cd = "move", random.uniform(1.0, 1.5)
            return
        if self.aggro and d < 110 and self.cd <= 0:
            self.state, self.st = "wind", 0.42
            w.fx.append(Warn(self.x, self.y, 20, 0.42))
            return
        wig = math.sin(self.anim * 0.8) * 0.45
        self._go(w, cx - cy * wig, cy + cx * wig, spd, dt)

    def ai_esqueleto(self, dt, w, p, d, cx, cy, nx, ny, spd):
        """ESQUELETO: camina hacia vos y pega con la espada (aviso); de lejos te revolea huesos."""
        if self.state == "wind":
            self.st -= dt
            if self.st <= 0:
                self.state, self.st = "swing", 0.2
                sfx("swing")
                if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 26:
                    p.hurt(w, self.dmg, nx, ny, src=self)
            return
        if self.state == "swing":
            self.st -= dt
            if self.st <= 0:
                self.state, self.cd = "move", random.uniform(0.9, 1.3)
            return
        if self.aggro and d < self.r + p.r + 22 and self.cd <= 0:
            self.state, self.st = "wind", 0.42
            self.facing = 1 if nx > 0 else -1
            return
        if self.aggro and 130 < d < 320 and self.cd <= 0 and w.los(self.x, self.y, p.x, p.y, 4) and random.random() < dt * 0.8:
            self.cd = 2.2
            pr = BoneShot(self.x, self.y, nx, ny, 250, self.dmg * 0.7, False, "rock", 6, 1.6, h=30)
            pr.owner = self
            w.projs.append(pr)
            sfx("swing")
            return
        self._go(w, cx, cy, spd, dt)

    # --- dibujo
    def sprite(self):
        f = int(self.anim) % 2
        fl = self.facing < 0
        k = self.kind
        if k == "arana":
            return spider_art(f, fl, self.state == "wind")
        if k == "murcielago":
            return bat_art(f, fl)
        if k == "serpiente":
            return snake_art(f, fl)
        return skeleton_art(f, self.state in ("wind", "swing"), fl)

    def draw(self, s, ox, oy):
        sp = self.sprite()
        self.frame = sp
        x, y = self.x - ox, self.y - oy
        lift = 0
        if self.kind == "murcielago":
            lift = 26 + round(math.sin(self.fly * 3) * 4)
        if self.state == "wind":                                            # aviso: tiembla y se agacha
            x += random.choice((-2, 0, 2))
        shadow(s, x - 12, y - 4, 24, 8, 90 if lift else 110)
        if self.flash > 0:
            sp = white_of(sp)
        bx = int(x - sp.get_width() / 2) // 2 * 2
        by = int(y - sp.get_height() - lift + 4) // 2 * 2
        s.blit(sp, (bx, by))
        if self.hp < self.maxhp:
            from .entities import mob_bar
            mob_bar(s, x, by - 8, 30, self.hp / self.maxhp)


# ---------------------------------------------------------------- COFRES
def chest_art(open_k=0.0):
    """COFRE DE BOTIN (arte 18x16, 3 cuadros nitidos: cerrado / entreabierto / abierto): tablas de roble en 3 tonos
    con juntas, 2 zunchos de hierro con remaches, cerradura de oro y, abierto, la tapa atras y el oro brillando."""
    f = 0 if open_k < 0.33 else (1 if open_k < 0.8 else 2)
    key = ("chest", f)
    if key in _art:
        return _art[key]
    a = pygame.Surface((18, 16), pygame.SRCALPHA)
    WL, WM, WD = (168, 112, 62), (132, 84, 44), (92, 56, 30)
    IL, ID = (150, 150, 164), (88, 88, 102)
    GD, GL = (214, 170, 60), (255, 230, 120)
    pygame.draw.rect(a, WM, (0, 8, 18, 8))                                   # caja
    pygame.draw.line(a, WL, (0, 8), (17, 8))
    pygame.draw.line(a, WD, (0, 15), (17, 15))
    pygame.draw.line(a, WD, (1, 12), (16, 12))                                # junta de tablas
    for x in (3, 14):                                                         # zunchos de hierro
        pygame.draw.line(a, IL, (x, 8), (x, 15))
        pygame.draw.line(a, ID, (x + 1, 8), (x + 1, 15))
        a.set_at((x, 10), ID); a.set_at((x, 13), ID)
    if f == 0:
        pygame.draw.rect(a, WM, (0, 2, 18, 6))                                # tapa abombada
        pygame.draw.line(a, WL, (1, 2), (16, 2))
        pygame.draw.line(a, WL, (0, 3), (0, 7))
        pygame.draw.line(a, WD, (0, 7), (17, 7))
        for x in (3, 14):
            pygame.draw.line(a, IL, (x, 2), (x, 7))
            pygame.draw.line(a, ID, (x + 1, 2), (x + 1, 7))
        pygame.draw.rect(a, GD, (8, 6, 2, 4)); a.set_at((8, 6), GL); a.set_at((9, 8), WD)   # cerradura
    elif f == 1:
        pygame.draw.rect(a, WM, (0, 1, 18, 5))
        pygame.draw.line(a, WL, (1, 1), (16, 1))
        pygame.draw.line(a, (255, 240, 170), (1, 7), (16, 7))                 # luz que se escapa
        for x in (3, 14):
            pygame.draw.line(a, IL, (x, 1), (x, 5))
    else:
        pygame.draw.rect(a, WD, (0, 0, 18, 5))                                # tapa abierta, atras
        pygame.draw.line(a, WM, (1, 1), (16, 1))
        for x in (3, 14):
            pygame.draw.line(a, ID, (x, 0), (x, 4))
        pygame.draw.rect(a, (58, 34, 20), (1, 5, 16, 3))
        for x, y in ((3, 6), (6, 5), (9, 6), (12, 5), (14, 6)):              # monedas
            a.set_at((x, y), GL); a.set_at((x + 1, y), GD)
    return _finish(a, key, False)


class LootChest(Obj):
    """Cofre de botin: E para abrir (la tapa se levanta, salen monedas, pociones y a veces un equipable). Queda
    abierto para siempre (G.flags["cave_chests"])."""

    def __init__(self, cid, x, y):
        super().__init__(x, y, None, 0, self.prompt_txt, self.on_e, 52, name="Cofre")
        self.cid = cid
        self.opened = cid in G.flags.get("cave_chests", [])
        self.k = 1.0 if self.opened else 0.0

    def prompt_txt(self):
        return "" if self.opened else "E: Abrir el cofre"

    def on_e(self, g):
        if self.opened:
            return None
        self.opened = True
        G.flags.setdefault("cave_chests", []).append(self.cid)
        sfx("door")
        w = g.world
        rnd = random.Random()
        gold = rnd.randint(20, 45)
        for i in range(4):
            w.drops.append(Drop(self.x, self.y + 6, "gold", gold // 4 + (1 if i < gold % 4 else 0)))
        w.drops.append(Drop(self.x, self.y + 6, rnd.choice(["p1", "p1", "p2", "p3"])))
        if rnd.random() < 0.5:
            w.drops.append(Drop(self.x, self.y + 6, rnd.choice(["x1", "x2", "x3"])))
        if rnd.random() < 0.35:
            pool = [k for k, v in D.ITEMS.items() if v.get("r") == "raro" and v.get("t") in ("w", "a", "r") and v.get("c") in ("", G.cls)]
            if pool:
                w.drops.append(Drop(self.x, self.y + 6, rnd.choice(pool)))
        for _ in range(8):
            w.fx.append(Spark(self.x, self.y - 16, (255, 226, 120), 120, 0.5, 3))
        G.save()
        return None

    def update(self, dt, w):
        if self.opened and self.k < 1.0:
            self.k = min(1.0, self.k + dt * 4)

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        sp = chest_art(self.k)
        shadow(s, x - 16, y - 6, 32, 10)
        s.blit(sp, (int(x - sp.get_width() / 2) // 2 * 2, int(y - sp.get_height() + 4) // 2 * 2))


# ---------------------------------------------------------------- decorados con cuerpo (ordenados por y)
def stalagmite_art(v):
    key = ("stal", v)
    if key in _art:
        return _art[key]
    h = (14, 18, 11)[v % 3]
    a = pygame.Surface((10, h + 1), pygame.SRCALPHA)
    for y in range(h):
        half = max(1, round(4 * (y + 1) / h))
        pygame.draw.line(a, PAL["face"], (5 - half, y), (5 + half - 1, y))
        a.set_at((5 - half, y), PAL["face_l"])
        a.set_at((5 + half - 1, y), PAL["face_d"])
    return _finish(a, key, False)


def crystal_art(v):
    key = ("crys", v)
    if key in _art:
        return _art[key]
    a = pygame.Surface((10, 14), pygame.SRCALPHA)
    C, CL, CD = ((90, 200, 220), (190, 250, 255), (50, 120, 160)) if v % 2 == 0 else ((170, 110, 230), (230, 200, 255), (110, 60, 160))
    pygame.draw.polygon(a, C, ((4, 1), (6, 4), (6, 13), (2, 13), (2, 4)))
    pygame.draw.polygon(a, CD, ((7, 6), (9, 8), (9, 13), (6, 13)))
    pygame.draw.line(a, CL, (3, 4), (3, 11))
    return _finish(a, key, False)


def torch_art(f):
    """ANTORCHA (arte 7x22, mismo contorno y escala que todo): palo de madera con vetas, cuenco de hierro con
    remaches y llama de 3 colores en 3 cuadros (sin pixeles sueltos de pantalla)."""
    key = ("torch", f % 3)
    if key in _art:
        return _art[key]
    a = pygame.Surface((7, 22), pygame.SRCALPHA)
    W1, W2, W3 = (130, 86, 48), (98, 62, 34), (70, 44, 26)
    pygame.draw.line(a, W1, (3, 10), (3, 21))
    pygame.draw.line(a, W2, (4, 10), (4, 21))
    a.set_at((3, 14), W3); a.set_at((4, 18), W3)
    pygame.draw.rect(a, (92, 88, 100), (1, 8, 5, 3))
    pygame.draw.line(a, (140, 136, 150), (1, 8), (5, 8))
    a.set_at((1, 10), (60, 56, 66)); a.set_at((5, 10), (60, 56, 66))
    Y, O, R = (255, 236, 140), (255, 168, 60), (220, 84, 40)
    flames = (((2, 1, 3, 7), (3, 4, 1, 3)), ((1, 2, 4, 6), (2, 4, 2, 3)), ((2, 0, 3, 8), (3, 3, 1, 4)))
    (ox_, oy_, ow, oh), (ix, iy, iw, ih) = flames[f % 3]
    pygame.draw.ellipse(a, R, (ox_, oy_, ow + 1, oh + 1))
    pygame.draw.ellipse(a, O, (ox_ + 1, oy_ + 1, max(1, ow - 1), max(1, oh - 1)))
    pygame.draw.rect(a, Y, (ix, iy, iw, ih))
    return _finish(a, key, False)


def torch_draw(s, x, y, t):
    sp = torch_art(int(t * 8))
    s.blit(sp, (int(x - sp.get_width() / 2) // 2 * 2, int(y - sp.get_height() + 2) // 2 * 2))


def tomb_art(v):
    key = ("tomb", v)
    if key in _art:
        return _art[key]
    a = pygame.Surface((12, 14), pygame.SRCALPHA)
    pygame.draw.rect(a, (110, 106, 118), (1, 3, 10, 11))
    pygame.draw.rect(a, (110, 106, 118), (2, 1, 8, 2))
    pygame.draw.line(a, (150, 146, 160), (2, 3), (2, 12))
    pygame.draw.line(a, (70, 66, 80), (6, 4), (6, 9)); pygame.draw.line(a, (70, 66, 80), (4, 6), (8, 6))
    if v % 2:
        a.set_at((9, 11), (40, 36, 44)); a.set_at((10, 12), (40, 36, 44))
    return _finish(a, key, False)


def boulder_art(w_px, h_px):
    key = ("boulder", w_px, h_px)
    if key in _art:
        return _art[key]
    aw, ah = w_px // 2, h_px // 2 + 8
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    rnd = random.Random(w_px * 31 + h_px)
    for i in range(7):
        r = rnd.randint(5, 9)
        cx, cy = rnd.randint(r, max(r, aw - r)), rnd.randint(ah - 2 * r, ah - r)
        pygame.draw.circle(a, PAL["face"], (cx, cy), r)
        pygame.draw.circle(a, PAL["face_l"], (cx - 2, cy - 2), max(1, r - 4))
        pygame.draw.circle(a, PAL["face"], (cx - 1, cy - 1), max(1, r - 5))
    return _finish(a, key, False)


def rope_art(sway):
    """CUERDA que cuelga del agujero de luz del pozo (arte 13x80): trenza de 2 tonos, nudo grueso abajo y la luz del
    dia arriba. sway -2..2 = se balancea (5 cuadros cacheados)."""
    key = ("rope", sway)
    if key in _art:
        return _art[key]
    a = pygame.Surface((13, 80), pygame.SRCALPHA)
    pygame.draw.ellipse(a, (240, 230, 190), (0, 0, 13, 6))
    pygame.draw.ellipse(a, (255, 252, 226), (3, 1, 7, 3))
    R1, R2 = (196, 160, 100), (150, 114, 66)
    for y in range(4, 74):
        dx = round(sway * (y - 4) / 70.0)
        a.set_at((6 + dx, y), R1 if (y // 2) % 2 else R2)
        a.set_at((7 + dx, y), R2 if (y // 2) % 2 else R1)
    pygame.draw.rect(a, R2, (5 + sway, 73, 4, 4))
    pygame.draw.line(a, R1, (5 + sway, 73), (8 + sway, 73))
    return _finish(a, key, False, skip=((240, 230, 190), (255, 252, 226)))


def rope_draw(s, x, y, t):
    """Cuerda que cuelga desde un agujero de luz en el techo (sube al pozo del pueblo)."""
    sp = rope_art(round(math.sin(t * 1.4) * 2))
    s.blit(sp, (int(x - sp.get_width() / 2) // 2 * 2, int(y - sp.get_height() + 2) // 2 * 2))


# ---------------------------------------------------------------- BaBOUSS (jefe)
SLIME, SLIME_L, SLIME_D, SLIME_S = (110, 190, 70), (176, 232, 112), (60, 120, 40), (80, 150, 52)


def babouss_art(f, mouth=0, flip=False):
    """BaBOUSS: BABOSA GIGANTE Y GORDA de perfil (arte 74x48 x PX = 148x96 px, mismo contorno y escala que todo).
    Joroba enorme (manto) con manchas y brillo de baba, faldon de reptar con flecos que ondulan, cabeza redonda
    adelante con 2 cuernos largos con OJOS saltones, 2 tentaculitos bajos, boca de jefe (cerrada: mueca; abierta:
    dientes y lengua) y una coronita de oro torcida que le hicieron los gnomos. Volumen por sombreado de 4 tonos con
    luz arriba-izquierda. f 0..2 = el cuerpo se estira y se encoge al reptar. Mira a la derecha."""
    key = ("babouss", f % 3, mouth, flip)
    if key in _art:
        return _art[key]
    AW, AH = 74, 48
    a = pygame.Surface((AW, AH), pygame.SRCALPHA)
    TON = ((198, 244, 140), SLIME_L, SLIME, SLIME_S, SLIME_D)
    SK = ((150, 200, 96), (112, 164, 70), (84, 132, 52), (60, 100, 40))
    st = (0, 1, -1)[f % 3]                                     # estira / encoge
    mantle = (31 + st, 25 - abs(st), 26 + st, 17 - st)         # cx, cy, rx, ry
    head = (58 + st, 30, 13, 11)
    skirt = (35, 40, 34, 7)

    def inside(e, x, y):
        cx, cy, rx, ry = e
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0

    def tone(e, x, y, pal):
        cx, cy, rx, ry = e
        v = -((x - cx) / rx * 0.55 + (y - cy) / ry * 0.85)     # luz arriba-izquierda
        i = 0 if v > 0.78 else 1 if v > 0.38 else 2 if v > -0.2 else 3 if v > -0.6 else 4
        return pal[min(i, len(pal) - 1)]

    for y in range(AH):
        for x in range(AW):
            if inside(mantle, x, y):
                edge = inside(head, x, y) and not inside(mantle, x + 1, y)     # borde joroba / cabeza
                a.set_at((x, y), SLIME_D if edge else tone(mantle, x, y, TON))
            elif inside(head, x, y):
                a.set_at((x, y), tone(head, x, y, TON))
            elif inside(skirt, x, y) and y >= 36:
                a.set_at((x, y), tone(skirt, x, y, SK))
    for x in range(3, 70):                                     # flecos del faldon que ondulan
        if (x + f * 2) % 5 == 0 and a.get_at((x, 45))[3]:
            a.set_at((x, 46), SK[2])
        if a.get_at((x, 44))[3] and (x + f) % 3 == 0:
            a.set_at((x, 45), SK[3])
    mcx, mcy = mantle[0], mantle[1]
    for dx, dy, r in ((-14, -4, 3), (-4, -9, 2), (6, -3, 3), (-10, 6, 2), (12, 5, 2), (0, 2, 2)):   # manchas
        pygame.draw.circle(a, SLIME_D, (mcx + dx, mcy + dy), r)
        a.set_at((mcx + dx - 1, mcy + dy - 1), SLIME_S)
    pygame.draw.ellipse(a, (60, 96, 44), (mcx + 14, mcy + 4, 5, 4))       # agujero de respirar
    a.set_at((mcx + 15, mcy + 5), (30, 50, 24))
    for x0 in (10, 18, 26):                                    # brillos de baba
        a.set_at((x0, mcy - 12 + (x0 % 3)), (240, 255, 220))
        a.set_at((x0 + 1, mcy - 12 + (x0 % 3)), (220, 250, 190))
    for x0, L in ((12, 4), (40, 3), (24, 5)):                  # babas que chorrean por el costado
        pygame.draw.line(a, SLIME_L, (x0, 37), (x0, 37 + L))
        a.set_at((x0, 38 + L), TON[0])
    hx, hy = head[0], head[1]
    sw = (0, 1, -1)[f % 3]
    for bx, by, tx, ty in ((hx - 3, hy - 9, hx - 7 + sw, 4), (hx + 3, hy - 9, hx + 7 - sw, 6)):   # cuernos con ojos
        pygame.draw.line(a, SLIME_S, (bx, by), (tx, ty))
        pygame.draw.line(a, SLIME, (bx + 1, by), (tx + 1, ty))
        pygame.draw.circle(a, (244, 244, 226), (tx + 1, ty - 1), 3)
        pygame.draw.rect(a, (24, 10, 20), (tx + 1, ty - 2, 2, 2))
        a.set_at((tx, ty - 2), (255, 255, 255))
        a.set_at((tx - 1, ty), (200, 60, 60))                  # venitas rojas
    pygame.draw.polygon(a, (214, 170, 60), ((hx - 4, hy - 10), (hx - 4, hy - 15), (hx - 2, hy - 13), (hx, hy - 16),
                                            (hx + 2, hy - 13), (hx + 4, hy - 15), (hx + 4, hy - 10)))   # coronita
    pygame.draw.line(a, (255, 230, 120), (hx - 3, hy - 11), (hx + 3, hy - 11))
    a.set_at((hx, hy - 12), (220, 50, 60))
    for tx in (hx + 9, hx + 12):                               # tentaculitos bajos
        pygame.draw.line(a, SLIME_S, (tx, hy + 7), (tx + 2, hy + 10))
        a.set_at((tx + 2, hy + 10), SLIME_L)
    mx, my = hx + 5, hy + 1
    if mouth:                                                  # boca abierta: dientes y lengua
        pygame.draw.ellipse(a, (64, 18, 30), (mx, my, 9, 8))
        pygame.draw.line(a, (236, 228, 206), (mx + 1, my + 1), (mx + 7, my + 1))
        for tx in (mx + 2, mx + 4, mx + 6):
            a.set_at((tx, my + 2), (236, 228, 206))
        pygame.draw.ellipse(a, (200, 70, 90), (mx + 2, my + 5, 5, 3))
    else:                                                      # mueca socarrona
        pygame.draw.line(a, (40, 64, 30), (mx + 1, my + 4), (mx + 8, my + 2))
        a.set_at((mx + 8, my + 1), (40, 64, 30))
    return _finish(a, key, flip)


class SlimePuddle:
    """Charco de BAVA VERDE que deja BaBouss al reptar: te frena mientras lo pisas; desaparece a los pocos segundos."""
    ui = False

    def __init__(self, x, y, life=5.0):
        self.x, self.y, self.life, self.t = x, y, life, 0.0
        self.r = random.randint(16, 24)
        self.alive = True

    def update(self, dt, w):
        self.t += dt
        if self.t >= self.life:
            self.alive = False
            return
        p = w.player
        if ((p.x - self.x) / (self.r + 6)) ** 2 + ((p.y - self.y) / (self.r * 0.6 + 4)) ** 2 < 1:
            p.wet_t = max(getattr(p, "wet_t", 0.0), 0.25)

    def draw(self, s, ox, oy):
        k = 1.0 if self.t < self.life - 1.2 else max(0.0, (self.life - self.t) / 1.2)
        aw = int(self.r * (0.6 + 0.4 * k))                         # ancho en pixeles de ARTE (se achica al secarse)
        if aw < 3:
            return
        sp = puddle_art(aw)
        s.blit(sp, (int(self.x - ox - sp.get_width() / 2) // 2 * 2, int(self.y - oy - sp.get_height() / 2) // 2 * 2))


def puddle_art(aw):
    """Charco de baba en la grilla de arte: borde oscuro (contorno del color de la baba), cuerpo y 2 brillos."""
    key = ("pud", aw)
    if key in _art:
        return _art[key]
    ah = max(2, round(aw * 0.55))
    a = pygame.Surface((aw + 2, ah + 2), pygame.SRCALPHA)
    pygame.draw.ellipse(a, SLIME_D, (0, 0, aw + 2, ah + 2))
    pygame.draw.ellipse(a, SLIME, (1, 1, aw, ah))
    if aw > 6:
        pygame.draw.line(a, SLIME_L, (aw // 4 + 1, 2), (aw // 4 + 2, 2))
        a.set_at((aw * 3 // 4, ah // 2 + 1), SLIME_L)
    sp = _art[key] = px_up(a)
    return sp


class MocoShot:
    """MOCO VERDE escupido en arco (se ve la sombra en el piso). Si te pega: daño y quedas PEGADO (Player.goo)."""
    friendly = False
    parryable = False
    kind = "moco"

    def __init__(self, x, y, tx, ty, dmg, dur=0.8):
        self.x0, self.y0, self.tx, self.ty, self.dur, self.dmg = x, y, tx, ty, dur, dmg
        self.x, self.y, self.h = x, y, 0.0
        self.t = 0.0
        self.alive = True
        self.owner = None

    def update(self, dt, w):
        self.t += dt
        k = min(1.0, self.t / self.dur)
        self.x = self.x0 + (self.tx - self.x0) * k
        self.y = self.y0 + (self.ty - self.y0) * k
        self.h = math.sin(math.pi * k) * 90 + 26 * (1 - k)
        p = w.player
        if self.h < 30 and dist(self.x, self.y, p.x, p.y) < p.r + 14 and p.alive:
            self.alive = False
            hp0, inv0 = p.hp, p.inv
            p.hurt(w, self.dmg, *norm(p.x - self.x0, p.y - self.y0), src=self.owner)
            dashing = getattr(p, "dash_t", 0) > 0
            if getattr(p, "goo", None) is None and (p.hp < hp0 or (inv0 > 0 and not dashing)):
                stick(w, p)                                            # te pega (salvo esquiva, dash o espejito)
            burst(w, self.x, self.y - 10, SLIME_L, 10, 120, 3, 0.4)
            return
        if k >= 1.0:
            self.alive = False
            w.puddles.append(SlimePuddle(self.x, self.y, 4.0))
            burst(w, self.x, self.y, SLIME, 6, 90, 2, 0.35)
            sfx("splash")

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        shadow(s, x - 8, y - 3, 16, 6, 90)
        sp = moco_art(int(self.t * 10) % 2)
        s.blit(sp, (int(x - sp.get_width() / 2) // 2 * 2, int(y - self.h - sp.get_height() / 2) // 2 * 2))


def moco_art(f):
    """MOCO VERDE en el aire (arte 8x9, 2 cuadros que tiemblan): gota con brillo, sombra y un hilo que cuelga."""
    key = ("moco", f)
    if key in _art:
        return _art[key]
    a = pygame.Surface((8, 9), pygame.SRCALPHA)
    pygame.draw.ellipse(a, SLIME_D, (0, f, 8, 7 - f))
    pygame.draw.ellipse(a, SLIME, (0, f, 7, 6 - f))
    pygame.draw.line(a, SLIME_L, (2, 1 + f), (3, 1 + f))
    a.set_at((4, 7), SLIME); a.set_at((4, 8), SLIME_D)
    return _finish(a, key, False)


def stick(w, p):
    """El heroe queda PEGADO al piso en un moco: hay que apretar ESPACIO para dar saltitos cada vez mas altos."""
    p.goo = dict(h=0.0, z=0.0, vz=0.0, t=0.0, n=0, x=p.x, y=p.y)
    p.state = "idle"
    sfx("splash")
    w.fx.append(DmgText(p.x, p.y - 70, "¡PEGADO!", False, SLIME_L))
    b = getattr(w, "boss", None)
    if b is not None and b.alive:
        b.laugh(w)


def goo_tick(w, dt):
    """Minijuego del moco: cada ESPACIO es un saltito; ganan altura de a poco (h) hasta despegarte. Si dejas de
    apretar, el moco te vuelve a tirar abajo despacio. Max 7 s pegado (siempre te soltas)."""
    p = w.player
    gd = getattr(p, "goo", None)
    if gd is None:
        return
    inp = w.game.inp
    gd["t"] += dt
    if inp.hit(pygame.K_SPACE) and gd["z"] <= 0.5:
        gd["n"] += 1
        gd["h"] = min(1.0, gd["h"] + 0.14)
        gd["vz"] = 70 + 170 * gd["h"]                                   # cada salto un poco mas alto
        sfx("swing")
        burst(w, p.x, p.y - 4, SLIME_L, 3, 60, 2, 0.3)
    gd["h"] = max(0.0, gd["h"] - dt * 0.12)
    gd["z"] += gd["vz"] * dt
    gd["vz"] -= 900 * dt
    if gd["z"] <= 0:
        gd["z"], gd["vz"] = 0.0, 0.0
    p.lift = gd["z"]
    p.x, p.y = gd["x"], gd["y"]                                      # pegado al piso: ni empujones lo mueven
    p.kvx = p.kvy = 0.0
    p.stun_t = max(getattr(p, "stun_t", 0.0), dt * 1.5)                   # pegado: no camina
    if gd["h"] >= 0.98 or gd["t"] > 7.0:
        p.goo = None
        p.lift = 0
        p.stun_t = 0.0
        sfx("splash")
        burst(w, p.x, p.y - 10, SLIME_L, 14, 160, 3, 0.5)
        w.fx.append(DmgText(p.x, p.y - 70, "¡Libre!", False, (220, 255, 200)))


_goo_ov = {}


def goo_overlay(s, w):
    """MOCO VERDE EN LA PANTALLA (pixel art): goterones que cuelgan de los bordes, el aviso ESPACIO y la barra de
    despegue."""
    p = w.player
    gd = getattr(p, "goo", None)
    if gd is None:
        return
    ov = _goo_ov.get("ov")
    if ov is None:
        ov = pygame.Surface((W // PX, H // PX), pygame.SRCALPHA)        # misma escala de pixel que el juego
        rnd = random.Random(5)
        cw, ch = W // PX, H // PX
        for y in range(ch):
            for x in range(cw):
                e = min(x, y, cw - 1 - x, ch - 1 - y)
                lim = 20 + rnd.randint(0, 6) + (24 if (x // 18) % 3 == 0 and y < ch // 2 else 0)
                if e < lim:
                    v = e / float(lim)
                    col = SLIME_L if v > 0.75 else (SLIME if v > 0.3 else SLIME_D)
                    ov.set_at((x, y), (*col, 215 if v < 0.85 else 150))
        for _ in range(16):                                              # goterones que cuelgan de arriba
            x = rnd.randint(8, cw - 12)
            L = rnd.randint(20, 52)
            pygame.draw.rect(ov, (*SLIME, 220), (x, 0, 5, L))
            pygame.draw.rect(ov, (*SLIME_D, 230), (x + 4, 0, 1, L))
            pygame.draw.rect(ov, (*SLIME_L, 230), (x, L - 2, 5, 5))
        ov = _goo_ov["ov"] = px_up(ov)
    s.blit(ov, (0, 0))
    t = pygame.time.get_ticks() / 1000.0
    msg = "¡ESPACIO! ¡ESPACIO!"
    col = (255, 255, 230) if int(t * 6) % 2 else (200, 255, 160)
    ptext(s, msg, W // 2, H // 2 - 120, col, scale=PX * 2, center=True)
    bw = 220
    x0, y0 = W // 2 - bw // 2, H // 2 - 80
    pygame.draw.rect(s, OUT, (x0 - 4, y0 - 4, bw + 8, 16))
    pygame.draw.rect(s, (40, 60, 30), (x0, y0, bw, 8))
    pygame.draw.rect(s, SLIME_L, (x0, y0, int(bw * gd["h"]) // 2 * 2, 8))


class BaBouss:
    """BaBOUSS: babosa GIGANTE. Repta como una culebra (cuerpo de segmentos que siguen el camino de la cabeza),
    deja BABA VERDE en el piso (SlimePuddle), escupe MOCOS en arco (te pegan al piso: ver stick/goo_tick), embiste
    y se RIE cada vez que te ve pegado. Vida de jefe y daño considerable."""
    kind = "babouss"
    minion = False
    r = 40
    bossbar = "BABOUSS"
    MAX_HP = 1500.0
    DMG = dict(body=30, slam=48, moco=22)

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.hp = self.maxhp = self.MAX_HP
        self.alive = True
        self.dying = False
        self.state, self.st = "intro", 0.0
        self.flash = 0.0
        self.stun = self.slow_t = self.root_t = self.burn = self.burn_dps = 0.0
        self.facing = -1
        self.vis_h = 96
        self.ang = math.pi
        self.puddle_t = 0.0
        self.anim = 0.0
        self.mouth_t = 0.0
        self.laugh_t = 0.0
        self.body_t = 0.0
        self.shots = 0
        self.dir = (-1.0, 0.0)
        self.frame = None
        self.die_t = 0.0

    # contrato
    def ignite(self, dps, secs):
        self.burn_dps, self.burn = dps * 0.6, secs

    def hurt(self, w, amount, crit, dx, dy):
        if not self.alive or self.state == "intro":
            return
        self.hp -= amount
        self.flash = 0.12
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.dying = True
            self.die_t = 0.0
            w.game.start_script(boss_death(w.game, self))

    def laugh(self, w):
        """Se RIE (cada vez que te ve pegado en el moco)."""
        if self.laugh_t > 0 or not self.alive:
            return
        self.laugh_t = 1.2
        self.mouth_t = 1.2
        sfx("roar")
        w.fx.append(Banner(self.x, self.y - 110, random.choice(("¡JUA JUA JUA!", "¡JAJAJAJA!", "¡JIJIJI, PEGADITO!")),
                           SLIME_L))

    def body_pts(self):
        """Puntos de choque del cuerpo GORDO (cola, centro, cabeza) a lo largo de donde mira: (x, y, radio)."""
        f = self.facing
        return ((self.x - f * 40, self.y, 26), (self.x, self.y, 32), (self.x + f * 40, self.y, 24))

    def update(self, dt, w):
        self.flash -= dt
        self.anim += dt
        self.laugh_t -= dt
        self.mouth_t -= dt
        self.body_t -= dt
        if self.dying:
            self.die_t += dt
            return
        if self.state == "intro":
            return
        p = w.player
        if self.burn > 0:
            self.burn -= dt
            self.hp -= self.burn_dps * dt
            if self.hp <= 0:
                self.hurt(w, 0.01, False, 0, 0)
                return
        if getattr(p, "goo", None) is not None:
            self.laugh(w)
        self.slow_t -= dt
        d = dist(self.x, self.y, p.x, p.y)
        ph2 = self.hp < self.maxhp * 0.5
        spd = (96 if ph2 else 78) * (0.6 if self.slow_t > 0 else 1.0)
        st = self.state
        self.st -= dt
        want = math.atan2(p.y - self.y, p.x - self.x)
        if st == "crawl":                                          # repta ondulando hacia vos
            wig = math.sin(self.anim * 2.4) * 0.9
            self._turn(want + wig, dt, 2.2)
            self._advance(w, spd, dt)
            if self.st <= 0:
                self._choose(w, p, d, ph2)
        elif st == "spit_w":                                       # se infla (aviso) y escupe
            self._turn(want, dt, 4)
            self.mouth_t = 0.2
            if self.st <= 0:
                n = 3 if ph2 else 2
                for i in range(n):
                    a = want + (i - (n - 1) / 2.0) * 0.35
                    mid = i == (n - 1) // 2                         # el del medio cae JUSTO donde estas parado
                    rr = d if mid else min(380, max(120, d)) + random.uniform(-30, 40)
                    tx, ty = self.x + math.cos(a) * rr, self.y + math.sin(a) * rr
                    m = MocoShot(self.x + math.cos(self.ang) * 30, self.y, tx, ty, self.DMG["moco"], 0.75 + i * 0.08)
                    m.owner = self
                    w.projs.append(m)
                    w.fx.append(Warn(tx, ty, 18, 0.75 + i * 0.08, (120, 230, 80)))
                sfx("splash")
                self.shots += 1
                if self.shots < (2 if ph2 else 1):
                    self.st = 0.5
                else:
                    self.shots = 0
                    self.state, self.st = "crawl", random.uniform(1.0, 1.6)
        elif st == "lunge_w":                                      # se recoge (aviso) ...
            self._turn(want, dt, 5)
            if self.st <= 0:
                p_ = w.player                                # el latigo llega hasta donde estas
                self.state, self.st = "lunge", min(0.85, dist(self.x, self.y, p_.x, p_.y) / 420.0 + 0.18)
                self.dir = (math.cos(self.ang), math.sin(self.ang))
                sfx("swing")
        elif st == "lunge":                                        # ... y se lanza como latigo
            self._advance(w, 420, dt)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r and self.body_t <= 0:
                self.body_t = 0.8
                p.hurt(w, self.DMG["slam"], math.cos(self.ang), math.sin(self.ang), src=self)
                p.kvx, p.kvy = math.cos(self.ang) * 420, math.sin(self.ang) * 420
                w.game.shake(8, 0.25)
            if self.st <= 0:
                self.state, self.st = "crawl", random.uniform(0.9, 1.4)
        # contacto con el cuerpo: duele
        if self.body_t <= 0 and p.alive:
            for sx, sy, r in self.body_pts():
                if dist(sx, sy, p.x, p.y) < r + p.r:
                    self.body_t = 0.9
                    p.hurt(w, self.DMG["body"], *norm(p.x - sx, p.y - sy), src=self)
                    break
        self.puddle_t -= dt                                         # deja BABA en el piso al reptar
        if self.puddle_t <= 0 and st in ("crawl", "lunge"):
            self.puddle_t = 0.35 if st == "crawl" else 0.12
            tx, ty = self.x - self.facing * 52, self.y + 2             # la baba sale por la cola
            w.puddles.append(SlimePuddle(tx, ty, random.uniform(4.0, 6.0)))

    def _turn(self, want, dt, rate):
        da = (want - self.ang + math.pi) % math.tau - math.pi
        self.ang += max(-rate * dt, min(rate * dt, da))
        c = math.cos(self.ang)
        if abs(c) > 0.2:
            self.facing = 1 if c > 0 else -1

    def _advance(self, w, spd, dt):
        ox_, oy_ = self.x, self.y
        dx, dy = math.cos(self.ang) * spd * dt, math.sin(self.ang) * spd * dt
        if not w.blocked(self.x + dx, self.y + dy, 30):
            self.x += dx
            self.y += dy
        else:
            self.ang += math.pi * 0.6                              # choca con la pared: gira

    def _choose(self, w, p, d, ph2):
        opts = ["spit", "spit", "lunge"] if d > 170 else ["lunge", "lunge", "spit"]
        c = random.choice(opts)
        if c == "spit":
            self.state, self.st = "spit_w", 0.55 if ph2 else 0.7
        else:
            self.state, self.st = "lunge_w", 0.5 if ph2 else 0.65
            w.fx.append(Warn(self.x, self.y, 60, self.st))

    def draw(self, s, ox, oy):
        k = 1.0
        if self.dying:
            k = max(0.0, 1.0 - self.die_t / 1.6)                     # se DERRITE
            if k <= 0:
                return
        fr = int(self.anim * (5 if self.state in ("crawl", "lunge") else 2)) % 3
        sp = babouss_art(fr, 1 if self.mouth_t > 0 else 0, self.facing < 0)
        if k < 1.0:                                                 # se derrite: se aplasta contra el piso
            sp = pygame.transform.scale(sp, (max(2, int(sp.get_width() * (1 + (1 - k) * 0.3)) // 2 * 2),
                                             max(2, int(sp.get_height() * k) // 2 * 2)))
        if self.flash > 0:
            sp = white_of(sp)
        self.frame = sp
        x, y = self.x - ox, self.y - oy
        shadow(s, x - 70, y - 10, 140, 22, 110)
        s.blit(sp, (int(x - sp.get_width() / 2) // 2 * 2, int(y - sp.get_height() + 8) // 2 * 2))
        if self.state in ("spit_w", "lunge_w") and not self.dying:   # aviso: tiembla con gotas
            if int(self.anim * 12) % 2:
                pygame.draw.rect(s, SLIME_L, (int(x) // 2 * 2 - 30, int(y) // 2 * 2 - 70, 4, 4))
                pygame.draw.rect(s, SLIME_L, (int(x) // 2 * 2 + 26, int(y) // 2 * 2 - 64, 4, 4))


def boss_intro(game, b):
    """Encuentro con BaBouss: la camara lo muestra, habla (texto EXACTO) y se cierra la entrada de la arena."""
    from .story import Say, Wait
    w = game.world
    p = w.player
    w.boss_started = True
    p.locked = True
    game.cam_focus = (b.x, b.y - 40)
    music(None)
    yield Wait(0.9)
    b.mouth_t = 3.0
    yield Say("BaBouss", "asi que tu eres el forajido que mato al maldito", at=b)
    yield Say("BaBouss", "si te crees tan fuerte como para entrar a mi cueva te dire la forma que tienes para salir de aqui", at=b)
    b.mouth_t = 1.5
    yield Say("BaBouss", "es la muerte humano.", at=b)
    for g_ in w.gnomes:                                           # los gnomos lo alientan
        g_.cheer = 2.0
    w.close_arena()
    game.shake(10, 0.5)
    sfx("quake")
    game.cam_focus = None
    b.state, b.st = "crawl", 1.0
    music("tension")
    p.locked = False


def boss_death(game, b):
    """BaBouss se derrite: botella con BABA VENENOSA (mision) + 1 equipable EPICO de tu clase, XP y oro. Se abre el
    pasillo de salida (sala circular con la cuerda que sube al pozo del pueblo)."""
    from .story import Say, Wait
    w = game.world
    p = w.player
    music(None)
    sfx("roar")
    game.shake(12, 0.8)
    w.fx.append(Banner(b.x, b.y - 120, "¡NOOOO... MI BABAAA...!", SLIME_L))
    for _ in range(30):
        w.fx.append(Spark(b.x + random.uniform(-60, 60), b.y - random.uniform(0, 60), SLIME_L, 120, 0.8, 3))
    for g_ in w.gnomes:                                           # los gnomos huyen
        g_.flee = True
    yield Wait(1.7)
    if b in w.enemies:
        w.enemies.remove(b)
    G.flags["babouss_dead"] = True
    epic = [k for k, v in D.ITEMS.items() if v.get("r") == "epico" and v.get("t") in ("w", "a") and v.get("c") in ("", G.cls)]
    wpn = [k for k in epic if D.ITEMS[k].get("t") == "w"]
    pick = random.choice(wpn or epic) if (wpn or epic) else None
    if pick:
        w.drops.append(Drop(b.x + 30, b.y + 10, pick))
    for _ in range(6):
        w.drops.append(Drop(b.x, b.y, "xp", 60))
    for _ in range(4):
        w.drops.append(Drop(b.x, b.y, "gold", 30))
    G.give("zbb")
    game.notify("+ " + D.item_name("zbb"), "zbb")
    sfx("win")
    w.open_exit()
    game.story.quest("cueva", "hecha")
    game.story.quest("baba")
    G.save()
    music("calma")
    yield Say("", "BaBouss se derritió. Entre la baba quedó una botella llena de BABA VENENOSA... y algo brillante.")
    yield Say("", "La roca del fondo de la arena se movió: hay un pasillo hacia arriba.")


def climb_rope(game):
    """Sube por la cuerda: el heroe se cuelga, trepa (se achica hacia la luz) y sale por el POZO del pueblo gnomo."""
    from .story import Wait, Fade, Tween, Until
    w = game.world
    p = w.player
    p.locked = True
    p.auto_to = (ROPE[0], ROPE[1] + 6, 110)
    yield Until(lambda: getattr(p, "auto_to", None) is None, timeout=1.5)
    p.auto_to = None
    p.x, p.y = ROPE[0], ROPE[1] + 6
    sfx("swing")
    yield Tween(0.9, lambda k: setattr(p, "lift", k * 90))
    yield Fade(1)
    p.lift = 0
    p.locked = False
    from .world import Village
    game.set_zone("aldea", spawn=Village.WELL_OUT)
    p2 = game.world.player
    p2.locked = True
    p2.lift = 40
    yield Fade(0)
    sfx("splash")
    yield Tween(0.35, lambda k: setattr(p2, "lift", 40 * (1 - k) + math.sin(math.pi * k) * 22))
    p2.lift = 0
    p2.locked = False
    game.notify("Saliste por el pozo del pueblo gnomo")


class CaveGnome(Obj):
    """Gnomo espectador de la arena de BaBouss: salta y alienta; al morir el jefe sale corriendo y desaparece."""

    def __init__(self, x, y, flip):
        super().__init__(x, y, None, 0, "", None, 0)
        self.flip_ = flip
        self.cheer = 0.0
        self.flee = False
        self.ph = random.uniform(0, 6)
        self.gone = False

    def visible(self):
        return not self.gone

    def update(self, dt, w):
        self.ph += dt
        self.cheer -= dt
        if self.flee:
            nx, ny = norm(2120 - self.x, 1100 - self.y)
            self.x += nx * 160 * dt
            self.y += ny * 160 * dt
            self.flip_ = nx < 0
            if dist(self.x, self.y, 2120, 1100) < 30 or self.ph > 30:
                self.gone = True

    def draw(self, s, ox, oy):
        sp = img("sprites/npc/gnomo.png", 40, self.flip_)
        hop = abs(math.sin(self.ph * (9 if self.cheer > 0 or self.flee else 3))) * (8 if self.cheer > 0 or self.flee else 2)
        x, y = self.x - ox, self.y - oy
        shadow(s, x - 10, y - 4, 20, 7)
        s.blit(sp, (int(x - sp.get_width() / 2) // 2 * 2, int(y - sp.get_height() - hop) // 2 * 2))
        if self.cheer > 0 and int(self.ph * 3) % 2 == 0:
            ptext(s, "¡BA-BOUSS!", int(x), int(y - 64 - hop), (200, 255, 160), center=True, mixed=True)


# ---------------------------------------------------------------- LA ZONA
class Cave(World):
    """Cueva del bosque (primera mazmorra). Ver docstring del modulo."""
    name = "cueva"
    W, H = W_, H_
    SPAWN = ENTRY

    def surface_at(self, x, y):
        return "piedra"

    def build(self):
        self.lights = []
        self.puddles = []
        self.gnomes = []
        self.boss = None
        self.boss_started = False
        self.gate_rect = None
        self.exit_rect = None
        grid()
        rnd = random.Random(31)
        # boca de la cueva: salir al bosque
        self.add(Obj(EXIT_MOUTH[0], EXIT_MOUTH[1], None, 0, "E: Salir al bosque", lambda g: g.leave_cave(), 70,
                     draw_fn=self._draw_mouth))
        # estalagmitas solidas y cristales que alumbran
        for x, y, v in ((170, 1300, 0), (430, 1430, 1), (720, 1210, 2), (1050, 1390, 0), (660, 560, 1), (1080, 760, 2),
                        (1400, 560, 0), (1730, 780, 1), (1450, 1150, 2), (1880, 1350, 0), (2440, 820, 1), (1930, 520, 2)):
            if floor_at(x, y):
                self.add(Obj(x, y, None, 0, draw_fn=(lambda v_: (lambda s, x_, y_: s.blit(stalagmite_art(v_), (x_ - 10, y_ - stalagmite_art(v_).get_height() + 4))))(v)))
                self.add_rect(x - 7, y - 6, 14, 8)
        for x, y, v in ((240, 1250, 0), (1000, 560, 1), (700, 760, 0), (1700, 520, 1), (1460, 780, 0), (2380, 230, 1),
                        (2300, 140, 0), (2460, 160, 1)):
            if floor_at(x, y):
                self.add(Obj(x, y, None, 0, draw_fn=(lambda v_: (lambda s, x_, y_: s.blit(crystal_art(v_), (x_ - 10, y_ - 26))))(v)))
                self.lights.append((x, y - 14, 90, (90, 200, 230) if v % 2 == 0 else (170, 110, 230)))
        for x, y in ((220, 1470), (380, 1470), (1960, 560), (2400, 560), (1960, 820), (2400, 820)):   # antorchas
            self.add(Obj(x, y, None, 0, draw_fn=lambda s, x_, y_: torch_draw(s, x_, y_, self.t)))
            self.lights.append((x, y - 44, 150, (255, 170, 80)))
        for i, (x, y) in enumerate(((1480, 1180), (1560, 1350), (1700, 1180), (1800, 1340), (1880, 1220))):   # cripta
            self.add(Obj(x, y, None, 0, draw_fn=(lambda v_: (lambda s, x_, y_: s.blit(tomb_art(v_), (x_ - 14, y_ - 28))))(i)))
            self.add_rect(x - 10, y - 6, 20, 8)
        # cofres de botin
        for cid, (x, y) in enumerate(((160, 1300), (1040, 1220), (680, 560), (1720, 560), (1420, 1320), (1860, 1160))):
            self.add(LootChest("c%d" % cid, x, y))
        # cuerda de salida (sala circular)
        self.add(Obj(ROPE[0], ROPE[1], None, 0, "E: Subir por la cuerda", lambda g: climb_rope(g), 60,
                     draw_fn=lambda s, x_, y_: rope_draw(s, x_, y_, self.t)))
        self.lights.append((ROPE[0], ROPE[1] - 150, 140, (255, 240, 200)))
        # enemigos por sala
        spawns = [("murcielago", 300, 1330), ("murcielago", 380, 1380),
                  ("arana", 820, 1250), ("arana", 960, 1300), ("arana", 880, 1380), ("arana", 1000, 1220),
                  ("murcielago", 760, 620), ("murcielago", 900, 560), ("murcielago", 1000, 700), ("murcielago", 760, 760),
                  ("murcielago", 1020, 600), ("arana", 860, 800),
                  ("serpiente", 1480, 600), ("serpiente", 1620, 700), ("serpiente", 1540, 760), ("serpiente", 1660, 580),
                  ("esqueleto", 1520, 1240), ("esqueleto", 1660, 1300), ("esqueleto", 1780, 1240), ("esqueleto", 1620, 1180)]
        for k, x, y in spawns:
            self.enemies.append(CaveMob(k, x, y))
        # arena de BaBouss
        if not G.flags.get("babouss_dead"):
            self.boss = BaBouss(ARENA[0] + 60, ARENA[1] - 40)
            self.enemies.append(self.boss)
            for i in range(8):
                a = i * math.tau / 8 + 0.3
                gx, gy = ARENA[0] + math.cos(a) * 250, ARENA[1] + math.sin(a) * 190
                if floor_at(gx, gy):
                    gn = CaveGnome(gx, gy, math.cos(a) > 0)
                    self.gnomes.append(gn)
                    self.objs.append(gn)
            self.exit_rect = EXIT_GATE
            self.add_rect(*EXIT_GATE)
            self.add(Obj(EXIT_GATE[0] + EXIT_GATE[2] // 2, EXIT_GATE[1] + EXIT_GATE[3], None, 0,
                         vis=lambda: self.exit_rect is not None,
                         draw_fn=lambda s, x_, y_: s.blit(boulder_art(EXIT_GATE[2] + 8, EXIT_GATE[3]),
                                                          (x_ - (EXIT_GATE[2] + 8) // 2, y_ - EXIT_GATE[3] - 16))))
        self.add(Obj(ARENA_GATE[0] + ARENA_GATE[2] // 2, ARENA_GATE[1] + ARENA_GATE[3], None, 0,
                     vis=lambda: self.gate_rect is not None,
                     draw_fn=lambda s, x_, y_: s.blit(boulder_art(ARENA_GATE[2] + 8, ARENA_GATE[3]),
                                                      (x_ - (ARENA_GATE[2] + 8) // 2, y_ - ARENA_GATE[3] - 16))))

    def _draw_mouth(self, s, x, y):
        """Boca de la cueva: luz del bosque entrando desde abajo."""
        for i, (w_, a_) in enumerate(((90, 40), (64, 60), (40, 90))):
            sf = pygame.Surface((w_, 30), pygame.SRCALPHA)
            sf.fill((255, 246, 200, a_))
            s.blit(sf, (int(x - w_ / 2) // 2 * 2, int(y - 6 + i * 4) // 2 * 2))

    def close_arena(self):
        """Cierra la entrada de la arena SOLO con el heroe adentro: si por algo quedo sobre el derrumbe o afuera, lo
        acomoda adentro antes (nunca queda encerrado afuera ni pisando la roca)."""
        p = self.player
        if not in_arena(p.x, p.y):
            p.x, p.y = ARENA_SAFE
        if self.gate_rect is None:
            self.gate_rect = ARENA_GATE
            self.add_rect(*ARENA_GATE)
            for _ in range(14):
                self.fx.append(Debris(ARENA_GATE[0] + ARENA_GATE[2] / 2, ARENA_GATE[1], 200))

    def open_exit(self):
        """Al morir BaBouss: se abre la salida (y la entrada de la arena)."""
        for r in (self.gate_rect, self.exit_rect):
            if r is not None and r in self.rects:
                self.rects.remove(r)
        self.gate_rect = self.exit_rect = None
        self._navc.clear()
        self.game.shake(8, 0.5)
        sfx("quake")
        for _ in range(16):
            self.fx.append(Debris(EXIT_GATE[0] + EXIT_GATE[2] / 2, EXIT_GATE[1] + 20, 220))
        self.game.arrow_to = (ROPE[0], ROPE[1])
        self.game.arrow_icon = "zbb"

    def extra_block(self, x, y, r):
        rr = r * 0.72
        for px_, py_ in ((x, y), (x - r, y), (x + r, y), (x, y - r * 0.6), (x, y + r * 0.6),
                         (x - rr, y - rr * 0.6), (x + rr, y - rr * 0.6), (x - rr, y + rr * 0.6), (x + rr, y + rr * 0.6)):
            if not floor_at(px_, py_):
                return True
        return False

    def update(self, dt, inp):
        goo_tick(self, dt)
        super().update(dt, inp)
        for pd in self.puddles:
            pd.update(dt, self)
        self.puddles = [pd for pd in self.puddles if pd.alive]
        b = self.boss
        if b is not None and b.alive and not self.boss_started and in_arena(self.player.x, self.player.y):
            self.boss_started = True                              # una sola vez (aunque el guion arranque al frame siguiente)
            self.game.start_script(boss_intro(self.game, b))

    def on_kill(self, m):
        """Botin de los bichos: XP, oro, a veces pocion o material, y se parten en pixeles."""
        t = m.t
        xp = t["xp"]
        for _ in range(max(1, min(5, int(xp // 5)))):
            self.drops.append(Drop(m.x, m.y, "xp", xp / max(1, min(5, int(xp // 5)))))
        lo, hi = t["gold"]
        self.drops.append(Drop(m.x, m.y, "gold", random.randint(lo, hi)))
        r = random.random()
        if r < 0.1:
            self.drops.append(Drop(m.x, m.y, "p1"))
        elif r < 0.18:
            self.drops.append(Drop(m.x, m.y, random.choice(["x1", "x2", "x3"])))
        if m.frame is not None:
            self.fx.append(Shatter(m.x, m.y, m.frame, m.facing))
        for _ in range(3):
            self.fx.append(Puff(m.x + random.uniform(-8, 8), m.y - 2))

    def draw_ground(self, s, ox, oy):
        s.fill((14, 12, 18))
        s.blit(cave_map(), (0, 0), (int(ox), int(oy), W, H))
        for pd in self.puddles:
            pd.draw(s, ox, oy)

    def draw_overlay(self, s):
        goo_overlay(s, self)
