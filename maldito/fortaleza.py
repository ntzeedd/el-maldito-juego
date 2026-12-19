"""LA FORTALEZA GNOMA (v1.0.18): el exterior en el continente, el campamento, el disfraz, el calabozo y el
GIGANTE GNOMO.

  Exterior (Continente, al noreste: donde guia Elgomez)
    - fortress_art(): la fortaleza como BLOQUE en vista 3/4: muralla con camino de ronda y almenas, 4 torres de
      esquina + 2 del portón con techos de GORRO DE GNOMO, torreón central enorme, patio, estandartes, antorchas y
      portón (cerrado / abierto). Su colision (fortress_rect) es EXACTAMENTE la huella dibujada; si el heroe pasa por
      detras, la muralla se vuelve translucida (draw_fort_slice).
    - GateGuard: los 2 gnomos ACORAZADOS con martillo que bloquean el portón (hablan, se miran entre ellos).
    - camp_*: el CAMPAMENTO gnomo a unos metros (carpas a rayas, fogata con olla, troncos, cajones, estandarte).
    - GnomeBody: gnomo vencido tirado en el piso. E: Desnudar -> queda desnudo con CENSURA de pixel (mosaico).
  Interior (zona "fortaleza")
    - Fortress: calabozo por grilla de 32 px: salas + pasillos, muros ALTOS de ladrillo (2 celdas de cara) con
      contrafuertes y estandartes, COLUMNAS 2x2 (dibujo = colision), alfombra roja hasta el TRONO, braseros, antorchas,
      cofres con buen botin, gnomos que salen al entrar a cada sala, el Gran Salon (intercepcion del General) y la
      ARENA (aislada: se llega encadenado), con gradas llenas de gnomos que gritan.
    - GnomeGiant: el jefe. 3 fases y 3 FORMAS (mazo / ancla / desatado) en ORDEN AL AZAR; ataques sucios
      (arena a los ojos, fintas, patada baja, trampas de oso, bombas, yunques, emboscadas desde las gradas,
      embestidas, pisotones) con cambios bruscos de ritmo.
"""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G
from .settings import S
from .entities import *

# =====================================================================  POSICIONES EN EL CONTINENTE
FORT_X, FORT_Y = 2600, -3640           # centro del frente de la muralla (base). El portón esta en el centro.
FORT_W, FORT_D = 800, 470              # ancho de la fortaleza y profundidad (hacia el norte)
GATE = (FORT_X, FORT_Y + 26)           # frente del portón (donde paran los guardias)
GATE_IN = (FORT_X, FORT_Y + 6)         # E: Entrar (portón abierto)
CAMP = (FORT_X - 980, FORT_Y + 400)    # campamento gnomo: "a unos metros" de la fortaleza (al suroeste)
EXPLORE = ((FORT_X - 560, FORT_Y - 200), (FORT_X + 560, FORT_Y - 200))   # alrededores: muralla oeste y este
QUIET_R = 1350                         # cerca de la fortaleza no aparecen orcos al azar (escenas limpias)
CLEAR_ZONES = ((FORT_X - 460, FORT_Y - FORT_D - 60, 920, FORT_D + 260),   # sin arboles: fortaleza + explanada
               (CAMP[0] - 340, CAMP[1] - 260, 680, 500))                    # sin arboles: campamento


def in_clear_zone(x, y):
    return any(rx <= x <= rx + rw and ry <= y <= ry + rh for rx, ry, rw, rh in CLEAR_ZONES)


_art = {}

# ---------------------------------------------------------------- paleta de la piedra
STONE = ((84, 86, 100), (106, 108, 124), (128, 130, 146), (150, 152, 168))
MORTAR = (58, 58, 70)
ROOF = ((150, 28, 34), (190, 40, 44), (226, 70, 64))
WOOD = ((70, 44, 26), (98, 64, 38), (126, 86, 52))
IRON = (54, 56, 66)


def _bricks(a, x0, y0, w, h, seed=1, moss=True):
    """Pared de ladrillos en la grilla de arte: hileras desplazadas, mortero, ladrillos de 3 tonos, musgo abajo."""
    rnd = random.Random(seed)
    pygame.draw.rect(a, MORTAR, (x0, y0, w, h))
    row = 0
    for y in range(y0, y0 + h, 5):
        off = 4 if row % 2 else 0
        x = x0 - off
        while x < x0 + w:
            bw = rnd.choice((7, 8, 8, 9))
            c = STONE[rnd.choice((0, 1, 1, 2, 2, 3))]
            bx0, bx1 = max(x0, x), min(x0 + w, x + bw - 1)
            if bx1 > bx0:
                pygame.draw.rect(a, c, (bx0, y, bx1 - bx0, min(4, y0 + h - y)))
                a.set_at((bx0, y), shade(c, 16))                       # canto con luz
            x += bw
        row += 1
    pygame.draw.rect(a, shade(STONE[0], -26), (x0, y0 + h - 3, w, 3))  # base hundida
    if moss:
        for _ in range(w // 5):
            mx = x0 + rnd.randrange(w)
            for k in range(rnd.randint(1, 4)):
                if y0 + h - 3 - k > y0:
                    a.set_at((mx, y0 + h - 3 - k), (70, 112, 58) if k % 2 else (92, 140, 70))


def _merlons(a, x0, y, w):
    for x in range(x0, x0 + w - 5, 10):                                 # almenas
        pygame.draw.rect(a, STONE[2], (x, y - 7, 7, 7))
        pygame.draw.rect(a, STONE[3], (x, y - 7, 7, 2))
        pygame.draw.rect(a, STONE[0], (x + 5, y - 5, 2, 5))
    pygame.draw.rect(a, STONE[1], (x0, y, w, 3))


def _cone_roof(a, cx, base_y, half, h):
    """Techo conico de GORRO DE GNOMO (rojo, sombreado, punta doblada)."""
    for i in range(h):
        k = i / float(h)
        hw = int(half * (1 - k))
        y = base_y - i
        for x in range(cx - hw, cx + hw + 1):
            c = ROOF[1] if x > cx - hw // 3 else ROOF[2]
            if x > cx + hw // 2:
                c = ROOF[0]
            if (y + x // 3) % 6 == 0:
                c = shade(c, -14)                                         # tejas
            a.set_at((x, y), c)
    tip = base_y - h
    for i in range(5):                                                   # punta caida hacia un lado
        a.set_at((cx + i // 2 + 1, tip - 1 + i // 3), ROOF[1])
    pygame.draw.rect(a, (40, 20, 20), (cx - half, base_y, half * 2 + 1, 2))   # alero


def _banner(a, x, y, h=26):
    pygame.draw.rect(a, (40, 28, 20), (x + 3, y - 2, 10, 2))
    pygame.draw.rect(a, ROOF[1], (x + 4, y, 8, h))
    pygame.draw.rect(a, ROOF[0], (x + 10, y, 2, h))
    for i in range(4):                                                   # punta de banderin
        a.set_at((x + 4 + i, y + h + i // 2), ROOF[1]); a.set_at((x + 11 - i, y + h + i // 2), ROOF[0])
    for i in range(6):                                                   # emblema: gorrito amarillo
        hw = i // 2
        for dx in range(-hw, hw + 1):
            a.set_at((x + 8 + dx, y + 6 + i), (240, 200, 70))
    pygame.draw.rect(a, (240, 200, 70), (x + 5, y + 12, 7, 1))


def _torch(a, x, y):
    pygame.draw.rect(a, (40, 30, 24), (x, y, 2, 6))
    pygame.draw.rect(a, (255, 170, 40), (x - 1, y - 4, 4, 4))
    a.set_at((x, y - 5), (255, 240, 160)); a.set_at((x + 1, y - 3), (255, 240, 160))


# ---------------------------------------------------------------- FORTALEZA EXTERIOR en vista 3/4 (rework)
# Un BLOQUE real visto desde arriba en 3/4: lo que se dibuja como "suelo" de la fortaleza es EXACTAMENTE su huella
# de colision (FOOT_*), sin muros invisibles ni pasto que bloquee. Arte 400 x FA_ROWS (x PX en pantalla):
#   - fila FA_P + g  = TOPE de un muro cuya huella esta en la fila de suelo g (0 = fondo, FA_D = frente)
#   - fila FA_P + FA_HF + g = el SUELO de la huella (patio) en la fila g
# El frente de la muralla (su cara sur) va de la fila FA_P + FA_D a FA_ROWS: su base coincide con FORT_Y.
FA_P, FA_D, FA_HF = 60, 235, 64                        # margen arriba (techos), profundidad, alto de la muralla
FA_ROWS = FA_P + FA_D + FA_HF                          # 359 filas de arte = 718 px
FOOT_W, FOOT_D = 400 * PX, FA_D * PX                   # huella en el suelo: 800 x 470 px
FA_BANDS = ((0, 240, FORT_Y - 440), (240, 480, FORT_Y - 200), (480, FA_ROWS * PX, FORT_Y))   # (desde, hasta, orden)
WALL_T = 16                                            # grosor de la muralla (arte)


def _walkway(a, x0, y0, w, h, seed):
    """Tope de muralla: adoquines del camino de ronda con juntas y algun pasto entre las piedras."""
    rnd = random.Random(seed)
    pygame.draw.rect(a, STONE[1], (x0, y0, w, h))
    for y in range(y0, y0 + h, 4):
        off = 3 if (y - y0) // 4 % 2 else 0
        for x in range(x0 - off, x0 + w, 6):
            bx0 = max(x0, x)
            bw = min(x0 + w, x + 5) - bx0
            if bw > 0:
                c = STONE[rnd.choice((1, 1, 2))]
                pygame.draw.rect(a, c, (bx0, y, bw, min(3, y0 + h - y)))
                a.set_at((bx0, y), shade(c, 14))
        if rnd.random() < 0.2:
            a.set_at((x0 + rnd.randrange(max(1, w)), y), (86, 122, 64))


def _crenels_h(a, x0, y, w, step=8):
    """Almenas sobre un borde horizontal (miradas desde arriba: dientes con luz arriba y sombra a la derecha)."""
    for x in range(x0, x0 + w - 4, step):
        pygame.draw.rect(a, STONE[3], (x, y - 5, 5, 5))
        pygame.draw.rect(a, STONE[2], (x, y - 3, 5, 3))
        pygame.draw.rect(a, STONE[0], (x + 4, y - 4, 1, 4))
    pygame.draw.rect(a, STONE[0], (x0, y, w, 1))


def _crenels_v(a, x, y0, h, step=8):
    for y in range(y0, y0 + h - 4, step):
        pygame.draw.rect(a, STONE[3], (x, y, 4, 5))
        pygame.draw.rect(a, STONE[0], (x, y + 4, 4, 1))


def _tower(a, x0, top, w, depth, face, seed, roof_h=40, window=True):
    """Torre cuadrada en 3/4: tope (camino con almenas), cara sur de ladrillo y TECHO DE GORRO de gnomo."""
    _walkway(a, x0, top, w, depth, seed)
    _crenels_h(a, x0, top + 4, w, 7)
    _crenels_v(a, x0, top + 4, depth - 4, 7)
    _crenels_v(a, x0 + w - 4, top + 4, depth - 4, 7)
    _bricks(a, x0, top + depth, w, face, seed + 1)
    pygame.draw.rect(a, shade(STONE[0], -20), (x0 + w - 3, top + depth, 3, face))   # canto en sombra
    pygame.draw.rect(a, STONE[3], (x0, top + depth, 2, face))                     # canto con luz
    if window:
        wx, wy = x0 + w // 2 - 3, top + depth + face // 3
        pygame.draw.rect(a, (26, 20, 26), (wx, wy, 6, 12))
        pygame.draw.rect(a, (255, 190, 90), (wx + 2, wy + 2, 2, 8))
    _cone_roof(a, x0 + w // 2, top + depth // 2 + 6, w // 2 - 4, roof_h)


def fortress_art(gate_open=False):
    """LA FORTALEZA GNOMA (exterior) en 3/4: muralla con camino de ronda y almenas, 4 torres de esquina y 2 del
    porton con techos de GORRO, un TORREON central enorme con ventanas encendidas y estandartes, el patio de losas
    con su camino al torreon, y el frente con el porton (cerrado: puertas con herrajes / abierto: rastrillo arriba
    y la luz del patio). La base del frente es FORT_Y; la huella completa es la colision."""
    key = ("fort3q", gate_open)
    if key in _art:
        return _art[key]
    a = pygame.Surface((400, FA_ROWS), pygame.SRCALPHA)
    rnd = random.Random(5)
    T = WALL_T
    gy = lambda g: FA_P + FA_HF + g                    # fila del SUELO para la profundidad g
    ty = lambda g: FA_P + g                            # fila del TOPE de un muro de alto FA_HF en g
    # ---- 1) PATIO (suelo de la huella, entre murallas): losas grandes, camino central y detalles
    pygame.draw.rect(a, (92, 88, 96), (T, gy(T), 400 - 2 * T, FA_D - 2 * T))
    for yy in range(gy(T), gy(FA_D - T), 8):
        for xx in range(T, 400 - T, 10):
            c = shade((92, 88, 96), rnd.randint(-10, 8))
            pygame.draw.rect(a, c, (xx, yy, 9, 7))
            a.set_at((xx, yy), shade(c, 12))
    pygame.draw.rect(a, (150, 120, 84), (186, gy(150), 28, gy(FA_D - T) - gy(150)))   # camino de tierra al torreon
    for i in range(40):
        a.set_at((186 + rnd.randrange(28), gy(150) + rnd.randrange(gy(FA_D - T) - gy(150))), (126, 98, 66))
    for bx, by in ((60, 170), (310, 160), (330, 196)):                    # barriles y cajones del patio
        pygame.draw.rect(a, WOOD[1], (bx, gy(by) - 8, 10, 10))
        pygame.draw.rect(a, WOOD[2], (bx, gy(by) - 8, 10, 2))
        pygame.draw.rect(a, IRON, (bx, gy(by) - 4, 10, 1))
    # ---- 2) MURALLA DEL FONDO: tope + cara interior (se ve desde el patio)
    _walkway(a, 0, ty(0), 400, T, 11)
    _crenels_h(a, 0, ty(0) + 5, 400)
    _bricks(a, 0, ty(T), 400, FA_HF, 12)
    for x in range(40, 380, 48):                                         # contrafuertes de la cara interior
        pygame.draw.rect(a, STONE[0], (x, ty(T), 4, FA_HF))
        pygame.draw.rect(a, STONE[2], (x, ty(T), 1, FA_HF))
    for bx in (96, 290):                                                 # estandartes colgando por dentro
        _banner(a, bx, ty(T) + 6, 34)
    # ---- 3) MURALLAS LATERALES: tope (camino de ronda) a todo lo largo
    for x0 in (0, 400 - T):
        _walkway(a, x0, ty(0), T, FA_D, 13 + x0)
        _crenels_v(a, x0 if x0 == 0 else x0 + T - 4, ty(0) + 4, FA_D)
    # ---- 4) TORREON central (huella x 140..260, g 70..160): alto, ventanas con luz, techo de gorro enorme
    KH = 128
    k_top = gy(70) - KH
    _walkway(a, 140, k_top, 120, 90, 21)
    _crenels_h(a, 140, k_top + 5, 120)
    _crenels_v(a, 140, k_top + 5, 86); _crenels_v(a, 256, k_top + 5, 86)
    _bricks(a, 140, k_top + 90, 120, KH, 22)
    pygame.draw.rect(a, STONE[3], (140, k_top + 90, 2, KH))
    pygame.draw.rect(a, shade(STONE[0], -22), (257, k_top + 90, 3, KH))
    for wx in (156, 192, 228):                                           # 2 pisos de ventanas encendidas
        for wy in (k_top + 104, k_top + 140):
            pygame.draw.rect(a, (26, 20, 26), (wx, wy, 10, 16))
            pygame.draw.rect(a, (255, 196, 90), (wx + 2, wy + 2, 6, 12))
            pygame.draw.rect(a, (255, 236, 170), (wx + 3, wy + 3, 2, 5))
    dx_, dy_ = 186, k_top + 90 + KH - 34                                 # puerta del torreon
    pygame.draw.rect(a, (18, 14, 20), (dx_, dy_, 28, 34))
    pygame.draw.ellipse(a, (18, 14, 20), (dx_, dy_ - 10, 28, 20))
    pygame.draw.rect(a, WOOD[1], (dx_ + 3, dy_ + 2, 22, 32))
    for x in range(dx_ + 7, dx_ + 25, 5):
        pygame.draw.rect(a, WOOD[0], (x, dy_ + 2, 1, 32))
    _banner(a, 150, k_top + 96, 40)
    _banner(a, 234, k_top + 96, 40)
    _cone_roof(a, 200, k_top + 50, 56, 52)
    for i in range(6):                                                   # banderin en la punta
        pygame.draw.rect(a, (240, 200, 70), (203 + i, k_top - 8 - i // 2, 1, 3))
    # ---- 5) TORRES DEL FONDO (esquinas de atras)
    for x0 in (0, 352):
        _tower(a, x0, ty(0) - 24, 48, 48, FA_HF + 24, 30 + x0)
    # ---- 6) MURALLA DEL FRENTE: tope + cara sur (con porton)
    _walkway(a, 0, ty(FA_D - T), 400, T, 41)
    _crenels_h(a, 0, ty(FA_D - T) + 5, 400)
    fy = ty(FA_D)                                                        # arriba de la cara del frente
    _bricks(a, 0, fy, 400, FA_HF, 42)
    for x in range(52, 360, 44):                                         # pilastras de refuerzo
        pygame.draw.rect(a, STONE[0], (x, fy + 2, 4, FA_HF - 2))
        pygame.draw.rect(a, STONE[3], (x, fy + 2, 1, FA_HF - 2))
    for bx in (80, 304):
        _banner(a, bx, fy + 6, 36)
    # ---- 7) TORRES DEL FRENTE (esquinas) y del PORTON
    for x0 in (0, 352):
        _tower(a, x0, ty(FA_D - 48) - 24, 48, 48, FA_HF + 24, 50 + x0)
    for x0 in (156, 220):
        _tower(a, x0, ty(FA_D - 24) - 16, 24, 24, FA_HF + 16, 60 + x0, roof_h=24, window=False)
    # ---- 8) PORTON: arco de piedra con dovelas
    gx0, gw, g_top = 180, 40, fy + 14
    pygame.draw.rect(a, STONE[0], (gx0 - 4, g_top - 4, gw + 8, FA_ROWS - g_top + 4))
    pygame.draw.ellipse(a, STONE[0], (gx0 - 4, g_top - 16, gw + 8, 26))
    for i in range(7):                                                   # dovelas del arco
        ang = math.pi * (i + 0.5) / 7
        vx, vy = 200 - math.cos(ang) * 22, g_top - 3 - math.sin(ang) * 11
        pygame.draw.rect(a, STONE[2], (int(vx) - 2, int(vy) - 2, 4, 4))
    pygame.draw.rect(a, (18, 14, 20), (gx0, g_top, gw, FA_ROWS - g_top))
    pygame.draw.ellipse(a, (18, 14, 20), (gx0, g_top - 12, gw, 22))
    if gate_open:                                                        # rastrillo levantado: se ve el patio
        pygame.draw.rect(a, (150, 120, 84), (gx0 + 2, FA_ROWS - 20, gw - 4, 20))
        pygame.draw.rect(a, (255, 196, 110), (gx0 + 8, FA_ROWS - 34, gw - 16, 14))
        for x in range(gx0 + 1, gx0 + gw - 1, 5):
            pygame.draw.rect(a, IRON, (x, g_top - 10, 2, 12))
            a.set_at((x, g_top + 2), (150, 150, 160))
    else:
        for x0 in (gx0 + 1, gx0 + gw // 2):
            pygame.draw.rect(a, WOOD[1], (x0, g_top - 4, gw // 2 - 1, FA_ROWS - g_top + 4))
            for x in range(x0 + 4, x0 + gw // 2 - 1, 5):
                pygame.draw.rect(a, WOOD[0], (x, g_top - 4, 1, FA_ROWS - g_top + 4))
            for y in (g_top + 8, g_top + 26, FA_ROWS - 8):
                pygame.draw.rect(a, IRON, (x0, y, gw // 2 - 1, 3))
                a.set_at((x0 + 2, y + 1), (150, 150, 160)); a.set_at((x0 + gw // 2 - 4, y + 1), (150, 150, 160))
        pygame.draw.rect(a, (210, 176, 70), (198, g_top + 20, 4, 4))     # aldaba
    _torch(a, 170, fy + 26)
    _torch(a, 228, fy + 26)
    outline_art(a)
    _art[key] = px_up(a)
    return _art[key]


def draw_fort_slice(s, x, y, sx0, b0, b1, key, top_w, player, gate_open):
    """Dibuja una tajada de la fortaleza. Si el heroe esta DETRAS (mas al norte) y la tajada lo tapa, se vuelve
    translucida (como el arco de la cabaña): nunca desaparece detras de la muralla."""
    art = fortress_art(gate_open)
    dst = (x - 100, y - (key - top_w) + b0)
    area = pygame.Rect(sx0, b0, 200, b1 - b0)
    if player is not None and player.y < key:
        ox_, oy_ = x - (FORT_X - 400 + sx0 + 100), y - key          # = -camara
        pr = pygame.Rect(round(player.x + ox_) - 16, round(player.y + oy_) - 60, 32, 62)
        if pr.colliderect(pygame.Rect(dst[0], dst[1], area.w, area.h)):
            gk = ("fortghost", gate_open)
            if gk not in _art:
                gh = art.copy()
                gh.set_alpha(120)
                _art[gk] = gh
            art = _art[gk]
    s.blit(art, dst, area)


def fortress_rect():
    """Colision de la fortaleza exterior = su HUELLA dibujada (ni un pixel de mas ni de menos)."""
    return (FORT_X - FOOT_W // 2, FORT_Y - FOOT_D, FOOT_W, FOOT_D)


def camp_tent_art(col):
    """Carpa a rayas del campamento gnomo (2 colores) con banderin."""
    key = ("ctent", col)
    if key in _art:
        return _art[key]
    a = pygame.Surface((44, 34), pygame.SRCALPHA)
    for y in range(4, 32):
        k = (y - 4) / 28.0
        half = int(2 + 19 * k)
        for x in range(22 - half, 22 + half):
            c = col if ((x - 22) // 4) % 2 == 0 else (236, 228, 210)
            if x >= 22:
                c = shade(c, -26)
            a.set_at((x, y), c)
    for y in range(20, 32):                                              # entrada
        half = int((y - 20) * 0.5) + 1
        for x in range(22 - half, 22 + half):
            a.set_at((x, y), (36, 26, 22))
    pygame.draw.line(a, (90, 60, 34), (22, 0), (22, 5))
    pygame.draw.rect(a, (240, 200, 70), (23, 0, 5, 3))
    outline_art(a)
    _art[key] = px_up(a)
    return _art[key]


def campfire_art(fr):
    """Fogata con olla colgando (2 cuadros de llama)."""
    key = ("cfire", fr)
    if key in _art:
        return _art[key]
    a = pygame.Surface((30, 28), pygame.SRCALPHA)
    pygame.draw.line(a, (70, 48, 30), (4, 26), (4, 6), 2)                # tripode
    pygame.draw.line(a, (70, 48, 30), (25, 26), (25, 6), 2)
    pygame.draw.line(a, (70, 48, 30), (4, 6), (25, 6), 1)
    pygame.draw.line(a, (40, 40, 44), (15, 6), (15, 10))
    pygame.draw.rect(a, (44, 44, 50), (10, 10, 11, 7))                   # olla
    pygame.draw.rect(a, (90, 160, 60), (11, 10, 9, 2))                   # guiso verde
    for i, (x, y) in enumerate(((8, 23), (12, 25), (18, 25), (22, 23))):    # lenios
        pygame.draw.rect(a, WOOD[i % 2], (x, y, 6, 3))
    fl = ((13, 18, 5, 6), (15, 15, 3, 4)) if fr == 0 else ((12, 19, 6, 5), (14, 16, 3, 5))
    pygame.draw.rect(a, (255, 120, 30), fl[0])
    pygame.draw.rect(a, (255, 220, 110), fl[1])
    outline_art(a, skip=((70, 48, 30),))
    _art[key] = px_up(a)
    return _art[key]


def crate_art():
    if "crate" in _art:
        return _art["crate"]
    a = pygame.Surface((16, 14), pygame.SRCALPHA)
    pygame.draw.rect(a, WOOD[2], (0, 0, 16, 14))
    pygame.draw.rect(a, WOOD[1], (0, 4, 16, 2)); pygame.draw.rect(a, WOOD[1], (0, 10, 16, 2))
    pygame.draw.line(a, WOOD[0], (1, 1), (14, 12))
    outline_art(a)
    _art["crate"] = px_up(a)
    return _art["crate"]


# =====================================================================  GNOMO VENCIDO (cuerpo) y su censura
def gnome_body_art(kind, naked, flip=False):
    """Gnomo tirado boca arriba (arte 34x14). naked: sin gorro ni ropa, con CENSURA de mosaico de pixel."""
    key = ("gbody", kind, naked, flip)
    if key in _art:
        return _art[key]
    a = pygame.Surface((36, 16), pygame.SRCALPHA)
    # MISMOS colores que el gnomo de pie (herramientas/gnomos_pixelart.py = estilo del gnomo de la aldea)
    skin, skin2 = (236, 196, 160), (196, 154, 120)
    hat = {"gnomo_honda": (120, 84, 52), "gnomo_guardia": (150, 158, 172)}.get(kind, (200, 52, 44))
    cloth = {"gnomo_honda": (120, 84, 54), "gnomo_guardia": (124, 130, 146)}.get(kind, (64, 120, 64))
    if not naked:                                                        # gorro puntiagudo hacia la izquierda
        for i in range(8):
            hw = 3 - i // 3
            for dy in range(-hw, hw + 1):
                c_ = shade(hat, 40) if dy == -hw and i >= 2 else (hat if dy < hw else shade(hat, -40))   # franja de brillo
                a.set_at((7 - i, 7 + dy), c_)
    pygame.draw.rect(a, skin, (8, 4, 6, 7))                              # cabeza
    a.set_at((10, 5), (30, 22, 26)); a.set_at((10, 8), (30, 22, 26))     # ojos cerrados (x)
    a.set_at((9, 4), (30, 22, 26)); a.set_at((11, 6), (30, 22, 26))
    a.set_at((12, 6), (214, 130, 110)); a.set_at((12, 7), (214, 130, 110))   # nariz rosada (como en la aldea)
    pygame.draw.rect(a, (240, 240, 236), (13, 3, 4, 9))                 # barba
    if naked:
        pygame.draw.rect(a, skin, (16, 3, 12, 9))                        # panza al aire
        pygame.draw.rect(a, skin2, (16, 9, 12, 3))
        a.set_at((19, 6), skin2)                                         # ombligo
        pygame.draw.rect(a, skin, (28, 4, 6, 3)); pygame.draw.rect(a, skin, (28, 8, 6, 3))   # piernas
        pygame.draw.rect(a, skin2, (33, 4, 2, 3)); pygame.draw.rect(a, skin2, (33, 8, 2, 3))
        for my in range(0, 3):                                           # CENSURA: mosaico de pixel
            for mx in range(0, 3):
                c = ((226, 180, 142), (190, 140, 104), (244, 206, 170))[(mx + my * 2) % 3]
                pygame.draw.rect(a, c, (25 + mx * 2, 4 + my * 2, 2, 2))
        pygame.draw.rect(a, (14, 10, 12), (24, 6, 8, 2))                 # barrita negra encima
    else:
        pygame.draw.rect(a, cloth, (16, 3, 12, 9))
        pygame.draw.rect(a, shade(cloth, -30), (16, 9, 12, 3))
        pygame.draw.rect(a, (72, 46, 28), (24, 3, 2, 9))                 # cinturon
        a.set_at((24, 7), (232, 192, 72))
        pygame.draw.rect(a, (92, 64, 42), (28, 4, 5, 3)); pygame.draw.rect(a, (92, 64, 42), (28, 8, 5, 3))
        pygame.draw.rect(a, (46, 30, 22), (33, 3, 3, 4)); pygame.draw.rect(a, (46, 30, 22), (33, 8, 3, 4))
    outline_art(a)
    if flip:
        a = pygame.transform.flip(a, True, False)
    _art[key] = px_up(a)
    return _art[key]


class GnomeBody:
    """Gnomo del campamento vencido. Se queda en el piso; despues del dialogo de Elgomez: E: Desnudar."""
    r = 8
    prio = 1

    def __init__(self, x, y, kind, flip):
        self.x, self.y, self.kind, self.flip = x, y, kind, flip
        self.naked = False
        self.reach = 48
        self.alive = True
        self.name = "Gnomo"

    def visible(self):
        return True

    def text(self):
        return "" if self.naked or G.flags.get("fort") not in ("desnudar", "disfraz") else "E: Desnudar"

    @property
    def fn(self):
        return None if self.naked or G.flags.get("fort") not in ("desnudar", "disfraz") else self._undress

    def interact(self, game):
        return self._undress(game)

    def _undress(self, game):
        if self.naked:
            return None
        self.naked = True
        w = game.world
        sfx("swing")
        for _ in range(6):
            w.fx.append(Puff(self.x + random.uniform(-14, 14), self.y - 6, (226, 220, 200)))
        if not G.has("s6"):
            G.give("s6")
            game.notify("Conseguiste: Ropa de gnomo  ·  equipala en el inventario [I]", "s6")
        else:
            game.notify("Gnomo desnudado")
        lst = G.flags.get("camp_bodies", [])
        if 0 <= getattr(self, "idx", -1) < len(lst):
            lst[self.idx][4] = 1                                         # queda guardado desnudo
        if G.flags.get("fort") == "desnudar":
            G.flags["fort"] = "disfraz"                                  # (la mision ya esta activa desde el dialogo)
        return None

    def update(self, dt, w):
        pass

    def draw(self, s, ox, oy):
        sp = gnome_body_art(self.kind, self.naked, self.flip)
        x, y = self.x - ox, self.y - oy
        shadow(s, x - 30, y - 6, 60, 10)
        s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 4))


def gnome_still(kind, flip=False):
    """Gnomo enemigo QUIETO (decorado / guardias): el PNG recortado y reducido x0.5 EXACTO (2 px por pixel de arte,
    igual que el rig en juego). Devuelve (superficie, alto hasta los pies)."""
    key = ("still", kind, flip)
    if key in _art:
        return _art[key]
    src = img("sprites/enemigos/%s.png" % kind)
    bb = src.get_bounding_rect()
    c = src.subsurface(bb).copy()
    c = pygame.transform.scale(c, (bb.w // 2, bb.h // 2))
    if flip:
        c = pygame.transform.flip(c, True, False)
    _art[key] = (c, bb.h // 2 - 4)                                       # 4 px de sombra horneada abajo
    return _art[key]


def draw_gnome_still(s, kind, x, y, flip, t):
    sp, foot = gnome_still(kind, flip)
    bob = 2 if math.sin(t * 2.2 + x * 0.01) > 0.6 else 0
    shadow(s, x - 14, y - 5, 28, 9)
    s.blit(sp, (round(x - sp.get_width() / 2), round(y - foot - bob)))


# =====================================================================  GUARDIAS DEL PORTON
class GateGuard:
    """Gnomo ACORAZADO con martillo plantado frente al porton. Bloquea el paso, habla y gira la cabeza (flip)
    para mirar a su compañero. look = 0 (al frente) | 1 (mira al otro)."""
    r = 12
    prio = 2

    def __init__(self, x, y, side, name="Guardia gnomo"):
        self.x, self.y, self.side, self.name = x, y, side, name
        self.look = 0
        self.t = random.uniform(0, 3)
        self.reach = 70
        self.alive = True
        self.vis_h = 52
        self.step_aside = 0.0              # 0..1: se corren a los costados cuando abren el porton

    def visible(self):
        return True

    def text(self):
        return "E: Hablar con los guardias" if G.flags.get("fort") in (None, "llegada", "rechazo", "explorar",
                                                                          "campamento") else ""

    @property
    def fn(self):
        return (lambda g: g.story.fort_guards_talk()) if self.text() else None

    def interact(self, game):
        f = self.fn
        return f(game) if f else None

    def update(self, dt, w):
        self.t += dt

    def pos(self):
        return self.x + self.side * 60 * ease_out(self.step_aside, 2), self.y - 10 * self.step_aside

    def draw(self, s, ox, oy):
        x, y = self.pos()
        x, y = x - ox, y - oy
        flip = (self.side < 0) if self.look == 0 else (self.side > 0)   # al frente: el martillo hacia afuera
        if getattr(self, "general", False):                              # GENERAL: capa roja y penacho dorado
            pygame.draw.rect(s, (16, 8, 10), (round(x) - 17, round(y) - 42, 34, 38))
            pygame.draw.rect(s, (150, 24, 30), (round(x) - 15, round(y) - 40, 30, 34))
            pygame.draw.rect(s, (110, 14, 20), (round(x) + 6, round(y) - 40, 9, 34))
        draw_gnome_still(s, "gnomo_guardia", x, y, flip, self.t)
        if getattr(self, "general", False):
            for i in range(5):
                pygame.draw.rect(s, (16, 8, 10), (round(x) - 3 + i * 2 - 1, round(y) - 66 - i * 3, 5, 5))
                pygame.draw.rect(s, (255, 206, 70), (round(x) - 3 + i * 2, round(y) - 65 - i * 3, 3, 3))
            ptext(s, "GENERAL", x, y - 84, (255, 214, 110), center=True)


# =====================================================================  CADENAS (cinematica del General)
class Chains(Fx):
    """Cadenas de hierro alrededor del heroe (eslabones de pixel que se cierran)."""
    life = 999.0

    def __init__(self, p):
        super().__init__(p.x, p.y)
        self.p = p
        self.on = True

    def update(self, dt):
        self.t += dt
        return self.on

    def draw(self, s, ox, oy):
        p = self.p
        x, y = round(p.x - ox), round(p.y - oy)
        k = min(1.0, self.t / 0.5)
        for row, yy in enumerate((-40, -28, -14)):
            w_ = int(18 * k) + 4
            for i in range(-w_, w_ + 1, 6):
                cx_, cy_ = x + i, y + yy + (2 if (i // 6 + row) % 2 else 0)
                pygame.draw.rect(s, (20, 18, 24), (cx_ - 3, cy_ - 3, 7, 6))
                pygame.draw.rect(s, (150, 156, 170), (cx_ - 2, cy_ - 2, 5, 4), 1)
        pygame.draw.rect(s, (20, 18, 24), (x - 5, y - 22, 10, 10))       # candado
        pygame.draw.rect(s, (200, 170, 70), (x - 4, y - 21, 8, 8))
        pygame.draw.rect(s, (60, 40, 20), (x - 1, y - 18, 2, 3))


# =====================================================================  PELIGROS DEL GIGANTE
class BearTrap:
    """Trampa de oso (la tira el Gigante): se arma en 0.5 s; si la pisas te atrapa 1.2 s y te muerde."""
    def __init__(self, x, y, dmg):
        self.x, self.y, self.dmg = x, y, dmg
        self.arm = 0.5
        self.hold = 0.0
        self.alive = True
        self.life = 14.0
        self.shut = False

    def update(self, dt, w):
        p = w.player
        self.life -= dt
        if self.life <= 0:
            self.alive = False
        if self.arm > 0:
            self.arm -= dt
            return
        if self.hold > 0:
            self.hold -= dt
            p.x, p.y = self.x, self.y + 2                               # agarrado del tobillo
            if self.hold <= 0:
                self.alive = False
            return
        if not self.shut and p.alive and dist(p.x, p.y, self.x, self.y) < 16 + p.r * 0.5:
            self.shut = True
            self.hold = 1.2
            p.hurt(w, self.dmg, 0, 0)
            sfx("crit")
            w.fx.append(DmgText(p.x, p.y - 60, "¡Trampa!", False, (255, 120, 80)))
            w.game.shake(5, 0.2)

    def draw(self, s, ox, oy):
        x, y = round(self.x - ox), round(self.y - oy)
        closed = self.shut
        pygame.draw.ellipse(s, (16, 12, 14), (x - 17, y - 7, 34, 14))
        pygame.draw.ellipse(s, (96, 98, 108), (x - 15, y - 6, 30, 12), 2)
        teeth = 6
        for i in range(teeth):
            tx = x - 12 + i * 5
            if closed:
                pygame.draw.rect(s, (200, 204, 214), (tx, y - 3, 3, 6))
            else:
                pygame.draw.rect(s, (200, 204, 214), (tx, y - 8, 3, 4))
                pygame.draw.rect(s, (200, 204, 214), (tx, y + 4, 3, 4))
        pygame.draw.rect(s, (150, 120, 60), (x - 2, y - 2, 4, 4))
        if self.arm > 0 and int(self.arm * 20) % 2:
            pygame.draw.ellipse(s, (255, 80, 60), (x - 17, y - 7, 34, 14), 1)


class Bomb:
    """Bomba gnoma lanzada en arco: cae, chisporrotea la mecha (circulo de aviso) y explota."""
    def __init__(self, x0, y0, x1, y1, dmg, fly=0.7, fuse=0.9):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.x, self.y = x0, y0
        self.dmg, self.fly, self.fuse = dmg, fly, fuse
        self.t = 0.0
        self.alive = True
        self.R = 74

    def update(self, dt, w):
        self.t += dt
        k = min(1.0, self.t / self.fly)
        self.x = self.x0 + (self.x1 - self.x0) * k
        self.y = self.y0 + (self.y1 - self.y0) * k
        self.h = math.sin(math.pi * k) * 120
        if k >= 1.0 and self.t - self.fly >= self.fuse:
            self.alive = False
            p = w.player
            w.fx.append(Ring(self.x, self.y, self.R, (255, 150, 60), 0.35, 6))
            burst(w, self.x, self.y - 10, (255, 140, 40), 18, 220, 4, 0.6)
            for _ in range(5):
                w.fx.append(Puff(self.x + random.uniform(-24, 24), self.y - random.uniform(0, 14), (70, 60, 56)))
            w.game.shake(6, 0.25)
            sfx("quake")
            if dist(p.x, p.y, self.x, self.y) < self.R + p.r:
                p.hurt(w, self.dmg, *norm(p.x - self.x, p.y - self.y))

    def draw(self, s, ox, oy):
        k = min(1.0, self.t / self.fly)
        x, y = round(self.x - ox), round(self.y - oy)
        if k >= 1.0:                                                    # aviso: el circulo se llena con la mecha
            f = (self.t - self.fly) / self.fuse
            surf = pygame.Surface((self.R * 2 + 4, self.R * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(surf, (255, 60, 40, 46), (self.R + 2, self.R + 2), self.R)
            pygame.draw.circle(surf, (255, 60, 40, 140), (self.R + 2, self.R + 2), max(2, int(self.R * f)))
            pygame.draw.circle(surf, (255, 110, 80, 220), (self.R + 2, self.R + 2), self.R, 2)
            s.blit(surf, (x - self.R - 2, y - self.R - 2))
        else:
            shadow(s, x - 8, y - 3, 16, 6)
        by = y - int(getattr(self, "h", 0)) - 10
        pygame.draw.circle(s, (14, 12, 16), (x, by), 9)
        pygame.draw.circle(s, (46, 46, 56), (x, by), 7)
        pygame.draw.rect(s, (120, 124, 140), (x - 4, by - 5, 3, 3))
        pygame.draw.line(s, (150, 110, 60), (x + 3, by - 7), (x + 7, by - 12), 2)
        if int(self.t * 16) % 2:
            pygame.draw.rect(s, (255, 230, 120), (x + 6, by - 15, 4, 4))


# =====================================================================  EL GIGANTE GNOMO
GIANT_FORMS = ("mazo", "ancla", "desatado")
FORM_NAME = {"mazo": "con su mazo", "ancla": "con el ancla", "desatado": "¡DESATADO!"}
# ataques de cada forma (se eligen al azar con peso; nunca el mismo dos veces seguidas)
GIANT_MOVES = {
    "mazo": (("golpe", 4), ("arena", 2), ("finta", 2), ("trampas", 2), ("yunque", 2), ("pisoton", 2)),
    "ancla": (("barrido", 4), ("embestida", 3), ("bombas", 3), ("arena", 2), ("emboscada", 2), ("trampas", 1)),
    "desatado": (("combo", 3), ("embestida", 3), ("bombas", 2), ("emboscada", 2), ("finta", 2), ("arena", 2),
                 ("pisoton", 2), ("yunque", 1)),
}


def _giant_body(form, leg):
    """Cuerpo del Gigante (arte 64x80, SIN arma) para la forma pedida. leg: 0/1/2 cuadro de caminata."""
    key = ("giant", form, leg)
    if key in _art:
        return _art[key]
    a = pygame.Surface((64, 82), pygame.SRCALPHA)
    skin, skin2, skin3 = (232, 186, 148), (192, 142, 106), (250, 212, 178)
    beard, beard2 = (238, 234, 222), (186, 180, 168)
    # piernas y botas (cuadro de caminata)
    lo = (0, -2, 2)[leg]
    for lx, dy in ((18, lo), (36, -lo)):
        pants = (88, 60, 40) if form != "ancla" else (70, 72, 84)
        pygame.draw.rect(a, pants, (lx, 62 + dy, 11, 12))
        pygame.draw.rect(a, shade(pants, -22), (lx + 8, 62 + dy, 3, 12))
        pygame.draw.rect(a, (46, 30, 22), (lx - 2, 72 + dy, 15, 7))
        pygame.draw.rect(a, (70, 48, 34), (lx - 2, 72 + dy, 15, 2))
    # torso
    if form == "mazo":
        pygame.draw.rect(a, (62, 120, 58), (12, 40, 40, 22))            # tunica verde
        pygame.draw.rect(a, (38, 80, 38), (44, 40, 8, 22))
        pygame.draw.rect(a, (96, 66, 40), (18, 46, 4, 16)); pygame.draw.rect(a, (96, 66, 40), (42, 46, 4, 16))  # tiradores
        pygame.draw.rect(a, (110, 74, 44), (18, 52, 28, 10))             # peto de cuero
        pygame.draw.rect(a, (200, 170, 70), (20, 54, 3, 3)); pygame.draw.rect(a, (200, 170, 70), (41, 54, 3, 3))
    elif form == "ancla":
        pygame.draw.rect(a, (106, 110, 126), (12, 40, 40, 22))          # coraza de hierro
        pygame.draw.rect(a, (70, 72, 86), (44, 40, 8, 22))
        pygame.draw.rect(a, (150, 156, 172), (14, 42, 26, 3))
        for rx in (16, 26, 36, 46):
            a.set_at((rx, 58), (200, 204, 214))
        for sx_ in (6, 50):                                              # hombreras con pinchos
            pygame.draw.rect(a, (80, 82, 96), (sx_, 36, 10, 8))
            for k in range(3):
                a.set_at((sx_ + 2 + k * 3, 35), (220, 224, 232)); a.set_at((sx_ + 2 + k * 3, 34), (220, 224, 232))
    else:                                                                # desatado: panza al aire con cicatrices
        pygame.draw.rect(a, skin, (12, 40, 40, 22))
        pygame.draw.rect(a, skin2, (44, 40, 8, 22))
        pygame.draw.rect(a, skin3, (16, 42, 14, 4))
        for i in range(8):                                               # cicatrices cruzadas
            a.set_at((20 + i, 48 + i // 2), (170, 70, 70)); a.set_at((38 - i, 50 + i // 2), (170, 70, 70))
        a.set_at((32, 56), skin2)
    pygame.draw.rect(a, (60, 38, 24), (12, 60, 40, 4))                   # cinturon
    pygame.draw.rect(a, (232, 192, 72), (29, 60, 6, 4))
    # brazos (el derecho sostiene el arma: mano en (56, 58))
    arm = skin if form == "desatado" else ((62, 120, 58) if form == "mazo" else (90, 92, 106))
    pygame.draw.rect(a, arm, (4, 42, 8, 16)); pygame.draw.rect(a, arm, (52, 42, 8, 14))
    pygame.draw.rect(a, skin, (3, 56, 9, 7)); pygame.draw.rect(a, skin, (52, 54, 9, 7))
    pygame.draw.rect(a, skin2, (3, 61, 9, 2)); pygame.draw.rect(a, skin2, (52, 59, 9, 2))
    # cabeza
    pygame.draw.rect(a, skin, (18, 20, 28, 16))
    pygame.draw.rect(a, skin2, (40, 20, 6, 16))
    eye = (255, 60, 40) if form == "desatado" else (30, 18, 16)
    pygame.draw.rect(a, (60, 36, 26), (21, 24, 8, 2)); pygame.draw.rect(a, (60, 36, 26), (35, 24, 8, 2))   # cejas de furia
    a.set_at((22, 23), (60, 36, 26)); a.set_at((42, 23), (60, 36, 26))
    pygame.draw.rect(a, eye, (24, 27, 3, 3)); pygame.draw.rect(a, eye, (37, 27, 3, 3))
    pygame.draw.rect(a, (214, 120, 100), (29, 28, 6, 6))                 # narizota
    pygame.draw.rect(a, (240, 150, 130), (30, 28, 2, 2))
    # barba (trenzada en la forma ancla)
    for y in range(33, 58):
        hw = int(16 - max(0, y - 44) * 0.7)
        for x in range(32 - hw, 32 + hw):
            c = beard if x < 32 + hw // 2 else beard2
            if x % 4 == 1 and y % 3 == 0:                               # mechones verticales
                c = beard2
            a.set_at((x, y), c)
    pygame.draw.rect(a, (120, 40, 40), (27, 36, 10, 3))                  # boca abierta gritando
    pygame.draw.rect(a, (240, 240, 230), (28, 36, 8, 1))
    if form == "ancla":
        for y in range(50, 60, 3):
            pygame.draw.rect(a, (200, 170, 70), (30, y, 4, 1))           # anillos de la trenza
    # sombrero segun la forma
    if form == "mazo":
        _cone_roof(a, 32, 20, 18, 20)                                    # gorro rojo gigante
    elif form == "ancla":
        pygame.draw.ellipse(a, (106, 110, 126), (16, 8, 32, 18))         # casco vikingo
        pygame.draw.rect(a, (150, 156, 172), (18, 12, 22, 3))
        pygame.draw.rect(a, (70, 72, 86), (16, 17, 32, 4))
        for sgn in (-1, 1):                                              # cuernos
            for i in range(9):
                a.set_at((32 + sgn * (16 + i // 2), 15 - i), (236, 226, 196))
                a.set_at((32 + sgn * (17 + i // 2), 15 - i), (196, 182, 150))
    else:
        pygame.draw.rect(a, skin, (20, 14, 24, 7))                       # pelado con vincha roja
        pygame.draw.rect(a, (200, 30, 36), (18, 18, 28, 3))
        pygame.draw.rect(a, (200, 30, 36), (44, 19, 4, 6))
        pygame.draw.rect(a, skin3, (24, 15, 8, 2))
    outline_art(a)
    _art[key] = px_up(a)
    return _art[key]


def _giant_weapon(form):
    """Arma (arte, vertical, la mano abajo). Devuelve (superficie x PX, pivote en px)."""
    key = ("gwpn", form)
    if key in _art:
        return _art[key]
    if form == "mazo":                                                   # mazo de madera con zunchos
        a = pygame.Surface((26, 52), pygame.SRCALPHA)
        pygame.draw.rect(a, WOOD[1], (11, 12, 4, 40))
        pygame.draw.rect(a, WOOD[0], (13, 12, 2, 40))
        pygame.draw.rect(a, WOOD[2], (1, 0, 24, 15))
        pygame.draw.rect(a, WOOD[1], (17, 0, 8, 15))
        for x in (5, 19):
            pygame.draw.rect(a, IRON, (x, 0, 3, 15))
        pygame.draw.rect(a, (150, 30, 34), (8, 5, 3, 3))                 # mancha de sangre
        piv = (13, 46)
    elif form == "ancla":                                                # ancla con cadena
        a = pygame.Surface((30, 54), pygame.SRCALPHA)
        for y in range(28, 54, 4):
            pygame.draw.rect(a, (120, 124, 140), (13, y, 4, 3))
        pygame.draw.rect(a, (70, 72, 86), (13, 4, 4, 26))
        pygame.draw.rect(a, (70, 72, 86), (7, 7, 16, 3))
        pygame.draw.circle(a, (70, 72, 86), (15, 3), 3, 1)
        for i in range(10):                                              # brazos curvos
            a.set_at((5 + i // 2, 26 - i), (90, 94, 108)); a.set_at((25 - i // 2, 26 - i), (90, 94, 108))
        pygame.draw.rect(a, (90, 94, 108), (5, 26, 20, 3))
        pygame.draw.rect(a, (180, 186, 200), (3, 18, 3, 3)); pygame.draw.rect(a, (180, 186, 200), (24, 18, 3, 3))
        piv = (15, 50)
    else:                                                                # desatado: puño con nudillera
        a = pygame.Surface((14, 14), pygame.SRCALPHA)
        pygame.draw.rect(a, (232, 186, 148), (1, 2, 12, 11))
        pygame.draw.rect(a, (192, 142, 106), (1, 10, 12, 3))
        pygame.draw.rect(a, (180, 186, 200), (1, 2, 12, 3))
        for i in range(4):
            a.set_at((2 + i * 3, 1), (230, 232, 240))
        piv = (7, 12)
    outline_art(a)
    res = (px_up(a), (piv[0] * PX, piv[1] * PX))
    _art[key] = res
    return res


class GnomeGiant:
    """EL GIGANTE GNOMO (jefe de la arena). Muchisima vida y daño. Pelea SUCIO y cambia de FORMA en cada fase,
    en un orden al azar, con ataques al azar (con peso) y pausas de duracion aleatoria (ritmo impredecible)."""
    kind = "gigante"
    minion = False
    bossbar = "GIGANTE GNOMO"
    r = 30

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.maxhp = self.hp = 3800.0 + 140.0 * G.level
        self.dmg = 34 + 2.2 * G.level
        self.alive = True
        self.dying = False
        self.invulnerable = False
        self.stun = 0.0; self.slow_t = 0.0; self.burn = 0.0; self.flash = 0.0
        self.facing = -1
        self.forms = list(GIANT_FORMS)
        random.shuffle(self.forms)                                       # orden de formas AL AZAR
        self.phase = 1
        self.form = self.forms[0]
        self.state, self.st = "intro", 1.4
        self.move = None
        self.last = None
        self.frenzy = 0.0                                               # rachas de furia: todo mas rapido
        self.walk = 0.0
        self.wa = -60.0                                                  # angulo del arma
        self.combo = 0
        self.dir = (0.0, 1.0)
        self.vis_h = 150
        self.sx = self.sy = 1.0
        self.morph = 0.0

    # --- interfaz de enemigo
    def ignite(self, dps, secs):
        self.burn = min(secs, 1.5)                                       # se apaga solo: casi inmune al fuego

    def hurt(self, w, amount, crit, dx, dy):
        if self.invulnerable or self.dying or self.state in ("intro", "morph"):
            return
        self.hp -= amount
        self.flash = 0.12
        ph = 1 if self.hp > self.maxhp * 0.66 else (2 if self.hp > self.maxhp * 0.33 else 3)
        if ph != self.phase and self.hp > 0:
            self.phase = ph
            self.form = self.forms[ph - 1]
            self.state, self.st = "morph", 1.6                         # CAMBIO DE FORMA
            self.morph = 1.6
            w.fx.append(Ring(self.x, self.y, 220, (255, 80, 50), 0.8, 8))
            w.fx.append(Banner(self.x, self.y - 190, "¡%s!" % ("FASE %d" % ph), (255, 120, 80)))
            for _ in range(16):
                w.fx.append(Puff(self.x + random.uniform(-50, 50), self.y - random.uniform(0, 120), (90, 80, 76)))
            w.game.shake(10, 0.6)
            sfx("boss")
        if self.hp <= 0:
            self.hp = 1
            self.dying = True
            self.alive = False
            w.on_boss_dead(self)

    def update(self, dt, w):
        self.flash -= dt
        self.burn = max(0.0, self.burn - dt)
        self.stun = 0.0                                                  # no se lo aturde
        self.slow_t = max(0.0, self.slow_t - dt)
        self.frenzy = max(0.0, self.frenzy - dt)
        self.morph = max(0.0, self.morph - dt)
        p = w.player
        if self.dying or not p.alive:
            return
        sp_k = (1.55 if self.frenzy > 0 else 1.0) * (0.6 if self.slow_t > 0 else 1.0)
        self.st -= dt * sp_k
        d = dist(self.x, self.y, p.x, p.y)
        nx, ny = norm(p.x - self.x, p.y - self.y)
        if abs(nx) > 0.15 and self.state in ("walk", "intro"):
            self.facing = 1 if nx > 0 else -1
        getattr(self, "s_" + self.state)(dt, w, p, d, nx, ny, sp_k)
        # animacion del arma hacia su objetivo
        tgt = getattr(self, "wtgt", -60.0)
        self.wa += (tgt - self.wa) * min(1.0, dt * getattr(self, "wk", 10.0))
        k = 1 - math.exp(-dt * 16)
        self.sx += (getattr(self, "tsx", 1.0) - self.sx) * k
        self.sy += (getattr(self, "tsy", 1.0) - self.sy) * k

    # --- estados
    def _pose(self, wa, k=10.0, sx=1.0, sy=1.0):
        self.wtgt, self.wk, self.tsx, self.tsy = wa, k, sx, sy

    def s_intro(self, dt, w, p, d, nx, ny, k):
        self._pose(-150, 6, 1.06, 0.94)
        if self.st <= 0:
            self.state, self.st = "walk", 0.8

    def s_morph(self, dt, w, p, d, nx, ny, k):
        self._pose(-120, 8, 1.0 + 0.08 * math.sin(self.st * 30), 1.0)
        if self.st <= 0:
            self.state, self.st = "walk", random.uniform(0.3, 0.9)
            w.fx.append(Banner(self.x, self.y - 170, "GIGANTE %s" % FORM_NAME[self.form].upper(), (255, 200, 120)))

    def s_walk(self, dt, w, p, d, nx, ny, k):
        spd = (70 + 16 * self.phase) * k
        if d > 70:
            ox, oy = self.x, self.y
            w.move(self, nx * spd * dt, ny * spd * dt)
            self.walk += dist(ox, oy, self.x, self.y) * 0.08
        self._pose(-60 + math.sin(self.walk) * 8, 8)
        if self.st <= 0:
            self.choose(w, p, d, nx, ny)

    def choose(self, w, p, d, nx, ny):
        pool = [(m, wt) for m, wt in GIANT_MOVES[self.form] if m != self.last]
        if d > 330:                                                      # lejos: prefiere lo que llega lejos
            pool = [(m, wt * (2 if m in ("arena", "yunque", "bombas", "embestida", "trampas", "emboscada") else 1)) for m, wt in pool]
        elif d < 140:
            pool = [(m, wt * (2 if m in ("golpe", "barrido", "finta", "combo", "pisoton") else 1)) for m, wt in pool]
        if sum(1 for e in w.enemies if e is not self and e.alive) >= 3:
            pool = [(m, wt) for m, wt in pool if m != "emboscada"]
        tot = sum(wt for _, wt in pool)
        r = random.uniform(0, tot)
        for m, wt in pool:
            r -= wt
            if r <= 0:
                break
        self.last = self.move = m
        self.dir = (nx, ny)
        self.target = (p.x, p.y)
        if random.random() < 0.18 + 0.08 * self.phase:                  # CAMBIO DE RITMO: racha de furia
            self.frenzy = random.uniform(2.0, 3.5)
            w.fx.append(DmgText(self.x, self.y - 170, "¡FURIA!", False, (255, 90, 60)))
        wind = {"golpe": 0.75, "arena": 0.35, "finta": 0.9, "trampas": 0.5, "yunque": 0.55, "pisoton": 0.8,
                "barrido": 0.8, "embestida": 0.6, "bombas": 0.5, "emboscada": 0.6, "combo": 0.45}[m]
        self.state, self.st = "wind", wind * random.uniform(0.75, 1.25)
        if m in ("golpe", "combo"):
            w.fx.append(Warn(self.x + nx * 70, self.y + ny * 70, 92, self.st))
        elif m == "pisoton":
            w.fx.append(Warn(self.x, self.y, 200, self.st))
        elif m == "barrido":
            w.fx.append(Warn(self.x, self.y, 150, self.st))
        elif m == "embestida":
            w.fx.append(Warn(self.x, self.y, 40, self.st))
        elif m == "emboscada":
            w.fx.append(DmgText(self.x, self.y - 170, "*silbido*", False, (230, 230, 240)))
            sfx("horn")

    def s_wind(self, dt, w, p, d, nx, ny, k):
        m = self.move
        if m in ("golpe", "combo", "finta"):
            self._pose(-160, 9, 1.08, 0.92)
        elif m == "barrido":
            self._pose(-60 - 140 * self.facing, 6, 1.05, 0.95)
        elif m == "embestida":
            self._pose(20 * self.facing, 8, 1.12, 0.88)
            self.dir = norm(p.x - self.x, p.y - self.y)                 # apunta hasta el ultimo momento
        elif m == "pisoton":
            self._pose(-90, 6, 0.92, 1.12)
        else:
            self._pose(-130, 10, 1.04, 0.96)
        if self.st > 0:
            return
        getattr(self, "a_" + m)(w, p)

    def s_rest(self, dt, w, p, d, nx, ny, k):
        if self.st <= 0:
            self.state, self.st = "walk", random.uniform(0.2, 1.4) / max(1.0, self.phase * 0.7)   # pausa irregular

    def s_dash(self, dt, w, p, d, nx, ny, k):
        self._pose(30 * self.facing, 10, 1.14, 0.88)
        sp = 520 * k
        ox, oy = self.x, self.y
        w.move(self, self.dir[0] * sp * dt, self.dir[1] * sp * dt)
        if random.random() < dt * 30:
            w.fx.append(Puff(self.x, self.y - 2))
        if not getattr(self, "dash_hit", False) and dist(self.x, self.y, p.x, p.y) < self.r + p.r + 10:
            self.dash_hit = True
            p.hurt(w, self.dmg * 1.2, *self.dir)
            w.game.shake(8, 0.3)
        if self.st <= 0 or dist(ox, oy, self.x, self.y) < sp * dt * 0.3:   # choco contra la pared: se aturde un poco
            if self.st > 0:
                w.game.shake(9, 0.3)
                sfx("quake")
                w.fx.append(Ring(self.x, self.y, 70, (220, 200, 160), 0.3, 4))
            self.state, self.st = "rest", 0.9

    def s_combo(self, dt, w, p, d, nx, ny, k):
        if self.st <= 0:
            if self.combo > 0:
                self.dir = norm(p.x - self.x, p.y - self.y)
                w.fx.append(Warn(self.x + self.dir[0] * 70, self.y + self.dir[1] * 70, 92, 0.32))
                self._pose(-160, 14, 1.08, 0.92)
                self.state, self.st, self.move = "wind", 0.32, "combo"
            else:
                self.state, self.st = "rest", 0.8

    # --- golpes
    def _slam_at(self, w, p, ix, iy, rad, dmg):
        self._pose(40, 30, 0.9, 1.1)
        w.fx.append(Ring(ix, iy, rad, (255, 140, 70), 0.3, 6))
        for _ in range(int(12 * S.quality_k()) + 4):
            w.fx.append(Debris(ix, iy, 220))
        w.game.shake(8, 0.3)
        sfx("quake")
        if dist(ix, iy, p.x, p.y) < rad + p.r:
            p.hurt(w, dmg, *norm(p.x - ix, p.y - iy))

    def a_golpe(self, w, p):
        self._slam_at(w, p, self.x + self.dir[0] * 70, self.y + self.dir[1] * 70, 92, self.dmg * 1.4)
        self.state, self.st = "rest", 1.0

    def a_combo(self, w, p):
        if self.combo <= 0:
            self.combo = 3
        self._slam_at(w, p, self.x + self.dir[0] * 70, self.y + self.dir[1] * 70, 92, self.dmg)
        self.combo -= 1
        self.state, self.st = "combo", 0.12

    def a_finta(self, w, p):
        """FINTA: levanta el arma... y NO pega. Si te acercaste a esquivar, te mete una PATADA BAJA."""
        w.fx.append(DmgText(self.x, self.y - 170, "¡Je!", False, (255, 220, 120)))
        self._pose(-60, 14)
        if dist(self.x, self.y, p.x, p.y) < 130:
            n = norm(p.x - self.x, p.y - self.y)
            w.fx.append(DmgText(p.x, p.y - 60, "¡Patada baja!", False, (255, 110, 80)))
            p.hurt(w, self.dmg * 0.9, *n)
            w.fx.append(Ring(p.x, p.y, 30, (255, 200, 160), 0.2, 3))
            sfx("crit")
            self.state, self.st = "rest", 0.5
        else:                                                            # nadie cayo: golpe de verdad, rapidisimo
            self.dir = norm(p.x - self.x, p.y - self.y)
            w.fx.append(Warn(self.x + self.dir[0] * 70, self.y + self.dir[1] * 70, 92, 0.22))
            self.move = "golpe"
            self.state, self.st = "wind", 0.22

    def a_arena(self, w, p):
        """Le tira ARENA a los ojos: si te pega, se te nubla la vista unos segundos."""
        n = norm(p.x - self.x, p.y - self.y)
        for i in (-1, 0, 1):
            a = math.atan2(n[1], n[0]) + i * 0.14
            pr = Proj(self.x, self.y, math.cos(a), math.sin(a), 330, self.dmg * 0.3, False, "sand", 12, 1.3, h=60)
            pr.owner = self
            w.projs.append(pr)
        sfx("swing")
        self.state, self.st = "rest", 0.7

    def a_trampas(self, w, p):
        n = 3 + self.phase
        for i in range(n):
            a = random.uniform(0, TAU)
            r = random.uniform(40, 150)
            tx, ty = w.free_spot(p.x + math.cos(a) * r, p.y + math.sin(a) * r, 12)
            w.hazards.append(BearTrap(tx, ty, self.dmg * 0.6))
        w.fx.append(DmgText(self.x, self.y - 170, "¡Cuidado dónde pisás!", False, (255, 200, 120)))
        sfx("swing")
        self.state, self.st = "rest", 0.6

    def a_yunque(self, w, p):
        n = 1 if self.phase == 1 else 3
        base = math.atan2(p.y - self.y, p.x - self.x)
        for i in range(n):
            a = base + (i - (n - 1) / 2) * 0.3
            pr = Proj(self.x, self.y, math.cos(a), math.sin(a), 290, self.dmg * 1.1, False, "anvil", 16, 2.4, h=80)
            pr.owner = self
            w.projs.append(pr)
        sfx("shoot")
        self.state, self.st = "rest", 0.8

    def a_bombas(self, w, p):
        n = 2 + self.phase
        for i in range(n):
            tx = p.x + random.uniform(-110, 110)
            ty = p.y + random.uniform(-90, 90)
            tx, ty = w.free_spot(tx, ty, 8)
            w.hazards.append(Bomb(self.x, self.y - 60, tx, ty, self.dmg * 0.9, 0.6 + i * 0.12, 0.85))
        sfx("swing")
        self.state, self.st = "rest", 0.7

    def a_pisoton(self, w, p):
        w.fx.append(Ring(self.x, self.y, 200, (255, 200, 90), 0.6, 8))
        w.game.shake(12, 0.5)
        sfx("quake")
        for _ in range(int(20 * S.quality_k()) + 6):
            w.fx.append(Debris(self.x, self.y, 320))
        if dist(self.x, self.y, p.x, p.y) < 200 + p.r:
            p.hurt(w, self.dmg, *norm(p.x - self.x, p.y - self.y))
        self.state, self.st = "rest", 1.0

    def a_barrido(self, w, p):
        """Revolea el ancla (o el mazo) en circulo: todo lo de alrededor recibe."""
        w.fx.append(Ring(self.x, self.y - 40, 150, (200, 210, 230), 0.4, 6))
        self._pose(-60 + 300 * self.facing, 18)
        sfx("swing")
        if dist(self.x, self.y, p.x, p.y) < 150 + p.r:
            p.hurt(w, self.dmg * 1.2, *norm(p.x - self.x, p.y - self.y))
        self.state, self.st = "rest", 0.9

    def a_embestida(self, w, p):
        self.dash_hit = False
        sfx("boss")
        self.state, self.st = "dash", 0.9

    def a_emboscada(self, w, p):
        """EMBOSCADA: gnomos saltan de las gradas (2 a 4, segun la fase)."""
        n = 1 + self.phase
        spots = getattr(w, "ambush_spots", [(self.x, self.y - 200)])
        for i in range(n):
            sx, sy = random.choice(spots)
            kind = random.choice(("gnomo", "gnomo", "gnomo_honda"))
            m = Mob(kind, sx + random.uniform(-30, 30), sy, 8, True)
            w.enemies.append(m)
            for _ in range(4):
                w.fx.append(Puff(m.x, m.y - 4))
        w.fx.append(DmgText(self.x, self.y - 170, "¡AHORA, MUCHACHOS!", False, (255, 220, 120)))
        self.state, self.st = "rest", 0.6

    # --- dibujo
    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        leg = 0 if self.state not in ("walk", "dash") else (1 if math.sin(self.walk * 1.6) > 0 else 2)
        body = _giant_body(self.form, leg)
        if self.facing > 0:
            body = _flip_cached(body)
        bw, bh = body.get_size()
        sw, sh = int(bw * self.sx), int(bh * self.sy)
        if (sw, sh) != (bw, bh):
            body = pygame.transform.scale(body, (sw, sh))
        if self.flash > 0:
            body = _white(body)
        elif self.frenzy > 0 and int(pygame.time.get_ticks() / 90) % 2:
            body = _red(body)
        shadow(s, x - 58, y - 12, 116, 22)
        bx, by = round(x - sw / 2), round(y - sh + 6)
        # arma detras/delante segun el lado
        wsurf, piv = _giant_weapon(self.form)
        hx = x + (24 * PX if self.facing > 0 else -24 * PX) * self.sx
        hy = y - (82 - 58) * PX * self.sy - 4
        ang = self.wa if self.facing > 0 else 180 - self.wa
        rot = pygame.transform.rotate(wsurf, -(ang + 90))
        # pivote rotado
        cx_, cy_ = wsurf.get_width() / 2, wsurf.get_height() / 2
        vx, vy = piv[0] - cx_, piv[1] - cy_
        r_ = math.radians(ang + 90)
        rx, ry = vx * math.cos(r_) - vy * math.sin(r_), vx * math.sin(r_) + vy * math.cos(r_)
        wpos = (round(hx - rot.get_width() / 2 - rx), round(hy - rot.get_height() / 2 - ry))
        s.blit(body, (bx, by))
        s.blit(rot, wpos)
        if self.morph > 0:                                               # humo del cambio de forma
            k = self.morph / 1.6
            for i in range(6):
                a = i * 1.05 + self.morph * 4
                pygame.draw.rect(s, (110, 100, 96), (round(x + math.cos(a) * 50 * (1 - k)) - 8,
                                                     round(y - 70 + math.sin(a) * 40) - 8, 16, 16))


_fx_cache = {}


def _flip_cached(sf):
    k = ("f", id(sf))
    if k not in _fx_cache:
        _fx_cache[k] = pygame.transform.flip(sf, True, False)
    return _fx_cache[k]


def _tinted(sf, col, tag):
    k = (tag, id(sf), sf.get_size())
    r = _fx_cache.get(k)
    if r is None:
        r = sf.copy()
        try:
            r.fill((*col, 0), special_flags=pygame.BLEND_RGBA_MAX)      # silueta del color (conserva el alfa)
        except Exception:
            pass
        if len(_fx_cache) > 200:
            _fx_cache.clear()
        _fx_cache[k] = r
    return r


def _white(sf):
    return _tinted(sf, (255, 255, 255), "w")


def _red(sf):
    r = _tinted(sf, (255, 60, 40), "r")
    out = sf.copy()
    r2 = r.copy()
    r2.set_alpha(110)
    out.blit(r2, (0, 0))
    return out


# =====================================================================  LA FORTALEZA (interior: calabozo)
CELL = 32
# salas y pasillos en celdas de 32 px: (x, y, ancho, alto). Los pasillos se meten 1 celda dentro de las salas.
ROOMS = {
    "entrada": (31, 43, 13, 10),
    "cuartel": (26, 23, 23, 12),
    "armeria": (3, 20, 12, 15),
    "tesoro": (59, 20, 13, 15),
    "salon": (24, 4, 27, 10),
    "arena": (51, 38, 22, 15),
}
HALLS = ((36, 34, 3, 10), (14, 27, 13, 3), (48, 27, 12, 3), (36, 13, 3, 11))
# enemigos que salen al entrar por primera vez a cada sala
ROOM_MOBS = {
    "cuartel": ("gnomo_guardia", "gnomo_guardia", "gnomo", "gnomo", "gnomo_honda"),
    "armeria": ("gnomo_honda", "gnomo_honda", "gnomo_honda", "gnomo_guardia", "gnomo"),
    "tesoro": ("gnomo_guardia", "gnomo_guardia", "gnomo", "gnomo", "gnomo", "gnomo_honda"),
}
# cofres: (sala, x en celdas, y en celdas, oro, cuantos objetos buenos)
CHESTS = (("cuartel", 47, 24, 160, 1), ("armeria", 4, 21, 220, 2), ("tesoro", 70, 21, 320, 3))
# COLUMNAS de 2x2 celdas (esquina de arriba a la izquierda). Son PARED en la grilla: se dibujan y colisionan con
# la MISMA celda (capitel arriba, fuste abajo) -> nada invisible ni falso. Dejan libre el pasillo central (x 35..39)
# y los pasillos laterales del cuartel (y 27..29).
PILLARS = ((32, 45), (41, 45), (32, 48), (41, 48),                        # vestibulo
           (29, 24), (44, 24), (29, 31), (44, 31),                        # cuartel
           (6, 23), (11, 23), (6, 31), (11, 31),                          # armeria
           (62, 23), (67, 24), (62, 31), (67, 31),                        # tesoro
           (27, 7), (31, 7), (43, 7), (47, 7), (27, 10), (31, 10), (43, 10), (47, 10))   # Gran Salon
FIRE_PILLARS = set(PILLARS[-8:])                                          # en el Gran Salon arden braseros arriba
CARPET = (36, 4, 3, 48)                                                  # alfombra roja: vestibulo -> Gran Salon (celdas)
THRONE = (36, 1)                                                        # trono tallado en la pared del Gran Salon


def room_px(name):
    x, y, w, h = ROOMS[name]
    return x * CELL, y * CELL, w * CELL, h * CELL


class Fortress:
    """Marcador para importar sin ciclos (la clase real se arma en make_fortress_class con World)."""


def make_fortress_class(World, Obj, Elgomez):
    class FortressZone(World):
        """Interior de la fortaleza gnoma: calabozo de salas con paredes de ladrillo, antorchas, cofres y la ARENA."""
        name = "fortaleza"
        W, H = 2400, 1792
        SPAWN = (1200, 1640)

        def build(self):
            gw, gh = self.W // CELL, self.H // CELL
            self.floor = [[False] * gw for _ in range(gh)]
            for (x, y, w, h) in list(ROOMS.values()) + list(HALLS):
                for cy in range(y, y + h):
                    for cx in range(x, x + w):
                        if 0 <= cx < gw and 0 <= cy < gh:
                            self.floor[cy][cx] = True
            for (px_, py_) in PILLARS:                                   # columnas: pared real de 2x2 celdas
                for cy in (py_, py_ + 1):
                    for cx in (px_, px_ + 1):
                        self.floor[cy][cx] = False
            self.gw, self.gh = gw, gh
            self.hazards = []
            self.seen_rooms = set(G.flags.get("fort_rooms", []))
            self.lights = []
            self.torches = []
            for cy in range(1, gh - 1):                                  # antorchas en las caras de pared
                for cx in range(gw):
                    if not self.floor[cy][cx] and self.floor[cy + 1][cx] and (cx * 7 + cy * 3) % 5 == 0 and \
                            not (self._room_at(cx * CELL + 16, (cy + 1) * CELL + 16) == "arena") and \
                            not self.floor[cy - 1][cx] and not (THRONE[0] <= cx <= THRONE[0] + 2 and cy <= THRONE[1] + 2):
                        tx, ty = cx * CELL + 16, cy * CELL + 12
                        self.torches.append((tx, ty))
                        self.lights.append((tx, ty + 30, 150, (255, 170, 80)))
            for (px_, py_) in FIRE_PILLARS:                              # braseros del Gran Salon
                self.lights.append((px_ * CELL + CELL, py_ * CELL + 20, 170, (255, 150, 70)))
            ax, ay, aw, ah = room_px("arena")
            self.lights += [(ax + aw * 0.25, ay + ah * 0.5, 260, (255, 160, 90)), (ax + aw * 0.75, ay + ah * 0.5, 260, (255, 160, 90))]
            self.ambush_spots = [(ax + 80 + i * (aw - 160) / 4.0, ay + 40) for i in range(5)]
            opened = set(G.flags.get("fort_chests", []))
            for i, (rm, cx, cy, gold, n) in enumerate(CHESTS):
                if i in opened:
                    continue
                o = Obj(cx * CELL + 16, cy * CELL + 26, None, 0, "E: Abrir cofre", None, 55, draw_fn=self.draw_chest)
                o.idx, o.gold, o.n = i, gold, n
                o.fn = lambda g, o=o: self.open_chest(g, o)
                self.add(o)
            ex, ey, ew, eh = room_px("entrada")                          # salida al continente (abajo de la entrada)
            out = Obj(ex + ew // 2, ey + eh - 24, None, 0, "E: Salir de la fortaleza",
                      lambda g: g.story.leave_fortress(), 60, draw_fn=self.draw_door)
            self.add(out)
            if G.flags.get("giant_dead"):
                self.add_arena_exit()
            self._ground = None
            self.crowd_t = 0.0
            if G.flags.get("fort_general"):
                self.seen_rooms.add("salon")

        # ---------------------------------------------------------- grilla y colision
        def _cell_floor(self, x, y):
            cx, cy = int(x // CELL), int(y // CELL)
            return 0 <= cx < self.gw and 0 <= cy < self.gh and self.floor[cy][cx]

        def extra_block(self, x, y, r):
            rr = r * 0.8
            for dx, dy in ((-rr, 0), (rr, 0), (0, -rr * 0.5), (0, rr * 0.5), (0, 0)):
                if not self._cell_floor(x + dx, y + dy):
                    return True
            return False

        def _room_at(self, x, y):
            for n, (rx, ry, rw, rh) in ROOMS.items():
                if rx * CELL <= x < (rx + rw) * CELL and ry * CELL <= y < (ry + rh) * CELL:
                    return n
            return None

        def surface_at(self, x, y):
            return "arena" if self._room_at(x, y) == "arena" else "piedra"

        # ---------------------------------------------------------- dibujo del suelo (cacheado entero)
        def ground(self):
            if self._ground is not None:
                return self._ground
            gw, gh = self.gw, self.gh
            a = pygame.Surface((self.W // PX, self.H // PX))
            a.fill((14, 11, 16))
            C = CELL // PX                                               # 16 px de arte por celda
            rnd = random.Random(77)
            for cy in range(gh):
                for cx in range(gw):
                    x0, y0 = cx * C, cy * C
                    if self.floor[cy][cx]:
                        if self._room_at(cx * CELL + 1, cy * CELL + 1) == "arena":
                            pygame.draw.rect(a, (176, 146, 98), (x0, y0, C, C))       # arena de la ARENA
                            for _ in range(6):
                                a.set_at((x0 + rnd.randrange(C), y0 + rnd.randrange(C)), rnd.choice(((160, 130, 86), (196, 166, 116))))
                            if rnd.random() < 0.05:
                                pygame.draw.rect(a, (120, 30, 30), (x0 + rnd.randrange(10), y0 + rnd.randrange(10), 4, 2))
                            continue
                        base = rnd.choice(((74, 72, 84), (80, 78, 90), (68, 66, 78)))
                        for ty in (0, 8):                                # losas de 8x8 con junta
                            for tx in (0, 8):
                                c = shade(base, rnd.randint(-6, 6))
                                pygame.draw.rect(a, c, (x0 + tx, y0 + ty, 8, 8))
                                pygame.draw.rect(a, shade(c, 12), (x0 + tx, y0 + ty, 7, 1))
                                pygame.draw.rect(a, (44, 42, 52), (x0 + tx + 7, y0 + ty, 1, 8))
                                pygame.draw.rect(a, (44, 42, 52), (x0 + tx, y0 + ty + 7, 8, 1))
                        if rnd.random() < 0.08:                          # grietas y musgo
                            for i in range(5):
                                a.set_at((x0 + 3 + i, y0 + 5 + (i % 2)), (40, 38, 46))
                        if rnd.random() < 0.05:
                            a.set_at((x0 + rnd.randrange(C), y0 + rnd.randrange(C)), (70, 104, 60))
                        if not self.floor[cy - 1][cx]:                   # sombra de la pared de arriba
                            pygame.draw.rect(a, (40, 36, 46), (x0, y0, C, 3))
                    else:
                        below = cy + 1 < gh and self.floor[cy + 1][cx]
                        below2 = cy + 2 < gh and self.floor[cy + 2][cx] and not below
                        if below:                                        # CARA de la pared (ladrillos con luz)
                            _bricks(a, x0, y0, C, C, cx * 31 + cy, moss=True)
                            if cx % 4 == 0:                              # contrafuerte cada 4 celdas
                                pygame.draw.rect(a, STONE[0], (x0, y0, 2, C))
                                pygame.draw.rect(a, STONE[3], (x0 + 2, y0, 1, C))
                        elif below2:                                     # cara ALTA (muros de 2 celdas: epico)
                            _bricks(a, x0, y0, C, C, cx * 17 + cy * 5, moss=False)
                            pygame.draw.rect(a, (30, 26, 36), (x0, y0, C, 2))       # cornisa
                            pygame.draw.rect(a, STONE[3], (x0, y0 + 2, C, 1))
                            if cx % 4 == 0:
                                pygame.draw.rect(a, STONE[0], (x0, y0, 2, C))
                                pygame.draw.rect(a, STONE[3], (x0 + 2, y0, 1, C))
                        else:                                            # tope de la pared
                            pygame.draw.rect(a, (34, 30, 42), (x0, y0, C, C))
                            if (cx + cy) % 3 == 0:
                                a.set_at((x0 + 5, y0 + 7), (44, 40, 54))
                            for dx_, side in ((-1, (x0, y0, 1, C)), (1, (x0 + C - 1, y0, 1, C))):
                                if 0 <= cx + dx_ < gw and self.floor[cy][cx + dx_]:
                                    pygame.draw.rect(a, (70, 64, 84), side)
                            if cy - 1 >= 0 and self.floor[cy - 1][cx]:
                                pygame.draw.rect(a, (70, 64, 84), (x0, y0, C, 1))
            self._draw_carpet(a, C)
            self._draw_banners(a, C)
            self._draw_throne(a, C)
            for (px_, py_) in PILLARS:
                self._draw_pillar(a, px_ * C, py_ * C, C, (px_, py_) in FIRE_PILLARS)
            ax, ay, aw, ah = room_px("arena")                            # gradas de la arena (madera) arriba
            pygame.draw.rect(a, (70, 46, 28), (ax // PX, ay // PX - 14, aw // PX, 12))
            for x in range(ax // PX, (ax + aw) // PX, 6):
                pygame.draw.rect(a, (98, 66, 40), (x, ay // PX - 14, 5, 5))
            for tx, ty in self.torches:
                _torch(a, tx // PX, ty // PX)
            self._ground = px_up(a)
            return self._ground

        # ---------------------------------------------------------- decorado EPICO (todo sobre celdas ya resueltas)
        def _draw_carpet(self, a, C):
            """Alfombra roja con guarda dorada del vestibulo al Gran Salon (solo sobre PISO: nunca tapa paredes)."""
            cx0, cy0, cw, ch = CARPET
            x0, x1 = cx0 * C + 6, (cx0 + cw) * C - 6
            for cy in range(cy0, cy0 + ch):
                for cx in range(cx0, cx0 + cw):
                    if not (0 <= cy < self.gh and self.floor[cy][cx]):
                        continue
                    y0 = cy * C
                    lx, rx = max(x0, cx * C), min(x1, (cx + 1) * C)
                    if rx <= lx:
                        continue
                    pygame.draw.rect(a, (128, 22, 30), (lx, y0, rx - lx, C))
                    for yy in range(y0, y0 + C, 4):                       # trama del tejido
                        pygame.draw.rect(a, (112, 18, 26), (lx, yy, rx - lx, 1))
            for cy in range(cy0, cy0 + ch):                               # guardas doradas a los costados
                if 0 <= cy < self.gh and self.floor[cy][cx0 + 1]:
                    pygame.draw.rect(a, (214, 170, 66), (x0, cy * C, 2, C))
                    pygame.draw.rect(a, (214, 170, 66), (x1 - 2, cy * C, 2, C))
                    if cy % 2 == 0:                                       # rombos dorados en el centro
                        mx, my = (x0 + x1) // 2, cy * C + 8
                        for d in range(3):
                            pygame.draw.rect(a, (214, 170, 66), (mx - d, my - 2 + d, 1 + 2 * d, 1))
                            pygame.draw.rect(a, (214, 170, 66), (mx - d, my + 2 - d, 1 + 2 * d, 1))

        def _draw_banners(self, a, C):
            """Estandartes rojos del gorro dorado colgando de las caras de pared de las salas (cada 5 celdas)."""
            for cy in range(1, self.gh - 1):
                for cx in range(self.gw):
                    if self.floor[cy][cx] or not self.floor[cy + 1][cx] or (cx * 3 + cy) % 5 != 2:
                        continue
                    if self.floor[cy - 1][cx] or self._room_at(cx * CELL + 16, (cy + 1) * CELL + 16) in (None, "arena"):
                        continue                                          # solo en paredes de salas (no columnas)
                    if any(px_ <= cx <= px_ + 1 and py_ <= cy <= py_ + 1 for px_, py_ in PILLARS):
                        continue
                    _banner(a, cx * C, (cy - 1) * C + 4, 20)

        def _draw_throne(self, a, C):
            """TRONO del rey gnomo tallado en la pared del Gran Salon (cara alta + cara baja: no ocupa piso)."""
            tx, ty = THRONE[0] * C, THRONE[1] * C + 4
            w_ = 3 * C
            pygame.draw.rect(a, (20, 14, 18), (tx + 6, ty, w_ - 12, 2 * C + 12))
            pygame.draw.rect(a, (150, 24, 30), (tx + 8, ty + 2, w_ - 16, 2 * C + 8))          # respaldo
            pygame.draw.rect(a, (110, 14, 20), (tx + w_ - 14, ty + 2, 6, 2 * C + 8))
            pygame.draw.rect(a, (214, 170, 66), (tx + 8, ty + 2, w_ - 16, 2))               # marco dorado
            pygame.draw.rect(a, (214, 170, 66), (tx + 8, ty + 2, 2, 2 * C + 8))
            pygame.draw.rect(a, (214, 170, 66), (tx + w_ - 10, ty + 2, 2, 2 * C + 8))
            cxm = tx + w_ // 2                                                               # emblema: gorro
            for i in range(10):
                hw = i // 2
                pygame.draw.rect(a, (240, 200, 70), (cxm - hw, ty + 6 + i, 2 * hw + 1, 1))
            pygame.draw.rect(a, (240, 200, 70), (cxm - 6, ty + 16, 13, 2))
            pygame.draw.rect(a, (96, 64, 38), (tx + 4, ty + 2 * C - 2, w_ - 8, 8))            # asiento
            pygame.draw.rect(a, (126, 86, 52), (tx + 4, ty + 2 * C - 2, w_ - 8, 2))

        def _draw_pillar(self, a, x0, y0, C, fire):
            """COLUMNA de 2x2 celdas vista en 3/4: capitel (arriba, celda de pared) y fuste estriado (abajo)."""
            w_ = 2 * C
            pygame.draw.rect(a, (20, 16, 24), (x0, y0, w_, 2 * C))                           # contorno
            pygame.draw.rect(a, STONE[2], (x0 + 1, y0 + 1, w_ - 2, C - 2))                   # capitel (tope)
            pygame.draw.rect(a, STONE[3], (x0 + 1, y0 + 1, w_ - 2, 2))
            pygame.draw.rect(a, STONE[1], (x0 + 4, y0 + 4, w_ - 8, C - 9))
            pygame.draw.rect(a, STONE[0], (x0 + 1, y0 + C - 3, w_ - 2, 2))                   # abaco en sombra
            sx0 = x0 + 4                                                                      # fuste estriado
            pygame.draw.rect(a, STONE[1], (sx0, y0 + C - 1, w_ - 8, C - 2))
            for i, xx in enumerate(range(sx0, sx0 + w_ - 8, 4)):
                pygame.draw.rect(a, STONE[2] if i < 3 else STONE[0], (xx, y0 + C - 1, 2, C - 2))
            pygame.draw.rect(a, STONE[3], (sx0, y0 + C - 1, 1, C - 2))
            pygame.draw.rect(a, (40, 36, 48), (sx0 + w_ - 9, y0 + C - 1, 1, C - 2))
            pygame.draw.rect(a, STONE[2], (x0 + 1, y0 + 2 * C - 4, w_ - 2, 3))               # basa
            if fire:                                                                          # brasero encendido
                bx, by = x0 + C - 6, y0 + 4
                pygame.draw.rect(a, IRON, (bx, by + 4, 12, 4))
                pygame.draw.rect(a, (255, 150, 40), (bx + 2, by, 8, 4))
                pygame.draw.rect(a, (255, 220, 120), (bx + 4, by - 2, 4, 3))
                a.set_at((bx + 5, by - 4), (255, 240, 180))

        def draw_ground(self, s, ox, oy):
            s.fill((14, 11, 16))
            g = self.ground()
            s.blit(g, (max(0, -ox), max(0, -oy)), (max(0, ox), max(0, oy), W, H))

        def draw_back(self, s, ox, oy):
            ax, ay, aw, ah = room_px("arena")                            # publico de la arena: gnomos que saltan
            if -100 < ay - oy < H + 100 and G.flags.get("fort_general"):
                from .world import gnome_sprite                          # el MISMO gnomo de la aldea (estilo unico)
                t = self.t
                for i in range(int(aw // 34)):
                    x = ax + 17 + i * 34 - ox
                    jump = PX * 2 if math.sin(t * 6 + i * 1.7) > 0.3 else 0
                    sp = gnome_sprite(i * 3 + 1, 1 if jump else 0, i % 2 == 1)
                    y = ay - 8 - oy - jump
                    s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height()))
            for hz in self.hazards:
                hz.draw(s, ox, oy)

        def add_arena_exit(self):
            ax, ay, aw, ah = room_px("arena")
            o = Obj(ax + 40, ay + ah // 2, None, 0, "E: Volver al Gran Salón", lambda g: g.story.arena_back(), 60,
                    draw_fn=self.draw_door)
            self.add(o)
            return o

        def draw_door(self, s, x, y):
            pygame.draw.rect(s, (16, 10, 8), (x - 22, y - 8, 44, 10))
            pygame.draw.rect(s, (96, 64, 38), (x - 20, y - 6, 40, 6))
            for i in range(3):
                pygame.draw.rect(s, (255, 220, 120), (x - 3, y - 26 - i * 8 + int(math.sin(self.t * 4) * 2), 6, 4))

        def draw_chest(self, s, x, y):
            from .world import draw_chest_at
            draw_chest_at(s, x, y + 2, "fort")                   # cofre de la fortaleza en pixel art (hierro, gema roja)

        def open_chest(self, g, o):
            if o in self.objs:
                self.objs.remove(o)
            G.flags.setdefault("fort_chests", []).append(o.idx)
            pool = [k for k, v in D.ITEMS.items() if v["r"] in ("raro", "epico") and v["t"] in "warm" and v["c"] in ("", G.cls)]
            random.shuffle(pool)
            for i, k in enumerate(pool[:o.n]):
                self.drops.append(Drop(o.x - 20 + i * 20, o.y + 20, k))
            for i in range(5):
                self.drops.append(Drop(o.x + random.uniform(-20, 20), o.y + 16, "gold", o.gold // 5))
            self.drops.append(Drop(o.x, o.y + 24, "p5" if o.n >= 2 else "p1"))
            for i in range(6):
                self.drops.append(Drop(o.x, o.y + 10, "xp", 40 + 15 * o.n))
            sfx("coin")
            burst(self, o.x, o.y - 16, (255, 220, 90), 14, 160, 3, 0.6)
            g.notify("¡Cofre de la fortaleza! +%d de oro" % o.gold)
            return None

        # ---------------------------------------------------------- logica
        def tick(self, dt):
            p = self.player
            for hz in self.hazards:
                hz.update(dt, self)
            self.hazards = [h for h in self.hazards if h.alive]
            g = self.game
            if g.script_running or g.cinematic:
                return
            rm = self._room_at(p.x, p.y)
            if rm in ROOM_MOBS and rm not in self.seen_rooms:            # sala nueva: salen los gnomos
                self.seen_rooms.add(rm)
                G.flags["fort_rooms"] = sorted(self.seen_rooms)
                rx, ry, rw, rh = room_px(rm)
                for i, kind in enumerate(ROOM_MOBS[rm]):
                    x = rx + 80 + (i % 3) * (rw - 160) / 2.0
                    y = ry + 70 + (i // 3) * (rh - 160)
                    x, y = self.free_spot(x, y, 14)
                    self.enemies.append(Mob(kind, x, y, 7 + G.level // 3))
                    for _ in range(3):
                        self.fx.append(Puff(x, y - 4))
                g.notify("¡Gnomos de la fortaleza!")
                sfx("horn")
            if rm == "salon" and not G.flags.get("fort_general"):          # mitad de camino: el GENERAL
                g.start_script(g.story.fort_general())

        def quest_target(self):
            if not G.flags.get("fort_general"):
                x, y, w, h = room_px("salon")
                return (x + w // 2, y + h // 2)
            return None

        def on_boss_dead(self, b):
            self.game.start_script(self.game.story.giant_death(self, b))

        def spawn_elgomez(self):
            p = self.player
            x, y = self.free_spot(p.x - 50, p.y + 10, 12)
            self.elgomez = self.add(Elgomez(x, y))
            self.elgomez.mode = "follow"
            self.elgomez.stamina = 1.0
            return self.elgomez

    return FortressZone
