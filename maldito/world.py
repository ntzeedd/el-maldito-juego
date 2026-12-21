"""Mundo: colisiones, camara, zonas (Campo de oleadas, Aldea con puerto, Cabana, Mar, Continente procedural)."""
import math, random, time
import pygame
from .rig import rig, draw_rig, Pose, RIGS
from .core import *
from . import data as D
from .state import G
from .entities import *
from .pets import PET_CLASSES
from .pescador import FISHER_SPRITE, draw_fisher


_ground_cache = {}


def boat_unlocked():
    """El barco solo se usa con el permiso del Viejo Pescador (se gana entregando OJO DE REPUESTO)."""
    return bool(G.sea.get("permit") or G.sea.get("boat"))


def lucky_following():
    """Lucky comprado y SIGUIENDO al heroe (condicion del easter egg del barco, #8)."""
    return bool(G.pets.get("lucky")) and G.pet_state.get("lucky") == "follow"


def boat_boarders():
    """Mascotas que SUBEN al barco al zarpar: las que siguen al heroe (y el Zeed del Tirador, que va a todos lados)."""
    out = []
    if G.pets.get("zeed") and (G.cls == "tirador" or G.pet_state.get("zeed") == "follow"):
        out.append("zeed")
    if lucky_following():
        out.append("lucky")
    return out


def traveled_by_boat(pid):
    """True si la mascota viajo en el barco al continente. Partidas viejas (sin la lista): Lucky solo si subio al barco
    (lucky_boat) y Zeed solo si es el del Tirador."""
    bp = G.flags.get("boat_pets")
    if bp is None:
        return bool(G.flags.get("lucky_boat")) if pid == "lucky" else (pid == "zeed" and G.cls == "tirador")
    return pid in bp


def dock_gnome_on():
    """El gnomo que cuida el barco en el muelle: solo con Lucky siguiendote y hasta que Lucky lo tira al agua."""
    return lucky_following() and not G.flags.get("dock_gnome_wet") and not G.sea.get("cont")


def wet_gnome_obj(w, x, y, var):
    """Gnomo empapado nadando de vuelta a la orilla despues del empujon de Lucky: asoma la cabeza (mitad de arriba
    del sprite) con burbujas, flota y nada hacia la arena; a los ~9 s ya salio del cuadro."""
    t0 = w.t

    def draw(s, sx, sy):
        k = w.t - t0
        if k > 9.0:
            return
        sp = gnome_sprite(var, int(k * 3) % 4, True, False, False)
        cut = int(sp.get_height() * 0.52) // 2 * 2
        dx = -int(min(k, 9.0) * 14) // 2 * 2                     # nada hacia la izquierda (la arena)
        bob = 2 if math.sin(k * 5) > 0 else 0
        bx, by = int(sx + dx - sp.get_width() // 2) // 2 * 2, int(sy - cut + bob) // 2 * 2
        s.blit(sp, (bx, by), (0, 0, sp.get_width(), cut))
        for i in range(3):                                      # ondas en el agua alrededor
            rr = 8 + ((int(k * 20) + i * 6) % 18)
            pygame.draw.rect(s, (220, 240, 250), (int(sx + dx - rr) // 2 * 2, int(sy + 2) // 2 * 2, 4, 2))
            pygame.draw.rect(s, (220, 240, 250), (int(sx + dx + rr - 4) // 2 * 2, int(sy + 2) // 2 * 2, 4, 2))
        if int(k * 3) % 3 == 0:                                 # burbujitas
            pygame.draw.rect(s, (200, 230, 250), (int(sx + dx + 10) // 2 * 2, int(sy - cut - 6 - (k * 30) % 14) // 2 * 2, 2, 2))

    return Obj(x, y, None, 0, draw_fn=draw)


def ground_block(tint):
    """Bloque de cesped 256x256 en pixel art (se pinta a media resolucion y se escala x2: pixeles de 2 px como los
    sprites). Manchas de 3 tonos, matas de pasto con luz y sombra, piedritas y flores con contorno. Cacheado."""
    blk = _ground_cache.get(tint)
    if blk is None:
        rnd = random.Random(1234)
        half = pygame.Surface((128, 128))
        half.fill((62, 122, 54))
        tones = ((58, 116, 51), (67, 129, 57), (55, 111, 49), (71, 134, 60))
        for _ in range(38):                                  # manchas IRREGULARES (racimos de circulitos), contraste bajo
            x0, y0 = rnd.randrange(128), rnd.randrange(128)
            c = rnd.choice(tones)
            for _k in range(rnd.randint(4, 7)):
                x, y, r = x0 + rnd.randint(-7, 7), y0 + rnd.randint(-5, 5), rnd.randint(2, 5)
                for ox_ in (-128, 0, 128):                   # se repite sin costuras
                    for oy_ in (-128, 0, 128):
                        pygame.draw.circle(half, c, (x + ox_, y + oy_), r)
        for _ in range(420):                                 # textura fina
            x, y = rnd.randrange(128), rnd.randrange(128)
            half.set_at((x, y), rnd.choice(((44, 94, 40), (84, 148, 66), (52, 106, 46))))
        for _ in range(46):                                  # matas de pasto: V con sombra y punta clara
            x, y = rnd.randrange(2, 126), rnd.randrange(3, 126)
            dk, md, lt = (34, 80, 34), (60, 126, 50), (120, 182, 80)
            for dx, h_ in ((-1, 2), (0, 3), (1, 2)):
                for k in range(h_):
                    half.set_at(((x + dx) % 128, (y - k) % 128), md if k < h_ - 1 else lt)
            half.set_at((x % 128, (y + 1) % 128), dk)
        for _ in range(4):                                   # piedritas
            x, y = rnd.randrange(2, 125), rnd.randrange(2, 125)
            half.set_at((x, y), (150, 152, 140)); half.set_at((x + 1, y), (120, 124, 114))
            half.set_at((x, y + 1), (46, 74, 44)); half.set_at((x + 1, y + 1), (46, 74, 44))
        for _ in range(8):                                   # flores
            x, y = rnd.randrange(2, 125), rnd.randrange(2, 125)
            col = rnd.choice(((250, 226, 96), (240, 240, 250), (240, 130, 170), (150, 180, 255)))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                half.set_at((x + dx, y + dy), col)
            half.set_at((x, y), (255, 200, 60) if col != (250, 226, 96) else (200, 120, 40))
            half.set_at((x, y + 2), (36, 84, 36))
        blk = pygame.transform.scale(half, (256, 256))
        if tint:
            blk.fill(tint[:3], special_flags=pygame.BLEND_RGB_MULT)
        blk = blk.convert()
        _ground_cache[tint] = blk
    return blk



# =====================================================================  COSTA (playa, orilla, muelle) en la grilla de arte
"""La costa se pinta en PIXELES DE ARTE (1 = 2 px de pantalla, como el pasto y los arboles) y se amplia x PX.
Capas (de abajo hacia arriba):
  1) agua animada (core.draw_water): bloque profundo con crestas, destellos y deriva lenta
  2) coast_layer: arena seca con textura, borde de pasto irregular con matas, arena humeda, aguas someras
     turquesa que se funden en degradado tramado y la sombra del muelle sobre el agua
  3) foam_frame: 8 cuadros de espuma que avanza y retrocede sobre la orilla
  4) pier_sprite: muelle de tablones con juntas, clavos, vigas, postes y frente, con contorno
Todo cacheado: por cuadro solo hay unos pocos blits."""
COAST_Y0 = 980                       # y (mundo) donde empieza la capa de costa
PIER = (968, 994, 64, 256)           # x, y, w, h del muelle (caminable)
_coast = {}


def shore_top(x):
    """Borde pasto -> arena (fila de arte) para la columna de arte x."""
    return 10 + round(2.2 * math.sin(x * 0.07) + 1.3 * math.sin(x * 0.19 + 1.0))


def shore_wet(x):
    """Borde arena -> agua (fila de arte)."""
    return 33 + round(1.6 * math.sin(x * 0.05 + 2.0) + 1.0 * math.sin(x * 0.23))


def coast_layer(world_w, world_h):
    key = ("coast", world_w, world_h)
    if key in _coast:
        return _coast[key]
    aw, ah = world_w // PX, (world_h - COAST_Y0) // PX
    rnd = random.Random(99)
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    SAND = ((228, 206, 150), (220, 197, 142), (234, 214, 160), (214, 190, 136))
    for x in range(aw):
        t, e = shore_top(x), shore_wet(x)
        a.set_at((x, t), (192, 176, 118))                      # sombra del pasto sobre la arena
        for y in range(t + 1, e - 3):
            v = math.sin(x * 0.21 + math.sin(y * 0.37) * 2.0) + math.sin(y * 0.53 + x * 0.07)
            c = SAND[0] if -0.6 < v < 0.7 else (SAND[1] if v <= -0.6 else SAND[2])
            if rnd.random() < 0.05:
                c = SAND[3]
            a.set_at((x, y), c)
        for y in range(e - 3, e):                               # arena humeda (con tramado en el borde)
            c = (204, 180, 128) if y < e - 1 else (190, 166, 116)
            if y == e - 3 and x % 2:
                c = (220, 197, 142)                             # tramado: seca/humeda alternadas
            a.set_at((x, y), c)
        for d in range(0, 22):                                  # aguas someras turquesa -> se funde con el mar
            al = 150 - d * 7
            if al <= 0:
                break
            if d % 2 and (x + d) % 2:                           # tramado pixel art en el degradado
                al = max(0, al - 30)
            a.set_at((x, e + d), (96, 206, 206, al))
        if rnd.random() < 0.22:                                 # matas de pasto que invaden la arena
            g = (60, 126, 50) if rnd.random() < 0.6 else (44, 98, 40)
            a.set_at((x, t), g)
            if rnd.random() < 0.5:
                a.set_at((x, t + 1), (120, 182, 80))
    for _ in range(int(aw * 0.12)):                             # conchas y piedritas con sombra
        x = rnd.randrange(1, aw - 2)
        y = rnd.randrange(shore_top(x) + 3, max(shore_top(x) + 4, shore_wet(x) - 4))
        if rnd.random() < 0.55:
            a.set_at((x, y), (250, 238, 224)); a.set_at((x + 1, y), (236, 196, 180)); a.set_at((x, y + 1), (184, 162, 112))
        else:
            a.set_at((x, y), (150, 142, 126)); a.set_at((x + 1, y), (118, 112, 100)); a.set_at((x, y + 1), (176, 154, 106))
    for _ in range(int(aw * 0.03)):                             # ondulas de viento en la arena seca
        x = rnd.randrange(2, aw - 6)
        y = rnd.randrange(shore_top(x) + 4, max(shore_top(x) + 5, shore_wet(x) - 6))
        for k in range(rnd.randint(3, 5)):
            a.set_at((x + k, y - (1 if k in (1, 2) else 0)), (210, 186, 132))
    # sombra del muelle sobre el agua (a la derecha y al pie)
    px0, py0, pw, ph = PIER
    sx0, sx1 = (px0 + pw) // PX, (px0 + pw) // PX + 3
    for y in range((1040 - COAST_Y0) // PX, (py0 + ph - COAST_Y0) // PX + 4):
        for x in range(sx0, sx1):
            if 0 <= y < ah:
                a.set_at((x, y), (8, 26, 56, 90))
    for y in range((py0 + ph - COAST_Y0) // PX + 4, (py0 + ph - COAST_Y0) // PX + 7):
        for x in range(px0 // PX + 1, sx1):
            if 0 <= y < ah:
                a.set_at((x, y), (8, 26, 56, 80))
    spr = px_up(a)
    _coast[key] = spr
    return spr


def foam_frame(world_w, k):
    """Espuma de la orilla, cuadro k de 8: la linea blanca avanza/retrocede y una segunda ola se deshace."""
    k %= 8
    key = ("foam", world_w, k)
    if key in _coast:
        return _coast[key]
    aw = world_w // PX
    a = pygame.Surface((aw, 48), pygame.SRCALPHA)
    ph = k * math.pi / 4
    for x in range(aw):
        e = shore_wet(x)
        up = 1 if math.sin(ph + x * 0.21) > 0.2 else 0
        a.set_at((x, e - up), (238, 246, 248))
        if math.sin(ph * 2 + x * 0.13) > -0.3:
            a.set_at((x, e - up + 1), (186, 228, 236))
        yr = e + 4 + round(1.5 * math.sin(ph + x * 0.02))
        if (x + k * 2) % 9 < 5:
            a.set_at((x, yr), (150, 210, 226, 210))
    spr = px_up(a)
    _coast[key] = spr
    return spr


def pier_art():
    """Muelle (arte): tablones transversales con junta oscura, veta y clavos, vigas laterales, postes con
    tapa clara que asoman a los lados, frente de 4 filas y pilotes que entran al agua; noray para el barco."""
    if "pier" in _coast:
        return _coast["pier"]
    rnd = random.Random(3)
    pw, ph = PIER[2] // PX, PIER[3] // PX                      # 32 x 128
    a = pygame.Surface((pw + 4, ph + 10), pygame.SRCALPHA)
    PL = ((150, 104, 62), (142, 98, 58), (158, 110, 66), (136, 94, 56))
    for y in range(ph):
        row, r = y // 4, y % 4
        base = PL[(row * 7) % 4]
        for x in range(2, pw + 2):
            if r == 3:
                c = (70, 46, 30)                              # junta
            else:
                c = shade(base, 18) if r == 0 else base
                if rnd.random() < 0.07:
                    c = shade(c, -16)                         # veta
            if x in (2, pw + 1):
                c = (60, 38, 24)
            elif x in (3, pw):
                c = shade(c, -22)                             # viga lateral
            a.set_at((x, y), c)
        if r == 1:                                            # clavos
            a.set_at((5, y), (78, 66, 60)); a.set_at((pw - 2, y), (78, 66, 60))
    for y in range(ph, ph + 4):                               # frente del muelle (grosor)
        for x in range(2, pw + 2):
            c = (104, 70, 42) if y < ph + 3 else (62, 40, 26)
            if (x - 2) % 8 == 7:
                c = (78, 52, 32)
            a.set_at((x, y), c)
    for px_ in (3, 4, 5, pw - 2, pw - 1, pw):                 # pilotes del frente entrando al agua
        for y in range(ph + 4, ph + 10):
            a.set_at((px_, y), (96, 64, 38) if px_ in (3, pw - 2) else (74, 50, 30))
    for k in range(6):                                        # postes laterales con tapa
        y0 = 6 + 24 * k
        if y0 + 4 > ph:
            break
        for x0 in (0, pw):
            for y in range(y0, y0 + 4):
                for x in range(x0, x0 + 4):
                    a.set_at((x, y), (164, 120, 74) if y == y0 else (120, 82, 48))
    for y in range(92, 98):                                   # noray (amarre del barco), lado derecho
        for x in (pw + 1, pw + 2):
            a.set_at((x, y), (196, 150, 98) if y == 92 else (110, 74, 44))
    outline_art(a, (40, 26, 18))
    _coast["pier"] = a
    return a


def pier_sprite():
    if "pier_spr" not in _coast:
        _coast["pier_spr"] = px_up(pier_art())
    return _coast["pier_spr"]


def sign_sprite():
    """Cartel de madera clavado en el muelle (barco bloqueado): tabla con una X roja pintada y poste."""
    if "sign" not in _coast:
        a = pygame.Surface((12, 14), pygame.SRCALPHA)
        for y in range(5, 14):
            a.set_at((5, y), (120, 82, 48)); a.set_at((6, y), (92, 62, 38))
        for y in range(0, 7):
            for x in range(1, 11):
                a.set_at((x, y), (176, 130, 80) if y else (204, 158, 102))
        for i in range(4):
            a.set_at((4 + i, 1 + i + 1), (190, 44, 36)); a.set_at((7 - i, 1 + i + 1), (190, 44, 36))
        outline_art(a, (40, 26, 18))
        _coast["sign"] = px_up(a)
    return _coast["sign"]


# =====================================================================  PUEBLO DE GNOMOS (estilo hobbit) - pixel art por codigo
"""Todo en la grilla de ARTE (x PX) con contorno oscuro, como el resto del mundo:
  - gnome_sprite: gnomos nuevos (gorro, barba, ropa, piernas en 4 cuadros de caminata) con variantes de color
  - hobbit_house: casas de tierra abovedadas con pasto encima, puerta redonda, ventanas redondas iluminadas,
    chimenea de piedra, flores y piedritas del camino
  - smithy: taller de herrero (piedra + techo de paja, fragua encendida, yunque, armas colgadas)
  - stall: puestos de mercadillo rusticos (toldo a rayas con borde festoneado, mostrador de tablas, mercaderia)
  - well_art: pozo de piedra del centro de la plaza;  kitten_box: caja de carton con Lucky asomado"""
_vill = {}
GN_HATS = ((200, 52, 44), (60, 96, 190), (70, 140, 70), (130, 70, 160), (220, 130, 40))
GN_CLOTH = ((64, 120, 64), (70, 92, 150), (120, 84, 54), (170, 140, 60), (110, 60, 60))
GN_BEARD = ((240, 240, 236), (196, 196, 200), (150, 110, 70))
GNOME = (
    ".......o........",
    "......oHo.......",
    "......oHHo......",
    ".....oHHHo......",
    ".....oHHHHo.....",
    "....oHhHHHHo....",
    "...oHhHHHHHHo...",
    "...oooooooooo...",
    "....oSSSSSSo....",
    "....oSEoSESo....",
    "....oSSNNSSo....",
    "...oBBBBBBBBo...",
    "..oCBBBBBBBBCo..",
    "..oCCBBBBBBCCo..",
    "..oSCCBBBBCCSo..",
    "...oCCCCCCCCo...",
    "...oKKKKKKKKo...",
    "...oCCCCCCCCo...",
)


def gnome_sprite(var=0, frame=0, flip=False, patch=False, pipe=False):
    """Gnomo 16x22 de arte. frame 0..3: 0 y 2 parado, 1 pierna izq adelante, 3 pierna der adelante (camina)."""
    key = ("gn", var, frame % 4, flip, patch, pipe)
    sp = _vill.get(key)
    if sp is not None:
        return sp
    hat = GN_HATS[var % len(GN_HATS)]
    cloth = GN_CLOTH[(var * 3 + 1) % len(GN_CLOTH)]
    beard = GN_BEARD[(var // 2) % len(GN_BEARD)]
    pal = {"H": hat, "h": shade(hat, 40), "S": (236, 196, 160), "E": (30, 22, 26), "N": (214, 130, 110),
           "B": beard, "C": cloth, "K": (70, 46, 26)}
    a = pygame.Surface((16, 23), pygame.SRCALPHA)
    bob = 1 if frame % 2 == 1 else 0                          # sube 1 pixel de arte al dar el paso
    for y, r in enumerate(GNOME):
        for x, ch in enumerate(r):
            if ch == "." or ch == "o":
                continue
            a.set_at((x, y - bob + 1), pal[ch])
    # piernas (pantalon + zapato) segun el paso
    P, F = (70, 54, 44), (50, 34, 26)
    lift = {1: (1, 0), 3: (0, 1)}.get(frame % 4, (0, 0))
    for i, (lx, up) in enumerate(((5, lift[0]), (9, lift[1]))):
        y0 = 19 - bob
        pygame.draw.rect(a, P, (lx, y0, 2, 2 - up))
        pygame.draw.rect(a, F, (lx - (1 if i == 0 else 0), y0 + 2 - up, 3, 1))
    if patch:                                                  # parche de pirata + tira
        a.set_at((6, 10 - bob), (16, 12, 14)); a.set_at((5, 10 - bob), (16, 12, 14))
        pygame.draw.line(a, (16, 12, 14), (4, 8 - bob), (11, 9 - bob))
    if pipe:                                                   # pipa
        pygame.draw.line(a, (110, 70, 40), (9, 12 - bob), (12, 13 - bob))
        a.set_at((12, 12 - bob), (90, 56, 30)); a.set_at((13, 12 - bob), (90, 56, 30))
    outline_art(a)
    sp = px_up(a)
    if flip:
        sp = pygame.transform.flip(sp, True, False)
    _vill[key] = sp
    return sp


_roads_cache = {}


def _vnoise(x, y, cell, seed):
    """Ruido de valor suave (interpolado) en la grilla de arte: bordes organicos estables."""
    gx, gy = x // cell, y // cell
    fx, fy = (x % cell) / float(cell), (y % cell) / float(cell)
    h = lambda a, b: ((a * 73856093 ^ b * 19349663 ^ seed * 83492791) & 1023) / 1023.0
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = h(gx, gy) + (h(gx + 1, gy) - h(gx, gy)) * sx
    bot = h(gx, gy + 1) + (h(gx + 1, gy + 1) - h(gx, gy + 1)) * sx
    return top + (bot - top) * sy


def road_layer(roads, ww, wh):
    """CAMINOS DE TIERRA de toda la zona en una capa (cacheada), pintada en la grilla de arte (2 px):
      - bordes ORGANICOS con el pasto (ruido suave: mordiscos de pasto hacia adentro y tierra hacia afuera)
      - canto oscuro donde la tierra se hunde y matas de pasto que invaden el borde
      - textura en 3 tonos, huellas de carro a lo largo del camino, pisadas y piedritas con brillo
      - los cruces se funden (es una sola mancha de tierra: sin parches ni cortes)"""
    key = (roads, ww, wh)
    lay = _roads_cache.get(key)
    if lay is not None:
        return lay
    cw, chh = ww // PX, wh // PX
    sd = {}
    rects = [(rx // PX, ry // PX, rw // PX, rh // PX) for rx, ry, rw, rh in roads]
    for rx, ry, rw, rh in rects:                                  # distancia con signo al camino mas cercano
        for y in range(max(0, ry - 4), min(chh, ry + rh + 4)):
            for x in range(max(0, rx - 4), min(cw, rx + rw + 4)):
                dx = max(rx - x, 0, x - (rx + rw - 1))
                dy = max(ry - y, 0, y - (ry + rh - 1))
                d = math.hypot(dx, dy) if (dx or dy) else -min(x - rx, rx + rw - 1 - x, y - ry, ry + rh - 1 - y) - 1
                if d < sd.get((x, y), 99):
                    sd[(x, y)] = d
    a = pygame.Surface((cw, chh), pygame.SRCALPHA)
    D0, D1, D2 = (146, 110, 72), (130, 96, 60), (164, 128, 86)
    RUT, RIM = (112, 82, 52), (100, 74, 46)
    hh = lambda x, y, k: (x * 92837111 ^ y * 689287499 ^ k * 283923481) & 255
    for (x, y), d in sd.items():
        edge = (_vnoise(x, y, 5, 7) - 0.5) * 4.6 + (_vnoise(x, y, 2, 3) - 0.5) * 1.4
        v = d - edge
        if v < 0:
            n = hh(x, y, 1)
            c = D0 if n < 150 else (D1 if n < 210 else D2)
            if _vnoise(x, y, 7, 11) > 0.68:
                c = shade(c, -10)                                  # manchas de tierra humeda
            if v > -1.2:
                c = RIM                                            # canto hundido del borde
            a.set_at((x, y), c)
        elif v < 1.3 and hh(x, y, 2) < 60:                         # matas de pasto que invaden el borde
            a.set_at((x, y), (88, 150, 62) if hh(x, y, 3) < 160 else (118, 178, 82))
    for rx, ry, rw, rh in rects:                                   # huellas de carro a lo largo de cada tramo
        horiz = rw >= rh
        L, Wd = (rw, rh) if horiz else (rh, rw)
        if Wd < 14:
            continue
        for frac in (0.32, 0.68):
            off = int(Wd * frac)
            for t in range(2, L - 2):
                if hh(t, off, 4) < 40:
                    continue
                x, y = (rx + t, ry + off) if horiz else (rx + off, ry + t)
                wob = 1 if _vnoise(t, off, 9, 5) > 0.6 else 0
                if horiz:
                    y += wob
                else:
                    x += wob
                if sd.get((x, y), 99) < -2:
                    a.set_at((x, y), RUT)
    rnd = random.Random(len(roads) * 31 + ww)
    cells = [k for k, d in sd.items() if d < -2]
    for _ in range(len(cells) // 90):                                 # piedritas con brillo y pisadas
        x, y = rnd.choice(cells)
        if rnd.random() < 0.7:
            a.set_at((x, y), (138, 134, 126))
            if (x + 1, y) in sd:
                a.set_at((x + 1, y), (150, 146, 138))
            if sd.get((x, y - 1), 99) < 0:
                a.set_at((x, y - 1), (196, 192, 184))
        else:
            a.set_at((x, y), RUT)
            a.set_at((x + 2, y + 1), RUT)
    lay = _roads_cache[key] = pygame.transform.scale(a, (cw * PX, chh * PX))
    return lay


HOUSE_ROOFS = (((170, 72, 54), (128, 50, 38), (204, 104, 76)),        # tejas de arcilla
               ((78, 96, 132), (56, 70, 100), (110, 130, 166)),       # pizarra
               ((98, 130, 64), (72, 100, 46), (130, 164, 86)),        # tejas con musgo
               ((180, 140, 74), (140, 104, 52), (212, 172, 100)))     # paja
HOUSE_WALLS = ((234, 216, 178), (224, 204, 164), (214, 196, 160))


def hobbit_house(wa=110, ha=80, door=(170, 60, 40), seed=1, sign=None):
    """CASA GNOMA (vista 3/4, grilla de arte x PX, contorno oscuro). Mismo lienzo y huella que antes (las colisiones
    no cambian), con estructura completa:
      - techo de tejas por hileras desfasadas (4 materiales segun la casa), cumbrera, alero que da sombra a la pared
      - paredes de entramado: revoque con textura, vigas, solera, riostras en cruz
      - cimiento de piedras irregulares con junta
      - puerta en arco con tablas, bisagras de hierro, picaporte, marco de piedra y escalon
      - dos ventanas con marco, parteluz, vidrio con luz calida, postigos y jardinera con flores
      - chimenea de piedra con sombrerete, farol junto a la puerta, enredadera en una esquina y pasto al pie"""
    key = ("house2", wa, ha, door, seed, sign)
    if key in _vill:
        return _vill[key]
    rnd = random.Random(seed)
    a = pygame.Surface((wa, ha), pygame.SRCALPHA)
    R0, R1, R2 = HOUSE_ROOFS[seed % len(HOUSE_ROOFS)]
    WL = HOUSE_WALLS[seed % len(HOUSE_WALLS)]
    BEAM, BEAM_D = (104, 68, 40), (72, 46, 26)
    cx = wa // 2
    base = ha - 2
    fh = 5                                                   # cimiento
    roof_top = 9
    eave = int(ha * 0.50)
    wx0, wx1 = 6, wa - 7
    wall_bot = base - fh
    hsh = lambda x, y: (x * 73 + y * 151 + seed * 37) % 97   # ruido estable
    # ---- paredes (revoque) ----
    for y in range(eave, wall_bot):
        for x in range(wx0, wx1 + 1):
            n = hsh(x, y)
            c = WL if n > 20 else shade(WL, -10)
            if x > wx1 - 5:
                c = shade(c, -18)                             # costado en sombra
            a.set_at((x, y), c)
    for y in (eave, eave + 1, eave + 2):                     # sombra del alero sobre la pared
        pygame.draw.line(a, shade(WL, -60 + (y - eave) * 18), (wx0, y), (wx1, y))
    # ---- entramado ----
    dw = max(14, (wa // 7) // 2 * 2)
    posts = (wx0, wx1, cx - dw // 2 - 6, cx + dw // 2 + 5)
    for px_ in posts:
        pygame.draw.rect(a, BEAM, (px_, eave + 2, 2, wall_bot - eave - 2))
        pygame.draw.line(a, BEAM_D, (px_ + 1, eave + 2), (px_ + 1, wall_bot - 1))
    pygame.draw.rect(a, BEAM, (wx0, eave + 3, wx1 - wx0 + 1, 2))                  # solera alta
    pygame.draw.rect(a, BEAM, (wx0, wall_bot - 2, wx1 - wx0 + 1, 2))              # solera baja
    for (xa, xb) in ((wx0 + 2, posts[2] - 1), (posts[3] + 2, wx1 - 1)):          # riostras en cruz
        if xb - xa > 10:
            pygame.draw.line(a, BEAM_D, (xa, wall_bot - 3), (xa + 6, eave + 6))
            pygame.draw.line(a, BEAM_D, (xb, wall_bot - 3), (xb - 6, eave + 6))
    # ---- cimiento de piedra ----
    for y in range(wall_bot, base + 1):
        row = (y - wall_bot) // 3
        for x in range(wx0 - 2, wx1 + 3):
            off = 3 if row % 2 else 0
            edge = (x + off) % 7 == 0 or (y - wall_bot) % 3 == 2
            v = hsh(x // 7, row)
            c = (126, 122, 116) if v % 3 == 0 else ((144, 140, 132) if v % 3 == 1 else (112, 108, 102))
            a.set_at((x, y), (82, 78, 74) if edge else c)
    # ---- techo de tejas ----
    for y in range(roof_top, eave + 1):
        k = (y - roof_top) / float(max(1, eave - roof_top))
        hw = int(wa * 0.30 + (wa / 2 - 1 - wa * 0.30) * k)
        r = (y - roof_top) // 3
        off = 3 if r % 2 else 0
        for x in range(cx - hw, cx + hw + 1):
            c = R0 if hsh(x // 6 + r, r) % 4 else R2
            if (y - roof_top) % 3 == 2:
                c = R1                                       # borde inferior de cada hilera
            elif (x - cx + off) % 6 == 0:
                c = R1                                       # junta entre tejas
            if x > cx + hw * 0.55:
                c = shade(c, -16)                            # faldon en sombra
            if x <= cx - hw + 1 or x >= cx + hw - 1:
                c = shade(R1, -20)                           # canto del techo
            a.set_at((x, y), c)
    pygame.draw.line(a, shade(R1, -40), (cx - int(wa / 2 - 1), eave), (cx + int(wa / 2 - 1), eave))   # alero
    rw = int(wa * 0.30)
    pygame.draw.rect(a, shade(R1, -10), (cx - rw, roof_top - 2, rw * 2 + 1, 3))       # cumbrera
    pygame.draw.line(a, R2, (cx - rw + 1, roof_top - 2), (cx + rw - 1, roof_top - 2))
    # ---- chimenea ----
    chx = cx + int(wa * 0.18)
    for y in range(1, roof_top + 9):
        for x in range(chx, chx + 8):
            v = hsh(x // 4, y // 3)
            c = (132, 126, 120) if v % 2 else (112, 106, 100)
            if y % 3 == 0 or (x + (y // 3) * 2) % 4 == 0:
                c = (84, 80, 76)
            a.set_at((x, y), c)
    pygame.draw.rect(a, (70, 66, 62), (chx - 1, 0, 10, 2))
    # ---- puerta en arco ----
    dh = wall_bot - eave - 6
    dx0, dy1 = cx - dw // 2, wall_bot + 1
    dy0 = dy1 - dh
    pygame.draw.rect(a, (128, 124, 116), (dx0 - 2, dy0 + dw // 2 - 1, dw + 4, dh - dw // 2 + 2))     # marco de piedra
    pygame.draw.circle(a, (128, 124, 116), (cx, dy0 + dw // 2), dw // 2 + 2)
    pygame.draw.rect(a, door, (dx0, dy0 + dw // 2, dw, dh - dw // 2))
    pygame.draw.circle(a, door, (cx, dy0 + dw // 2), dw // 2)
    for k_ in range(dx0 + 3, dx0 + dw, 3):                                         # tablas
        pygame.draw.line(a, shade(door, -36), (k_, dy0 + 2 + max(0, dw // 2 - int(math.sqrt(max(0, (dw / 2) ** 2 - (k_ - cx) ** 2))))), (k_, dy1 - 1))
    for hy in (dy0 + dw // 2 + 2, dy1 - 5):                                         # bisagras
        pygame.draw.line(a, (40, 36, 40), (dx0, hy), (dx0 + dw // 2, hy))
    a.set_at((dx0 + dw - 3, dy0 + dh // 2 + 2), (250, 210, 90))                     # picaporte
    pygame.draw.rect(a, (150, 146, 138), (dx0 - 3, base - 1, dw + 6, 2))            # escalon
    # ---- ventanas ----
    wy = eave + (wall_bot - eave) // 2 - 6
    for wcx in (cx - int(wa * 0.29), cx + int(wa * 0.29)):
        x0 = wcx - 6
        pygame.draw.rect(a, BEAM_D, (x0 - 1, wy - 1, 14, 12))
        pygame.draw.rect(a, (255, 210, 116), (x0, wy, 12, 10))
        pygame.draw.rect(a, (255, 236, 170), (x0 + 1, wy + 1, 4, 3))                 # reflejo
        pygame.draw.line(a, BEAM_D, (wcx, wy), (wcx, wy + 9))
        pygame.draw.line(a, BEAM_D, (x0, wy + 4), (x0 + 11, wy + 4))
        for sx_ in (x0 - 5, x0 + 13):                                               # postigos
            pygame.draw.rect(a, door, (sx_, wy - 1, 4, 12))
            pygame.draw.line(a, shade(door, -36), (sx_ + 2, wy - 1), (sx_ + 2, wy + 10))
        pygame.draw.rect(a, (110, 72, 40), (x0 - 2, wy + 11, 16, 3))                 # jardinera
        for fx in range(x0 - 1, x0 + 13, 2):
            a.set_at((fx, wy + 10), rnd.choice(((230, 80, 100), (250, 220, 90), (190, 120, 240), (255, 255, 255))))
            a.set_at((fx + 1, wy + 10), (70, 130, 52))
    # ---- farol junto a la puerta ----
    lx = dx0 + dw + 5
    pygame.draw.line(a, (40, 36, 40), (lx, dy0 + 6), (lx + 3, dy0 + 6))
    pygame.draw.rect(a, (40, 36, 40), (lx + 2, dy0 + 7, 4, 6))
    pygame.draw.rect(a, (255, 220, 120), (lx + 3, dy0 + 8, 2, 4))
    # ---- enredadera y pasto al pie ----
    vx = wx0 + 1 if seed % 2 else wx1 - 2
    for y in range(wall_bot, eave + 4, -1):
        if hsh(vx, y) % 3:
            a.set_at((vx + (y % 3) - 1, y), (70, 130, 52) if y % 2 else (96, 160, 70))
    for x in range(wx0 - 2, wx1 + 3):
        if hsh(x, 3) % 4 == 0:
            a.set_at((x, base), (84, 150, 62))
            a.set_at((x, base - 1), (110, 176, 80))
    outline_art(a, (30, 22, 16))
    sp = px_up(a)
    _vill[key] = sp
    return sp


def smithy_art():
    """Taller del herrero: muro de piedra, vigas, techo de paja con chimenea grande, boca de la fragua (el fuego se
    anima aparte), yunque, barril de agua y armas colgadas."""
    if "smithy" in _vill:
        return _vill["smithy"]
    rnd = random.Random(5)
    a = pygame.Surface((96, 72), pygame.SRCALPHA)
    for y in range(30, 70):                                               # muro de piedra
        for x in range(4, 92):
            c = (118, 112, 106) if ((x // 6) + (y // 4)) % 2 else (104, 98, 92)
            if y % 4 == 0 or (x + (y // 4) * 3) % 6 == 0:
                c = (74, 70, 66)
            a.set_at((x, y), c)
    for x in (4, 34, 62, 91):                                             # vigas
        pygame.draw.rect(a, (96, 64, 36), (x - 1, 30, 3, 40))
    pygame.draw.rect(a, (96, 64, 36), (2, 30, 92, 3))
    for y in range(6, 32):                                                # techo de paja
        k = (y - 6) / 26.0
        half = int(20 + 28 * k)
        for x in range(48 - half, 48 + half):
            c = (196, 160, 80) if (x + y * 2) % 5 else (170, 134, 62)
            if y % 5 == 0:
                c = (150, 116, 52)
            a.set_at((x, y), c)
    pygame.draw.rect(a, (110, 104, 100), (64, 0, 12, 18))                 # chimenea
    pygame.draw.rect(a, (80, 76, 72), (64, 0, 12, 2))
    pygame.draw.rect(a, (30, 18, 14), (40, 44, 22, 22))                   # boca de la fragua (negra: el fuego va encima)
    pygame.draw.rect(a, (74, 70, 66), (38, 42, 26, 3))
    for i, c in enumerate(((200, 204, 214), (176, 180, 190), (150, 120, 70))):   # armas colgadas
        pygame.draw.line(a, c, (10 + i * 6, 38), (10 + i * 6, 54), 2)
        pygame.draw.rect(a, (110, 70, 40), (9 + i * 6, 54, 4, 3))
    pygame.draw.rect(a, (80, 56, 34), (74, 52, 12, 16))                   # barril de agua
    pygame.draw.rect(a, (60, 120, 170), (75, 52, 10, 3))
    pygame.draw.rect(a, (120, 124, 130), (74, 58, 12, 1))
    outline_art(a, (30, 22, 16))
    _vill["smithy"] = px_up(a)
    return _vill["smithy"]


def anvil_art():
    if "anvil" not in _vill:
        a = pygame.Surface((16, 10), pygame.SRCALPHA)
        pygame.draw.rect(a, (70, 72, 80), (2, 0, 12, 3)); pygame.draw.rect(a, (100, 104, 112), (2, 0, 12, 1))
        pygame.draw.polygon(a, (70, 72, 80), ((14, 0), (16, 1), (14, 3)))
        pygame.draw.rect(a, (56, 58, 66), (6, 3, 4, 4)); pygame.draw.rect(a, (56, 58, 66), (4, 7, 8, 3))
        outline_art(a)
        _vill["anvil"] = px_up(a)
    return _vill["anvil"]


STALL_STYLE = {
    "food": ((200, 60, 50), (240, 232, 214), "food"),
    "rings": ((70, 90, 170), (236, 228, 200), "rings"),
    "daily": ((70, 130, 70), (240, 230, 200), "mixed"),
    "fish": ((60, 110, 150), (230, 236, 240), "fish"),
}


def stall_art(kind="food"):
    """Puesto de mercadillo rustico 60x46 de arte: postes, toldo a rayas con borde festoneado, mostrador de tablas,
    cajones y la mercaderia de cada rubro (pan, manzanas y queso / pociones / anillos / mezcla)."""
    key = ("stall", kind)
    if key in _vill:
        return _vill[key]
    c1, c2, goods = STALL_STYLE.get(kind, STALL_STYLE["food"])
    a = pygame.Surface((60, 46), pygame.SRCALPHA)
    W_, WL, WD = (138, 92, 54), (176, 126, 78), (96, 62, 36)
    for x in (4, 54):                                                     # postes
        pygame.draw.rect(a, W_, (x, 8, 3, 36)); pygame.draw.rect(a, WL, (x, 8, 1, 36))
    for i in range(0, 60, 6):                                             # toldo a rayas
        pygame.draw.rect(a, c1 if (i // 6) % 2 == 0 else c2, (i, 2, 6, 10))
    pygame.draw.rect(a, shade(c1, 30), (0, 2, 60, 1))
    for i in range(0, 60, 6):                                             # borde festoneado
        pygame.draw.circle(a, c1 if (i // 6) % 2 == 0 else c2, (i + 3, 12), 3)
    pygame.draw.rect(a, WD, (2, 30, 56, 2))                               # mostrador
    pygame.draw.rect(a, W_, (2, 32, 56, 10)); pygame.draw.rect(a, WL, (2, 32, 56, 1))
    for x in range(8, 56, 12):
        pygame.draw.line(a, WD, (x, 33), (x, 41))
    rnd = random.Random(len(kind))
    if goods in ("food", "mixed"):
        for i in range(5):
            pygame.draw.circle(a, (210, 50, 40), (9 + i * 3, 28), 2)       # manzanas
        pygame.draw.ellipse(a, (214, 160, 90), (25, 24, 12, 6)); pygame.draw.line(a, (180, 120, 60), (27, 26), (34, 26))   # pan
        pygame.draw.polygon(a, (240, 200, 80), ((40, 30), (50, 30), (45, 24)))                                               # queso
    if goods in ("rings", "mixed"):
        for i in range(6):
            pygame.draw.circle(a, (240, 200, 70) if i % 2 else (210, 214, 224), (10 + i * 7, 28), 2, 1)
        for i, c in enumerate(((220, 60, 60), (60, 160, 220), (90, 200, 90))):
            pygame.draw.rect(a, c, (44 + i * 4, 23, 3, 6)); pygame.draw.rect(a, (230, 230, 240), (44 + i * 4, 21, 3, 2))
    if goods == "fish":
        for i in range(4):
            pygame.draw.ellipse(a, (140, 170, 190), (8 + i * 11, 25, 9, 4)); a.set_at((8 + i * 11, 27), (60, 80, 100))
    pygame.draw.rect(a, (110, 74, 42), (6, 42, 10, 4)); pygame.draw.rect(a, (110, 74, 42), (44, 42, 10, 4))   # cajones
    outline_art(a, (30, 22, 16))
    _vill[key] = px_up(a)
    return _vill[key]


def cave_mouth_art():
    """BOCA DE LA CUEVA DEL BOSQUE (pixel art 70x48 x PX): monticulo de rocas grises con musgo, arco oscuro que se
    pierde hacia adentro y un par de estalactitas en el borde. Luz arriba-izquierda, contorno oscuro."""
    if "cave_mouth" not in _vill:
        a = pygame.Surface((70, 48), pygame.SRCALPHA)
        R, RL, RD, M = (112, 104, 112), (150, 142, 148), (76, 70, 80), (86, 128, 62)
        rnd = random.Random(9)
        for cx, cy, r in ((14, 30, 13), (56, 30, 13), (24, 18, 13), (46, 18, 13), (35, 14, 13), (8, 40, 8), (62, 40, 8)):
            pygame.draw.circle(a, RD, (cx, cy), r)
            pygame.draw.circle(a, R, (cx - 1, cy - 1), r - 1)
            pygame.draw.circle(a, RL, (cx - 3, cy - 3), max(2, r - 7))
        pygame.draw.ellipse(a, (16, 12, 18), (20, 20, 30, 40))                  # el arco oscuro
        pygame.draw.ellipse(a, (34, 28, 36), (22, 22, 26, 30))
        pygame.draw.ellipse(a, (10, 8, 12), (26, 28, 18, 24))
        for x in (25, 31, 41, 45):                                                # estalactitas
            pygame.draw.line(a, RD, (x, 21), (x, 21 + rnd.randint(2, 4)))
        for _ in range(16):                                                       # musgo
            x, y = rnd.randint(4, 66), rnd.randint(6, 30)
            if a.get_at((x, y))[3] and not (20 <= x <= 50 and y >= 20):
                a.set_at((x, y), M)
        pygame.draw.rect(a, (0, 0, 0, 0), (24, 44, 22, 4))
        outline_art(a)
        _vill["cave_mouth"] = px_up(a)
    return _vill["cave_mouth"]


def well_art():
    if "well" not in _vill:
        a = pygame.Surface((34, 30), pygame.SRCALPHA)
        pygame.draw.rect(a, (96, 64, 36), (4, 0, 2, 18)); pygame.draw.rect(a, (96, 64, 36), (28, 0, 2, 18))
        pygame.draw.polygon(a, (150, 70, 50), ((0, 4), (17, -4), (34, 4), (30, 6), (4, 6)))
        pygame.draw.line(a, (96, 64, 36), (5, 8), (29, 8))
        pygame.draw.line(a, (180, 170, 150), (17, 8), (17, 16))
        pygame.draw.ellipse(a, (120, 116, 112), (1, 14, 32, 16))
        pygame.draw.ellipse(a, (40, 60, 90), (5, 16, 24, 9))
        pygame.draw.ellipse(a, (70, 110, 160), (8, 17, 18, 6))
        for x in range(2, 32, 5):
            pygame.draw.line(a, (90, 86, 84), (x, 22), (x, 27))
        outline_art(a, (30, 22, 16))
        _vill["well"] = px_up(a)
    return _vill["well"]


def kitten_box(blink=False, empty=False):
    """Caja de carton con Lucky (minigato naranja, redondo) asomado. blink: ojos cerrados."""
    key = ("box", blink, empty)
    if key in _vill:
        return _vill[key]
    a = pygame.Surface((24, 20), pygame.SRCALPHA)
    if not empty:                                                         # Lucky asomando
        O, OL, OD = (240, 150, 60), (255, 190, 110), (200, 110, 40)
        pygame.draw.circle(a, O, (12, 9), 6)
        pygame.draw.polygon(a, O, ((6, 6), (7, 1), (10, 4))); pygame.draw.polygon(a, O, ((18, 6), (17, 1), (14, 4)))
        a.set_at((8, 3), (255, 170, 170)); a.set_at((16, 3), (255, 170, 170))
        pygame.draw.line(a, OL, (9, 5), (15, 5))
        pygame.draw.line(a, OD, (7, 8), (9, 8)); pygame.draw.line(a, OD, (15, 8), (17, 8))       # rayitas
        if blink:
            pygame.draw.line(a, (40, 26, 20), (9, 9), (10, 9)); pygame.draw.line(a, (40, 26, 20), (14, 9), (15, 9))
        else:
            a.set_at((9, 9), (30, 20, 16)); a.set_at((15, 9), (30, 20, 16)); a.set_at((10, 8), (255, 255, 255))
        a.set_at((12, 11), (240, 120, 130))
    C, CL, CD = (182, 140, 90), (210, 170, 116), (140, 104, 62)           # caja de carton
    pygame.draw.rect(a, C, (2, 11, 20, 9)); pygame.draw.rect(a, CL, (2, 11, 20, 1))
    pygame.draw.polygon(a, CL, ((2, 11), (0, 8), (8, 8), (9, 11)))
    pygame.draw.polygon(a, CD, ((22, 11), (24, 8), (16, 8), (15, 11)))
    pygame.draw.line(a, CD, (12, 12), (12, 19))
    outline_art(a, (30, 22, 16))
    _vill[key] = px_up(a)
    return _vill[key]


class Crack:
    """Grieta PROCEDURAL en el suelo, en el punto exacto de un impacto: crater oscuro + rayos quebrados que se
    ramifican, con borde claro (luz) y fondo rojizo. Crece en 0.4 s; las temporales se borran con el tiempo."""

    def __init__(self, x, y, scale=1.0, life=None, seed=None):
        self.x, self.y, self.scale, self.life = x, y, scale, life
        self.t = 0.0
        rnd = random.Random(seed if seed is not None else int(x * 7 + y * 13))
        self.lines = []                                     # (puntos, grosor)
        n = rnd.randint(7, 9)
        for i in range(n):
            a = i * TAU / n + rnd.uniform(-0.25, 0.25)
            L = rnd.uniform(90, 170) * scale
            pts, px, py, ang = [(0.0, 0.0)], 0.0, 0.0, a
            segs = rnd.randint(4, 6)
            for k in range(segs):
                ang += rnd.uniform(-0.45, 0.45)
                px += math.cos(ang) * L / segs
                py += math.sin(ang) * L / segs * 0.55          # perspectiva cenital: el suelo se ve achatado
                pts.append((px, py))
                if k == segs // 2 and rnd.random() < 0.6:     # ramas
                    b, bx, by = ang + rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.0), px, py
                    br = [(bx, by)]
                    for _ in range(3):
                        b += rnd.uniform(-0.4, 0.4)
                        bx += math.cos(b) * L * 0.12; by += math.sin(b) * L * 0.12 * 0.55
                        br.append((bx, by))
                    self.lines.append((br, max(2, int(4 * scale))))
            self.lines.append((pts, max(2, int(8 * scale))))
        self.rocks = [(rnd.uniform(-60, 60) * scale, rnd.uniform(-30, 30) * scale, rnd.choice((2, 4, 4, 6))) for _ in range(int(16 * scale))]

    def update(self, dt):
        self.t += dt
        return self.life is None or self.t < self.life

    def draw(self, s, ox, oy):
        g = min(1.0, self.t / 0.4)                           # crecimiento
        fade = 1.0 if self.life is None else max(0.0, min(1.0, (self.life - self.t) / 0.8))
        if fade <= 0:
            return
        cx, cy = self.x - ox, self.y - oy
        cr = 34 * self.scale
        shadow(s, cx - cr, cy - cr * 0.5, cr * 2, cr, int(150 * fade))       # crater
        for pts, w_ in self.lines:
            n = max(2, int(len(pts) * g + 0.999))
            seg = [(cx + px, cy + py) for px, py in pts[:n]]
            if len(seg) < 2:
                continue
            pygame.draw.lines(s, (int(60 * fade), int(40 * fade), int(34 * fade)), False, [(x_ + 2, y_ + 2) for x_, y_ in seg], int(w_) + 2)
            pygame.draw.lines(s, (int(16 * fade), int(10 * fade), int(12 * fade)), False, seg, int(w_))
            if w_ >= 4:
                pygame.draw.lines(s, (int(120 * fade), int(40 * fade), int(20 * fade)), False, seg, 2)   # brillo rojo del fondo
        for rx, ry, rs in self.rocks:
            pygame.draw.rect(s, (int(110 * fade), int(92 * fade), int(76 * fade)), (round(cx + rx), round(cy + ry), rs, rs))


def draw_lamp(s, x, y):
    """Farola de la aldea en pixel art; el farol brilla mas de noche."""
    night = G.hour >= 18 or G.hour < 6.5
    shadow(s, x - 7, y - 3, 14, 6)
    pygame.draw.rect(s, (20, 12, 26), (x - 3, y - 34, 6, 35))
    pygame.draw.rect(s, (70, 70, 84), (x - 2, y - 33, 4, 33))
    pygame.draw.rect(s, (110, 110, 126), (x - 2, y - 33, 1, 33))
    pygame.draw.rect(s, (20, 12, 26), (x - 7, y - 47, 14, 15))
    pygame.draw.rect(s, (255, 214, 120) if night else (150, 140, 110), (x - 5, y - 45, 10, 11))
    pygame.draw.rect(s, (255, 250, 210) if night else (190, 186, 160), (x - 3, y - 43, 3, 4))
    pygame.draw.rect(s, (52, 52, 66), (x - 8, y - 49, 16, 3))


# ---------------- ARBOLES procedurales en pixel art (reemplazan al PNG de 32x32 estirado) ----------------
TREE_PALETTES = {
    "verde": ((26, 70, 40), (44, 112, 52), (84, 160, 64), (150, 206, 96)),
    "pino": ((20, 62, 52), (36, 100, 72), (66, 146, 90), (128, 198, 122)),
    "oliva": ((48, 72, 32), (84, 114, 44), (128, 158, 62), (188, 204, 110)),
    "magico": ((22, 46, 78), (36, 92, 128), (66, 156, 178), (160, 236, 230)),
}
_tree_cache = {}


def make_tree(v, h, pal="verde"):
    """Arbol de alto h (px de pantalla): copa en capas (sombra / medio / luz / brillo), hojas sueltas, tronco con corteza,
    raices y contorno. Se pinta a media resolucion y se escala x2 (pixel de 2 px, coherente con los personajes)."""
    key = (v, h, pal)
    t = _tree_cache.get(key)
    if t is not None:
        return t
    rnd = random.Random(v * 977 + h)
    dk, md, lt, hi = TREE_PALETTES[pal]
    h2 = max(16, h // 2)
    w2 = int(h2 * 0.95)
    sf = pygame.Surface((w2, h2), pygame.SRCALPHA)
    cx = w2 // 2
    # tronco
    ty0 = int(h2 * 0.52)
    tw = max(3, h2 // 8)
    pygame.draw.rect(sf, (98, 64, 40), (cx - tw // 2, ty0, tw, h2 - ty0 - 1))
    pygame.draw.rect(sf, (66, 42, 28), (cx + tw // 2 - 1, ty0, 1, h2 - ty0 - 1))
    pygame.draw.rect(sf, (128, 88, 56), (cx - tw // 2, ty0, 1, h2 - ty0 - 1))
    sf.set_at((cx - tw // 2 - 1, h2 - 2), (78, 52, 34)); sf.set_at((cx + tw // 2, h2 - 2), (66, 42, 28))
    for k in range(ty0 + 2, h2 - 2, 3):
        sf.set_at((cx - tw // 2 + 1 + (k % 2), k), (70, 46, 30))
    # copa
    R = h2 * 0.33
    ccx, ccy = cx, h2 * 0.38
    blobs = [(0, 0, 1.0), (-0.58, 0.28, 0.68), (0.58, 0.28, 0.68), (-0.3, -0.48, 0.64), (0.36, -0.42, 0.6), (0.0, 0.5, 0.66)]
    blobs = [(ccx + bx * R + rnd.uniform(-1, 1), ccy + by * R + rnd.uniform(-1, 1), br * R) for bx, by, br in blobs]
    for bx, by, br in blobs:
        pygame.draw.circle(sf, dk, (round(bx), round(by + 1.5)), round(br))
    for bx, by, br in blobs:
        pygame.draw.circle(sf, md, (round(bx), round(by)), round(br * 0.9))
    for bx, by, br in blobs:
        pygame.draw.circle(sf, lt, (round(bx - br * 0.25), round(by - br * 0.3)), round(br * 0.52))
    for bx, by, br in blobs[3:5] + blobs[:1]:
        pygame.draw.circle(sf, hi, (round(bx - br * 0.35), round(by - br * 0.45)), max(1, round(br * 0.2)))
    # hojas sueltas (textura)
    for _ in range(int(R * R * 0.9)):
        x, y = rnd.randrange(w2), rnd.randrange(int(h2 * 0.75))
        c = sf.get_at((x, y))
        if c[3] == 0:
            continue
        rgb = (c[0], c[1], c[2])
        if rgb == md:
            sf.set_at((x, y), dk if rnd.random() < 0.6 else lt)
        elif rgb == lt and rnd.random() < 0.5:
            sf.set_at((x, y), hi if rnd.random() < 0.3 else md)
    if v % 6 == 5 and pal != "magico":                     # algunos con frutos
        for _ in range(4):
            x, y = int(ccx + rnd.uniform(-R, R) * 0.8), int(ccy + rnd.uniform(-R, R) * 0.6)
            if sf.get_at((x, y))[3]:
                sf.set_at((x, y), (220, 50, 50)); sf.set_at((x, y - 1), (255, 140, 120))
    if pal == "magico":                                     # destellos del bosque magico
        for _ in range(5):
            x, y = int(ccx + rnd.uniform(-R, R)), int(ccy + rnd.uniform(-R, R))
            if 0 <= x < w2 and 0 <= y < h2 and sf.get_at((x, y))[3]:
                sf.set_at((x, y), (230, 255, 250))
    sf = pixel_enhance(sf, outline=True, shade=False)          # contorno de 1 pixel de arte (= 2 px), como todo
    t = pygame.transform.scale(sf, (sf.get_width() * 2, sf.get_height() * 2))
    _tree_cache[key] = t
    return t


_shadow_cache = {}


def soft_shadow(w, h, a=90):
    """Sombra ovalada semitransparente (cacheada)."""
    key = (w, h, a)
    s = _shadow_cache.get(key)
    if s is None:
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, a), (0, 0, w, h))
        pygame.draw.ellipse(s, (0, 0, 0, min(255, a + 40)), (w // 5, h // 5, w * 3 // 5, h * 3 // 5))
        _shadow_cache[key] = s
    return s


class Obj:
    """Objeto del mundo (sprite anclado abajo-centro). fn(game) puede devolver un generador (guion)."""

    def __init__(self, x, y, sprite=None, h=0, prompt="", fn=None, reach=55, tint=None, flip=False, vis=None, draw_fn=None, solid=None, name=""):
        self.x, self.y, self.sprite, self.h, self.prompt, self.fn = x, y, sprite, h, prompt, fn
        self.reach, self.tint, self.flip, self.vis, self.draw_fn, self.name = reach, tint, flip, vis, draw_fn, name
        self.r = 8
        self.solid = solid
        self.alive = True

    def visible(self):
        return self.vis() if self.vis else True

    def text(self):
        return self.prompt() if callable(self.prompt) else self.prompt

    def interact(self, game):
        return self.fn(game) if self.fn else None

    def update(self, dt, w):
        pass

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        if self.sprite:
            sp = img(self.sprite, self.h, self.flip, self.tint)
            s.blit(sp, (x - sp.get_width() / 2, y - sp.get_height()))
        if self.draw_fn:
            self.draw_fn(s, x, y)


class Npc(Obj):
    """Gnomo / personaje que deambula cerca de su lugar."""

    def __init__(self, x, y, sprite="sprites/npc/gnomo.png", h=40, prompt="", fn=None, wander=0, tint=None, name="", vis=None, draw_fn=None):
        super().__init__(x, y, sprite, h, prompt, fn, 55, tint, name=name, vis=vis, draw_fn=draw_fn)
        self.home = (x, y)
        self.wander = wander
        self.tx, self.ty = x, y
        self.t = random.uniform(0, 4)
        self.walk = 0
        self.moving = False
        self.var = random.randint(0, 9)          # variante de gnomo (gorro / ropa / barba)
        self.patch = self.pipe = self.hammer = False
        self.pose = None

    def update(self, dt, w):
        self.moving = False
        at = getattr(self, "auto_to", None)
        if at is not None:                                         # caminata guiada (cinematicas)
            d = dist(self.x, self.y, at[0], at[1])
            if d > 3:
                nx, ny = norm(at[0] - self.x, at[1] - self.y)
                sp = at[2] if len(at) > 2 else 110
                self.x += nx * min(d, sp * dt)
                self.y += ny * min(d, sp * dt)
                if abs(nx) > 0.2:
                    self.flip = nx < 0
                self.moving = True
                self.walk += dt * 12
                return
            self.auto_to = None
        if getattr(self, "panic", 0) > 0:                          # gnomos en panico: corren en circulitos y tiemblan
            self.panic -= dt
            a = self.walk * 0.6 + self.home[0]
            self.x = self.home[0] + math.cos(a) * 18
            self.y = self.home[1] + math.sin(a) * 9
            self.flip = math.sin(a) > 0
            self.moving = True
            self.walk += dt * 16
            return
        if not self.wander:
            return
        self.t -= dt
        if self.t <= 0:
            self.t = random.uniform(2, 6)
            self.tx = self.home[0] + random.uniform(-self.wander, self.wander)
            self.ty = self.home[1] + random.uniform(-self.wander * 0.6, self.wander * 0.6)
        d = dist(self.x, self.y, self.tx, self.ty)
        if d > 4:
            nx, ny = norm(self.tx - self.x, self.ty - self.y)
            ox, oy = self.x, self.y
            w.move(self, nx * 40 * dt, ny * 40 * dt)
            self.flip = nx < 0
            self.moving = True
            self.walk += dt * 10
            if dist(ox, oy, self.x, self.y) < 0.1:
                self.t = 0

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        if self.sprite == "sprites/npc/gnomo.png" and getattr(self, "fallen", 0) > 0:
            # gnomo PATEADO: tirado en el suelo (acostado) con estrellitas que le giran sobre la cabeza
            sp = pygame.transform.rotate(gnome_sprite(self.var, 0, self.flip, self.patch, self.pipe), -90 if self.flip else 90)
            shadow(s, x - 20, y - 5, 40, 8)
            s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 6))
            t_ = pygame.time.get_ticks() / 1000.0
            for i in range(3):
                a_ = t_ * 4 + i * TAU / 3
                sx_, sy_ = int(x + math.cos(a_) * 14) // 2 * 2, int(y - 30 + math.sin(a_) * 5) // 2 * 2
                pygame.draw.rect(s, (255, 230, 90), (sx_ - 2, sy_, 6, 2)); pygame.draw.rect(s, (255, 230, 90), (sx_, sy_ - 2, 2, 6))
            return
        if self.sprite == "sprites/npc/gnomo.png":
            # GNOMO nuevo (pixel art): 4 cuadros de caminata (piernas alternadas + paso con rebote de 1 pixel de arte)
            fr = (int(self.walk * 0.8) % 4) if self.moving else 0
            sp = gnome_sprite(self.var, fr, self.flip, self.patch, self.pipe)
            shadow(s, x - 11, y - 4, 22, 7)
            s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 4))
            if self.hammer:                                         # herrero: martillo que sube y golpea el yunque
                ph = getattr(self, "hammer_ph", (pygame.time.get_ticks() / 1000.0 * 1.6) % 1.0)
                ang = -1.9 + 1.9 * (ph / 0.25) if ph < 0.25 else (-1.9 * min(1.0, (ph - 0.25) / 0.6))
                hx, hy = x + 8, y - 22
                ex, ey = hx + math.cos(ang) * 16, hy + math.sin(ang) * 16
                pygame.draw.line(s, (110, 70, 40), (hx, hy), (ex, ey), 3)
                pygame.draw.rect(s, (90, 92, 100), (ex - 4, ey - 3, 8, 6))
        elif self.sprite == FISHER_SPRITE:
            draw_fisher(self, s, x, y)                              # el Viejo Pescador: HUMANO (pescador.py)
        elif self.sprite in RIGS:
            # personaje con esqueleto (Alcalde Bartolo): camina moviendo las piernas, baston que se balancea
            if self.pose is None:
                self.pose = Pose()
            P = self.pose
            ph = self.walk * 0.9
            k = 1.0 if self.moving else 0.0
            P.lx, P.rx = round(math.sin(ph) * 3 * k), round(-math.sin(ph) * 3 * k)
            P.ly, P.ry = -round(max(0.0, math.sin(ph)) * 2 * k), -round(max(0.0, -math.sin(ph)) * 2 * k)
            P.bdy = (1.0 if abs(math.cos(ph)) > 0.7 else 0.0) * k
            P.wa = -90 + math.sin(ph) * 5 * k
            P.wdx, P.wdy = 0, P.bdy
            shadow(s, x - 12, y - 4, 24, 8)
            draw_rig(s, rig(self.sprite, self.h, self.tint, self.flip), x, y, P, owner=self)
        else:
            bob = abs(math.sin(self.walk)) * 2 if self.moving else 0
            shadow(s, x - 10, y - 4, 20, 7)
            sp = img(self.sprite, self.h, self.flip, self.tint)
            s.blit(sp, (x - sp.get_width() / 2, y - sp.get_height() + 4 - bob))
        if self.draw_fn:
            self.draw_fn(s, x, y)


class World:
    name = "mundo"
    W, H = 1600, 1100
    infinite = False
    ground_tint = None
    tree_pal = None          # paleta de arboles de la zona (None = mezcla verde/pino/oliva)
    lights = ()             # luces fijas de la zona: [(x, y, radio, color)]

    def surface_at(self, x, y):
        """Superficie bajo los pies (para el sonido de los pasos). Cada zona la refina."""
        return "pasto"

    def __init__(self, game):
        self.game = game
        self.player = None
        self.enemies, self.projs, self.fx, self.drops, self.pets, self.objs = [], [], [], [], [], []
        self.cracks = []         # grietas en el suelo (Crack)
        self.trees = {}          # celda -> [(x, y, r, variante)]
        self.rects = []          # (x, y, w, h) solidos
        self.mouse_world = (0, 0)
        self.cam = (0.0, 0.0)
        self.t = 0.0
        self._navc = {}          # por tamaño: celda de navegacion -> caminable (cache: arboles y paredes no cambian)
        self._nav = {}           # celda -> distancia (en pasos) hasta el jugador
        self._nav_pc = None
        self._nav_t = -9.0
        self.build()

    # ---------- construccion
    def build(self):
        pass

    def add_tree(self, x, y, v=0):
        self.trees.setdefault((int(x // 128), int(y // 128)), []).append((x, y, 11, v))
        self._navc.clear()

    def add_rect(self, x, y, w, h):
        self.rects.append((x, y, w, h))
        self._navc.clear()

    # ---------- NAVEGACION DE MOBS ("GPS": campo de flujo por tamaño + ruta suavizada + anti-atasco)
    # La zona se divide en celdas de NAV px. Desde la celda del jugador se hace una busqueda en anchura (BFS) por las
    # celdas por donde ENTRA el mob: hay dos campos, uno para mobs chicos (orco, arquero, brujo: hueco de 14 px) y
    # otro para grandes (toro, elefante: hueco de 22 px), asi nunca se los manda por un hueco donde no caben.
    # Cada celda guarda los pasos hasta el jugador. nav_dir no apunta a la celda vecina sino a la MAS LEJANA del
    # camino que el mob puede ver en linea recta (hasta 6 pasos): recorta las esquinas y se mueve organico.
    NAV, NAV_R = 24, 42
    NAV_CLEAR = {"s": 14, "b": 22}

    def nav_free(self, cx, cy, k="s"):
        cache = self._navc.setdefault(k, {})
        v = cache.get((cx, cy))
        if v is None:
            v = cache[(cx, cy)] = not self.blocked((cx + 0.5) * self.NAV, (cy + 0.5) * self.NAV, self.NAV_CLEAR[k])
        return v

    def nav_update(self):
        p = self.player
        n = self.NAV
        pc = (int(p.x // n), int(p.y // n))
        if pc == self._nav_pc and self.t - self._nav_t < 0.5:
            return
        if self.t - self._nav_t < getattr(self, "NAV_MIN_DT", 0.0):   # mundos grandes: no recalcula por cada paso
            return
        self._nav_pc, self._nav_t = pc, self.t
        kinds = ["s"]
        if any(e.alive and e.r > 13 for e in self.enemies):
            kinds.append("b")
        fields = {}
        for k in kinds:
            dist_ = {pc: 0}
            frontier = [pc]
            R = self.NAV_R
            while frontier:
                nxt = []
                for (cx, cy) in frontier:
                    d = dist_[(cx, cy)] + 1
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                        c = (cx + dx, cy + dy)
                        if c in dist_ or abs(c[0] - pc[0]) > R or abs(c[1] - pc[1]) > R:
                            continue
                        if not self.nav_free(c[0], c[1], k):
                            continue
                        if dx and dy and not (self.nav_free(cx + dx, cy, k) and self.nav_free(cx, cy + dy, k)):
                            continue                                   # no corta esquinas de arboles/paredes
                        dist_[c] = d
                        nxt.append(c)
                frontier = nxt
            fields[k] = dist_
        self._nav = fields

    def nav_dir(self, x, y, r=12):
        """Direccion unitaria por la RUTA MAS CORTA hacia el jugador para un mob de radio r (o None)."""
        k = "b" if r > 13 else "s"
        field = self._nav.get(k) if isinstance(self._nav, dict) else None
        if not field:
            return None
        n = self.NAV
        cx, cy = int(x // n), int(y // n)
        cur = field.get((cx, cy))
        if cur is None:
            # pegado a un arbol (su celda no le sirve): va a la celda buena mas cercana QUE VE en linea recta;
            # si no ve ninguna, primero se DESPEGA del obstaculo (empuje opuesto al tronco mas cercano)
            best, bd = None, 10 ** 9
            for dx in (-2, -1, 0, 1, 2):
                for dy in (-2, -1, 0, 1, 2):
                    d = field.get((cx + dx, cy + dy))
                    if d is None:
                        continue
                    sc = d + 0.5 * math.hypot(dx, dy)
                    if sc < bd and self.los(x, y, (cx + dx + 0.5) * n, (cy + dy + 0.5) * n, max(4, r - 5)):
                        best, bd = (cx + dx, cy + dy), sc
            if best is not None:
                return norm((best[0] + 0.5) * n - x, (best[1] + 0.5) * n - y)
            px_ = py_ = 0.0
            gx, gy = int(x // 128), int(y // 128)
            for ggx in (gx - 1, gx, gx + 1):
                for ggy in (gy - 1, gy, gy + 1):
                    for tx, ty, tr, _v in self.trees_in(ggx, ggy):
                        dd = dist(x, y, tx, ty)
                        if 0.01 < dd < tr + r + 30:
                            px_ += (x - tx) / (dd * dd)
                            py_ += (y - ty) / (dd * dd)
            return norm(px_, py_) if (px_ or py_) else None
        # baja por el campo hasta 6 pasos y se queda con el mas lejano que se ve en linea recta (ruta suavizada)
        path, c, d = [], (cx, cy), cur
        for _ in range(6):
            nb, nd = None, d
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    v = field.get((c[0] + dx, c[1] + dy))
                    if v is not None and v < nd:
                        nb, nd = (c[0] + dx, c[1] + dy), v
            if nb is None:
                break
            path.append(nb)
            c, d = nb, nd
        if not path:
            return None
        target = path[0]
        for cell in reversed(path[1:]):
            tx, ty = (cell[0] + 0.5) * n, (cell[1] + 0.5) * n
            if self.los(x, y, tx, ty, min(r, 20)):
                target = cell
                break
        return norm((target[0] + 0.5) * n - x, (target[1] + 0.5) * n - y)

    def los(self, x0, y0, x1, y1, r):
        """Linea de vision caminable: muestrea el segmento cada 14 px con el radio del mob."""
        d = dist(x0, y0, x1, y1)
        k = int(d // 14)
        for i in range(1, k):
            t = i / float(k)
            if self.blocked(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r):
                return False
        return True

    def add(self, o):
        self.objs.append(o)
        return o

    def free_spot(self, x, y, r=10):
        for i in range(40):
            a = i * 0.8
            rr = i * 6
            px, py = x + math.cos(a) * rr, y + math.sin(a) * rr
            if not self.blocked(px, py, r):
                return px, py
        return x, y

    # ---------- colision
    def blocked(self, x, y, r):
        if not self.infinite and (x < r or y < r or x > self.W - r or y > self.H - r):
            return True
        cx, cy = int(x // 128), int(y // 128)
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for tx, ty, tr, _ in self.trees_in(gx, gy):
                    if (tx - x) ** 2 + (ty - y) ** 2 < (tr + r) ** 2:
                        return True
        for rx, ry, rw, rh in self.rects:
            qx, qy = clamp(x, rx, rx + rw), clamp(y, ry, ry + rh)
            if (qx - x) ** 2 + (qy - y) ** 2 < r * r:
                return True
        return self.extra_block(x, y, r)

    def extra_block(self, x, y, r):
        return False

    # ---------- pesca libre (#6): con la caña del Viejo Pescador se pesca en CUALQUIER agua de la zona
    FISH_REACH = (20, 32, 44)              # distancias (px) a las que se busca agua alrededor del heroe

    def water_at(self, x, y):
        """True si el punto (x, y) es agua donde tiene sentido tirar la caña. Las zonas con agua lo redefinen."""
        return False

    def fish_spot(self, x, y):
        """Primer punto de agua pescable a <= 44 px del heroe (16 direcciones x 3 distancias), o None."""
        for d in self.FISH_REACH:
            for k in range(16):
                a = k * math.pi / 8
                wx, wy = x + math.cos(a) * d, y + math.sin(a) * d
                if self.water_at(wx, wy):
                    return (wx, wy)
        return None

    def _fish_target(self):
        """Obj de interaccion 'E: Pescar' en la orilla mas cercana (solo si el heroe ya tiene una caña)."""
        if not G.has_rod() or any(getattr(e, "kind", "") == "ciclope" and e.alive for e in self.enemies):
            return None                                        # sin caña, o con el Cíclope suelto: no se pesca
        p = self.player
        spot = self.fish_spot(p.x, p.y)
        if spot is None:
            return None
        fo = getattr(self, "_fish_obj", None)
        if fo is None:
            fo = self._fish_obj = Obj(0, 0, None, 0, lambda: "E: Pescar" if G.rod() else "E: Pescar (equipá la caña)",
                                      self._fish_here, 999)
        fo.x, fo.y = spot
        return fo

    def _fish_here(self, g):
        p = self.player
        fo = getattr(self, "_fish_obj", None)
        if fo is not None and hasattr(p, "face"):
            dx, dy = fo.x - p.x, fo.y - p.y                    # mira hacia el agua al lanzar
            n = math.hypot(dx, dy) or 1.0
            p.face = (dx / n, dy / n)
        return g.story.fish()

    def trees_in(self, gx, gy):
        return self.trees.get((gx, gy), ())

    def remove_tree(self, t):
        """Saca un arbol del suelo (el jefe lo arranca). Devuelve True si estaba."""
        key = (int(t[0] // 128), int(t[1] // 128))
        lst = self.trees.get(key)
        if lst and t in lst:
            lst.remove(t)
            self._navc.clear()                               # la navegacion vuelve a ver el paso libre
            return True
        return False

    def move(self, e, dx, dy):
        if getattr(e, "noclip", False):
            e.x += dx; e.y += dy
            return
        r = e.r if e.r < 14 else 14          # los grandes colisionan con radio reducido (no se traban)
        if dx and not self.blocked(e.x + dx, e.y, r):
            e.x += dx
        if dy and not self.blocked(e.x, e.y + dy, r):
            e.y += dy

    def nearest_enemy(self, x, y, rng):
        best, bd = None, rng
        for e in self.enemies:
            if e.alive:
                d = dist(e.x, e.y, x, y)
                if d < bd:
                    best, bd = e, d
        return best

    # ---------- eventos
    def on_kill(self, m):
        self.game.on_kill(self, m)

    def on_boss_dead(self, b):
        self.game.on_boss_dead(self, b)

    # ---------- bucle
    def update(self, dt, inp):
        self.t += dt
        p = self.player
        mx, my = inp.mouse
        self.mouse_world = (mx + self.cam[0], my + self.cam[1])
        p.mouse_x, p.mouse_y = self.mouse_world
        p.update(dt, self, inp)
        if self.enemies and self.player is not None:
            self.nav_update()
        for e in self.enemies:
            e.update(dt, self)
        self.enemies = [e for e in self.enemies if e.alive or getattr(e, "dying", False)]
        for pr in self.projs:
            pr.update(dt, self)
        self.projs = [x for x in self.projs if x.alive]
        for d in self.drops:
            d.update(dt, self)
        self.drops = [d for d in self.drops if d.alive]
        for o in self.objs:
            o.update(dt, self)
        for pt in self.pets:
            pt.update(dt, self)
        self.fx = [f for f in self.fx if f.update(dt)]
        if self.cracks:
            self.cracks = [c for c in self.cracks if c.update(dt)]
        self.tick(dt)

    def tick(self, dt):
        pass

    def interact_target(self):
        p = self.player
        best, bd = None, 1e9
        for o in self.objs + self.pets:
            if isinstance(o, Obj):
                if not o.visible() or not o.fn:
                    continue
                nd_ = getattr(o, "near_d", None)                   # distancia propia (p. ej. al borde de la cama)
                d = nd_(p.x, p.y) if nd_ is not None else dist(p.x, p.y, o.x, o.y)
                if d < o.reach and d - getattr(o, "prio", 0) * 40 < bd:      # vendedores y tiendas primero
                    best, bd = o, d - getattr(o, "prio", 0) * 40
            elif getattr(o, "visible", True):
                d = dist(p.x, p.y, o.x, o.y)
                if d < 60 and d < bd:
                    best, bd = o, d
        if best is None and p is not None:
            best = self._fish_target()                         # #6: si no hay otra cosa, pescar en el agua cercana
        return best

    # ---------- dibujo
    def camera(self):
        p = self.player
        # foco de camara (cinematicas): Game.cam_focus = (x, y) hace un paneo suave hasta ese punto y, al soltarlo,
        # vuelve suave al jugador. Sin foco, la camara sigue al jugador al instante (como siempre).
        foc = getattr(self.game, "cam_focus", None)
        tx, ty = (foc if foc is not None else (p.x, p.y))
        cc = getattr(self, "_cc", None)
        ease = getattr(self, "_cam_ease", 0.0)
        if foc is not None:
            ease = 1.2
        if cc is None or ease <= 0:
            cc = (tx, ty)
        else:
            dt = min(0.05, getattr(self.game, "dt_real", 1 / 60.0) or 1 / 60.0)
            k = 1 - math.exp(-dt * 3.2)
            cc = (cc[0] + (tx - cc[0]) * k, cc[1] + (ty - cc[1]) * k)
            if foc is None:
                ease -= dt
                if dist(cc[0], cc[1], tx, ty) < 3:
                    ease = 0.0
        self._cc, self._cam_ease = cc, ease
        cx, cy = cc[0] - W / 2, cc[1] - H / 2 - 20
        if not self.infinite:
            cx = clamp(cx, 0, self.W - W) if self.W > W else -(W - self.W) / 2     # zonas chicas: centradas
            cy = clamp(cy, 0, self.H - H) if self.H > H else -(H - self.H) / 2
        sh = self.game.shake_amt
        if sh > 0:
            cx += random.uniform(-sh, sh); cy += random.uniform(-sh, sh)
        self.cam = (cx, cy)
        return self.cam

    def draw_ground(self, s, ox, oy):
        """Suelo con un bloque de 256x256 prearmado (cacheado): ~20 blits por frame en vez de ~190."""
        blk = ground_block(self.ground_tint)
        x0, y0 = int(ox // 256) * 256, int(oy // 256) * 256
        for gy in range(y0, int(oy + H) + 256, 256):
            for gx in range(x0, int(ox + W) + 256, 256):
                s.blit(blk, (gx - ox, gy - oy))

    def draw_back(self, s, ox, oy):
        pass

    def draw(self, s):
        ox, oy = self.camera()
        ox, oy = int(ox), int(oy)
        self.draw_ground(s, ox, oy)
        self.draw_back(s, ox, oy)
        for d in self.drops:
            d.draw(s, ox, oy)
        items = []
        x0, x1 = int((ox - 80) // 128), int((ox + W + 80) // 128)
        y0, y1 = int((oy - 40) // 128), int((oy + H + 160) // 128)
        for gx in range(x0, x1 + 1):
            for gy in range(y0, y1 + 1):
                for tx, ty, tr, v in self.trees_in(gx, gy):
                    items.append((ty, 0, (tx, ty, v)))
        for o in self.objs:
            if o.visible() and -200 < o.x - ox < W + 200 and -200 < o.y - oy < H + 300:
                items.append((o.y, 1, o))
        for e in self.enemies:
            items.append((e.y, 1, e))
        for pt in self.pets:
            if pt.visible:
                items.append((pt.y, 1, pt))
        sy_ = getattr(self.player, "sort_y", None)             # orden de dibujo forzado (p. ej. subido al Cíclope)
        items.append((self.player.y if sy_ is None else sy_, 1, self.player))
        items.sort(key=lambda t: t[0])
        for _, kind, o in items:
            if kind == 0:
                self.draw_tree(s, o, ox, oy)
            else:
                o.draw(s, ox, oy)
        for pr in self.projs:
            pr.draw(s, ox, oy)
        for f in self.fx:
            if not f.ui:                                  # numeros de dano y textos se dibujan DESPUES de la oscuridad
                f.draw(s, ox, oy)
        self.draw_front(s, ox, oy)

    def draw_ui_fx(self, s):
        ox, oy = int(self.cam[0]), int(self.cam[1])
        for f in self.fx:
            if f.ui:
                f.draw(s, ox, oy)

    def draw_tree(self, s, t, ox, oy):
        x, y, v = t
        pal = self.tree_pal if self.tree_pal else ("verde", "pino", "oliva")[v % 3]
        sp = make_tree(v % 6, TREE_H + 4 + (v % 3) * 8, pal)               # 72-88 px
        sh = soft_shadow(46, 14)
        s.blit(sh, (round(x - ox - 23), round(y - oy - 5)))
        s.blit(sp, (round(x - ox - sp.get_width() / 2), round(y - oy - sp.get_height() + 6)))

    def draw_front(self, s, ox, oy):
        pass

    def spawn_pets(self, near=None):
        """Mascotas que acompanan al jugador a otra zona (Paco nunca sale de la aldea)."""
        self.pets = []
        p = self.player
        i = 0
        for pid in ("zeed", "lucky"):
            if G.pets.get(pid) and (G.pet_state[pid] == "follow" or (pid == "zeed" and G.cls == "tirador")):
                pt = PET_CLASSES[pid](p.x - 30 - 26 * i, p.y + 14)
                pt.mode = "follow"
                self.pets.append(pt)
                i += 1


# =====================================================================  CAMPO DE OLEADAS
class Field(World):
    name = "campo"
    W, H = 1700, 1150

    def build(self):
        rnd = random.Random(42)
        for _ in range(110):
            x, y = rnd.uniform(60, self.W - 60), rnd.uniform(60, self.H - 60)
            if dist(x, y, self.W / 2, self.H / 2) > 190:
                self.add_tree(x, y, rnd.randint(0, 5))
        from .slot import SlotMachine                      # import tardio: slot.py importa world.Obj
        self.slot = self.add(SlotMachine(self.W / 2 + 170, self.H / 2 - 70))
        self.add_rect(self.W / 2 + 150, self.H / 2 - 80, 40, 14)
        # (el rotulo "SLOT" va pintado en la marquesina de la propia maquina: ver SlotMachine.draw)
        self.wave_t = 3.0
        self.wave_on = False
        self.boss_wave = False
        self.dead_slot = False

    def tick(self, dt):
        g = self.game
        if g.script_running or g.cinematic:
            return
        alive = [e for e in self.enemies if e.alive]
        if self.boss_wave:
            return
        if not self.wave_on:
            self.wave_t -= dt
            if self.wave_t <= 0:
                self.start_wave()
        elif not alive:
            self.wave_on = False
            self.wave_t = 4.0
            G.wave += 1
            G.best_wave = max(G.best_wave, G.wave)
            g.notify("Oleada superada")
            G.save()

    def start_wave(self):
        g = self.game
        n = G.wave
        if n % 5 == 0:
            g.start_boss_event(self)
            return
        self.wave_on = True
        cnt = int((5 + 2.5 * n) * 2 * 0.5)
        types = ["orco"] * 6
        if n >= 2: types += ["arquero"] * 2
        if n >= 3: types += ["brujo"]
        if n >= 4: types += ["toro"]
        if n >= 6: types += ["elefante"]
        for _ in range(cnt):
            self.spawn_mob(random.choice(types), n)
        self.wave_total = cnt                                    # para el contador "enemigos restantes" del HUD
        g.notify("Oleada %d" % n)
        music("combate")          # oleadas: ambiente de combate suave (la "tension" queda para el jefe)

    def spawn_mob(self, kind, wave):
        p = self.player
        for _ in range(30):
            a = random.uniform(0, TAU)
            d = random.uniform(380, 520)
            x, y = p.x + math.cos(a) * d, p.y + math.sin(a) * d
            if 40 < x < self.W - 40 and 40 < y < self.H - 40 and not self.blocked(x, y, 14):
                self.enemies.append(Mob(kind, x, y, wave))
                return
        self.enemies.append(Mob(kind, *self.free_spot(self.W / 2, 100), wave))

    def draw_back(self, s, ox, oy):
        # grietas: SIEMPRE en el punto exacto del impacto (caida del jefe, mazazos, terremotos)
        for c in self.cracks:
            c.draw(s, ox, oy)

    def add_crack(self, x, y, scale=1.0, life=None):
        c = Crack(x, y, scale, life)
        self.cracks.append(c)
        return c

    def near_free(self, x, y, r=38, maxd=120):
        """Lugar libre MAS CERCANO a (x, y) (espiral corta): el jefe cae donde se marco, no en cualquier lado."""
        if not self.blocked(x, y, r):
            return x, y
        for d in range(12, maxd, 12):
            for i in range(12):
                a = i * TAU / 12
                nx_, ny_ = x + math.cos(a) * d, y + math.sin(a) * d
                if 40 < nx_ < self.W - 40 and 40 < ny_ < self.H - 40 and not self.blocked(nx_, ny_, r):
                    return nx_, ny_
        return x, y


# =====================================================================  ALDEA (con puerto)
class Village(World):
    """Aldea de los gnomos (estilo hobbit): casas de tierra abovedadas, herreria humeante, plaza empedrada con puestos
    de mercadillo y sus vendedores, pozo, el vendedor de gatitos con Lucky, puerto y el portal de llegada."""
    name = "aldea"
    W, H = 2000, 1300
    DOOR = (380, 352)
    PORTAL = (858, 762)          # portal de llegada: en el pasto, al costado del camino del sur
    PLAZA = (1000, 540)
    CAVE = (1918, 166)           # boca de la CUEVA DEL BOSQUE: escondida en la punta noreste del bosque
    CAVE_OUT = (1908, 216)       # donde aparecés al salir de la cueva
    WELL_OUT = (1215, 604)       # donde aparecés al subir por la cuerda de la cueva (al pie del pozo)
    # sendero escondido: sale del final de la calle principal, zigzaguea entre arboles y sube hasta la boca
    CAVE_PATH = ((1684, 508, 150, 48), (1786, 392, 48, 164), (1786, 392, 150, 48), (1888, 184, 48, 256))
    # arboles que tapan el sendero (no se ve la cueva desde el pueblo)
    CAVE_TREES = ((1720, 440), (1744, 360), (1716, 300), (1770, 318), (1846, 470), (1872, 600),
                  (1960, 470), (1960, 540), (1846, 330), (1846, 262), (1840, 196), (1985, 300), (1985, 380),
                  (1810, 130), (1800, 250), (1880, 520), (1915, 590), (1770, 600))
    HOMES = ((690, 320, (170, 60, 40), 11), (1210, 240, (60, 130, 90), 12), (340, 790, (150, 110, 50), 13), (1590, 780, (90, 80, 160), 14))
    SMITH_GOODS = ["e1", "d1", "m1", "t1", "a1", "ar1", "ar2", "s1", "s2", "s3"]

    def surface_at(self, x, y):
        if y > 1040:
            return "madera" if PIER[0] <= x <= PIER[0] + PIER[2] else "arena"
        px_, py_ = self.PLAZA
        if dist(x, y, px_, py_) < 250:
            return "piedra"
        if any(rx - 6 <= x <= rx + rw + 6 and ry - 6 <= y <= ry + rh + 6 for rx, ry, rw, rh in self.roads):
            return "tierra"
        return "pasto"

    def ground_sign(self, txt, x, y, solid=True):
        """Cartel FISICO clavado en el suelo (tabla + postes), ordenado por y con el heroe: reemplaza a los carteles
        que flotaban sobre los techos. Los postes son solidos (no se atraviesan)."""
        self.add(Obj(x, y, None, 0, draw_fn=lambda s, x_, y_: draw_ground_sign(s, txt, x_, y_)))
        if solid:
            w = ground_sign(txt).get_width()
            self.add_rect(x - w // 2 + 6, y - 6, 8, 8)
            self.add_rect(x + w // 2 - 14, y - 6, 8, 8)

    def build(self):
        g = self.game
        self.smoke = []
        self.lights = []
        rnd = random.Random(7)
        self.roads = [(300, 500, 1400, 64), (968, 300, 64, 720), (350, 340, 64, 170), (1620, 330, 64, 180), (1450, 300, 64, 30)]
        for _ in range(130):
            x, y = rnd.uniform(40, self.W - 40), rnd.uniform(40, 980)
            if not self.near_any(x, y, 90):
                self.add_tree(x, y, rnd.randint(0, 5))
        # SENDERO AL BOSQUE (detras de la alcaldia) hasta la boca de la CUEVA DEL BOSQUE (cueva.py): se agrega
        # DESPUES de plantar el bosque (el resto del pueblo queda igual) y se despejan los arboles del camino.
        self.roads += list(self.CAVE_PATH)
        clear = list(self.CAVE_PATH) + [(1840, 70, 160, 140)]
        for key in list(self.trees):
            self.trees[key] = [t for t in self.trees[key] if not any(rx - 40 < t[0] < rx + rw + 40 and ry - 40 < t[1] < ry + rh + 40
                                                                     for rx, ry, rw, rh in clear)]
        for tx, ty in self.CAVE_TREES:
            self.add_tree(tx, ty, (tx * 7 + ty) % 6)
        cx_, cy_ = self.CAVE
        self.add(Obj(cx_, cy_ - 2, None, 0, draw_fn=lambda s, x, y: s.blit(cave_mouth_art(), (x - 70, y - 92))))
        self.add_rect(cx_ - 70, cy_ - 70, 38, 64)
        self.add_rect(cx_ + 32, cy_ - 70, 38, 64)
        self.add_rect(cx_ - 70, 0, 140, cy_ - 60)
        self.add(Obj(cx_, cy_ + 4, None, 0, "E: Entrar a la cueva", lambda g: g.go_cave(), 56))
        # ---- CASAS DE TIERRA estilo hobbit (mismas huellas solidas de siempre)
        self.add_rect(250, 170, 260, 130)                              # cabaña (hogar del heroe), puerta abajo al centro
        self.add(Obj(*self.DOOR, None, 0, "E: Entrar a la cabaña", lambda g: g.go_cabin(), 50))
        self.add(Obj(380, 304, None, 0, draw_fn=lambda s, x, y: s.blit(hobbit_house(130, 86, (60, 96, 160), 3), (x - 130, y - 172))))
        self.add_rect(1330, 250, 260, 130)                             # casa de empeños
        self.add(Obj(1460, 384, None, 0, draw_fn=lambda s, x, y: s.blit(hobbit_house(130, 86, (120, 70, 150), 5), (x - 130, y - 172))))
        self.ground_sign("Empeños", 1380, 424)
        self.add(Npc(1520, 418, "sprites/npc/gnomo.png", 44, "E: Prestamista (Casa de Empeños)", lambda g: g.open_pawn(), 0, name="Prestamista"))
        self.add_rect(1560, 90, 220, 120)                              # alcaldia
        self.add(Obj(1670, 214, None, 0, draw_fn=lambda s, x, y: s.blit(hobbit_house(110, 80, (200, 150, 50), 9), (x - 110, y - 160))))
        self.ground_sign("Alcaldía", 1584, 250)
        for (hx, hy, door, seed) in self.HOMES:                        # casitas de los vecinos
            self.add_rect(hx - 88, hy - 86, 176, 86)
            self.add(Obj(hx, hy, None, 0, draw_fn=(lambda d_, sd_: (lambda s, x, y: s.blit(hobbit_house(90, 64, d_, sd_), (x - 90, y - 128))))(door, seed)))
            self.smoke.append((hx + 40, hy - 128))
        self.smoke += [(380 + 56, 304 - 172), (1460 + 56, 384 - 172), (1670 + 48, 214 - 160)]
        # ---- TALLER DEL HERRERO (fragua encendida, yunque, herrero martillando)
        self.add_rect(472, 590, 188, 80)
        self.add(Obj(566, 676, None, 0, draw_fn=self.draw_smithy))
        self.add(Obj(640, 706, None, 0, draw_fn=lambda s, x, y: s.blit(anvil_art(), (x - 16, y - 20))))
        self.add_rect(626, 694, 30, 14)
        self.smith = self.add(Npc(612, 708, "sprites/npc/gnomo.png", 44, "E: Herrero (armas, armaduras y skins)",
                                  lambda g: g.open_shop([k for k in self.SMITH_GOODS if k in D.ITEMS], "Herrería del pueblo"), 0, name="Herrero"))
        self.smith.var, self.smith.hammer, self.smith.prio = 4, True, 1
        self.smoke.append((566 + 44, 676 - 144))
        self.lights.append((570, 640, 120, (255, 140, 50)))
        # el Alcalde Bartolo vive en la PLAZA (se lo ve de entrada); la alcaldia queda como su edificio
        self.mayor = self.add(Npc(850, 610, "sprites/npc/alcalde_bartolo.png", 52, "E: Alcalde Bartolo", lambda g: g.story.mayor_talk(), name="Alcalde"))
        # ---- PLAZA: puestos de mercadillo rusticos, cada uno con su VENDEDOR gnomo (el mercader a caballo ya no esta)
        px, py = self.PLAZA
        self.stalls = []
        stalls = [(-190, "food", ["ch", "f1", "f2", "f3", "p1", "p2", "p3", "p4"], "Panadera (comida y pociones)", "Feria: comida y pociones", True, 0),
                  (0, "rings", ["r1", "r2", "r3", "r4", "h1", "h2"], "Joyero (anillos y herramientas)", "Feria: anillos y herramientas", True, 3),
                  (190, "daily", None, "Puesto del día (3 ofertas)", "Puesto del día", False, 2)]
        for dx, kind, goods, who, title, feria, var in stalls:
            sx = px + dx
            fv = (lambda: G.flags.get("feria", False)) if feria else None
            self.add(Obj(sx, py - 56, None, 0, vis=fv, draw_fn=(lambda k_: (lambda s, x, y: s.blit(stall_art(k_), (x - 60, y - 92))))(kind)))
            fn = (lambda gd, nm: (lambda g: g.open_shop([k for k in gd if k in D.ITEMS], nm)))(goods, title) if goods else \
                (lambda g: g.open_shop(D.plaza_stock(G.day), "Puesto del día"))
            v = self.add(Npc(sx, py - 72, "sprites/npc/gnomo.png", 44, "E: " + who, fn, 0, vis=fv, name=who.split()[0]))
            v.var, v.reach, v.prio = var, 82, 1
            if kind == "daily":
                self.merchant = v                                       # el mercader del dia (charla al acercarse)
            self.add_rect(sx - 56, py - 80, 112, 26)
        # pozo de piedra
        self.add(Obj(1215, 572, None, 0, draw_fn=lambda s, x, y: s.blit(well_art(), (x - 34, y - 60))))
        self.add_rect(1185, 548, 60, 24)
        # VENDEDOR DE GATITOS con su caja de carton: adentro solo esta LUCKY (minigato naranja)
        self.add(Obj(1110, 616, None, 0, vis=lambda: G.flags.get("feria", False) and not G.pets["lucky"],
                     draw_fn=lambda s, x, y: s.blit(kitten_box(int(self.t * 1.3) % 5 == 0), (x - 24, y - 40))))
        self.kitten = self.add(Npc(1146, 612, "sprites/npc/gnomo.png", 44, "E: Señor de los gatitos", lambda g: g.story.kitten_seller(),
                                   vis=lambda: G.flags.get("feria", False) and not G.pets["lucky"], name="Señor"))
        self.kitten.var, self.kitten.prio = 1, 1
        # gnomos
        lines = ["¡Bienvenido, forastero!", "Hoy hay feria, no te la pierdas.", "Dicen que el Maldito se fue... ¿o no?", "Mi gorro es más puntiagudo que el tuyo.",
                 "¿Viste al gato naranja? Cuidado, come demasiado.", "El muelle queda al sur. El pescador es el único humano del pueblo... y es medio raro."]
        for i in range(7):
            x, y = rnd.uniform(700, 1300), rnd.uniform(580, 700)
            ln = lines[i % len(lines)]
            self.add(Npc(x, y, "sprites/npc/gnomo.png", 38, "E: Hablar", (lambda l: (lambda g: g.say_one("Gnomo", l)))(ln), 90, tint=random.choice([(255, 255, 255), (255, 220, 220), (220, 255, 220), (220, 230, 255)])))
        # puerto: playa al sur, muelle de tablones, puesto del pescador y su barco amarrado
        self.dock = PIER
        self.add(Obj(870, 1012, None, 0, draw_fn=lambda s, x, y: s.blit(stall_art("fish"), (x - 60, y - 92))))
        self.add_rect(830, 987, 80, 24)
        # el VIEJO PESCADOR: el unico humano del pueblo gnomo (sprite propio, ver pescador.fisher_sprite)
        self.fisher = self.add(Npc(930, 1022, FISHER_SPRITE, 58, "E: Viejo Pescador", lambda g: g.story.fisher_talk(), name="Pescador"))
        self.boat = Boat(1040, 1200)                      # popa pegada al muelle, linea de flotacion en y=1200
        self.add(Obj(1100, 1200, None, 0, draw_fn=lambda s, x, y: self.boat.draw(s, x - 60, y, self.t, plate=not boat_unlocked())))
        # #26: la zona para SUBIR al barco es todo el tramo del muelle que da al barco (antes solo unos pixeles del
        # borde derecho). La punta del muelle (y > ~1205) queda para pescar.
        self.add(Obj(1000, 1160, None, 0,
                     lambda: ("E: Zarpar en el barco" if boat_unlocked() else "E: Barco del Viejo Pescador (bloqueado)"),
                     lambda g: g.story.boat_use(), 80))
        self.add(Obj(1000, 1236, None, 0, lambda: "E: Pescar" if G.rod() else "E: Pescar (equipá la caña)", lambda g: g.story.fish(), 50,
                     vis=lambda: G.has_rod() and not any(getattr(e, "kind", "") == "ciclope" and e.alive for e in self.enemies)))
        # #8 easter egg: con Lucky siguiendote, un GNOMO cuida el barco en el muelle (ademas del viejo en su puesto)
        self.dock_gnome = self.add(Npc(1022, 1190, "sprites/npc/gnomo.png", 42, "E: Gnomo del muelle",
                                       lambda g: g.story.dock_gnome_talk(), name="Gnomo del muelle", vis=dock_gnome_on))
        self.dock_gnome.var, self.dock_gnome.flip = 3, True
        # el PORTAL por el que se llega desde el campo de batalla (coherencia espacial): se ve del lado de la aldea
        # Solo existe mientras el heroe esta LLEGANDO: al salir de el se cierra (Story.cross_portal fija portal_close)
        # y ya no vuelve a dibujarse en la plaza (ni al volver a la zona ni al cargar partida).
        self.portal_born, self.portal_close = -99.0, None
        if G.flags.get("portal") and not G.flags.get("arrived") and not G.flags.get("portal_closed"):
            px_, py_ = self.PORTAL
            po_ = self.add(Obj(px_, py_, None, 0, draw_fn=lambda s, x, y: self.game.story.draw_portal(s, x, y),
                               vis=lambda: not G.flags.get("portal_closed")))
            po_.lamps = lambda: [] if G.flags.get("portal_closed") else [(self.PORTAL[0], self.PORTAL[1] - 40, 170, (190, 120, 255))]
        self.fair_ready = False
        # farolas: siguen las calles; de noche dan luz calida (Game.draw_lighting)
        for lx, ly in ((560, 486), (722, 486), (1280, 486), (1440, 486), (1700, 486), (950, 380), (1050, 700), (760, 640),
                       (1240, 640), (448, 420), (1040, 960)):
            self.add(Obj(lx, ly, None, 0, draw_fn=draw_lamp))
            self.add_rect(lx - 3, ly - 3, 6, 6)
            self.lights.append((lx, ly - 34, 130, (255, 196, 120)))

    def near_any(self, x, y, r):
        extra = [(hx - 100, hy - 140, 200, 160) for hx, hy, _d, _s in self.HOMES] + [(460, 520, 220, 220), (1170, 520, 100, 80)]
        for rx, ry, rw, rh in [(250, 170, 260, 200), (1330, 250, 260, 200), (1560, 90, 220, 200), (0, 975, 2000, 400)] + extra + self.roads:
            if rx - r < x < rx + rw + r and ry - r < y < ry + rh + r:
                return True
        return False

    def extra_block(self, x, y, r):
        # el mar: se camina por la arena (hasta la orilla) y por el muelle
        if y > 1040 - r:
            px0, py0, pw, ph = PIER
            return not (px0 + r <= x <= px0 + pw - r and y < py0 + ph - r)
        return False

    def water_at(self, x, y):
        # #6: todo el mar de la aldea (desde la orilla, y > 1046) salvo las tablas del muelle
        if y <= 1046 or not (0 <= x <= self.W) or y > self.H:
            return False
        px0, py0, pw, ph = PIER
        return not (px0 - 2 <= x <= px0 + pw + 2 and y < py0 + ph + 2)

    def draw_ground(self, s, ox, oy):
        super().draw_ground(s, ox, oy)
        s.blit(road_layer(tuple(self.roads), self.W, self.H), (0, 0), (int(ox), int(oy), W, H))   # caminos de tierra
        # plaza EMPEDRADA (piedras irregulares en la grilla de arte, borde de piedras grandes y matas de pasto)
        px, py = self.PLAZA
        s.blit(plaza_art(), (px - 270 - ox, py - 130 - oy))
        # ---- costa (solo si se ve)
        if oy + H < COAST_Y0:
            return
        draw_water(s, ox, oy, self.t, top=1030 - oy)
        self.boat.draw_reflection(s, ox, oy, self.t)
        s.blit(coast_layer(self.W, self.H), (-ox, COAST_Y0 - oy))
        s.blit(foam_frame(self.W, int(self.t * 5)), (-ox, COAST_Y0 - oy))
        # ondas alrededor de los pilotes del muelle
        px0, py0, pw, ph = PIER
        k = int(self.t * 3) % 2
        for wy in list(range(py0 + 12 + 48, py0 + ph, 48)) + [py0 + ph + 14]:
            if wy < 1046:
                continue
            for wx in (px0 - 4, px0 + pw + 4):
                c = (170, 220, 236)
                pygame.draw.rect(s, c, (wx - 6 - k * 2 - ox, wy + 4 - oy, 4, 2))
                pygame.draw.rect(s, c, (wx + 2 + k * 2 - ox, wy + 4 - oy, 4, 2))
        s.blit(pier_sprite(), (px0 - 2 * PX - ox, py0 - oy))
        if boat_unlocked():                                    # pasarela del muelle al barco
            for i in range(14):
                c = (176, 130, 80) if i % 4 else (120, 82, 48)
                pygame.draw.rect(s, c, (px0 + pw - 4 + i * 2 - ox, 1176 - oy, 2, 6))
            pygame.draw.rect(s, (60, 38, 24), (px0 + pw - 4 - ox, 1182 - oy, 28, 2))
        # cabo de amarre: del noray al barco (curva)
        bx = px0 + pw + 4
        for i in range(10):
            t_ = i / 9.0
            x_ = bx + t_ * 22
            y_ = 1180 + math.sin(t_ * math.pi) * 6
            pygame.draw.rect(s, (90, 70, 50), (int(x_) // 2 * 2 - ox, int(y_) // 2 * 2 - oy, 2, 2))

    def draw_back(self, s, ox, oy):
        pass

    def auto_scenes(self):
        """Escenas de la PLAZA que arrancan solas al LLEGAR o ACERCARSE (sin tener que apretar nada):
        la bienvenida de la feria (la primera vez), el mercader del dia y el puesto de gatitos (una vez por dia)."""
        g = self.game
        if g.script_running or g.cinematic or g.ui is not None or g.dlg.active or not G.flags.get("feria"):
            return
        p = self.player
        st = g.story
        if not G.flags.get("fair_welcome") and dist(p.x, p.y, *self.PLAZA) < 230:
            G.flags["fair_welcome"] = True
            g.start_script(st.fair_welcome())
            return
        m = getattr(self, "merchant", None)
        if m is not None and G.flags.get("auto_merchant") != G.day and dist(p.x, p.y, m.x, m.y) < 120:
            G.flags["auto_merchant"] = G.day
            g.start_script(st.merchant_hello())
            return
        k = getattr(self, "kitten", None)
        if (k is not None and not G.pets["lucky"] and G.flags.get("auto_kitten") != G.day
                and dist(p.x, p.y, k.x, k.y) < 120):
            G.flags["auto_kitten"] = G.day
            g.start_script(st.kitten_seller())

    def draw_smithy(self, s, x, y):
        s.blit(smithy_art(), (x - 96, y - 144))
        t = self.t                                                     # fuego de la fragua (pixel, titila)
        fx, fy = x - 96 + 40 * PX, y - 144 + 44 * PX
        for i in range(11):
            h_ = 6 + int(5 * abs(math.sin(t * 9 + i * 1.7)))
            c = (255, 220, 120) if i % 3 == 0 else ((255, 140, 40) if i % 2 else (220, 70, 30))
            pygame.draw.rect(s, c, (fx + 2 + i * 4, fy + 44 - h_ * 2, 4, h_ * 2))
        pygame.draw.rect(s, (255, 240, 180), (fx + 14, fy + 36, 16, 4))

    def update(self, dt, inp):
        super().update(dt, inp)
        self.auto_scenes()
        # humo de chimeneas (casas y herreria) y chispas del yunque cuando el herrero martilla
        self.smoke_t = getattr(self, "smoke_t", 0.0) - dt
        if self.smoke_t <= 0:
            self.smoke_t = 0.35
            for sx, sy in self.smoke:
                if abs(sx - self.player.x) < W and abs(sy - self.player.y) < H:
                    pf = Puff(sx + random.uniform(-3, 3), sy, (150, 146, 150))
                    pf.vx, pf.vy, pf.life = random.uniform(-6, 10), -random.uniform(18, 30), 2.2
                    self.fx.append(pf)
        sm = getattr(self, "smith", None)
        if sm is not None:
            # MARTILLO: fase propia con cadencia levemente irregular (cada golpe sortea su ritmo). El golpe suena y
            # chispea JUSTO cuando el martillo toca el yunque en el dibujo (fase 0.25, ver Npc.draw): golpe de acero
            # sobre metal (core.anvil_hit), con variacion de tono y atenuado por la distancia al heroe.
            rate = getattr(sm, "hammer_rate", 1.6)
            ph0 = getattr(sm, "hammer_ph", 0.0)
            ph = ph0 + dt * rate
            if ph0 < 0.25 <= ph and abs(sm.x - self.player.x) < W:
                for _ in range(6):
                    self.fx.append(Spark(sm.x + 26, sm.y - 16, (255, random.randint(170, 230), 80), 120, 0.4, 3))
                anvil_hit(dist(sm.x, sm.y, self.player.x, self.player.y))
            if ph >= 1.0:
                ph -= 1.0
                sm.hammer_rate = random.uniform(1.35, 1.8)
            sm.hammer_ph = ph


_plaza = {}


def plaza_art():
    """Plaza empedrada 270x130 de arte (540x260 px): piedras de tamaños distintos con juntas, borde de piedras
    grandes, matas y flores en el contorno."""
    if "p" in _plaza:
        return _plaza["p"]
    rnd = random.Random(21)
    wa, ha = 270, 130
    a = pygame.Surface((wa, ha), pygame.SRCALPHA)
    cx, cy = wa / 2.0, ha / 2.0
    ST = ((150, 142, 126), (138, 130, 116), (162, 154, 138), (128, 120, 106))
    for y in range(ha):
        for x in range(wa):
            nx_, ny_ = (x - cx) / (wa / 2.0), (y - cy) / (ha / 2.0)
            r = nx_ ** 4 + ny_ ** 4                                    # rectangulo con esquinas redondeadas
            if r > 1.0:
                continue
            row = y // 5
            off = (row * 3) % 7
            c = ST[((x + off) // 7 + row * 5) % 4]
            if y % 5 == 4 or (x + off) % 7 == 6:
                c = (96, 90, 80)                                       # juntas
            if r > 0.86:
                c = (112, 106, 96) if (x // 4 + y // 4) % 2 else (124, 118, 106)     # borde de piedras grandes
            a.set_at((x, y), c)
    for _ in range(60):                                                # matas y flores en el contorno
        t_ = rnd.uniform(0, TAU)
        x = int(cx + math.cos(t_) * (wa / 2.0 - 2) * 0.99)
        y = int(cy + math.sin(t_) * (ha / 2.0 - 2) * 0.97)
        if 0 <= x < wa and 0 <= y < ha:
            a.set_at((x, y), (70, 130, 52))
            if rnd.random() < 0.3 and y > 0:
                a.set_at((x, y - 1), rnd.choice(((230, 90, 110), (250, 220, 90), (255, 255, 255))))
    _plaza["p"] = px_up(a)
    return _plaza["p"]


# =====================================================================  CABANA (interior real: paredes, puertas, 4 ambientes)
"""Interior de la cabaña en la grilla de ARTE (x PX), con paredes SOLIDAS y muebles con su huella exacta:
   DORMITORIO (izq.)  |  COCINA (arriba al centro)  |  BAÑO (arriba a la der., con puerta)
                      |  LIVING (abajo): TV con el Noticiero Gnomo, sillon y alfombra
   Puerta de entrada abajo al centro. La cama, la heladera, la mesada, la mesa, la TV, el sillon, el inodoro y la
   ducha son solidos: no se pueden atravesar. Los muebles se ordenan por su base (el heroe pasa por delante/detras bien)."""
CAB_IN = (16, 92, 704, 444)          # interior caminable (x0, y0, x1, y1)
_cab = {}


def _cab_art(name):
    """Muebles en pixel art (arte sin ampliar -> px_up). Plantillas por codigo, contorno de 1 pixel de arte."""
    if name in _cab:
        return _cab[name]
    rnd = random.Random(hash(name) & 0xffff)
    WOOD, WOOD_L, WOOD_D = (138, 92, 54), (176, 126, 78), (96, 62, 36)

    def S(w, h):
        return pygame.Surface((w, h), pygame.SRCALPHA)

    def R(a, x, y, w, h, c):
        pygame.draw.rect(a, c, (x, y, w, h))

    if name == "bed":                                        # 40x58: cabecera, almohadas, frazada, pie
        a = S(40, 58)
        R(a, 0, 0, 40, 10, WOOD_D); R(a, 1, 1, 38, 2, WOOD_L); R(a, 0, 10, 40, 48, WOOD)
        R(a, 3, 11, 34, 9, (232, 228, 218)); R(a, 3, 18, 34, 2, (196, 190, 180))
        R(a, 19, 11, 2, 9, (210, 204, 194))
        R(a, 2, 20, 36, 33, (176, 50, 50))
        R(a, 2, 20, 36, 4, (214, 220, 230))                  # sabana doblada
        R(a, 2, 24, 36, 2, (150, 40, 42))
        for y in range(28, 52, 6):
            R(a, 2, y, 36, 1, (196, 70, 66))                 # pliegues
        R(a, 2, 50, 36, 3, (140, 36, 38))
        R(a, 0, 53, 40, 5, WOOD_D); R(a, 1, 53, 38, 1, WOOD_L)
    elif name == "nightstand":
        a = S(14, 18)
        R(a, 0, 6, 14, 12, WOOD); R(a, 0, 6, 14, 2, WOOD_L); R(a, 2, 11, 10, 1, WOOD_D); R(a, 6, 13, 2, 1, (220, 190, 120))
        R(a, 5, 0, 4, 4, (255, 226, 140)); R(a, 6, 4, 2, 2, (120, 100, 80))                         # lampara
    elif name == "chest":
        _cab[name] = chest_art("wood")
        return _cab[name]
    elif name == "counter":                                  # 96x26: mesada con bacha y cocina
        a = S(96, 26)
        R(a, 0, 0, 96, 9, (196, 192, 184)); R(a, 0, 0, 96, 1, (230, 228, 222)); R(a, 0, 8, 96, 1, (150, 146, 140))
        R(a, 0, 9, 96, 17, WOOD)
        for x in range(0, 96, 16):
            R(a, x + 1, 11, 14, 13, WOOD_L if x % 32 else (160, 112, 68)); R(a, x + 12, 16, 2, 2, (230, 200, 120))
        R(a, 8, 2, 20, 6, (150, 160, 172)); R(a, 9, 3, 18, 4, (110, 122, 138)); R(a, 17, 0, 2, 3, (200, 206, 214))   # bacha
        R(a, 58, 1, 30, 7, (40, 40, 46))                                                                             # anafe
        for bx, by in ((61, 2), (71, 2), (61, 5), (71, 5)):
            R(a, bx, by, 5, 2, (90, 90, 98))
        R(a, 82, 2, 4, 5, (200, 60, 40))
    elif name == "fridge":
        a = S(22, 40)
        R(a, 0, 0, 22, 40, (214, 226, 232)); R(a, 0, 0, 22, 2, (244, 250, 252)); R(a, 0, 14, 22, 1, (150, 162, 170))
        R(a, 20, 0, 2, 40, (176, 188, 196)); R(a, 16, 4, 2, 8, (130, 140, 150)); R(a, 16, 18, 2, 14, (130, 140, 150))
        R(a, 3, 20, 5, 4, (230, 120, 60)); R(a, 9, 22, 4, 4, (90, 170, 230))                                        # imanes
    elif name == "table":
        a = S(34, 26)
        R(a, 2, 0, 30, 16, WOOD_L); R(a, 2, 0, 30, 2, (204, 156, 100)); R(a, 2, 14, 30, 2, WOOD_D)
        R(a, 4, 16, 3, 8, WOOD_D); R(a, 27, 16, 3, 8, WOOD_D)
        R(a, 14, 4, 6, 6, (236, 232, 222)); R(a, 15, 5, 4, 3, (200, 90, 60))                                        # plato
        R(a, 0, 18, 6, 6, WOOD); R(a, 28, 18, 6, 6, WOOD)                                                             # banquitos
    elif name == "tv":                                       # 34x32: TV de tubo sobre mueble
        a = S(34, 32)
        R(a, 2, 0, 30, 20, (52, 48, 56)); R(a, 2, 0, 30, 1, (96, 92, 104))
        R(a, 4, 2, 22, 16, (16, 22, 30))
        R(a, 27, 4, 3, 3, (180, 60, 50)); R(a, 27, 9, 3, 2, (120, 120, 130)); R(a, 27, 12, 3, 2, (120, 120, 130))
        pygame.draw.line(a, (150, 150, 160), (12, 0), (7, -6 + 6)); pygame.draw.line(a, (150, 150, 160), (20, 0), (24, 0))
        R(a, 0, 20, 34, 12, WOOD); R(a, 0, 20, 34, 2, WOOD_L); R(a, 2, 24, 14, 6, WOOD_D); R(a, 18, 24, 14, 6, WOOD_D)
    elif name == "sofa":                                     # 46x22: sillon mirando hacia la TV (respaldo abajo)
        a = S(46, 22)
        C, CL, CD = (70, 96, 150), (102, 130, 186), (46, 64, 108)
        R(a, 0, 0, 46, 14, C); R(a, 0, 0, 46, 2, CL); R(a, 22, 1, 2, 12, CD)
        R(a, 0, 0, 5, 18, CD); R(a, 41, 0, 5, 18, CD)
        R(a, 0, 14, 46, 8, CD); R(a, 2, 14, 42, 2, C)
    elif name == "rug":
        a = S(70, 36)
        pygame.draw.ellipse(a, (120, 46, 46), (0, 0, 70, 36)); pygame.draw.ellipse(a, (168, 80, 60), (4, 3, 62, 30))
        pygame.draw.ellipse(a, (214, 170, 100), (14, 9, 42, 18), 1); pygame.draw.ellipse(a, (120, 46, 46), (24, 13, 22, 10))
    elif name == "rug_bed":
        a = S(40, 22)
        R(a, 0, 0, 40, 22, (70, 110, 90)); R(a, 2, 2, 36, 18, (96, 140, 112)); R(a, 4, 4, 32, 14, (70, 110, 90))
        for x in range(0, 40, 3):
            a.set_at((x, 0), (226, 216, 190)); a.set_at((x, 21), (226, 216, 190))
    elif name == "toilet":
        a = S(14, 20)
        R(a, 1, 0, 12, 7, (236, 240, 244)); R(a, 1, 0, 12, 1, (255, 255, 255)); R(a, 5, 2, 4, 1, (180, 186, 194))
        pygame.draw.ellipse(a, (236, 240, 244), (0, 7, 14, 13)); pygame.draw.ellipse(a, (150, 196, 220), (3, 9, 8, 8))
    elif name == "sink":
        a = S(18, 14)
        R(a, 0, 4, 18, 10, (236, 240, 244)); R(a, 3, 6, 12, 5, (160, 200, 222)); R(a, 8, 0, 2, 5, (190, 196, 206))
        R(a, 2, 0, 14, 2, (200, 220, 236))                                                                            # espejo
    elif name == "shower":                                   # 40x46: plato, azulejos, mampara de vidrio, flor
        a = S(40, 46)
        for y in range(0, 46, 6):
            for x in range(0, 40, 6):
                R(a, x, y, 6, 6, (198, 226, 240) if (x // 6 + y // 6) % 2 else (176, 210, 230))
        R(a, 2, 4, 36, 40, (128, 176, 206)); R(a, 2, 4, 36, 2, (160, 200, 222))
        for y in range(8, 42, 6):
            R(a, 4, y, 32, 1, (110, 156, 188))
        R(a, 18, 24, 4, 4, (60, 70, 80))                                                                              # desague
        R(a, 30, 0, 4, 8, (190, 196, 206)); R(a, 26, 7, 10, 3, (210, 216, 224))                                       # flor
        R(a, 0, 44, 40, 2, (226, 240, 248))
        for y in range(10, 44):                                                                                        # mampara
            a.set_at((2, y), (230, 244, 252))
    elif name == "plant":
        a = S(12, 20)
        R(a, 2, 12, 8, 8, (160, 86, 52)); R(a, 2, 12, 8, 2, (196, 110, 70))
        for x, y, c in ((5, 2, (70, 140, 64)), (2, 6, (60, 126, 56)), (8, 5, (84, 160, 72)), (4, 8, (60, 126, 56)), (7, 9, (84, 160, 72))):
            R(a, x, y, 3, 4, c)
    elif name == "doormat":
        a = S(30, 10)
        R(a, 0, 0, 30, 10, (120, 86, 50)); R(a, 2, 2, 26, 6, (150, 112, 66))
        for x in range(3, 27, 3):
            R(a, x, 3, 1, 4, (120, 86, 50))
    else:
        a = S(4, 4)
    outline_art(a, (34, 22, 18))
    spr = px_up(a)
    _cab[name] = spr
    return spr


def _pad_art(a, p=1):
    """Copia del arte con p pixeles de aire alrededor (el contorno de outline_art necesita lugar donde dibujarse)."""
    b = pygame.Surface((a.get_width() + 2 * p, a.get_height() + 2 * p + 1), pygame.SRCALPHA)
    b.blit(a, (p, p))
    return b


# ---------------------------------------------------------------------------- COFRES (pixel art comun a todo el juego)
CHEST_PAL = {
    # cuerpo (luz, medio, sombra, veta), herrajes (luz, medio, sombra), cerradura (luz, medio, sombra), gema
    "wood": ((184, 128, 74), (146, 96, 54), (100, 64, 36), (120, 78, 44),
             (176, 182, 196), (122, 128, 144), (76, 80, 94), (255, 230, 130), (222, 170, 52), (140, 94, 30), None),
    "treasure": ((170, 104, 58), (130, 76, 40), (86, 48, 26), (108, 62, 32),
                 (255, 232, 140), (226, 174, 56), (150, 104, 32), (255, 246, 200), (240, 196, 80), (150, 104, 32), (90, 200, 255)),
    "fort": ((122, 86, 60), (92, 62, 42), (60, 40, 28), (76, 50, 34),
             (150, 156, 172), (98, 104, 120), (58, 62, 76), (196, 202, 214), (128, 134, 150), (70, 74, 88), (220, 50, 60)),
}


def chest_art(kind="wood"):
    """COFRE en pixel art (24x21 de arte + contorno, x PX = 52x46): tapa abovedada de tablas con luz arriba, frente de
    tablones con juntas y vetas, herrajes con remaches en las esquinas y al medio, filo de la tapa, cerradura con
    bocallave y brillo, patas y sombra de contacto. kind: "wood" (cabaña), "treasure" (tesoros del continente,
    herrajes de oro y gema), "fort" (fortaleza gnoma: madera oscura, hierro y gema roja). Cacheado."""
    key = ("chest", kind)
    if key in _cab:
        return _cab[key]
    (WL, WM, WD, WV, BL, BM, BD, LL, LM, LD, GEM) = CHEST_PAL.get(kind, CHEST_PAL["wood"])
    a = pygame.Surface((24, 21), pygame.SRCALPHA)
    P = a.set_at
    # --- tapa abovedada (filas 0..7): tablas horizontales, la luz arriba-izquierda
    for y in range(0, 8):
        ins = 2 if y == 0 else 1 if y == 1 else 0
        for x in range(ins, 24 - ins):
            c = WM
            if y <= 2:
                c = WL if x < 18 else WM
            if y == 4:
                c = WD                                             # junta entre tablas de la tapa
            if y in (5, 6) and (x * 7 + y * 3) % 9 == 0:
                c = WV                                             # veta
            if x == ins:
                c = WL if y < 6 else WM
            if x == 23 - ins:
                c = WD
            P((x, y), c)
    for x in range(1, 23):                                         # filo de la tapa (sombra bajo el borde)
        P((x, 7), WD)
    # --- frente (filas 8..18): tablones con junta y vetas
    for y in range(8, 19):
        for x in range(0, 24):
            c = WM
            if y in (12, 16):
                c = WD                                             # juntas de tablones
            elif y in (13, 17):
                c = WL if x < 20 else WM                           # canto iluminado del tablon de abajo
            elif (x * 5 + y * 11) % 13 == 0:
                c = WV
            if x == 0:
                c = WL
            if x == 23:
                c = WD
            if y == 18:
                c = WD
            P((x, y), c)
    # --- herrajes: esquinas (bandas verticales) y fleje horizontal en el filo de la tapa
    for bx in (2, 3, 20, 21):
        for y in range(0 if bx in (3, 20) else 1, 19):
            P((bx, y), BL if bx in (2, 20) else BM)
        P((bx, 19 if bx in (3, 20) else 18), BD)
    for x in range(0, 24):
        P((x, 8), BM)
        P((x, 9), BD if x not in (0, 23) else BM)
    P((0, 8), BL)
    for bx in (2, 20):                                             # remaches
        for ry in (2, 11, 15):
            P((bx, ry), (255, 255, 250) if kind != "fort" else BL)
            P((bx + 1, ry + 1), BD)
    # --- cerradura con bocallave
    for y in range(6, 14):
        for x in range(10, 14):
            c = LM
            if x == 10 or y == 6:
                c = LL
            if x == 13 or y == 13:
                c = LD
            P((x, y), c)
    P((11, 9), (24, 14, 10)); P((12, 9), (24, 14, 10)); P((11, 10), (24, 14, 10)); P((11, 11), (24, 14, 10))
    P((10, 6), (255, 255, 240))
    if GEM:                                                        # gema sobre la tapa (tesoro / fortaleza)
        P((11, 2), GEM); P((12, 2), shade(GEM, -50)); P((11, 1), shade(GEM, 60)); P((12, 3), shade(GEM, -70))
    # --- patas
    for fx in (1, 2, 21, 22):
        P((fx, 19), WD)
    b = _pad_art(a)                                                # 1 pixel de aire para que el contorno cierre
    outline_art(b, (30, 18, 14))
    for x in range(4, 23):                                         # sombra de contacto (sin contorno)
        if b.get_at((x, 22)).a == 0:
            b.set_at((x, 22), (0, 0, 0, 70))
    spr = px_up(b)
    _cab[key] = spr
    return spr


def draw_chest_at(s, x, y, kind="wood"):
    """Dibuja el cofre con la BASE en (x, y) (la misma referencia que usan los Obj del mundo)."""
    sp = chest_art(kind)
    s.blit(sp, (int(x) - sp.get_width() // 2, int(y) - sp.get_height() + 2))


def _wall_strip(w_px, h_px, kind="outer"):
    """Muros de la cabaña con TEXTURA de pixel (antes eran rectangulos lisos): tapa con luz, tablas/troncos con juntas,
    vetas y nudos, borde en sombra. kind: "outer" (muro perimetral oscuro), "inner" (tabique), "front" (frente de
    troncos horizontales del baño). En la grilla de arte (x PX). Cacheado."""
    key = ("wstrip", w_px, h_px, kind)
    if key in _cab:
        return _cab[key]
    aw, ah = max(1, w_px // PX), max(1, h_px // PX)
    rnd = random.Random(w_px * 31 + h_px * 7 + len(kind))
    base = {"outer": (62, 40, 24), "inner": (96, 64, 38), "front": (118, 78, 46)}[kind]
    cap = {"outer": (108, 72, 44), "inner": (140, 98, 60), "front": (140, 98, 60)}[kind]
    a = pygame.Surface((aw, ah))
    vertical = ah > aw
    for y in range(ah):
        for x in range(aw):
            c = base
            if kind == "front":
                if y % 4 == 3:
                    c = shade(base, -34)                           # junta entre troncos
                elif y % 4 == 0:
                    c = shade(base, 14)
            elif vertical:
                if y % 9 == 8:
                    c = shade(base, -22)                           # junta de tabla
                elif x == 0:
                    c = shade(base, 12)
            else:
                if x % 11 == 10:
                    c = shade(base, -22)
                elif y == ah - 1:
                    c = shade(base, -16)
            a.set_at((x, y), c)
    for _ in range(max(2, aw * ah // 14)):                         # vetas y nudos
        x, y = rnd.randrange(aw), rnd.randrange(ah)
        a.set_at((x, y), shade(base, -14 if rnd.random() < 0.7 else 10))
    if kind != "front":                                            # tapa del muro (vista 3/4)
        for x in range(aw):
            a.set_at((x, 0), shade(cap, 16))
            if ah > 1:
                a.set_at((x, 1), cap)
    if kind == "inner" and aw > 2:                                 # canto derecho en sombra
        for y in range(ah):
            a.set_at((aw - 1, y), shade(base, -36))
    spr = px_up(a).convert()
    _cab[key] = spr
    return spr


OUTLINE_DARK = (18, 16, 21)        # contorno oscuro definido de la norma visual (#121015)
TRIM = ((160, 114, 70), (118, 78, 46), (80, 52, 30))       # moldura de madera de la casa: luz / medio / sombra
OAK = dict(L=(214, 162, 106), M=(180, 126, 76), F=(192, 138, 86), D=(130, 88, 50), R=(104, 68, 38))


BLUE_DOOR = dict(L=(110, 146, 206), M=(60, 96, 160), F=(74, 110, 176), D=(38, 62, 112), R=(30, 48, 92))   # azul de la casa


def panel_door_art(aw=20, ah=30, hinge="right", pal=None):
    """HOJA de puerta INTERIOR de casa (dormitorio / baño), de frente: roble color miel con 4 TABLEROS rehundidos
    (bisel oscuro arriba-izq. y claro abajo-der.), largueros y travesaños lisos, pomo redondo de bronce del lado
    opuesto a las bisagras y 2 bisagras chicas de libro. Luz arriba-izquierda, sombra abajo-derecha, contorno
    #121015 de 1 pixel de arte. aw x ah de arte (x PX). Cacheado."""
    OAK = pal or globals()["OAK"]
    key = ("paneldoor", aw, ah, hinge, OAK["M"])
    if key in _cab:
        return _cab[key]
    if aw < 12:                                                     # hoja de CANTO (girando): tabla lisa sin tableros
        return door_edge_art(aw, ah, pal)
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    a.fill(OAK["M"])
    st, rt, mr, br = 3, 3, ah // 2 - 1, 4                          # largueros, travesaño de arriba, central y de abajo
    mid = aw // 2
    panels = ((st, rt, mid - 1 - st, mr - rt), (mid + 1, rt, aw - st - mid - 1, mr - rt),
              (st, mr + 3, mid - 1 - st, ah - br - mr - 3), (mid + 1, mr + 3, aw - st - mid - 1, ah - br - mr - 3))
    for px0, py0, pw, ph in panels:                                 # tableros rehundidos con bisel
        pygame.draw.rect(a, OAK["F"], (px0, py0, pw, ph))
        pygame.draw.line(a, OAK["R"], (px0, py0), (px0 + pw - 1, py0))
        pygame.draw.line(a, OAK["R"], (px0, py0), (px0, py0 + ph - 1))
        pygame.draw.line(a, OAK["L"], (px0 + 1, py0 + ph - 1), (px0 + pw - 1, py0 + ph - 1))
        pygame.draw.line(a, OAK["L"], (px0 + pw - 1, py0 + 1), (px0 + pw - 1, py0 + ph - 1))
        a.set_at((px0 + 1, py0 + 1), OAK["L"])                      # brillo puntual del campo
    pygame.draw.line(a, OAK["L"], (0, 0), (aw - 1, 0))             # canto de arriba con luz
    pygame.draw.line(a, OAK["L"], (0, 0), (0, ah - 1))             # canto izquierdo con luz
    pygame.draw.line(a, OAK["D"], (aw - 1, 1), (aw - 1, ah - 1))   # canto derecho en sombra
    pygame.draw.line(a, OAK["D"], (1, ah - 1), (aw - 1, ah - 1))   # canto de abajo en sombra
    hx = aw - 1 if hinge == "right" else 0
    for hy in (4, ah - 7):                                          # bisagras de libro (chicas, hierro)
        pygame.draw.rect(a, (72, 74, 86), (hx, hy, 1, 3))
        a.set_at((hx, hy), (170, 176, 190))
    kx = 1 if hinge == "right" else aw - 3                          # pomo redondo de bronce
    ky = mr
    pygame.draw.rect(a, (176, 124, 36), (kx, ky, 2, 2))
    a.set_at((kx, ky), (255, 226, 120))
    a.set_at((kx + 1, ky + 2), (110, 74, 20))
    b = _pad_art(a)
    outline_art(b, OUTLINE_DARK)
    _cab[key] = px_up(b)
    return _cab[key]


def door_edge_art(aw, ah, pal=None):
    """Hoja de puerta girando (casi de canto): tabla lisa de aw x ah de arte con canto de luz, sombra y el pomo
    asomando. Misma madera y contorno que panel_door_art. Cacheado."""
    P = pal or OAK
    key = ("dooredge", aw, ah, P["M"])
    if key in _cab:
        return _cab[key]
    aw = max(2, aw)
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    a.fill(P["M"])
    pygame.draw.line(a, P["L"], (0, 0), (0, ah - 1))
    pygame.draw.line(a, P["L"], (0, 0), (aw - 1, 0))
    if aw > 2:
        pygame.draw.line(a, P["D"], (aw - 1, 1), (aw - 1, ah - 1))
    for y in range(5, ah - 3, 7):
        a.set_at((aw // 2, y), P["R"])                              # junta de la tabla
    a.set_at((aw // 2, ah // 2 - 1), (255, 226, 120))               # pomo de bronce
    b = _pad_art(a)
    outline_art(b, OUTLINE_DARK)
    _cab[key] = px_up(b)
    return _cab[key]


def door_top_art(ah, pal=None):
    """Hoja CERRADA en un muro VERTICAL vista desde arriba (vista 3/4): tabla de roble de 5 x ah de arte en la linea
    del tabique (otro color que el muro: se distingue a simple vista), juntas de tablas, canto con luz y el pomo
    de bronce asomando hacia los dos cuartos. Cacheado."""
    P = pal or OAK
    key = ("doortop", ah, P["M"])
    if key in _cab:
        return _cab[key]
    a = pygame.Surface((7, ah), pygame.SRCALPHA)
    pygame.draw.rect(a, P["M"], (1, 0, 5, ah))
    pygame.draw.line(a, P["L"], (1, 0), (1, ah - 1))
    pygame.draw.line(a, P["L"], (1, 0), (5, 0))
    pygame.draw.line(a, P["D"], (5, 1), (5, ah - 1))
    pygame.draw.line(a, P["D"], (2, ah - 1), (5, ah - 1))
    for y in range(6, ah - 2, 6):
        pygame.draw.line(a, P["R"], (2, y), (4, y))
    for x in (0, 6):                                                # pomo a cada lado
        a.set_at((x, ah // 2), (176, 124, 36))
        a.set_at((x, ah // 2 - 1), (255, 226, 120))
    b = _pad_art(a)
    outline_art(b, OUTLINE_DARK)
    _cab[key] = px_up(b)
    return _cab[key]


class Door(Obj):
    """PUERTA INTERACTUABLE de la cabaña (E: abrir / cerrar), con la MISMA hoja de tableros en todas las puertas
    (panel_door_art, 25 x 30 de arte = 50 x 60 px; la de entrada, azul de la casa y mas baja: queda en el muro de
    adelante y no tapa la habitacion) y el MISMO vano de 50 px entre jambas (door_post).
    orient "h": vano en un muro horizontal (x0..x0+L sobre el muro y0..y0+th). La hoja se ve de frente; al abrir
                gira sobre la bisagra y se angosta hasta quedar de canto contra la jamba.
    orient "v": vano en un tabique vertical (y0..y0+L sobre el muro x0..x0+th). LA MISMA PUERTA DEL BAÑO GIRADA A
                SU PARED: cerrada llena el vano (hoja de roble vista desde arriba, con pomos); al abrir se acorta HACIA
                LA BISAGRA (jamba de arriba, largo = L * cos th, como el baño se angosta con L * cos th) hasta quedar
                de canto contra la jamba. No aparece ninguna hoja de frente dentro del cuarto (eso era lo que se veia
                "invertido": abierta parecia cerrada y cerrada parecia abierta).
    COLISION SINCRONIZADA: cerrada, el vano es solido (rect en World.rects); abierta, solo la hoja girada (una tabla
    angosta pegada a la bisagra). El estado logico cambia AL TERMINAR de abrir y AL EMPEZAR a cerrar: nunca hay un
    cuadro en que se ve abierta y no se pasa (o al reves). No cierra si alguien esta parado en el vano."""
    ANIM = 0.22
    LEAF_AH = 30

    def __init__(self, world, x0, y0, L, th, orient="h", hinge="left", swing=-1, closed=True, pal=None, leaf_ah=None,
                 exit_fn=None, label="puerta"):
        cx, cy = (x0 + L / 2.0, y0 + th) if orient == "h" else (x0 + th / 2.0, y0 + L)
        super().__init__(cx, cy, None, 0, self.prompt_txt, self.on_e, 46)
        self.w, self.x0, self.y0, self.L, self.th = world, x0, y0, L, th
        self.orient, self.hinge, self.swing, self.pal = orient, hinge, swing, pal
        self.leaf_ah = leaf_ah or self.LEAF_AH
        self.exit_fn, self.label = exit_fn, label
        self.k = 0.0 if closed else 1.0                 # 0 = cerrada, 1 = abierta (animado)
        self.target = self.k
        self.open = not closed
        self._rect = None
        self.near_d = self._near
        self.prio = 0.3
        self._sync()

    # ---- estado / colision
    def closed_rect(self):
        if self.orient == "h":
            return (self.x0, self.y0, self.L, self.th)
        return (self.x0, self.y0, self.th, self.L)

    def open_rect(self):
        """La hoja abierta: tabla de 6 px pegada a la bisagra, del lado hacia donde gira."""
        if self.orient == "h":
            hx = self.x0 if self.hinge == "left" else self.x0 + self.L - 6
            return (hx, self.y0 - self.L + 4, 6, self.L - 4)
        return (self.x0, self.y0, self.th, 6)            # de canto contra la jamba de arriba (en la linea del muro)

    def _sync(self):
        r = self.open_rect() if self.open else self.closed_rect()
        if self._rect is not None and self._rect in self.w.rects:
            self.w.rects.remove(self._rect)
        self.w.rects.append(r)
        self._rect = r
        self.w._navc.clear()

    def _occupied(self, r):
        rx, ry, rw, rh = r
        ents = [self.w.player] + list(self.w.pets) + list(self.w.enemies)
        for e in ents:
            if e is None:
                continue
            er = getattr(e, "r", 8) or 8
            qx, qy = clamp(e.x, rx, rx + rw), clamp(e.y, ry, ry + rh)
            if (qx - e.x) ** 2 + (qy - e.y) ** 2 < er * er:
                return True
        return False

    def set_open(self, want):
        """Abre o cierra (animado). Devuelve False si no se puede cerrar porque alguien esta en el vano."""
        if want == (self.target >= 1.0):
            return True
        if not want:
            if self._occupied(self.closed_rect()):
                return False
            self.open = False                           # cerrar: el vano se vuelve solido YA
            self._sync()
            sfx("door_close")
        else:
            if self._occupied(self.open_rect()):
                return False
            sfx("door")
        self.target = 1.0 if want else 0.0
        return True

    def update(self, dt, w):
        if self.k != self.target:
            d = dt / self.ANIM
            self.k = min(self.target, self.k + d) if self.target > self.k else max(self.target, self.k - d)
            if self.k >= 1.0 and not self.open:         # termino de abrir: recien ahi se pasa
                self.open = True
                self._sync()

    def leaf_line(self):
        """(bisagra, punta libre) de la hoja en el mundo segun la animacion. La bisagra NO se mueve nunca."""
        th = math.pi / 2 * self.k
        if self.orient == "v":                          # como el baño girado: la punta recorre la linea del muro
            hx = self.x0 + self.th / 2.0
            return (hx, self.y0), (hx, self.y0 + self.L * math.cos(th))
        hx = self.x0 if self.hinge == "left" else self.x0 + self.L
        d = 1 if self.hinge == "left" else -1
        return (hx, self.y0), (hx + d * self.L * math.cos(th), self.y0 - self.L * math.sin(th))

    # ---- interaccion
    def _near(self, x, y):
        rx, ry, rw, rh = self.closed_rect()
        return math.hypot(x - clamp(x, rx, rx + rw), y - clamp(y, ry, ry + rh))

    def prompt_txt(self):
        if self.exit_fn is not None:
            return "E: Salir"
        return ("E: Cerrar " if self.target >= 1.0 else "E: Abrir ") + self.label

    def on_e(self, g):
        if self.exit_fn is not None:
            return self._exit(g)
        if not self.set_open(self.target < 1.0):
            g.notify("Hay algo en el paso: no se puede cerrar")
        return None

    def _exit(self, g):
        from .story import Until
        if self.target < 1.0:
            self.set_open(True)
            yield Until(lambda: self.open, timeout=1.0)
        r = self.exit_fn(g)
        if r is not None and hasattr(r, "send"):
            yield from r

    # ---- dibujo
    def _leaf_alpha(self, img_, rx, ry, rw, rh):
        p = self.w.player
        if p is not None and rx - 10 < p.x < rx + rw + 10 and ry < p.y < ry + rh:
            img_ = img_.copy()
            img_.set_alpha(120)                         # el heroe pasa por detras: la hoja se vuelve translucida
        return img_

    def draw(self, s, ox, oy):
        th = math.pi / 2 * self.k
        if self.orient == "h":
            aw = self.L // PX
            vis = max(2, int(round(aw * math.cos(th))))
            leaf = panel_door_art(vis, self.leaf_ah, "right" if self.hinge == "right" else "left", self.pal)
            lw, lh = leaf.get_size()
            base = self.y0 + self.th + 6                  # el pie de la hoja apoya JUSTO en el umbral, como las jambas
            lx = (self.x0 - PX) if self.hinge == "left" else (self.x0 + self.L + PX - lw)
            img_ = self._leaf_alpha(leaf, lx, base - lh, lw, lh)
            s.blit(img_, (lx - ox, base - lh - oy))
            return
        # VERTICAL (puerta del cuarto): la puerta del baño girada 90 grados a su pared. La hoja (vista desde arriba en
        # la linea del tabique) se acorta SIEMPRE hacia la bisagra de la jamba de arriba (x0, y0): largo = L * cos th,
        # minimo 3 px de arte (el canto, como el baño queda en 2). Nada sale hacia el cuarto, nada se desliza.
        aw = self.L // PX
        ah_ = max(3, int(round(aw * math.cos(th))))
        top = door_top_art(ah_, self.pal)
        s.blit(top, (self.x0 + self.th // 2 - top.get_width() // 2 - ox, self.y0 - PX - oy))


def door_post(w_px, h_px):
    """Jamba / marco de una puerta interior vista en 3/4: poste de moldura (tapa con luz, frente medio, canto en
    sombra) de (w x h) px de arte con contorno #121015. Cacheado."""
    key = ("post", w_px, h_px)
    if key in _cab:
        return _cab[key]
    aw, ah = max(3, w_px // PX), max(4, h_px // PX)
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    a.fill(TRIM[1])
    pygame.draw.line(a, TRIM[0], (0, 0), (0, ah - 1))
    pygame.draw.line(a, TRIM[0], (0, 0), (aw - 1, 0))
    pygame.draw.line(a, shade(TRIM[0], 10), (0, 1), (aw - 2, 1))
    pygame.draw.line(a, TRIM[2], (aw - 1, 1), (aw - 1, ah - 1))
    pygame.draw.line(a, TRIM[2], (0, ah - 1), (aw - 1, ah - 1))
    b = _pad_art(a)
    outline_art(b, OUTLINE_DARK)
    _cab[key] = px_up(b)
    return _cab[key]


def threshold_art(w_px, h_px, vertical=False):
    """UMBRAL de madera en el piso de un paso (tabla de roble con canto de luz y junta en sombra). Cacheado."""
    key = ("sill", w_px, h_px, vertical)
    if key in _cab:
        return _cab[key]
    aw, ah = max(2, w_px // PX), max(2, h_px // PX)
    a = pygame.Surface((aw, ah))
    a.fill(TRIM[1])
    if vertical:
        pygame.draw.line(a, TRIM[0], (0, 0), (0, ah - 1))
        pygame.draw.line(a, TRIM[2], (aw - 1, 0), (aw - 1, ah - 1))
        for y in range(5, ah, 8):
            a.set_at((aw // 2, y), TRIM[2])
    else:
        pygame.draw.line(a, TRIM[0], (0, 0), (aw - 1, 0))
        pygame.draw.line(a, TRIM[2], (0, ah - 1), (aw - 1, ah - 1))
        for x in range(5, aw, 8):
            a.set_at((x, ah // 2), TRIM[2])
    _cab[key] = px_up(a).convert()
    return _cab[key]


def _floor_tile(kind):
    """Bloque de piso 64x64 (32x32 de arte): madera (tablas con vetas), cocina (baldosa terracota), baño (azulejo)."""
    key = ("floor", kind)
    if key in _cab:
        return _cab[key]
    rnd = random.Random(len(kind) * 31)
    a = pygame.Surface((32, 32))
    if kind == "wood":
        PL = ((150, 104, 62), (142, 98, 58), (158, 110, 66), (136, 94, 56))
        for y in range(32):
            row = y // 4
            for x in range(32):
                c = PL[(row * 3 + (x + row * 11) // 16) % 4]
                if y % 4 == 3 or (x + row * 11) % 16 == 0:
                    c = (92, 60, 36)
                elif y % 4 == 0:
                    c = shade(c, 12)
                elif rnd.random() < 0.06:
                    c = shade(c, -14)
                a.set_at((x, y), c)
    elif kind == "kitchen":
        for y in range(32):
            for x in range(32):
                c = (196, 120, 82) if ((x // 8) + (y // 8)) % 2 else (226, 206, 170)
                if x % 8 == 7 or y % 8 == 7:
                    c = shade(c, -36)
                a.set_at((x, y), c)
    else:
        for y in range(32):
            for x in range(32):
                c = (214, 232, 242) if ((x // 8) + (y // 8)) % 2 else (186, 214, 232)
                if x % 8 == 7 or y % 8 == 7:
                    c = (150, 176, 196)
                a.set_at((x, y), c)
    spr = px_up(a).convert()
    _cab[key] = spr
    return spr


def _wall_face(w_px, h_px, window=False):
    """Pared del fondo de la CASA-MADRIGUERA (coherente con la casa hobbit de la aldea): revoque de tierra calido con
    vigas de madera curvas, zocalo de piedra y VENTANAS REDONDAS con marco de madera y cruz (como las de afuera)."""
    key = ("wall", w_px, h_px, window)
    if key in _cab:
        return _cab[key]
    aw, ah = w_px // PX, h_px // PX
    rnd = random.Random(7)
    a = pygame.Surface((aw, ah))
    for y in range(ah):
        for x in range(aw):
            c = (176, 136, 92) if (x * 7 + y * 13) % 11 else (164, 124, 84)            # revoque de tierra
            if y < 3:
                c = (120, 86, 54)
            a.set_at((x, y), c)
    for _ in range(aw // 3):                                                          # textura del revoque
        a.set_at((rnd.randrange(aw), rnd.randrange(3, ah - 6)), (150, 112, 74))
    for bx in range(0, aw, 60):                                                       # vigas de madera
        pygame.draw.rect(a, (96, 62, 36), (bx, 0, 4, ah - 5))
        pygame.draw.rect(a, (124, 84, 50), (bx, 0, 1, ah - 5))
    pygame.draw.rect(a, (96, 62, 36), (0, 2, aw, 3))                                  # viga de arriba
    for x in range(0, aw, 6):                                                         # zocalo de piedra
        pygame.draw.rect(a, (120, 116, 108) if (x // 6) % 2 else (136, 132, 122), (x, ah - 6, 6, 6))
        pygame.draw.rect(a, (84, 80, 74), (x, ah - 6, 1, 6))
    pygame.draw.rect(a, (84, 80, 74), (0, ah - 6, aw, 1))
    if window:
        for wx in range(30, aw - 10, 60):                                             # ventanas redondas
            cx, cy = wx, 18
            pygame.draw.circle(a, (90, 58, 32), (cx, cy), 10)
            pygame.draw.circle(a, (128, 178, 214), (cx, cy), 8)
            pygame.draw.circle(a, (176, 214, 236), (cx - 2, cy - 2), 4)
            pygame.draw.rect(a, (90, 58, 32), (cx - 8, cy - 1, 17, 2)); pygame.draw.rect(a, (90, 58, 32), (cx - 1, cy - 8, 2, 17))
    spr = px_up(a).convert()
    _cab[key] = spr
    return spr


class Cabin(World):
    name = "cabana"
    W, H = 720, 460
    DOOR_IN = (360, 418)        # centro del vano de la puerta de entrada (sobre el muro de abajo)
    SPAWN = (360, 372)          # al entrar / despertar: delante de la puerta, SIN tocar la hoja ni el vano
    ZEED_DOOR = (338, 402)      # donde Zeed espera a las 9:00: junto a la puerta, sin taparla ni bloquear el paso
    LIVING_X = 462              # eje del living: TV, alfombra y sillon alineados
    hud_gap = 150               # la barra inferior abre un hueco al centro: la puerta de entrada queda a la vista

    # rectangulos de pared (solidos)
    WALLS = [
        (0, 0, 720, 92),            # pared del fondo (cara de troncos)
        (0, 92, 16, 368),           # pared izquierda
        (704, 92, 16, 368),         # pared derecha
        (0, 444, 335, 16), (385, 444, 335, 16),          # pared de abajo con la puerta de entrada (vano x 335..385)
        (236, 92, 14, 204), (236, 346, 14, 98),          # dormitorio | resto (vano y 296..346: 50 px, como el baño)
        (506, 92, 14, 172),                              # baño (pared vertical)
        (520, 250, 70, 14), (640, 250, 64, 14),          # baño (pared de abajo, puerta en x 590..640)
    ]

    def surface_at(self, x, y):
        return "madera"

    def build(self):
        for r in self.WALLS:
            self.add_rect(*r)
        # --- DORMITORIO
        self.bed = self.add(Obj(74, 214, None, 0, "E: Dormir (hasta las 9:00)", lambda g: g.story.sleep(), 30,
                                draw_fn=self.draw_bed))
        # solo se duerme pegado a la cama (al costado o al pie): se mide la distancia al BORDE del colchon, no al centro
        self.bed.near_d = lambda x, y: math.hypot(x - clamp(x, 34, 114), y - clamp(y, 98, 214))
        self.add_rect(34, 98, 80, 116)                                  # cama SOLIDA (huella exacta)
        self.add(Obj(136, 132, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("nightstand"), (x - 14, y - 36))))
        self.add_rect(122, 108, 28, 24)
        self.add(Obj(70, 420, None, 0, "E: Cofre", lambda g: g.open_chest(), 55,
                     draw_fn=lambda s, x, y: draw_chest_at(s, x, y, "wood")))
        self.add_rect(48, 392, 44, 28)
        self.add(Obj(214, 140, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("plant"), (x - 12, y - 40))))
        self.add_rect(204, 120, 20, 20)
        # --- COCINA
        self.add(Obj(354, 148, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("counter"), (x - 96, y - 52))))
        self.add_rect(258, 96, 192, 52)
        self.add(Obj(478, 176, None, 0, "E: Heladera (1 comida por día)", lambda g: g.story.fridge(), 60,
                     draw_fn=lambda s, x, y: s.blit(_cab_art("fridge"), (x - 22, y - 80))))
        self.add_rect(456, 96, 44, 80)
        self.add(Obj(378, 232, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("table"), (x - 34, y - 52))))
        self.add_rect(344, 182, 68, 46)                                 # mesa + banquitos: SOLIDA en toda su huella
        # --- BAÑO
        self.add(Obj(658, 190, None, 0, "E: Ducha", lambda g: g.story.shower(), 56,
                     draw_fn=lambda s, x, y: s.blit(_cab_art("shower"), (x - 40, y - 92))))
        self.add_rect(618, 96, 80, 94)
        self.add(Obj(546, 136, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("toilet"), (x - 14, y - 40))))
        self.add_rect(534, 100, 26, 36)
        self.add(Obj(590, 124, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("sink"), (x - 18, y - 28))))
        self.add_rect(574, 100, 34, 24)
        # --- LIVING: TV con el Noticiero Gnomo, sillon
        # TV, alfombra y sillon comparten el MISMO eje (x = LIVING_X), corridos a la derecha de la puerta: el sillon
        # queda centrado frente a la pantalla y el paso desde la entrada (x 330..390) sigue libre.
        lx_ = self.LIVING_X
        self.add(Obj(lx_, 330, None, 0, "E: Ver el Noticiero Gnomo", lambda g: g.story.tv(), 70,
                     draw_fn=self.draw_tv))
        self.add_rect(lx_ - 32, 288, 66, 42)
        self.add(Obj(lx_, 434, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("sofa"), (x - 46, y - 44))))
        self.add_rect(lx_ - 44, 398, 92, 36)
        self.add(Obj(684, 300, None, 0, draw_fn=lambda s, x, y: s.blit(_cab_art("plant"), (x - 12, y - 40))))
        self.add_rect(674, 280, 20, 20)
        # --- PUERTAS INTERACTUABLES (clase Door): mismo vano de 50 px entre jambas y la misma hoja de tableros en
        # las tres; E abre / cierra con colision sincronizada. La de entrada es la salida ("E: Salir": abre y sale).
        self.doors = dict(
            cuarto=self.add(Door(self, 236, 296, 50, 14, "v", swing=-1, closed=False, label="puerta del cuarto")),
            bano=self.add(Door(self, 590, 250, 50, 14, "h", hinge="left", closed=True, label="puerta del baño")),
            entrada=self.add(Door(self, 335, 444, 50, 16, "h", hinge="left", closed=True, pal=BLUE_DOOR, leaf_ah=22,
                                  exit_fn=lambda g: g.go_village(), label="puerta")))
        self.lights = [(136, 100, 120, (255, 200, 120)), (lx_, 290, 140, (120, 170, 255)), (360, 160, 150, (255, 220, 170)),
                       (610, 150, 110, (210, 230, 255))]

    # lugares para subir a la cama (al costado derecho, bajo la mesita de luz; al pie; al costado izquierdo)
    BEDSIDE = ((128, 184), (74, 236), (25, 176))

    def bedside(self, x, y):
        """El costado de la cama mas cercano al heroe (llega caminando en linea recta sin cruzar la cama)."""
        opts = [b for b in self.BEDSIDE if not (b == self.BEDSIDE[2] and x > 40)]
        return min(opts, key=lambda b: dist(x, y, b[0], b[1]))

    @staticmethod
    def _bed_body(fr):
        """Cuerpo del heroe recortado del cuadro del rig (sin escalar si entra: pixel nitido)."""
        bb = fr.get_bounding_rect()
        body = fr.subsurface(bb).copy() if bb.w and bb.h else fr
        mh = 70                                                     # largo util: almohada -> pie del colchon
        if body.get_height() > mh:
            k_ = mh / body.get_height()
            body = pygame.transform.scale(body, (max(1, int(body.get_width() * k_)), mh))
        if body.get_width() > 60:                                   # nada sobresale de los costados de la cama
            body = body.subsurface((body.get_width() // 2 - 30, 0, 60, body.get_height())).copy()
        return body

    @staticmethod
    def _blanket(s, x, y, top_):
        """Frazada roja con el doblez blanco arriba y rayas (de top_ hasta el pie del colchon)."""
        bot = y - 12
        if bot - top_ < 2:
            return
        pygame.draw.rect(s, (176, 50, 50), (x - 36, top_, 72, bot - top_))
        pygame.draw.rect(s, (214, 220, 230), (x - 36, top_, 72, min(6, bot - top_)))
        for yy_ in range(top_ + 12, bot - 4, 12):
            pygame.draw.rect(s, (196, 70, 66), (x - 36, yy_, 72, 2))
        pygame.draw.rect(s, OUTLINE_DARK, (x - 36, top_ - 1, 72, 1))           # canto del doblez

    def draw_bed(self, s, x, y):
        """Cama + quien duerme en ella: ZEED hecho bolita desde la primera vez que entras (hasta que a las 9:00 se va
        a la puerta) y el heroe acostado mientras duerme. ACOSTARSE / LEVANTARSE es una ANIMACION (bed_anim, la
        maneja story.sleep): desde el costado de la cama el heroe sube con un saltito hasta la almohada y la frazada
        se desliza desde el pie hasta el pecho (al levantarse, al reves). Solo se traslada por pixeles enteros: nada
        de rotar ni escalar el sprite (pixel art nitido)."""
        s.blit(_cab_art("bed"), (x - 40, y - 116))
        t = self.t
        lie_top = y - 112                                           # cabeza en la almohada
        full_top = lie_top + 26                                     # frazada tapando del pecho para abajo
        anim = getattr(self, "bed_anim", None)
        someone = False
        if anim is not None:
            body = self._bed_body(anim["frame"])
            bw, bh = body.get_size()
            kk = anim["k"] if anim["mode"] == "in" else 1.0 - anim["k"]       # 0 = de pie al costado, 1 = acostado
            m = clamp(kk / 0.7, 0.0, 1.0)
            m = m * m * (3 - 2 * m)                                 # suave al arrancar y al llegar
            fx, fy = anim["from"]
            sx_, sy_ = x + fx - self.bed.x - bw // 2, y + fy - self.bed.y - bh + 2       # de pie (pies en el piso)
            lx_, ly_ = x - bw // 2, lie_top                                             # acostado
            hop = int(14 * math.sin(math.pi * m))                   # saltito para subir / bajar de la cama
            bx_ = int(round((sx_ + (lx_ - sx_) * m) / PX)) * PX
            by_ = int(round((sy_ + (ly_ - sy_) * m - hop) / PX)) * PX
            s.blit(body, (bx_, by_))
            kb = clamp((kk - 0.6) / 0.4, 0.0, 1.0)                  # la frazada sube cuando ya esta acostado
            if kb > 0:
                top_ = int(round((y - 14 - (y - 14 - full_top) * kb) / PX)) * PX
                self._blanket(s, x, y, top_)
            someone = kk > 0.6
        elif getattr(self, "sleeper", None) is not None:        # el heroe ACOSTADO A LO LARGO del colchon
            body = self._bed_body(self.sleeper)                     # cabeza en la almohada, pies hacia el pie de cama
            s.blit(body, (x - body.get_width() // 2, lie_top))
            self._blanket(s, x, y, full_top)
            someone = True
        if self.zeed_on_bed():
            z = img("sprites/mascotas/zeed.png", 26)
            zz = pygame.transform.rotate(z, -90)                    # acostado de costado, hecho bolita
            bob = 2 if int(t * 1.2) % 2 else 0                      # respira
            zy = y - 30 if someone else y - 54                      # con el heroe acostado, Zeed duerme a los pies
            s.blit(zz, (x + 4 - zz.get_width() // 2, zy - zz.get_height() // 2 + bob))
            for i in range(3):                                      # zzz
                k = (t * 0.6 + i / 3.0) % 1.0
                ptext(s, "z", x + 16 + int(k * 14), zy - 16 - int(k * 26), (220, 226, 255))

    def zeed_on_bed(self):
        """Hasta el primer despertar Zeed DUERME en la cama (todas las clases: el del Tirador tambien, ver update)."""
        return (not G.flags.get("feria")) and getattr(self, "zeed_cry", None) is None

    def update(self, dt, inp):
        super().update(dt, inp)
        if G.cls != "tirador":
            return
        for z in self.pets:                                         # el Zeed del Tirador: dormido en la cama
            if getattr(z, "pid", "") != "zeed":
                continue
            if self.zeed_on_bed():
                z.visible, z.scripted, z.bed_nap = False, True, True
                z.x, z.y = self.bed.x, self.bed.y - 30
            elif getattr(z, "bed_nap", False):
                z.bed_nap, z.visible = False, True
                if getattr(self, "zeed_cry", None) is not z:
                    z.scripted = False

    def draw_front(self, s, ox, oy):
        super().draw_front(s, ox, oy)
        z = getattr(self, "zeed_cry", None)
        if z is not None and getattr(z, "pid", "") == "zeed":           # el Zeed del Tirador (mascota) llorando
            self.zeed_bubble(s, z.x - ox, z.y - oy)

    def zeed_bubble(self, s, x, y):
        """Zeed en la puerta: da un saltito y aparece "¡MIAU!" cada vez que llora (cada 2.5 s, Game.zeed_cry)."""
        since = getattr(self, "zeed_since", 9.0)
        if since < 0.9:
            n = getattr(self, "zeed_n", 1)
            msg = ("¡Miau!", "¡Miaaau!", "¡Miau miau!", "¡¡MIAAAAAU!!")[min(3, max(0, n - 1))]
            # globito chico a la escala del gato (letra de pixel chica, borde oscuro fino y colita hacia Zeed)
            fs_ = 12
            tw_ = font(fs_, True).size(msg)[0]
            bw_, bh_ = tw_ + 10, 15
            bx_, by_ = int(x - bw_ // 2), int(y - 48 - bh_ - since * 10)
            pygame.draw.rect(s, (30, 18, 16), (bx_ - 1, by_ - 1, bw_ + 2, bh_ + 2), border_radius=4)
            pygame.draw.rect(s, (252, 244, 228), (bx_, by_, bw_, bh_), border_radius=3)
            pygame.draw.polygon(s, (252, 244, 228), [(x - 3, by_ + bh_ - 1), (x + 3, by_ + bh_ - 1), (x, by_ + bh_ + 4)])
            text(s, msg, x, by_ + 2, fs_, (120, 40, 30), center=True, bold=True)
            if since < 0.25:                                       # rayitas de enojo
                for k in (-1, 1):
                    pygame.draw.line(s, (255, 120, 100), (x + 18 * k, y - 40), (x + 26 * k, y - 46), 2)

    def draw_tv(self, s, x, y):
        tv = _cab_art("tv")
        s.blit(tv, (x - 34, y - 64))
        t = self.t
        sx, sy = x - 34 + 4 * PX, y - 64 + 2 * PX                     # pantalla (22x16 de arte)
        k = int(t * 2) % 3
        cols = ((60, 120, 200), (200, 80, 60), (70, 160, 90))
        pygame.draw.rect(s, cols[k], (sx, sy, 22 * PX, 12 * PX))
        pygame.draw.rect(s, (230, 230, 240), (sx, sy + 12 * PX, 22 * PX, 4 * PX))   # zocalo de noticias
        off = int(t * 12) % 22
        for i in range(0, 22, 4):
            pygame.draw.rect(s, (40, 40, 60), (sx + ((i + off) % 22) * PX, sy + 13 * PX, 2 * PX, PX * 2))
        pygame.draw.rect(s, (255, 230, 120), (sx + 3 * PX, sy + 3 * PX, 6 * PX, 6 * PX))   # cara del presentador
        pygame.draw.rect(s, (40, 40, 60), (sx + 4 * PX, sy + 5 * PX, PX, PX)); pygame.draw.rect(s, (40, 40, 60), (sx + 7 * PX, sy + 5 * PX, PX, PX))
        if int(t * 8) % 2:                                             # parpadeo de tubo
            pygame.draw.rect(s, (255, 255, 255), (sx, sy + (int(t * 40) % 16) * PX, 22 * PX, PX))

    def draw_ground(self, s, ox, oy):
        s.fill((14, 10, 8))
        x0, y0, x1, y1 = CAB_IN
        wood, kit, bath = _floor_tile("wood"), _floor_tile("kitchen"), _floor_tile("bath")

        def tile(t, rx0, ry0, rx1, ry1):
            for gy in range(ry0, ry1, 64):
                for gx in range(rx0, rx1, 64):
                    w_, h_ = min(64, rx1 - gx), min(64, ry1 - gy)
                    s.blit(t, (gx - ox, gy - oy), (0, 0, w_, h_))
        tile(wood, x0, y0, x1, y1)
        tile(kit, 250, 92, 506, 250)
        tile(bath, 520, 92, 704, 250)
        s.blit(_cab_art("rug"), (self.LIVING_X - 70 - ox, 344 - oy))
        s.blit(_cab_art("rug_bed"), (110 - ox, 236 - oy))
        s.blit(_cab_art("doormat"), (330 - ox, 414 - oy))
        # pared del fondo (troncos) con ventanas
        s.blit(_wall_face(720, 92, True), (-ox, -oy))
        # paredes laterales y de abajo (vigas oscuras con tapa clara)
        # muros con TEXTURA de pixel (tablas/troncos con juntas, vetas y tapa con luz; antes rectangulos lisos)
        for rx, ry, rw, rh in ((0, 92, 16, 368), (704, 92, 16, 368), (0, 444, 335, 16), (385, 444, 335, 16)):
            s.blit(_wall_strip(rw, rh, "outer"), (rx - ox, ry - oy))
        # paredes interiores (vista 3/4: tapa + frente)
        for rx, ry, rw, rh in ((236, 92, 14, 204), (236, 346, 14, 98), (506, 92, 14, 172)):
            s.blit(_wall_strip(rw, rh, "inner"), (rx - ox, ry - oy))
        for rx, ry, rw, rh in ((520, 250, 70, 14), (640, 250, 64, 14)):
            pygame.draw.rect(s, (140, 98, 60), (rx - ox, ry - 18 - oy, rw, 4))          # tapa
            s.blit(_wall_strip(rw, rh + 14, "front"), (rx - ox, ry - 14 - oy))          # frente de troncos
            pygame.draw.rect(s, (60, 38, 24), (rx - ox, ry + rh - 3 - oy, rw, 3))        # zocalo
        # DORMITORIO: umbral de madera en el paso + jambas de moldura en las dos puntas del tabique (la hoja es un Obj)
        s.blit(threshold_art(14, 50, True), (236 - ox, 296 - oy))
        for py_ in (280, 340):
            s.blit(door_post(14, 20), (234 - ox, py_ - oy))
        # BAÑO: umbral de madera en el paso + jambas de moldura a todo el alto del muro (la hoja es un Obj, ver build)
        s.blit(threshold_art(50, 14), (590 - ox, 250 - oy))
        for px_ in (582, 636):
            s.blit(door_post(8, 34), (px_ - ox, 230 - oy))
        # ENTRADA: umbral + jambas iguales a las del baño (mismo vano de 50 px)
        s.blit(threshold_art(50, 16), (335 - ox, 444 - oy))
        for px_ in (323, 385):                                    # jambas SIMETRICAS a ras del vano (x 335..385): la hoja queda centrada
            s.blit(door_post(8, 34), (px_ - ox, 426 - oy))


# =====================================================================  MAR (combate contra el Leviatan Abisal)
from .leviatan import (SeaMonster, InkShot, ThrownBarrel, barrel_sprite, WATER_Y, HEAD_X,
                       DECK_X, DECK_Y, DECK_L, DECK_H, DECK_TOP, SECTIONS, in_section, draw_broken)


class Sea(World):
    """Arena del jefe: cubierta grande (vista desde arriba) en medio del mar; el Leviatan emerge detras.
    Orden de dibujo: agua -> tentaculos de fondo -> cabeza -> cubierta -> zonas de peligro -> tentaculos de ataque
    -> (heroe, balas, efectos). Los proyectiles del heroe cruzan el agua (proj_free)."""
    name = "mar"
    W, H = 960, 540
    proj_free = True

    def surface_at(self, x, y):
        return "madera"                                          # cubierta del barco

    def build(self):
        self.boat = (DECK_X, DECK_Y, DECK_L * PX, DECK_H * PX)
        self.monster = None
        self.barrel = None
        self.barrel_t = 8.0
        self.thrown = []
        self.lights = []
        self.broken = []                 # secciones de cubierta arrancadas por Tentass (QTE fallado)
        # TORMENTA del viaje: el barco avanza (el agua corre hacia atras), lluvia, rayos y oleaje fuerte
        self.storm = 1.0                 # 0 = calma, 1 = tormenta plena
        self.sail = 70.0                 # velocidad con la que "corre" el agua (px/s): el barco avanza
        self.scroll = 0.0
        self.bolt_t = 3.0
        self.bolt = None                 # (puntos, vida) del rayo actual
        self.flash = 0.0
        self.thunder = []
        rnd = random.Random(77)
        self.rain = [[rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(520, 700), rnd.choice((6, 8, 10))] for _ in range(150)]
        # CINEMATICA tras Tentass (story.sea_victory): el barco a la deriva y la NUEVA ISLA entrando por la derecha
        self.cine = 0.0                  # 0..1 franjas negras de cine (arriba/abajo); con > 0 no se dibuja el HUD
        self.isle_k = 0.0                # 0..1 cuanto entro la isla en cuadro
        self.card = None                 # (titulo, subtitulo, t de inicio): cartel de presentacion de la isla

    def extra_block(self, x, y, r):
        """Caminable = interior real de la cubierta (misma forma que el dibujo, sin la regala) y el mastil.
        Las secciones que Tentass arranco son AGUA: no se pisan."""
        for sid in self.broken:
            if in_section(sid, x, y, r):
                return True
        ax, ay = (x - DECK_X) / PX, (y - DECK_Y) / PX
        m = 6 + r / PX
        if not (m <= ay <= DECK_H - m):
            return True
        l, rr = deck_span(int(ay), DECK_L, DECK_H)
        if not (l + m <= ax <= rr - m):
            return True
        return dist(ax, ay, DECK_L * 0.51, DECK_H / 2.0) < 6 + r / PX

    # ---- cubierta rota
    def break_section(self, sid):
        """Tentass arranca una seccion: astillas, tablas volando, salpicadura y temblor. Si el heroe estaba encima,
        se lleva un golpe fuerte y queda tirado en lo que queda de cubierta."""
        if sid in self.broken:
            return
        self.broken.append(sid)
        sx, sy, sw, sh = SECTIONS[sid][1]
        cx, cy = sx + sw / 2, sy + sh / 2
        for _ in range(int(40 * S.quality_k()) + 10):
            self.fx.append(Debris(cx + random.uniform(-sw / 3, sw / 3), cy + random.uniform(-sh / 3, sh / 3), 420,
                                  random.choice(((150, 104, 60), (120, 82, 46), (90, 60, 34), (214, 180, 130)))))
        for _ in range(16):
            self.fx.append(Spark(cx + random.uniform(-sw / 2, sw / 2), cy, (220, 240, 255), 200, 0.7, 4))
        self.fx.append(Ring(cx, cy, max(sw, sh) * 0.7, (220, 240, 255), 0.5, 6))
        self.fx.append(Banner(480, DECK_TOP + 50, "¡Arrancó %s!" % SECTIONS[sid][0], (255, 140, 120)))
        self.game.shake(16, 0.6)
        self.game.hitstop(0.12)
        sfx("quake"); sfx("kill_big")
        p = self.player
        if self.extra_block(p.x, p.y, p.r):
            p.hurt(self, 30 if self.monster is None else self.monster.dmg(30), 0, 0)
            best = None
            for rr in range(0, 400, 12):                         # lo mas cerca hacia el centro de la cubierta
                for i in range(16):
                    a = i * TAU / 16
                    x, y = p.x + math.cos(a) * rr, p.y + math.sin(a) * rr
                    if not self.blocked(x, y, p.r):
                        best = (x, y)
                        break
                if best:
                    break
            p.x, p.y = best or (480, 410)
            self.fx.append(Ring(p.x, p.y, 40, (220, 240, 255), 0.3, 3))
        if self.barrel is not None and self.extra_block(self.barrel.x, self.barrel.y, 6):
            if self.barrel in self.objs:
                self.objs.remove(self.barrel)
            self.barrel = None

    # ---- barriles explosivos
    def spawn_barrel(self):
        opts = [q for q in ((DECK_X + 110, DECK_Y + 190), (DECK_X + 470, DECK_Y + 190), (DECK_X + 120, DECK_Y + 60),
                            (DECK_X + 300, DECK_Y + 150), (DECK_X + 200, DECK_Y + 130)) if not self.blocked(q[0], q[1], 14)]
        x, y = random.choice(opts or [(480, 410)])
        o = Obj(x, y, None, 0, "E: Levantar barril explosivo", lambda g: self.pick_barrel(), 46,
                draw_fn=lambda s, x_, y_: (shadow(s, x_ - 12, y_ - 4, 24, 7), s.blit(barrel_sprite(), (x_ - 12, y_ - 26))))
        o.glow, o.glow_col = 1, (255, 140, 60)
        self.barrel = o
        self.add(o)
        self.fx.append(Ring(x, y - 10, 40, (255, 170, 80), 0.4, 3))

    def pick_barrel(self):
        if self.barrel in self.objs:
            self.objs.remove(self.barrel)
        self.barrel = None
        self.player.carry = True
        self.carry_grace = 0.25                  # la misma E que lo levanta no lo lanza
        sfx("ui")
        return None

    def update(self, dt, inp):
        super().update(dt, inp)
        m = self.monster
        p = self.player
        self.carry_grace = max(0.0, getattr(self, "carry_grace", 0.0) - dt)
        if getattr(p, "carry", False) and not p.locked and self.carry_grace <= 0 and (inp.a_hit("interact") or inp.a_hit("attack") or inp.clicks):
            p.carry = False
            self.thrown.append(ThrownBarrel(p.x, p.y - 40))
            sfx("swing")
        for tb in self.thrown:
            tb.update(dt, self, m)
        self.thrown = [t for t in self.thrown if t.alive]
        if m and not m.dying and not m.intro and self.barrel is None and not getattr(p, "carry", False) and not self.thrown:
            self.barrel_t -= dt
            if self.barrel_t <= 0:
                self.barrel_t = 11.0
                self.spawn_barrel()
        self.lights = (m.lights() if m else []) + [(pr.x, pr.y - 12, 34, (255, 110, 190)) for pr in self.projs
                                                   if isinstance(pr, InkShot) and pr.pearl]
        self.storm_tick(dt)

    # ---- tormenta
    def storm_tick(self, dt):
        self.scroll += self.sail * dt
        self.flash = max(0.0, self.flash - dt)
        if self.bolt:
            self.bolt[1] -= dt
            if self.bolt[1] <= 0:
                self.bolt = None
        for th in self.thunder:
            th[0] -= dt
            if th[0] <= 0:
                sfx("quake")
                self.game.shake(3 + 4 * th[1], 0.4)
        self.thunder = [th for th in self.thunder if th[0] > 0]
        if self.storm > 0.3:
            self.bolt_t -= dt
            if self.bolt_t <= 0:
                self.bolt_t = random.uniform(3.5, 8.0) / self.storm
                self.lightning()

    def lightning(self, big=False):
        """Rayo: se ramifica desde el cielo hasta el mar, destello blanco y el trueno llega un instante despues."""
        x = random.choice((random.uniform(30, 300), random.uniform(660, 930)))
        pts, y = [(x, -10)], -10
        while y < WATER_Y + 10:
            y += random.uniform(14, 30)
            x += random.uniform(-22, 22)
            pts.append((x, y))
        self.bolt = [pts, 0.22]
        self.flash = 0.35 if big else 0.22
        self.thunder.append([0.25 + random.uniform(0, 0.3), 1.0 if big else 0.6])

    def draw_ground(self, s, ox, oy):
        t = self.t
        draw_water(s, int(self.scroll) // 2 * 2, 0, t)           # el agua corre hacia atras: el barco AVANZA
        if self.storm > 0.05:
            self.draw_swell(s, t)
        if self.isle_k > 0:                                     # la nueva isla entra por la derecha (pasos de PX)
            ia = new_isle_art()                                 # ...y FRENA antes del casco: entre la proa y la costa
            fx = isle_stop_x()                                  # siempre queda una franja de agua abierta (sin pisarse)
            ix = int(W - (W - fx) * smooth01(self.isle_k)) // PX * PX
            s.blit(ia, (ix, 0))
        if self.bolt:                                           # rayo lejano (detras de todo)
            pts = self.bolt[0]
            pygame.draw.lines(s, (150, 190, 255), False, pts, 6)
            pygame.draw.lines(s, (255, 255, 255), False, pts, 2)
        m = self.monster
        bite = m is not None and any(type(h).__name__ == "Bite" for h in m.hazards)
        if m:
            m.bg_tentacles(s, t)
            if not bite:
                m.draw_head(s, t, self)
        bx, by, bw, bh = self.boat
        bob = PX if math.sin(t * 1.4) > 0.5 else 0
        if self.storm > 0.3:                                    # oleaje fuerte: el barco cabecea mas
            bob = (PX * 2 if math.sin(t * 2.1) > 0.3 else (-PX if math.sin(t * 2.1) < -0.6 else 0))
        s.blit(ship_deck_sprite(DECK_L, DECK_H), (bx, by + bob))
        for i in range(0, 120, 8):                              # estela detras de la popa (avanza hacia la derecha)
            k_ = (int(self.scroll / 6) + i // 8) % 4
            pygame.draw.rect(s, (220, 240, 250), (bx - 14 - i, by + 60 + k_ * 26 + (i // 8 % 2) * 6, 8, 2))
        for sid in self.broken:                                 # huecos que dejo Tentass
            draw_broken(s, sid, t)
        k = int(t * 4) % 2                                     # espuma contra el casco: sigue la FORMA del casco
        l0, r0 = deck_span(DECK_H - 1, DECK_L, DECK_H)          # (antes una tira recta del ancho de la caja: en la
        for i in range(l0 * PX, r0 * PX - 4, 12):               #  proa ahusada quedaba espuma suelta fuera del barco)
            if (i // 12 + k) % 3:
                pygame.draw.rect(s, (200, 232, 244), (bx + i, by + bh + 4 + (i // 12 + k) % 2 * 2, 6, 2))
        for ay in range(6, DECK_H - 4, 6):                      # espuma de proa pegada al borde derecho del casco
            if (ay // 6 + k) % 3:
                _l, rr = deck_span(ay, DECK_L, DECK_H)
                pygame.draw.rect(s, (200, 232, 244), (bx + rr * PX + PX * 3 + (ay // 6 + k) % 2 * PX,
                                                      by + bob + ay * PX, 2 * PX, PX))
        if m:
            for hz in m.hazards:
                hz.draw_under(s, t)
            if bite:
                m.draw_head(s, t, self)
            # y-sort de los peligros respecto del heroe: lo que esta "en el piso" o detras va aca (debajo de el);
            # lo que le cae encima o pasa por delante (on_top) se dibuja en draw_front, despues del heroe.
            p = self.player
            for hz in m.hazards:
                if not (hasattr(hz, "on_top") and hz.on_top(p)):
                    hz.draw_over(s, t)
            if m.qte is not None:
                m.qte.draw_world(s, t, p)

    def draw_front(self, s, ox, oy):
        p = self.player
        m = self.monster
        if m:
            for hz in m.hazards:
                if hasattr(hz, "on_top") and hz.on_top(p):
                    hz.draw_over(s, self.t)
            if m.qte is not None:
                m.qte.draw_coil(s, self.t, p)                    # el tentaculo envuelve al heroe (por delante)
        if getattr(p, "carry", False):                          # barril sobre la cabeza
            b = barrel_sprite()
            s.blit(b, (int(p.x) - 12, int(p.y) - 92))
        for tb in self.thrown:
            tb.draw_over(s, self.t)

    def draw_ui_fx(self, s):
        self.draw_rain(s)                                       # la lluvia y el rayo van ENCIMA de la oscuridad
        super().draw_ui_fx(s)

    def draw_swell(self, s, t):
        """Oleaje de tormenta: crestas largas de espuma que corren en diagonal (pixel)."""
        k = self.storm
        for i in range(9):
            y = int((i * 64 + t * 22) % (H + 60)) - 30
            x0 = int((-self.scroll * 1.3 + i * 173) % (W + 300)) - 200
            ln = 120 + (i % 3) * 40
            for j in range(0, ln, 4):
                yy = y + int(math.sin((x0 + j) * 0.03 + t * 2) * 4)
                if j % 12 < 8:
                    pygame.draw.rect(s, (200, 228, 244) if j % 24 < 12 else (150, 196, 226), ((x0 + j) // 2 * 2, yy // 2 * 2, 4, 2))
            if k < 0.5:
                break

    def draw_rain(self, s):
        """Lluvia en diagonal (trazos de pixel) y el destello del rayo encima de todo."""
        if self.storm > 0.05:
            dt = getattr(self.game, "dt_real", 1 / 60.0) or 1 / 60.0
            n = int(len(self.rain) * self.storm * (0.5 + 0.5 * S.quality_k()))
            for d in self.rain[:n]:
                d[1] += d[2] * dt
                d[0] -= d[2] * 0.35 * dt
                if d[1] > H:
                    d[1] -= H + 20
                    d[0] = random.uniform(0, W + 120)
                x, y = int(d[0]) // 2 * 2, int(d[1]) // 2 * 2
                pygame.draw.line(s, (120, 150, 200), (x + 1, y), (x + 1 - d[3] * 0.35, y + d[3]), 1)
                pygame.draw.line(s, (200, 220, 250), (x, y), (x - d[3] * 0.35, y + d[3]), 1)
        if self.flash > 0:
            if not hasattr(self, "_flash_s"):
                self._flash_s = pygame.Surface((W, H), pygame.SRCALPHA)
                self._flash_s.fill((235, 240, 255, 255))
            self._flash_s.set_alpha(int(120 * min(1.0, self.flash / 0.22)))
            s.blit(self._flash_s, (0, 0))

    def draw_cine(self, s):
        """Franjas de cine (color de contorno #121015, en pasos de PX) y el cartel de la isla en letra de pixel.
        Lo llama Game.frame DESPUES del HUD (y con cine > 0 el HUD no se dibuja)."""
        bh = int(56 * smooth01(self.cine)) // PX * PX
        if bh > 0:
            s.fill(OUTLINE_DARK, (0, 0, W, bh))
            s.fill(OUTLINE_DARK, (0, H - bh, W, bh))
        if self.card is not None:
            title, sub, t0 = self.card
            age = self.t - t0
            a = int(clamp(age / 0.6, 0, 1) * 4) / 4.0                  # aparece en 4 pasos (sin degradado continuo)
            if a > 0:
                ts = pfont_surf(title, (255, 214, 120), PX * 3, OUTLINE_DARK, True, False, True)
                ss = pfont_surf(sub, (222, 236, 244), PX, OUTLINE_DARK, True, True)
                cy = bh + 28                                    # arriba, sobre el mar abierto (abajo va el dialogo)
                ln = int(min(1.0, age / 0.9) * (ts.get_width() // 2 + 20)) // PX * PX   # filete dorado que se abre
                ts.set_alpha(int(255 * a)); ss.set_alpha(int(255 * a))
                s.blit(ts, (W // 2 - ts.get_width() // 2, cy))
                s.blit(ss, (W // 2 - ss.get_width() // 2, cy + ts.get_height() + 12))
                ts.set_alpha(255); ss.set_alpha(255)
                if ln > 0:
                    yy = cy + ts.get_height() + 4
                    s.fill(OUTLINE_DARK, (W // 2 - ln - PX, yy - PX, 2 * ln + 2 * PX, 3 * PX))
                    s.fill((224, 166, 38), (W // 2 - ln, yy, 2 * ln, PX))

    def camera(self):
        self.cam = (0, 0)
        return self.cam


def smooth01(k):
    k = clamp(k, 0.0, 1.0)
    return k * k * (3 - 2 * k)


_isle = {}
ISLE_GAP = 44                    # agua abierta (px de pantalla) que queda SIEMPRE entre la proa y la isla


def _isle_coast(y):
    """Columna (pixeles de arte de la isla) donde empieza la arena en la fila y."""
    return 22 + 0.38 * y + 6 * math.sin(y * 0.07) + 3 * math.sin(y * 0.19 + 1.3)


def isle_stop_x():
    """X de pantalla donde se DETIENE la isla: fila por fila, el primer pixel opaco de la isla (el agua baja, 5 pixeles
    de arte antes de la arena) queda ISLE_GAP a la derecha del casco (borde de la cubierta + su sombra + la espuma).
    Asi la isla nunca se mete debajo del barco y el casco no queda 'pegado' a la costa."""
    if "stop" not in _isle:
        need = W - new_isle_art().get_width()
        for y in range(DECK_Y - 4 * PX, DECK_Y + (DECK_H + 8) * PX, PX):
            ay = int(clamp((y - DECK_Y) / PX, 0, DECK_H - 1))
            _l, rr = deck_span(ay, DECK_L, DECK_H)
            hull = DECK_X + (rr + 6) * PX                       # casco + sombra + espuma de proa
            first = int(_isle_coast(y // PX) - 5) * PX            # primer pixel opaco de esa fila de la isla
            need = max(need, hull + ISLE_GAP - first)
        _isle["stop"] = int(need) // PX * PX + PX * (1 if int(need) % PX else 0)
    return _isle["stop"]


def new_isle_art():
    """LA NUEVA ISLA vista desde arriba (misma camara cenital del mar), pixel art NATIVO de 220x270 ampliado x PX:
    rompiente de espuma, agua baja turquesa, arena mojada, playa, borde de pasto y selva; palmeras y rocas con
    contorno #121015 y sombreado por bloques (luz arriba-izquierda, sombra proyectada abajo-derecha)."""
    if "art" in _isle:
        return _isle["art"]
    AW, AH = 220, 270
    a = pygame.Surface((AW, AH), pygame.SRCALPHA)
    rnd = random.Random(91)

    coast = _isle_coast

    def edge(y):                                                # donde empieza el pasto
        return coast(y) + 20 + 4 * math.sin(y * 0.11 + 0.6)

    blot = {}                                                   # manchas de pasto oscuro en bloques de 4x4
    for by in range(0, AH, 4):
        for bx in range(0, AW, 4):
            blot[(bx, by)] = rnd.random()
    for y in range(AH):
        c0, e0 = coast(y), edge(y)
        for x in range(AW):
            d = x - c0
            if d < -5:
                continue
            h = (x * 73 + y * 151) % 17
            if d < -1:
                col = (104, 200, 206) if (x + y // 2) % 6 else (132, 216, 218)          # agua baja
            elif d < 0:
                col = (236, 248, 250) if (y // 3) % 3 else (150, 220, 224)             # espuma de la rompiente
            elif d < 3:
                col = (186, 150, 98)                                                    # arena mojada
            elif x < e0:
                col = (214, 186, 124) if h == 0 else (236, 210, 150) if h == 5 else (228, 200, 140)
            elif x < e0 + 1:
                col = (60, 116, 50)                                                     # borde del pasto
            else:
                b = blot[(x // 4 * 4, y // 4 * 4)]
                col = (70, 132, 58) if b < 0.3 else (118, 182, 84) if b > 0.85 else (92, 158, 70)
                if x > e0 + 60:                                                         # selva cerrada adentro
                    col = (52, 104, 46) if b < 0.5 else (64, 122, 52)
            a.set_at((x, y), col)
    # sombras proyectadas (abajo-derecha) y luego palmeras / rocas en su propia capa con contorno
    props = pygame.Surface((AW, AH), pygame.SRCALPHA)
    spots = []
    for i in range(9):
        y = 18 + i * 28 + rnd.randint(-6, 6)
        if 0 < y < AH - 12:
            spots.append(("palm", int(edge(y) + rnd.randint(-6, 10)), y))
    for i in range(7):
        y = 26 + i * 36 + rnd.randint(-8, 8)
        if 0 < y < AH - 6:
            spots.append(("rock", int(coast(y) + rnd.randint(4, 12)), y))
    for kind, x, y in spots:
        if kind == "palm":
            for j in range(-5, 7):                               # sombra de la copa, corrida abajo-derecha
                for i_ in range(-5, 7):
                    if i_ * i_ + j * j < 30 and 0 <= x + 3 + i_ < AW and 0 <= y + 3 + j < AH:
                        r_, g_, b_, _ = a.get_at((x + 3 + i_, y + 3 + j))
                        a.set_at((x + 3 + i_, y + 3 + j), (int(r_ * 0.7), int(g_ * 0.7), int(b_ * 0.72)))
            for ang in range(0, 360, 60):                       # 6 hojas en estrella
                rad = math.radians(ang + 15)
                for st in range(1, 7):
                    px_, py_ = int(round(x + math.cos(rad) * st)), int(round(y + math.sin(rad) * st))
                    lit = math.cos(rad) + math.sin(rad) < -0.3
                    col = (112, 190, 80) if lit else (34, 96, 40) if math.cos(rad) + math.sin(rad) > 0.6 else (58, 140, 56)
                    for ox_, oy_ in ((0, 0), (0, 1) if abs(math.cos(rad)) > 0.7 else (1, 0)):
                        if 0 <= px_ + ox_ < AW and 0 <= py_ + oy_ < AH:
                            props.set_at((px_ + ox_, py_ + oy_), col)
            for ox_, oy_, col in ((0, 0, (150, 100, 48)), (1, 0, (120, 80, 40)), (0, 1, (120, 80, 40)), (1, 1, (90, 58, 30))):
                props.set_at((x + ox_, y + oy_), col)            # cocos
        else:
            for j in range(-2, 3):
                for i_ in range(-3, 4):
                    if i_ * i_ / 9.0 + j * j / 4.0 <= 1.0:
                        v = -(i_ + j)
                        props.set_at((x + i_, y + j), (176, 170, 160) if v > 1 else (132, 126, 122) if v > -2 else (96, 90, 92))
            if 0 <= x + 4 < AW and y + 3 < AH:
                for i_ in range(-2, 4):
                    if 0 <= x + i_ < AW:
                        r_, g_, b_, _ = a.get_at((x + i_, y + 3))
                        a.set_at((x + i_, y + 3), (int(r_ * 0.72), int(g_ * 0.72), int(b_ * 0.74)))
    outline_art(props, OUTLINE_DARK)
    a.blit(props, (0, 0))
    _isle["art"] = px_up(a)
    return _isle["art"]


# =====================================================================  CONTINENTE (procedural por chunks)
# =====================================================================  SAN DIEGO (playa del Nuevo Continente)
_sd = {}
BAYER4 = ((0.0, 0.5), (0.75, 0.25))

ELGOMEZ = (                       # 16x26 de arte: pelo largo con vincha, barba, tunica azafran, porro en la mano
    "....HHHHHH......",
    "...HHHHHHHH.....",
    "..HHRRYYGGHH....",
    "..HHSSSSSSHH....",
    "..HHSESSESHH....",
    "..HHSSSNSSHH....",
    "..HHBBSSBBHH....",
    "..HHBBBBBBHH....",
    "..HH.BBBB.HH....",
    "...H.OOOO.H.....",
    "....OOOOOOO.....",
    "...OOOoOOOOO....",
    "...OOOoOOOOOJW..",
    "..SOOOoOOOOSJ...",
    "..SOOOoOOOO.....",
    "...OOOoOOOO.....",
    "...OOOoOOOO.....",
    "...OOOOOOOO.....",
    "...oOOOOOOo.....",
    "....OOOOOO......",
)
ELG_PAL = {"H": (110, 74, 40), "R": (200, 40, 40), "Y": (240, 200, 40), "G": (60, 160, 70), "S": (214, 168, 130),
           "E": (40, 26, 22), "N": (186, 130, 100), "B": (130, 92, 56), "O": (230, 140, 40), "o": (190, 100, 30),
           "J": (240, 236, 220), "W": (255, 120, 60)}


def elgomez_sprite(frame=0, pose="walk", flip=False):
    """Elgomez: vagabundo budista/hippie. pose walk (4 cuadros), sit (sentado fumando), lie (tirado en la carpa)."""
    key = ("elg", frame % 4, pose, flip)
    sp = _sd.get(key)
    if sp is not None:
        return sp
    a = pygame.Surface((16, 27), pygame.SRCALPHA)
    bob = 1 if pose == "walk" and frame % 2 == 1 else 0
    for y, r in enumerate(ELGOMEZ):
        for x, ch in enumerate(r):
            if ch != ".":
                a.set_at((x, y + 1 - bob), ELG_PAL[ch])
    if pose == "sit":                                         # piernas cruzadas (flor de loto)
        pygame.draw.rect(a, ELG_PAL["O"], (2, 20, 12, 3))
        pygame.draw.rect(a, ELG_PAL["S"], (2, 23, 3, 1)); pygame.draw.rect(a, ELG_PAL["S"], (11, 23, 3, 1))
    else:                                                     # piernas y sandalias segun el paso
        lift = {1: (1, 0), 3: (0, 1)}.get(frame % 4, (0, 0)) if pose == "walk" else (0, 0)
        for lx, up in ((5, lift[0]), (9, lift[1])):
            y0 = 21 - bob
            pygame.draw.rect(a, ELG_PAL["S"], (lx, y0, 2, 3 - up))
            pygame.draw.rect(a, (120, 80, 40), (lx - 1, y0 + 3 - up, 3, 1))
    outline_art(a)
    if pose == "lie":                                         # tirado: el mismo dibujo acostado
        a = pygame.transform.rotate(a, 90)
    sp = px_up(a)
    if flip:
        sp = pygame.transform.flip(sp, True, False)
    _sd[key] = sp
    return sp


def palm_art():
    """Palmera de playa: tronco curvo con anillos, 6 hojas que cuelgan y cocos."""
    if "palm" in _sd:
        return _sd["palm"]
    a = pygame.Surface((70, 92), pygame.SRCALPHA)
    for i in range(70):                                       # tronco curvo
        y = 90 - i
        x = 30 + int(8 * math.sin(i / 70.0 * 2.2))
        c = (150, 112, 70) if (i // 4) % 2 else (124, 90, 54)
        pygame.draw.rect(a, c, (x, y, 5, 1))
        a.set_at((x, y), (176, 136, 90))
    tx, ty = 30 + int(8 * math.sin(2.2)), 20
    for ang, ln in ((-2.9, 30), (-2.3, 28), (-0.3, 30), (-0.85, 28), (-1.6, 18), (0.4, 24), (3.5, 24)):
        for j in range(ln):                                   # hojas que cuelgan
            x = tx + math.cos(ang) * j
            y = ty + math.sin(ang) * j + (j * j) * 0.018
            for k in (-1, 0, 1):
                if 0 <= x < 70 and 0 <= y + k < 92:
                    a.set_at((int(x), int(y + k)), (70, 150, 60) if k else (110, 190, 80))
            if j % 3 == 0 and 0 <= x < 70 and 0 <= y + 2 < 92:
                a.set_at((int(x), int(y) + 2), (50, 110, 44))
    for dx, dy in ((-2, 2), (2, 3), (0, 5)):                  # cocos
        pygame.draw.rect(a, (110, 74, 40), (tx + dx, ty + dy, 3, 3))
    outline_art(a)
    _sd["palm"] = px_up(a)
    return _sd["palm"]


def tent_art():
    """Carpa remendada de Elgomez: lona con parches, palo, cuerdas, bandera de la paz y una alfombrita."""
    if "tent" in _sd:
        return _sd["tent"]
    a = pygame.Surface((60, 40), pygame.SRCALPHA)
    for y in range(6, 36):
        k = (y - 6) / 30.0
        half = int(4 + 24 * k)
        for x in range(30 - half, 30 + half):
            c = (150, 120, 80) if x < 30 else (124, 98, 64)
            if (x + y) % 9 == 0:
                c = shade(c, -18)
            a.set_at((x, y), c)
    for y in range(22, 36):                                   # entrada oscura
        half = int((y - 22) * 0.6) + 1
        for x in range(30 - half, 30 + half):
            a.set_at((x, y), (40, 30, 24))
    for px_, py_, c in ((16, 24, (180, 60, 60)), (42, 18, (70, 120, 170)), (22, 14, (200, 170, 60))):   # parches
        pygame.draw.rect(a, c, (px_, py_, 5, 4))
    pygame.draw.line(a, (110, 74, 40), (30, 0), (30, 8))       # palo y bandera de la paz
    pygame.draw.rect(a, (240, 240, 230), (31, 0, 7, 5))
    a.set_at((34, 2), (60, 60, 60)); a.set_at((33, 3), (60, 60, 60)); a.set_at((35, 3), (60, 60, 60))
    pygame.draw.rect(a, (160, 60, 120), (22, 36, 18, 3))       # alfombrita
    outline_art(a)
    _sd["tent"] = px_up(a)
    return _sd["tent"]


def sand_block():
    """Bloque de arena 256x256 (arte 128 x2): granos, conchitas y ondas del viento. Cacheado."""
    if "sand" in _sd:
        return _sd["sand"]
    rnd = random.Random(42)
    half = pygame.Surface((128, 128))
    half.fill((222, 196, 140))
    for _ in range(900):
        x, y = rnd.randrange(128), rnd.randrange(128)
        half.set_at((x, y), rnd.choice(((210, 182, 128), (232, 208, 156), (200, 172, 120))))
    for i in range(14):                                       # ondas del viento
        y0 = rnd.randrange(128)
        for x in range(rnd.randrange(128), rnd.randrange(128) + 24):
            half.set_at((x % 128, (y0 + int(2 * math.sin(x * 0.3))) % 128), (204, 176, 122))
    for _ in range(5):                                        # conchitas
        x, y = rnd.randrange(2, 125), rnd.randrange(2, 125)
        half.set_at((x, y), (250, 236, 226)); half.set_at((x + 1, y), (236, 190, 180)); half.set_at((x, y + 1), (236, 190, 180))
    _sd["sand"] = pygame.transform.scale(half, (256, 256))
    return _sd["sand"]


def wreck_sprite(tilt=0):
    """El barco del Viejo Pescador ENCALLADO: el casco visto desde arriba, girado con la proa hacia la arena."""
    key = ("wreck", tilt)
    if key in _sd:
        return _sd[key]
    base = ship_deck_sprite(150, 56)
    sp = pygame.transform.rotate(base, 90 + tilt)
    _sd[key] = sp
    return sp


class Elgomez(Npc):
    """ELGOMEZ (el de las noticias): vive tirado en una carpa bajo una palmera en San Diego. Despues de la charla es
    tu GUIA hacia los gnomos que se llevaron a la princesa: te sigue, NO pelea (los enemigos lo ignoran) y se CANSA:
    cuando se le acaba el aguante se sienta a fumar y la flecha guia se apaga hasta que descansa."""
    TRAIL = (2600, -3600)                 # hacia donde se fueron los gnomos con la princesa (noreste)
    LINES_TIRED = ("Bro... pará un toque, me cansé.", "Uff... cinco minutitos y seguimos.", "Mis piernas dicen que no, bro.")
    LINES_GO = ("Listo, ya fue. Sigamos.", "Ok, ok... por allá, bro.", "Vamos, que la princesa no se rescata sola... creo.")

    def __init__(self, x, y):
        super().__init__(x, y, "sprites/npc/gnomo.png", 46, "E: Hablar con Elgomez", None, 0, name="Elgomez")
        self.mode = "tent"                 # tent | follow | rest
        self.stamina = 1.0
        self.rest_t = 0.0
        self.say_t = 0.0
        self.say_txt = ""
        self.smoke_t = 0.0
        self.walk = 0.0
        self.flip = False
        self.prio = 1

    def text(self):
        return "E: Hablar con Elgomez" if self.mode == "tent" else ""

    def visible(self):
        return True

    def talk(self, msg):
        self.say_txt, self.say_t = msg, 3.0

    def update(self, dt, w):
        self.say_t = max(0.0, self.say_t - dt)
        self.smoke_t -= dt
        if self.smoke_t <= 0:                                  # humito del porro
            self.smoke_t = 0.5
            sx = self.x + (-10 if self.mode == "tent" else (8 if not self.flip else -8))
            sy = self.y - (14 if self.mode == "tent" else 34)
            w.fx.append(Puff(sx, sy, (200, 200, 190)))
        if self.mode == "tent":
            return
        p = w.player
        g = w.game
        if self.mode == "script":                              # cinematica: camina adonde le digan (auto_to)
            at = getattr(self, "auto_to", None)
            self.moving = False
            if at is not None:
                d_ = dist(self.x, self.y, at[0], at[1])
                if d_ > 3:
                    nx, ny = norm(at[0] - self.x, at[1] - self.y)
                    sp = at[2] if len(at) > 2 else 110
                    self.x += nx * min(d_, sp * dt)
                    self.y += ny * min(d_, sp * dt)
                    self.flip = nx < 0
                    self.moving = True
                    self.walk += dt * 8
                else:
                    self.auto_to = None
            return
        d = dist(self.x, self.y, p.x, p.y)
        if self.mode == "rest":
            self.moving = False
            self.rest_t -= dt
            self.stamina = min(1.0, self.stamina + dt / 8.0)
            g.arrow_to = None                                  # descansando: no guia
            if self.rest_t <= 0:
                self.mode = "follow"
                self.talk(random.choice(self.LINES_GO))
            return
        qt = getattr(w, "quest_target", None)                  # guiando: la flecha apunta al objetivo de la mision
        g.arrow_to = qt() if qt else self.TRAIL
        if d > 900:                                            # te alejaste mucho: aparece atras tuyo (fuera de vista)
            a = random.uniform(0, TAU)
            self.x, self.y = w.free_spot(p.x + math.cos(a) * 520, p.y + math.sin(a) * 520, 12)
            return
        self.moving = d > 70
        if self.moving:
            spd = 118.0
            nx, ny = norm(p.x - self.x, p.y - self.y)
            w.move(self, nx * spd * dt, ny * spd * dt)
            self.flip = nx < 0
            self.walk += dt * 8
            self.stamina -= dt / 35.0                          # se cansa caminando (~35 s de caminata)
            if self.stamina <= 0:
                self.stamina = 0.0
                self.mode = "rest"
                self.rest_t = 8.0
                self.talk(random.choice(self.LINES_TIRED))

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        if self.mode == "tent":
            sp = elgomez_sprite(0, "lie")
            s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 6))
        else:
            pose = "sit" if self.mode == "rest" else "walk"
            fr = int(self.walk) % 4 if self.moving else 0
            sp = elgomez_sprite(fr, pose, self.flip)
            shadow(s, x - 11, y - 4, 22, 7)
            s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 4))
        if self.say_t > 0 and self.say_txt:                    # comentario flotante (no frena el juego)
            ptext(s, self.say_txt, x, y - 72, (255, 240, 200), center=True)
        if self.mode == "rest":
            ptext(s, "z", x + 14, y - 58 - int((self.rest_t * 6) % 6), (220, 220, 240), center=True)



class Continent(World):
    """NUEVO CONTINENTE: mundo infinito por CUADRILLAS (chunks, estilo Minecraft) con NIEBLA de distancia.

    - Cuadrillas de CH = 256 px. Se generan solo dentro del RADIO elegido en Opciones > Gráficos > Distancia de
      visión (2, 3, 4 o 6 cuadrillas), de la mas cercana a la mas lejana, con PRESUPUESTO de tiempo por frame
      (GEN_BUDGET): nunca un tiron al cruzar de cuadrilla. Las 3x3 alrededor del heroe se generan siempre ya.
    - Las cuadrillas que quedan FUERA del radio se DESCARGAN (sus arboles, tesoros y su cache de navegacion):
      la memoria y el costo no crecen por mas que camines horas. Al volver se regeneran IGUALES (semilla por
      cuadrilla) y los tesoros ya abiertos no reaparecen.
    - NIEBLA atmosferica densa en el borde del radio (anillo con tramado de pixel) y sobre cualquier cuadrilla
      todavia no generada: el borde del mundo nunca se ve.
    - La navegacion de los mobs ("GPS") no recalcula por cada paso del heroe (NAV_MIN_DT) y solo invalida las
      celdas de la cuadrilla que cambio (antes cada arbol nuevo borraba TODA la cache: era la caida de FPS).
    - SAN DIEGO: la costa sur. Arena entre SAND_Y y SHORE_Y, mar abajo (no se pisa). Ahi encalla el barco y vive
      Elgomez en su carpa bajo una palmera.
    """
    name = "continente"
    infinite = True
    ground_tint = (160, 215, 255, 255)
    tree_pal = "magico"
    CH = 256
    GEN_BUDGET = 0.003            # segundos por frame para generar cuadrillas nuevas
    NAV_MIN_DT = 0.3              # el "GPS" de los mobs se recalcula como mucho cada 0.3 s
    NAV_R = 27                    # radio del GPS en celdas (27 x 24 px = 648 px: cubre donde aparecen los mobs)
    SAND_Y, SHORE_Y = -60, 260    # San Diego: arena entre estas dos alturas, mar desde SHORE_Y hacia abajo
    FOREST_Y = -170               # los arboles empiezan arriba de esta altura
    TENT = (230, 40)              # carpa + palmera de Elgomez
    WRECK = (-120, 150)           # donde queda encallado el barco
    FOG = (150, 170, 196)

    def surface_at(self, x, y):
        if self.SAND_Y <= y <= self.SHORE_Y:
            return "arena"
        return "pasto"

    def spawn_pets(self, near=None):
        """Al continente SOLO llegan las mascotas que SUBIERON AL BARCO con el heroe (story.set_sail las anota en
        G.flags["boat_pets"]). Un gato que se quedo en la aldea NUNCA aparece aca esperando."""
        super().spawn_pets(near)
        self.pets = [pt for pt in self.pets if traveled_by_boat(pt.pid)]

    def build(self):
        self.chunks = {}          # (cx, cy) -> lista de objetos de esa cuadrilla (tesoros)
        self.opened = set(G.flags.get("opened_chests", []))
        self.spawn_t = 3.0
        self._fog = {}
        self.ship = None          # barco de la cinematica de encallamiento: dict(x, y, tilt, phase)
        self.elgomez = None
        if G.flags.get("san_diego"):
            self.add_wreck(0)
        self.build_fortress()
        self.add(Obj(self.TENT[0] + 40, self.TENT[1] - 4, None, 0, draw_fn=lambda s, x, y: s.blit(palm_art(), (x - 62, y - 176))))
        self.add(Obj(self.TENT[0], self.TENT[1], None, 0, draw_fn=lambda s, x, y: s.blit(tent_art(), (x - 60, y - 74))))
        self.add_rect(self.TENT[0] - 52, self.TENT[1] - 22, 104, 20)
        self.ensure(0, 0)

    # ---------------------------------------------------------------- cuadrillas
    @staticmethod
    def view():
        return S.view_chunks()

    def add_tree(self, x, y, v=0):                              # sin borrar toda la cache de navegacion
        self.trees.setdefault((int(x // 128), int(y // 128)), []).append((x, y, 11, v))

    def _nav_forget(self, cx, cy):
        n = self.NAV
        x0, x1 = int(cx * self.CH // n) - 2, int((cx + 1) * self.CH // n) + 2
        y0, y1 = int(cy * self.CH // n) - 2, int((cy + 1) * self.CH // n) + 2
        for cache in self._navc.values():
            if len(cache) > 40000:
                cache.clear()
                continue
            for gx in range(x0, x1 + 1):
                for gy in range(y0, y1 + 1):
                    cache.pop((gx, gy), None)

    def ensure(self, x, y):
        R = self.view()
        pcx, pcy = int(x // self.CH), int(y // self.CH)
        need = []
        for dx in range(-R, R + 1):
            for dy in range(-R, R + 1):
                d2 = dx * dx + dy * dy
                if d2 <= R * R + R and (pcx + dx, pcy + dy) not in self.chunks:
                    need.append((d2, (pcx + dx, pcy + dy)))
        if need:
            need.sort()
            t0 = time.perf_counter()
            for d2, c in need:
                if d2 > 2 and time.perf_counter() - t0 > self.GEN_BUDGET:
                    break                                       # el resto en los proximos frames (con niebla)
                self.gen_chunk(*c)
        for c in [c for c in self.chunks if max(abs(c[0] - pcx), abs(c[1] - pcy)) > R + 1]:
            self.unload_chunk(*c)

    def gen_chunk(self, cx, cy):
        objs = self.chunks[(cx, cy)] = []
        rnd = random.Random(cx * 73856093 ^ cy * 19349663 ^ 0x5EED)
        x0, y0 = cx * self.CH, cy * self.CH
        for _ in range(rnd.randint(2, 4)):
            x, y = x0 + rnd.uniform(0, self.CH), y0 + rnd.uniform(0, self.CH)
            v = rnd.randint(0, 5)
            if y < self.FOREST_Y and dist(x, y, 0, 0) > 160 and not FZ.in_clear_zone(x, y):
                self.add_tree(x, y, v)
        if rnd.random() < 0.05 and (cx, cy) not in self.opened and y0 + self.CH < self.FOREST_Y and \
                not FZ.in_clear_zone(x0 + self.CH / 2, y0 + self.CH / 2):
            x, y = x0 + rnd.uniform(40, self.CH - 40), y0 + rnd.uniform(40, self.CH - 40)
            loot = rnd.choice(["ch", "ch", "p1", "p2", "zt2", "f1", "f3", "r1", "e1", "h1"])
            gold = rnd.randint(25, 80)
            if not self.blocked(x, y, 14):
                o = Obj(x, y, None, 0, "E: Abrir tesoro", None, 50, draw_fn=self.draw_chest)
                o.loot, o.gold, o.chunk = loot, gold, (cx, cy)
                o.fn = lambda g, o=o: self.open_chest(g, o)
                self.add(o)
                objs.append(o)
        self._nav_forget(cx, cy)

    def unload_chunk(self, cx, cy):
        objs = self.chunks.pop((cx, cy), [])
        for gx in (cx * 2, cx * 2 + 1):                          # 1 cuadrilla = 2x2 celdas de arboles (128 px)
            for gy in (cy * 2, cy * 2 + 1):
                self.trees.pop((gx, gy), None)
        if objs:
            self.objs = [o for o in self.objs if o not in objs]
        self._nav_forget(cx, cy)

    def open_chest(self, g, o):
        self.opened.add(o.chunk)
        G.flags["opened_chests"] = [list(c) for c in self.opened][-400:]
        if o in self.chunks.get(o.chunk, []):
            self.chunks[o.chunk].remove(o)
        return g.story.open_treasure(o)

    def trees_in(self, gx, gy):
        return self.trees.get((gx, gy), ())

    def extra_block(self, x, y, r):
        return y > self.SHORE_Y - r                               # el mar de San Diego no se pisa

    def water_at(self, x, y):
        return y > self.SHORE_Y + 6                               # #6: se pesca desde toda la playa de San Diego

    def draw_chest(self, s, x, y):
        draw_chest_at(s, x, y + 2, "treasure")                   # cofre de tesoro en pixel art (herrajes de oro, gema)

    # ---------------------------------------------------------------- San Diego
    def add_wreck(self, tilt):
        wx, wy = self.WRECK
        sp = wreck_sprite(tilt)
        self.wreck = self.add(Obj(wx, wy + sp.get_height() // 2 - 10, None, 0,
                                  draw_fn=lambda s, x, y, sp=sp: s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 10))))
        self.add_rect(wx - sp.get_width() // 2 + 8, wy - sp.get_height() // 2 + 20, sp.get_width() - 16, sp.get_height() - 30)

    # ---------------------------------------------------------------- LA FORTALEZA GNOMA (exterior) y el campamento
    def build_fortress(self):
        st = G.flags.get("fort")
        opened = st == "dentro"
        # la fortaleza (3/4) en tajadas de 200 px de ancho x 3 franjas de alto: nunca desaparece en el borde de la
        # pantalla y cada franja se ordena con su profundidad (lo que esta DETRAS de la muralla queda tapado por ella)
        top_w = FZ.FORT_Y - FZ.FA_ROWS * PX                       # borde de arriba del dibujo en el mundo
        for i in range(4):
            sx0 = i * 200
            for b0, b1, key in FZ.FA_BANDS:
                self.add(Obj(FZ.FORT_X - 400 + sx0 + 100, key, None, 0,
                             draw_fn=lambda s, x, y, sx0=sx0, b0=b0, b1=b1, key=key:
                             FZ.draw_fort_slice(s, x, y, sx0, b0, b1, key, top_w, self.player,
                                                G.flags.get("fort") == "dentro")))
        self.add_rect(*FZ.fortress_rect())                       # colision = la huella dibujada, exacta
        self.guards = [self.add(GateGuard(FZ.FORT_X - 34, FZ.FORT_Y + 30, -1, "Guardia gnomo")),
                       self.add(GateGuard(FZ.FORT_X + 34, FZ.FORT_Y + 30, 1, "Guardia gnomo"))]
        if opened:
            for gg in self.guards:
                gg.step_aside = 1.0
        else:
            self.gate_block = (FZ.FORT_X - 60, FZ.FORT_Y + 14, 120, 26)     # los guardias tapan el porton
            self.add_rect(*self.gate_block)
        door = Obj(FZ.GATE_IN[0], FZ.GATE_IN[1] + 40, None, 0, "E: Entrar a la fortaleza",
                   lambda g: g.story.enter_fortress(), 70, vis=lambda: G.flags.get("fort") == "dentro")
        door.prio = 3
        self.add(door)
        cx, cy = FZ.CAMP                                         # campamento gnomo
        for dx, dy, col in ((-150, -70, (198, 40, 44)), (10, -110, (60, 110, 200)), (160, -60, (198, 40, 44))):
            self.add(Obj(cx + dx, cy + dy, None, 0, draw_fn=lambda s, x, y, col=col: s.blit(FZ.camp_tent_art(col), (x - 44, y - 64))))
            self.add_rect(cx + dx - 36, cy + dy - 20, 72, 18)
        self.add(Obj(cx, cy + 10, None, 0, draw_fn=lambda s, x, y: s.blit(FZ.campfire_art(int(self.t * 6) % 2), (x - 30, y - 50))))
        self.add_rect(cx - 22, cy - 4, 44, 14)
        for dx, dy in ((-210, 40), (-190, 60), (220, 30)):
            self.add(Obj(cx + dx, cy + dy, None, 0, draw_fn=lambda s, x, y: s.blit(FZ.crate_art(), (x - 16, y - 26))))
            self.add_rect(cx + dx - 14, cy + dy - 10, 28, 10)
        self.camp_mobs = []
        self.camp_decor = []
        if st in (None, "llegada", "rechazo", "explorar", "campamento"):
            for i, (dx, dy, kind) in enumerate(FZ_CAMP_GNOMES):        # gnomos sentados alrededor del fuego
                o = self.add(Obj(cx + dx, cy + dy, None, 0,
                                 draw_fn=lambda s, x, y, k=kind, f=dx > 0: FZ.draw_gnome_still(s, k, x, y, f, self.t)))
                o.vis_h = 52
                o.kind = kind
                self.camp_decor.append(o)
        elif st == "pelea_campamento":
            self.camp_fight()
        for i, b in enumerate(G.flags.get("camp_bodies", [])):   # gnomos vencidos (vestidos o desnudos)
            gb = self.add(GnomeBody(b[0], b[1], b[2], b[3]))
            gb.naked = bool(b[4])
            gb.idx = i

    def camp_bodies_list(self):
        return [o for o in self.objs if isinstance(o, GnomeBody)]

    def camp_fight(self):
        """Los gnomos del campamento se paran y atacan (gritan amenazas por la princesa mientras pelean)."""
        cx, cy = FZ.CAMP
        for o in self.camp_decor:
            if o in self.objs:
                self.objs.remove(o)
        self.camp_decor = []
        for dx, dy, kind in FZ_CAMP_GNOMES:
            m = Mob(kind, cx + dx, cy + dy, 6 + G.level // 3)
            m.camp = True
            m.keep_body = True
            m.shout_cd = random.uniform(1.0, 3.0)
            self.camp_mobs.append(m)
            self.enemies.append(m)

    def quest_target(self):
        st = G.flags.get("fort")
        if st in (None, "llegada", "rechazo"):
            return FZ.GATE
        if st == "explorar":
            seen = G.flags.get("fort_seen", [])
            left = [pt for i, pt in enumerate(FZ.EXPLORE) if i not in seen]
            p = self.player
            return min(left, key=lambda q: dist(q[0], q[1], p.x, p.y)) if left else FZ.CAMP
        if st in ("campamento", "pelea_campamento", "desnudar", "disfraz"):
            return FZ.CAMP
        if st == "dentro":
            return FZ.GATE_IN
        return None                                              # en plena escena (disfraz): sin flecha

    def fort_tick(self, dt):
        """Disparadores de la historia de la fortaleza (solo con Elgomez de guia y sin otra escena corriendo)."""
        g = self.game
        p = self.player
        for gg in getattr(self, "guards", ()):
            if G.flags.get("fort") == "dentro" and gg.step_aside < 1.0:
                gg.step_aside = min(1.0, gg.step_aside + dt * 1.2)
        for m in list(getattr(self, "camp_mobs", ())):           # gnomos del campamento: gritos y cuerpos
            if m.alive:
                m.shout_cd -= dt
                if m.shout_cd <= 0:
                    m.shout_cd = random.uniform(2.5, 5.0)
                    m.shout, m.shout_t = random.choice(FZ_SHOUTS), 2.2
            else:
                self.camp_mobs.remove(m)
                gb = self.add(GnomeBody(m.x, m.y, m.kind, m.facing < 0))
                G.flags.setdefault("camp_bodies", []).append([m.x, m.y, m.kind, m.facing < 0, 0])
                gb.idx = len(G.flags["camp_bodies"]) - 1
        if not G.flags.get("elgomez") or g.script_running or g.cinematic or g.ui:
            return
        st = G.flags.get("fort")
        if st is None and dist(p.x, p.y, *FZ.GATE) < 560:
            g.start_script(g.story.fort_arrive())
        elif st in (None, "llegada") and dist(p.x, p.y, *FZ.GATE) < 150:
            g.start_script(g.story.fort_guards_talk())
        elif st == "explorar":
            seen = G.flags.setdefault("fort_seen", [])
            for i, pt in enumerate(FZ.EXPLORE):
                if i not in seen and dist(p.x, p.y, *pt) < 220:
                    seen.append(i)
                    g.start_script(g.story.fort_explored(i, len(seen) >= len(FZ.EXPLORE)))
                    break
        elif st == "campamento" and dist(p.x, p.y, *FZ.CAMP) < 430:
            g.start_script(g.story.camp_ambush())
        elif st == "pelea_campamento" and not self.camp_mobs:
            g.start_script(g.story.camp_cleared())
        elif st in ("desnudar", "disfraz", "disfraz_ok") and G.looks.get("outfit") == "s6":
            g.start_script(g.story.disguise_go())

    def spawn_elgomez(self, mode):
        if self.elgomez is None:
            if mode == "tent":
                x, y = self.TENT[0] - 4, self.TENT[1] + 6
            else:
                p = self.player
                x, y = self.free_spot(p.x - 50, p.y + 20, 12)
            self.elgomez = self.add(Elgomez(x, y))
        self.elgomez.mode = mode
        return self.elgomez

    def draw_ground(self, s, ox, oy):
        super().draw_ground(s, ox, oy)
        sy0, sy1 = self.SAND_Y - oy, self.SHORE_Y - oy
        if sy1 < 0 or sy0 > H:
            if sy1 < 0:                                          # todo mar (muy al sur)
                draw_water(s, ox, oy, self.t, top=0)
            return
        blk = sand_block()                                       # franja de arena
        top = max(0, int(sy0))
        x0 = int(ox // 256) * 256
        for gy in range(int((oy + top) // 256) * 256, int(oy + min(H, sy1)) + 256, 256):
            for gx in range(x0, int(ox + W) + 256, 256):
                ry0 = max(gy, oy + top, self.SAND_Y)
                ry1 = min(gy + 256, oy + H, self.SHORE_Y)
                if ry1 > ry0:
                    s.blit(blk, (gx - ox, ry0 - oy), (0, ry0 - gy, 256, ry1 - ry0))
        if 0 <= sy0 < H:                                         # borde pasto -> arena (dientes de pixel)
            for x in range(int(-ox % 8) - 8, W, 8):
                h_ = 2 + ((x + int(ox)) // 8 * 7) % 3 * 2
                pygame.draw.rect(s, (200, 176, 120), (x, int(sy0) - h_, 8, h_))
                pygame.draw.rect(s, (98, 150, 70), (x + 2, int(sy0) - h_ - 2, 4, 2))
        if sy1 < H:                                              # mar + espuma de la orilla
            draw_water(s, ox, oy, self.t, top=sy1)
            k = int(self.t * 3) % 4
            for x in range(int(-ox % 12) - 12, W, 12):
                yy = int(sy1) + ((x // 12 + k) % 3) * 2
                pygame.draw.rect(s, (236, 246, 250), (x, yy - 2, 8, 2))
                pygame.draw.rect(s, (190, 220, 236), (x + 2, yy + 2, 6, 2))
            pygame.draw.rect(s, (196, 170, 120), (0, int(sy1) - 4, W, 2))            # arena mojada

    def draw_back(self, s, ox, oy):
        sh = self.ship
        if sh is not None:                                       # barco de la cinematica (navegando / chocando)
            sp = wreck_sprite(int(sh["tilt"]))
            s.blit(sp, (int(sh["x"] - sp.get_width() / 2 - ox), int(sh["y"] - sp.get_height() / 2 - oy)))
            for i in range(0, 60, 8):                            # estela
                if sh["phase"] == "sail":
                    pygame.draw.rect(s, (230, 244, 250), (int(sh["x"] - 40 + (i % 16) * 5 - ox), int(sh["y"] + sp.get_height() / 2 + i - oy), 8, 2))

    # ---------------------------------------------------------------- niebla
    def fog_ring(self, R):
        """Anillo de niebla (W+64 x H+64) centrado en el heroe: transparente cerca, DENSO en el borde del radio.
        Tramado de pixel de 2 px en bandas de alfa (sin degradado suave). Cacheado por radio."""
        f = self._fog.get(R)
        if f is None:
            start, full = (R - 1) * self.CH, (R - 0.35) * self.CH
            fw, fh = W + 64, H + 64
            half = pygame.Surface((fw // 2, fh // 2), pygame.SRCALPHA)
            cx, cy = fw / 4.0, fh / 4.0
            for y in range(fh // 2):
                for x in range(fw // 2):
                    d = math.hypot(x - cx, y - cy) * 2
                    if d <= start:
                        continue
                    k = min(1.0, (d - start) / (full - start)) + BAYER4[y % 2][x % 2] * 0.12
                    a_ = int(min(1.0, k) * 6) * 40
                    if a_ > 0:
                        half.set_at((x, y), (*self.FOG, min(240, a_)))
            f = self._fog[R] = pygame.transform.scale(half, (fw, fh))
        return f

    def draw_front(self, s, ox, oy):
        R = self.view()
        p = self.player
        if (R - 1) * self.CH < 600:                               # el anillo solo se ve con radios cortos
            fr = self.fog_ring(R)
            s.blit(fr, (int(p.x - ox - fr.get_width() / 2), int(p.y - oy - fr.get_height() / 2)))
        key = "hole"
        hole = self._fog.get(key)
        if hole is None:
            hole = self._fog[key] = pygame.Surface((self.CH, self.CH), pygame.SRCALPHA)
            hole.fill((*self.FOG, 236))
        for gx in range(int(ox // self.CH), int((ox + W) // self.CH) + 1):         # cuadrillas aun sin generar
            for gy in range(int(oy // self.CH), int((oy + H) // self.CH) + 1):
                if (gx, gy) not in self.chunks:
                    s.blit(hole, (gx * self.CH - ox, gy * self.CH - oy))

    # ---------------------------------------------------------------- logica
    def tick(self, dt):
        p = self.player
        self.ensure(p.x, p.y)
        if G.flags.get("elgomez") and self.elgomez is None:
            self.spawn_elgomez("follow")
        sh = self.ship
        if sh is not None and sh["phase"] == "sail":
            sh["y"] -= sh["v"] * dt
        self.fort_tick(dt)
        self.spawn_t -= dt
        quiet = dist(p.x, p.y, FZ.FORT_X, FZ.FORT_Y - 100) < FZ.QUIET_R          # zona de la fortaleza: sin orcos al azar
        if self.spawn_t <= 0 and len([e for e in self.enemies if e.alive]) < 9 and not self.game.script_running and not quiet:
            self.spawn_t = 2.5
            d0 = dist(p.x, p.y, 0, 0)
            wave = 4 + int(d0 / 700) + G.level // 3
            a = random.uniform(0, TAU)
            x, y = p.x + math.cos(a) * 520, p.y + math.sin(a) * 520
            if not self.blocked(x, y, 14) and dist(x, y, *self.TENT) > 360:
                kind = random.choice(["orco", "orco", "arquero", "brujo", "toro"] + (["elefante"] if wave > 6 else []))
                self.enemies.append(Mob(kind, x, y, wave))
        self.enemies = [e for e in self.enemies if (e.alive and dist(e.x, e.y, p.x, p.y) < 1400) or getattr(e, "camp", False)]
        if random.random() < dt * 8:
            self.fx.append(Spark(p.x + random.uniform(-480, 480), p.y + random.uniform(-290, 290), (190, 255, 220), 14, 1.6, 3))


# =====================================================================  LA FORTALEZA GNOMA (v1.0.18)
from . import fortaleza as FZ                     # al final: fortaleza importa entities/core (sin ciclo con world)

FZ_CAMP_GNOMES = ((-90, 30, "gnomo"), (80, 40, "gnomo"), (-20, 100, "gnomo"), (150, -10, "gnomo_honda"),
                  (-170, -10, "gnomo_honda"))
FZ_SHOUTS = ("¡Te vamos a matar, grandote!", "¡La princesa es NUESTRA reina!", "¡Muerte al ladrón de reinas!",
             "¡Nadie toca a nuestra princesa!", "¡Te hacemos picadillo!", "¡De acá no salís vivo!")


class GateGuard(FZ.GateGuard, Obj):
    """Guardia del porton (Obj para que el juego lo trate como algo con lo que se habla)."""


class GnomeBody(FZ.GnomeBody, Obj):
    """Gnomo vencido del campamento (Obj: E: Desnudar)."""


Fortress = FZ.make_fortress_class(World, Obj, Elgomez)
