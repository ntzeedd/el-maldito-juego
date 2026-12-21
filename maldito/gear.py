"""EQUIPO VISIBLE: lo que el heroe lleva puesto se VE en su sprite, en tiempo real.

El heroe es un rig (rig.py): cuerpo + 2 piernas + arma que rota en la mano. Aca se arma una COPIA del rig con:
  - ARMA: la del PNG se reemplaza por el arte de pixel del arma equipada (20 armas: espadas, hacha, bastones, garrote,
    cetros, dagas y arcos), con la mano del heroe agarrandola. La rareza se nota en la gema del pomo
    (raro = azul, epico = violeta). Sin arma equipada queda la del PNG original.
  - ARMADURA: el torso se repinta con el material (cuero con cinturon, cota de malla, placas con hombreras, coraza del
    jefe con puas, egida maldita con ribete de oro y gema). Se respeta el sombreado original (luz/sombra del PNG).
  - ANILLO: una gema del color del anillo en la mano del arma (y un destello que titila, ver Player.draw).
  - ASPECTO (skins de la feria): los "Atuendo" cambian el color de la ropa y agregan un detalle en la cabeza
    (corona real, hoja del bosque, gorro de gnomo, capucha sombra); los "Brillo" ponen un halo de color al arma.
Todo se dibuja en la grilla de ARTE (1 px = 1 pixel de arte) y se amplia x PX: misma densidad que el resto.
Cacheado por combinacion de equipo: dibujar al heroe sigue siendo solo blits.
"""
import math
import pygame
from .core import PX, outline_art, shade, recolor
from . import data as D
from .state import G
from .rig import rig, Rig

SKIN, SKIN_D = (232, 195, 158), (196, 154, 118)

# ---------------------------------------------------------------------------------------------- ARMAS
# '*' = centro de la mano (pivote de giro). h = mano, p = pomo/gema (cambia con la rareza). '.' = vacio.
# Las armas de cuerpo a cuerpo y bastones APUNTAN HACIA ARRIBA (reposo -90); los arcos apuntan a la DERECHA (reposo 0).
W_ART = {
    # ---- GUERRERO
    "e1": (("..W..", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLM.", ".WLD.",
            "ggggg", ".gpg.", "..b..", ".h*h.", ".hhh.", "..p.."),
           dict(W=(250, 252, 255), L=(214, 222, 230), M=(160, 170, 182), D=(110, 118, 132), g=(200, 160, 50),
                b=(96, 62, 30), p=(150, 110, 40))),
    "e2": (("...Y...", "..YO...", "..YOR..", ".YOOR..", "..YOR..", ".YOORR.", "..YOR..", ".YOORR.", "..YOR..",
            ".YOORR.", "..YOR..", "..YOR..", "kkkkkkk", "k..p..k", "...b...", "..h*h..", "..hhh..", "...p..."),
           dict(Y=(255, 236, 140), O=(255, 150, 40), R=(210, 50, 30), k=(60, 52, 56), b=(80, 40, 24), p=(255, 120, 40))),
    "e3": (("....bLL..", "....bWLM.", "....bWcLM", "....bWLcM", "....bWLLM", "....bWLM.", "....bLL..", "....b....",
            "....b....", "....b....", "....b....", "....b....", "....b....", "...h*h...", "...hhh...", "....b....",
            "....p...."),
           dict(L=(196, 206, 220), W=(246, 250, 255), M=(120, 132, 150), c=(110, 200, 255), b=(110, 74, 40),
                p=(90, 170, 255))),
    "e4": (("...K...", "..KRK..", "..KRK.K", ".KKRKK.", "..KRK..", "K.KRK..", ".KKRKK.", "..KRK..", "..KRK.K",
            ".KKRKK.", "..KRK..", "..KRK..", "..KRK..", "sssssss", "s..X..s", "...b...", "..h*h..", "..hhh..", "...X..."),
           dict(K=(54, 40, 52), R=(236, 40, 44), s=(222, 212, 190), X=(255, 60, 60), b=(40, 26, 30))),
    # ---- MAGO (bastones)
    "m1": ((".bbb.", "b.t.b", "b..bb", ".bbb.", "..b..", "..b..", "..t..", "..b..", "..b..", "..b..", "..b..", "..b..",
            "..b..", "..b..", "..b..", ".h*h.", ".hhh.", "..b..", "..b..", "..b..", "..p.."),
           dict(b=(150, 100, 52), t=(98, 62, 30), p=(110, 74, 40))),
    "m2": (("..C..", ".CWC.", "CWCWC", ".CWC.", "..C..", ".c.c.", "..c..", "..s..", "..s..", "..s..", "..s..", "..s..",
            "..s..", "..s..", "..s..", ".h*h.", ".hhh.", "..s..", "..s..", "..s..", "..p.."),
           dict(C=(150, 220, 255), W=(250, 255, 255), c=(200, 230, 250), s=(176, 196, 214), p=(120, 200, 255))),
    "m3": ((".g.g.", "gVVVg", "gVWVg", "gVVVg", ".ggg.", "..g..", "..u..", "..u..", "..u..", "..u..", "..u..", "..u..",
            "..u..", "..u..", "..u..", ".h*h.", ".hhh.", "..u..", "..u..", "..g..", "..p.."),
           dict(g=(214, 176, 64), V=(170, 90, 255), W=(240, 220, 255), u=(70, 46, 110), p=(190, 120, 255))),
    "m4": (("K.....K", ".K...K.", ".KVVVK.", "KVWEVVK", ".KVVVK.", "..KKK..", "...K...", "...K...", "...V...", "...K...",
            "...K...", "...K...", "...V...", "...K...", "...K...", "..h*h..", "..hhh..", "...K...", "...K...", "..KVK..",
            "...p..."),
           dict(K=(34, 24, 40), V=(150, 60, 220), W=(255, 230, 255), E=(255, 60, 120), p=(200, 80, 255))),
    # ---- DRUIDA
    "d1": ((".BBB.", "BbBbB", "BBBbB", "BbBBB", ".BBB.", ".BbB.", "..B..", "..B..", "..B..", "..B..", "..B..", "..B..",
            ".h*h.", ".hhh.", "..B..", "..p.."),
           dict(B=(140, 92, 50), b=(96, 60, 30), p=(110, 74, 40))),
    "d2": ((".l...", "lLl.l", ".lb.L", "..bl.", "..b..", "..b..", ".lb..", "..b..", "..b..", "..bl.", "..b..", "..b..",
            "..b..", "..b..", ".h*h.", ".hhh.", "..b..", "..b..", "..b..", "..p.."),
           dict(l=(110, 200, 80), L=(170, 240, 120), b=(130, 88, 46), p=(110, 200, 80))),
    "d3": (("..e..", ".eEe.", ".eEe.", "v.e.v", ".vbv.", "..b..", "..v..", "..b..", "..b..", "..b..", ".vb..", "..b..",
            "..b..", "..b..", ".h*h.", ".hhh.", "..b..", "..b..", "..b..", "..p.."),
           dict(e=(60, 200, 110), E=(190, 255, 210), v=(80, 150, 60), b=(120, 84, 44), p=(60, 200, 110))),
    "d4": (("L..L..L", "LL.L.LL", ".LLSLL.", "..gSg..", "...g...", "...g...", "...b...", "...b...", "...g...", "...b...",
            "...b...", "...b...", "...b...", "..h*h..", "..hhh..", "...b...", "...b...", "...g...", "...p..."),
           dict(L=(120, 220, 90), S=(230, 255, 160), g=(222, 186, 70), b=(150, 104, 56), p=(230, 255, 160))),
    # ---- ASESINO (dagas)
    "a1": (("..W..", ".WLM.", ".WLM.", ".WLM.", ".WLD.", ".WLD.", "ggggg", "..b..", ".h*h.", ".hhh.", "..p.."),
           dict(W=(250, 252, 255), L=(210, 218, 230), M=(150, 160, 176), D=(100, 108, 124), g=(150, 150, 160),
                b=(60, 50, 50), p=(120, 120, 130))),
    "a2": (("..G..", ".GgG.", ".Ggq.", ".GgG.", ".Ggq.", ".GgG.", "kkkkk", "..b.q", ".h*h.", ".hhh.", "..p.."),
           dict(G=(150, 230, 90), g=(80, 160, 50), q=(190, 255, 120), k=(50, 60, 50), b=(50, 40, 40), p=(150, 230, 90))),
    "a3": (("..V..", ".VvU.", ".VvU.", ".VvU.", ".VvU.", ".VvU.", "kkkkk", "..b..", ".h*h.", ".hhh.", "..p.."),
           dict(V=(180, 140, 230), v=(110, 70, 160), U=(60, 36, 90), k=(40, 30, 50), b=(30, 24, 36), p=(150, 80, 220))),
    "a4": (("...F", "..Ff", ".Ff.", ".Ff.", ".Ff.", ".FF.", "rrrr", ".b..", "h*h.", "hhh.", ".p.."),
           dict(F=(246, 238, 220), f=(196, 180, 150), r=(170, 30, 40), b=(60, 30, 30), p=(255, 60, 60))),
}
# ARCOS: se generan (curva de la pala + cuerda + flecha) con su paleta: pala, pala oscura, cuerda, extra
BOWS = {
    "t1": dict(L=(150, 102, 54), Ld=(100, 66, 34), S=(230, 226, 210), A=(150, 110, 70), H=(200, 206, 214), x=None),
    "t2": dict(L=(210, 70, 40), Ld=(140, 40, 26), S=(255, 220, 160), A=(120, 70, 40), H=(255, 160, 60), x="fire"),
    "t3": dict(L=(70, 110, 60), Ld=(40, 70, 36), S=(220, 220, 200), A=(120, 90, 60), H=(200, 206, 214), x="wrap"),
    "t4": dict(L=(222, 186, 70), Ld=(40, 34, 40), S=(150, 240, 255), A=(60, 50, 60), H=(150, 240, 255), x="gold"),
}
GEM = {"": None, "raro": (90, 150, 255), "epico": (190, 110, 255), "legendario": (255, 170, 40)}
RING_COL = {"r1": (255, 100, 130), "r2": (255, 150, 50), "r3": (120, 230, 255), "r4": (230, 30, 50),
            "r5": (110, 220, 110), "r6": (90, 140, 255), "r7": (190, 90, 255)}


def base_id(i):
    """'e2_r' -> 'e2' (las variantes de rareza comparten dibujo)."""
    return (i or "").split("_")[0]


def _bow_art(b):
    rows, cols = 21, 19
    g = [["."] * cols for _ in range(rows)]
    for r in range(rows):                                         # pala: curva hacia la DERECHA (hacia el blanco)
        x = 3 + round(5 * math.sin(math.pi * r / (rows - 1)))
        g[r][x] = "L"
        if 0 < r < rows - 1:
            g[r][x + 1] = "D"
        if 1 <= r < rows - 1:
            g[r][3] = "S" if g[r][3] == "." else g[r][3]          # cuerda recta
    for x in range(4, 16):                                        # flecha encocada
        g[10][x] = "A"
    g[10][16], g[10][17], g[9][16], g[11][16] = "H", "H", "H", "H"
    g[9][4], g[11][4], g[9][5], g[11][5] = "F", "F", "F", "F"     # plumas
    for r in (9, 10, 11):                                         # mano en el agarre
        for x in (7, 8, 9):
            g[r][x] = "h"
    g[10][8] = "*"
    if b["x"] == "wrap":
        for r in (5, 15):
            x = 3 + round(5 * math.sin(math.pi * r / 20))
            g[r][x], g[r][x + 1] = "w", "w"
    elif b["x"] == "fire":
        for r in (0, 20):
            g[r][2], g[r][4] = "f", "f"
    elif b["x"] == "gold":
        for r in (2, 6, 14, 18):                                  # incrustaciones de oro (no tocar el agarre)
            x = 3 + round(5 * math.sin(math.pi * r / 20))
            g[r][x] = "g"
    pal = dict(L=b["L"], D=b["Ld"], S=b["S"], A=b["A"], H=b["H"], F=(240, 240, 240), w=(110, 74, 40),
               f=(255, 200, 60), g=(255, 230, 120))
    return ["".join(r) for r in g], pal


_wcache = {}


def weapon_layer(iid, ring=None, glow=None):
    """(superficie x PX, pivote en px, largo en px, angulo de reposo) del arma equipada, o None si no hay dibujo."""
    bid = base_id(iid)
    key = (iid, ring, glow)
    if key in _wcache:
        return _wcache[key]
    if bid in W_ART:
        rows, pal = W_ART[bid]
        pal = dict(pal)
        rest = -90
    elif bid in BOWS:
        rows, pal = _bow_art(BOWS[bid])
        rest = 0
    else:
        _wcache[key] = None
        return None
    gem = GEM.get(D.item(iid).get("r", ""))
    if gem and "p" in pal and D.item(iid).get("r") != "legendario":
        pal["p"] = gem
    pal.setdefault("h", SKIN)
    pal["*"] = SKIN
    w, h = max(len(r) for r in rows), len(rows)
    pad = 2 if glow else 1
    a = pygame.Surface((w + pad * 2, h + pad * 2), pygame.SRCALPHA)
    gx = gy = 0
    hand = []
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch == "*":
                gx, gy = x, y
            if ch in "h*":
                hand.append((x, y))
            c = pal.get(ch)
            if c is not None:
                a.set_at((x + pad, y + pad), c)
    for x, y in hand:                                             # mano sombreada abajo
        if (x, y + 1) not in hand:
            a.set_at((x + pad, y + pad), SKIN_D)
    if ring:                                                      # ANILLO: gema en el dedo, al lado del pivote
        a.set_at((gx - 1 + pad, gy + pad), RING_COL.get(base_id(ring), (255, 220, 120)))
    outline_art(a, (24, 16, 18))
    if glow:                                                      # BRILLO (skin): halo de color alrededor del arma
        src = a.copy()
        for y in range(a.get_height()):
            for x in range(a.get_width()):
                if src.get_at((x, y))[3] == 0:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < a.get_width() and 0 <= ny < a.get_height() and src.get_at((nx, ny))[3] > 0:
                            a.set_at((x, y), (*glow, 150))
                            break
    surf = pygame.transform.scale(a, (a.get_width() * PX, a.get_height() * PX))
    piv = ((gx + pad) * PX + PX / 2, (gy + pad) * PX + PX / 2)
    if rest == -90:
        top = min(y for y, r in enumerate(rows) if r.strip("."))
        wlen = (gy - top + 0.5) * PX
    else:
        right = max(len(r.rstrip(".")) for r in rows) - 1
        wlen = (right - gx + 0.5) * PX
    r = _wcache[key] = (surf, piv, wlen, rest)
    return r


# ---------------------------------------------------------------------------------------------- ARMADURAS
ARMOR = {   # paleta por luz (sombra, medio, luz, brillo) + patron
    "ar1": dict(pal=((84, 52, 28), (126, 82, 44), (164, 112, 64), (196, 146, 92)), pat="leather"),
    "ar2": dict(pal=((84, 90, 100), (128, 136, 148), (168, 176, 188), (210, 216, 226)), pat="chain"),
    "ar3": dict(pal=((96, 104, 118), (150, 160, 176), (196, 206, 220), (240, 246, 255)), pat="plate"),
    "ar4": dict(pal=((30, 18, 22), (64, 30, 36), (110, 40, 44), (190, 60, 60)), pat="boss"),
    "ar5": dict(pal=((24, 16, 34), (50, 30, 70), (84, 52, 110), (130, 90, 170)), pat="aegis"),
}
TRIM = {"": (200, 160, 60), "raro": (90, 150, 255), "epico": (190, 110, 255), "legendario": (255, 200, 80)}
# ATUENDOS (skins): color de la ropa + detalle en la cabeza
OUTFIT = {"s1": ((176, 32, 44), "hood"), "s2": ((60, 70, 190), "crown"), "s3": ((44, 42, 52), "shadow"),
          "s4": ((70, 130, 56), "leaf"), "s5": ((70, 110, 210), "gnome"),
          "s6": ((62, 120, 58), "disfraz")}     # Ropa de gnomo (v1.0.18): tunica verde + gorro alto + barba blanca
GLOW = {"w1": (255, 70, 70), "w2": (80, 255, 140), "w3": (120, 210, 255)}


def _lum(c):
    return c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11


def _down(sf):
    return pygame.transform.scale(sf, (sf.get_width() // PX, sf.get_height() // PX))


def _up(sf):
    return pygame.transform.scale(sf, (sf.get_width() * PX, sf.get_height() * PX))


def _is_skin(c):
    return c[0] > 170 and c[1] > 120 and c[0] > c[1] > c[2] and c[0] - c[2] > 40


def _paint_armor(a, aid):
    bid = base_id(aid)
    spec = ARMOR.get(bid)
    if spec is None:
        return
    w, h = a.get_size()
    rows = [y for y in range(h) if any(a.get_at((x, y))[3] > 0 for x in range(w))]
    if not rows:
        return
    y0, y1 = rows[0], rows[-1]
    t0 = y1 - int((y1 - y0 + 1) * 0.42) + 1                      # torso: el 42% de abajo del cuerpo
    pal = spec["pal"]
    trim = TRIM.get(D.item(aid).get("r", ""), TRIM[""])
    pts = []
    for y in range(t0, y1 + 1):
        for x in range(w):
            c = a.get_at((x, y))
            if c[3] == 0 or _lum(c) < 46 or _is_skin(c):          # contorno y manos quedan
                continue
            pts.append((x, y, _lum(c)))
    if not pts:
        return
    lo, hi = min(p[2] for p in pts), max(p[2] for p in pts)
    xs = [p[0] for p in pts]
    xl, xr = min(xs), max(xs)
    for x, y, l in pts:
        k = 0 if hi - lo < 1 else (l - lo) / (hi - lo)
        c = pal[min(3, int(k * 3.2))]
        pat = spec["pat"]
        if pat == "chain" and (x + y) % 2 == 0:
            c = shade(c, -26)
        elif pat in ("plate", "boss", "aegis") and (y - t0) % 3 == 2:
            c = pal[0] if pat != "boss" else (150, 30, 30)        # juntas entre placas
        if pat in ("plate", "boss") and x == xl + 1:
            c = pal[3]                                            # filo de luz a la izquierda
        if pat == "aegis" and (x in (xl, xr) or y == t0):
            c = trim if D.item(aid).get("r") else (220, 180, 70)  # ribete de oro
        a.set_at((x, y), c)
    cx = (xl + xr) // 2
    if spec["pat"] == "leather":                                  # cinturon con hebilla
        for x in range(xl, xr + 1):
            if a.get_at((x, y1 - 1))[3] > 0 and _lum(a.get_at((x, y1 - 1))) >= 46:
                a.set_at((x, y1 - 1), (60, 36, 20))
        a.set_at((cx, y1 - 1), trim)
    if spec["pat"] in ("plate", "boss", "aegis"):                 # hombreras: placa clara en las esquinas de arriba
        for x in (xl, xl + 1, xr - 1, xr):
            for y in (t0, t0 + 1):
                if a.get_at((x, y))[3] > 0:
                    a.set_at((x, y), pal[3] if spec["pat"] == "plate" else pal[2])
        if spec["pat"] == "boss":                                 # puas de hueso sobre las hombreras
            for x in (xl, xr):
                if t0 - 1 >= 0 and a.get_at((x, t0 - 1))[3] == 0:
                    a.set_at((x, t0 - 1), (226, 214, 190))
    if spec["pat"] == "aegis":                                    # gema maldita en el pecho
        a.set_at((cx, t0 + 2), (230, 80, 255))
        a.set_at((cx, t0 + 3), (150, 40, 200))


def _head_top(a):
    w, h = a.get_size()
    for y in range(h):
        xs = [x for x in range(w) if a.get_at((x, y))[3] > 0]
        if xs:
            return (min(xs) + max(xs)) // 2, y
    return w // 2, 0


def _accessory(a, kind):
    """Detalle del atuendo en la cabeza. Devuelve un lienzo mas alto si hace falta espacio arriba (corona, gorro)."""
    if kind == "disfraz":                                         # DISFRAZ DE GNOMO: barba blanca + gorro rojo alto
        cx, ty = _head_top(a)
        rows = []
        for y in range(ty, min(a.get_height(), ty + 22)):
            xs = [x for x in range(a.get_width()) if _is_skin(a.get_at((x, y)))]
            if xs:
                rows.append((y, xs))
            elif rows:
                break
        for j, (y, xs) in enumerate(rows[-3:]):                   # las 3 filas de abajo de la cara = barba
            for x in xs:
                a.set_at((x, y), (238, 234, 222) if (x + j) % 4 else (198, 192, 180))
        if rows:
            y0 = rows[-1][0] + 1
            xs = rows[-1][1]
            for k in range(2):                                    # punta de la barba sobre el pecho
                for x in range(min(xs) + 1 + k, max(xs) - k):
                    if 0 <= y0 + k < a.get_height():
                        a.set_at((x, y0 + k), (238, 234, 222) if k == 0 else (198, 192, 180))
        kind = "gnome_tall"
    if kind in ("crown", "gnome", "leaf", "gnome_tall"):
        extra = {"crown": 3, "gnome": 6, "leaf": 3, "gnome_tall": 9}[kind]
        b = pygame.Surface((a.get_width(), a.get_height() + extra), pygame.SRCALPHA)
        b.blit(a, (0, extra))
        a = b
        cx, ty = _head_top(a)
        dark = (30, 20, 20)
        if kind == "crown":
            pts = [(-2, 0), (-1, 0), (0, 0), (1, 0), (2, 0), (-2, -1), (0, -1), (2, -1), (-2, -2), (0, -2), (2, -2)]
            for dx, dy in pts:
                a.set_at((cx + dx, ty - 1 + dy), (240, 200, 60))
            a.set_at((cx, ty - 1), (230, 40, 60))
            for dx in (-3, 3):
                a.set_at((cx + dx, ty - 1), dark)
        elif kind in ("gnome", "gnome_tall"):
            tall = kind == "gnome_tall"
            n_ = 9 if tall else 6
            for i in range(n_):                                   # gorro rojo puntiagudo de gnomo
                wd = ((4, 4, 3, 3, 2, 2, 1, 1, 0) if tall else (3, 2, 2, 1, 1, 0))[i]
                for dx in range(-wd, wd + 1):
                    a.set_at((cx + dx, ty - 1 - i), (210, 40, 44) if dx > -wd else (160, 24, 30))
                a.set_at((cx - wd - 1, ty - 1 - i), dark)
                a.set_at((cx + wd + 1, ty - 1 - i), dark)
            a.set_at((cx, ty - n_ - 1), dark)
        else:                                                     # hoja del bosque
            for dx, dy, c in ((0, -1, (60, 120, 40)), (1, -2, (110, 200, 80)), (2, -3, (150, 230, 100)), (1, -3, (110, 200, 80))):
                a.set_at((cx + dx, ty + dy), c)
    elif kind == "shadow":                                        # ojos rojos que brillan bajo la capucha
        cx, ty = _head_top(a)
        for y in range(ty, min(a.get_height(), ty + 14)):
            row = [x for x in range(a.get_width()) if _is_skin(a.get_at((x, y)))]
            if row:
                for x in row:
                    a.set_at((x, y), (60, 50, 60))
                a.set_at((row[-1], y), (255, 40, 40))
                break
    elif kind == "hood":                                          # ribete dorado en el cuello del atuendo carmesi
        pass
    return a



# ---------------------------------------------------------------------------------------------- PERSONALIZACION
# Todo se pinta en la grilla de ARTE del heroe en juego (HERO_H): la misma densidad de pixel que el resto del juego.
# Cara de cada clase en esa grilla: (x0, y0, x1, y1) y ultima fila de la cabeza (debajo empieza el torso).
LOOK_H = 62
HEADS = {"guerrero": ((2, 5, 7, 9), 9), "mago": ((3, 8, 9, 14), 14), "druida": ((4, 6, 9, 10), 10),
         "asesino": ((3, 6, 8, 11), 11), "tirador": ((3, 7, 9, 12), 12)}
OUTLINE = (20, 11, 26)
SKIN_S = (196, 154, 118)


def _ramp(col, k):
    """Color `col` con luz k (0 = sombra, 1 = medio, 2 = luz)."""
    f = (0.62, 1.0, 1.28)[k]
    return tuple(max(0, min(255, int(v * f + (18 if k == 2 else 0)))) for v in col)


def _tone(col, l, lmax):
    """Recolorea hacia `col` respetando la luz original (l / lmax): sirve tambien sobre grises y negros."""
    k = 0.45 + 0.75 * (l / max(1.0, lmax))
    return tuple(max(0, min(255, int(v * k))) for v in col)


class _Canvas:
    """Lienzo de arte que crece hacia arriba si un sombrero se pasa del borde (set seguro)."""

    def __init__(self, a):
        self.a, self.top = a, 0

    def grow_up(self, n):
        if n <= 0:
            return
        b = pygame.Surface((self.a.get_width(), self.a.get_height() + n), pygame.SRCALPHA)
        b.blit(self.a, (0, n))
        self.a, self.top = b, self.top + n

    def get(self, x, y):
        y += self.top
        if 0 <= x < self.a.get_width() and 0 <= y < self.a.get_height():
            return self.a.get_at((x, y))
        return (0, 0, 0, 0)

    def set(self, x, y, c):
        y += self.top
        if 0 <= x < self.a.get_width() and 0 <= y < self.a.get_height():
            self.a.set_at((x, y), c)


def _hair(cv, f, hair):
    """Cabeza descubierta: cara + gorro de pelo con flequillo y pelo atras (mirando a la derecha)."""
    x0, y0, x1, y1 = f
    H, h, i = hair, _ramp(hair, 0), _ramp(hair, 2)
    for y in range(y0, y1 + 1):                                  # cara
        for x in range(x0, x1 + 1):
            cv.set(x, y, SKIN if y < y1 else SKIN_S)
    for x in range(x0, x1 + 2):                                  # gorro de pelo (3 filas)
        cv.set(x, y0 - 1, H)
        cv.set(x, y0 - 2, i if x in (x0 + 1, x0 + 2) else H)
    for x in range(x0 + 1, x1 + 1):
        cv.set(x, y0 - 3, H)
    for y in range(y0 - 2, y1):                                  # pelo de atras (nuca)
        cv.set(x0 - 1, y, h)
    for y in range(y0, y0 + 2):
        cv.set(x0, y, H)                                         # patilla
    cv.set(x0 + 1, y0, h)                                        # flequillo
    cv.set(x1 - 1, y0 + 1, OUTLINE)                              # ojo
    cv.set(x1 - 1, y0 + 2, OUTLINE)


def _headwear(cv, kind, f, T):
    """Accesorio de cabeza del color T (sombra/medio/luz). Coordenadas relativas a la cara."""
    x0, y0, x1, y1 = f
    t, u = _ramp(T, 0), _ramp(T, 2)
    if kind == "horned":                                         # casco con cuernos de hueso
        for y in range(y0 - 4, y0):
            for x in range(x0 - 1, x1 + 2):
                if y == y0 - 4 and x in (x0 - 1, x1 + 1):
                    continue
                cv.set(x, y, u if y == y0 - 3 and x < x1 else (t if y == y0 - 1 else T))
        cv.set(x1, y0, T); cv.set(x1, y0 + 1, t)                 # nasal
        bone, bone_s = (232, 220, 196), (180, 164, 140)
        for dx, dy, c in ((-2, -2, bone_s), (-2, -3, bone), (-2, -4, bone), (-1, -5, bone)):     # cuernos que suben
            cv.set(x0 + dx, y0 + dy, c)
        for dx, dy, c in ((2, -2, bone_s), (2, -3, bone), (2, -4, bone), (1, -5, bone)):
            cv.set(x1 + dx, y0 + dy, c)
    elif kind == "hood":                                         # capucha arcana con punta atras
        for y in range(y0 - 4, y0):
            for x in range(x0 - 2, x1 + 2):
                if y == y0 - 4 and x > x1 - 1:
                    continue
                cv.set(x, y, u if y == y0 - 3 and x0 <= x <= x0 + 2 else T)
        for y in range(y0, y1 + 1):
            cv.set(x0 - 2, y, t); cv.set(x0 - 1, y, T)
        cv.set(x1 + 1, y0, t); cv.set(x1 + 1, y0 + 1, t)
        cv.set(x0 - 3, y0 - 3, t); cv.set(x0 - 3, y0 - 2, t)     # punta
        cv.set((x0 + x1) // 2, y0 - 1, (255, 230, 140))          # broche
    elif kind == "circlet":                                      # diadema con gema
        for x in range(x0, x1 + 2):
            cv.set(x, y0 - 1, u if x % 2 else T)
        cv.set((x0 + x1) // 2 + 1, y0 - 1, (230, 40, 70))
        cv.set((x0 + x1) // 2 + 1, y0 - 2, T)
    elif kind == "leaves":                                       # corona de hojas
        for j, x in enumerate(range(x0 - 1, x1 + 2)):
            cv.set(x, y0 - 2, T if j % 2 else t)
            if j % 2 == 0:
                cv.set(x, y0 - 3, u)
        cv.set(x1 + 1, y0 - 1, (230, 80, 90))                    # bayita
    elif kind == "antlers":                                      # cornamenta
        for bx, sx in ((x0, -1), (x1, 1)):
            for k in range(1, 6):
                cv.set(bx, y0 - 3 - k, T if k < 5 else u)
            cv.set(bx + sx, y0 - 6, T); cv.set(bx + 2 * sx, y0 - 7, u)
            cv.set(bx - sx, y0 - 5, t)
    elif kind == "bandana":                                      # pañuelo atado atras
        for y in range(y0 - 3, y0 + 1):
            for x in range(x0 - 1, x1 + 2):
                if y == y0 - 3 and x in (x0 - 1, x1 + 1):
                    continue
                if y == y0 and x > x0:
                    continue
                cv.set(x, y, (u if (x + y) % 3 == 0 else T) if y < y0 - 1 else t)
        cv.set(x0 - 2, y0, T); cv.set(x0 - 3, y0 + 1, t); cv.set(x0 - 2, y0 + 1, T)     # nudo y puntas
    elif kind == "mask":                                         # antifaz sobre los ojos
        for y in (y0 + 1, y0 + 2):
            for x in range(x0, x1 + 2):
                cv.set(x, y, T if y == y0 + 1 else t)
        cv.set(x1 - 1, y0 + 1, (236, 236, 246))                  # ojo que brilla
        cv.set(x1 - 1, y0 + 2, OUTLINE)
        cv.set(x0 - 1, y0 + 1, t); cv.set(x0 - 2, y0 + 2, t)     # tiras atras
    elif kind == "cap":                                          # gorra con visera y pluma
        for y in range(y0 - 4, y0):
            for x in range(x0 - 1, x1 + 1):
                if y == y0 - 4 and x in (x0 - 1, x1):
                    continue
                cv.set(x, y, u if y == y0 - 3 and x < x0 + 3 else T)
        for x in range(x1 - 1, x1 + 3):
            cv.set(x, y0 - 1, t)                                 # visera
        red, red_s = (226, 68, 56), (160, 40, 36)
        for dx, dy, c in ((-1, -4, red_s), (-2, -5, red), (-2, -6, red), (-3, -7, red), (-3, -8, red_s)):
            cv.set(x0 + dx, y0 + dy, c)
    elif kind == "headband":                                     # vincha con cola atras
        for x in range(x0 - 1, x1 + 2):
            cv.set(x, y0 - 1, T if x % 3 else u)
        cv.set(x0 - 2, y0, T); cv.set(x0 - 3, y0 + 1, t); cv.set(x0 - 2, y0 + 1, t)


def _outline_head(cv, bottom):
    """Contorno de 1 px alrededor de lo pintado en la zona de la cabeza (filas <= bottom)."""
    a, top = cv.a, cv.top
    w = a.get_width()
    adds = []
    for y in range(-top, bottom + 1):
        for x in range(w):
            if cv.get(x, y)[3] != 0:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if ny <= bottom and cv.get(nx, ny)[3] != 0 and cv.get(nx, ny)[:3] != OUTLINE:
                    adds.append((x, y))
                    break
    for x, y in adds:
        cv.set(x, y, OUTLINE)


def _recolor_orig_head(cv, f, bottom, hat, hair):
    """Cabeza ORIGINAL de la clase: el sombrero/casco/capucha toma el color elegido y asoma una patilla de pelo."""
    x0, y0, x1, y1 = f
    w = cv.a.get_width()
    if hat:
        pts = []
        for y in range(0, bottom + 1):
            for x in range(w):
                c = cv.get(x, y)
                if c[3] == 0 or tuple(c[:3]) == OUTLINE or _is_skin(c) or _lum(c) < 18:
                    continue
                if c[0] > 200 and c[1] < 80:                         # ojo rojo del asesino: queda
                    continue
                if y0 <= y <= y1 and x0 <= x <= x1:                  # adentro de la cara (ojos): queda
                    continue
                pts.append((x, y, _lum(c)))
        if pts:
            lmax = max(p[2] for p in pts)
            for x, y, l in pts:
                cv.set(x, y, _tone(hat, l, lmax))
    if hair:                                                     # patilla bajo el sombrero (nuca, mirando a la derecha)
        for y in (y0, y0 + 1):
            if _is_skin(cv.get(x0, y)):
                cv.set(x0, y, hair if y == y0 else _ramp(hair, 0))


def _suit(a, top, pat, acc, lmin=46):
    """Diseño del traje sobre el torso (filas >= top). Respeta contorno, manos y sombreado.
    lmin: luz minima para ser tela (el asesino viste negro: su tela es mas oscura que el contorno de otras clases)."""
    w, h = a.get_size()
    pts = [(x, y) for y in range(top, h) for x in range(w)
           if a.get_at((x, y))[3] > 0 and _lum(a.get_at((x, y))) >= lmin and not _is_skin(a.get_at((x, y)))]
    if not pts or pat == "plain":
        return
    ys = [p[1] for p in pts]
    xs = [p[0] for p in pts]
    ty, by_, xl, xr = min(ys), max(ys), min(xs), max(xs)
    cx = (xl + xr) // 2
    A, As, Al = acc, _ramp(acc, 0), _ramp(acc, 2)
    leather, leather_s = (84, 52, 28), (60, 36, 20)
    for x, y in pts:
        c = a.get_at((x, y))
        n = None
        if pat == "trim" and (y == ty or y == by_ or x in (xl, xr)):
            n = Al if y == ty else A
        elif pat == "belt" and y == ty + int((by_ - ty) * 0.62):
            n = A if x == cx else leather
        elif pat == "stripe" and abs(x - cx) <= 1:
            n = Al if x == cx - 1 else A
            if y == ty + 2 and x == cx:
                n = (200, 40, 50)                                  # emblema
        elif pat == "dots" and (x * 3 + y * 5) % 7 == 0 and xl < x < xr and ty < y < by_:
            n = Al
        elif pat == "straps" and (x - xl == y - ty or xr - x == y - ty):
            n = leather if (x + y) % 3 else leather_s
        elif pat == "sash" and 0 <= (x - xl) - (y - ty) <= 1:
            n = A if (x - xl) - (y - ty) == 0 else As
        if n is not None:
            a.set_at((x, y), (*n, c[3]))


def custom_body(cls, body, look, cloth):
    """Cuerpo del heroe en la grilla de arte (LOOK_H) con: color del traje, diseño del traje, cabeza elegida y
    colores de pelo / sombrero. Devuelve (lienzo, filas que crecio arriba)."""
    face, bottom = HEADS.get(cls, ((2, 5, 7, 9), 9))
    heads, suits = D.LOOK_HEADS.get(cls, []), D.LOOK_SUITS.get(cls, [])
    hi = look.get("head", 0) or 0
    si = look.get("suit", 0) or 0
    hair = tuple(look["hair"]) if look.get("hair") else D.HAIR_COLS[0][1]
    hat = tuple(look["hat"]) if look.get("hat") else None
    a = body.copy()
    if cloth:                                                    # el TRAJE toma el color (la cabeza NO)
        rc = recolor(a, cloth)
        a.blit(rc, (0, bottom + 1), (0, bottom + 1, a.get_width(), a.get_height() - bottom - 1))
    if suits and 0 < si < len(suits):
        _, pat, acc = suits[si]
        _suit(a, bottom + 1, pat, acc, 20 if cls == "asesino" else 46)
    cv = _Canvas(a)
    kind = heads[hi][1] if heads and 0 <= hi < len(heads) else "orig"
    if kind == "orig":
        _recolor_orig_head(cv, face, bottom, hat, hair if look.get("hair") else None)
    else:
        cv.grow_up(8)                                            # lugar para cuernos / pluma / cornamenta
        for y in range(-cv.top, bottom + 1):                     # se borra la cabeza original
            for x in range(cv.a.get_width()):
                cv.set(x, y, (0, 0, 0, 0))
        _hair(cv, face, hair)
        if kind != "hair":
            _headwear(cv, kind, face, hat or D.HEADWEAR_COL.get(kind, (150, 150, 160)))
        _outline_head(cv, bottom)
        rows = [y for y in range(cv.a.get_height()) if any(cv.a.get_at((x, y))[3] for x in range(cv.a.get_width()))]
        cut = min(rows[0], cv.top) if rows else 0                # se recorta lo que sobro arriba (nunca filas originales)
        if cut:
            b = pygame.Surface((cv.a.get_width(), cv.a.get_height() - cut), pygame.SRCALPHA)
            b.blit(cv.a, (0, -cut))
            cv.a, cv.top = b, cv.top - cut
    return cv.a, cv.top


_rcache = {}


def _look_key(lk):
    return (lk.get("head", 0) or 0, lk.get("suit", 0) or 0, tuple(lk["hair"]) if lk.get("hair") else None,
            tuple(lk["hat"]) if lk.get("hat") else None)


def gear_key():
    eq = G.equipped
    lk = getattr(G, "looks", None) or {}
    return (G.cls, eq.get("w") or D.FISTS, eq.get("a"), eq.get("r"), lk.get("outfit"), lk.get("glow"),
            tuple(G.tint) if G.tint else None, _look_key(lk))


def preview_key(cls, tint, look):
    """Clave para la vista previa de la pantalla de creacion (sin equipo)."""
    return (cls, None, None, None, None, None, tuple(tint) if tint else None, _look_key(look))


def hero_rig(h, flip=False, key=None):
    """Rig del heroe CON el equipo puesto (cacheado por combinacion). Uso: draw_rig(s, hero_rig(HERO_H, flip), ...)."""
    key = key or gear_key()
    ck = (key, h, flip)
    R = _rcache.get(ck)
    if R is not None:
        return R
    if flip:
        R = hero_rig(h, False, key).mirror()
        _rcache[ck] = R
        return R
    cls, wid, aid, rid, outfit, glow, tint, lk = key
    if h != LOOK_H:                                               # SIEMPRE se arma a la escala del juego y se amplia
        R = _scaled(hero_rig(LOOK_H, False, key), max(1, round(h / float(LOOK_H))))      # x entero: misma densidad
        if len(_rcache) > 120:
            _rcache.clear()
        _rcache[ck] = R
        return R
    ot = OUTFIT.get(base_id(outfit)) if outfit else None
    cloth = ot[0] if ot else (tint if tint and tint != (255, 255, 255) else None)
    base = rig("sprites/heroes/%s.png" % cls, h, cloth)          # piernas (pantalon) con el color del traje
    R = Rig()
    for k in Rig.__slots__:
        if k != "fx":
            setattr(R, k, getattr(base, k))
    R.fx = {}
    look = dict(head=lk[0], suit=lk[1], hair=lk[2], hat=lk[3])
    body, grow = custom_body(cls, _down(rig("sprites/heroes/%s.png" % cls, h, None).body), look, cloth)
    if aid:
        a2 = body.subsurface((0, grow, body.get_width(), body.get_height() - grow)).copy()
        _paint_armor(a2, aid)
        body.blit(a2, (0, grow))
    if ot:
        b2 = _accessory(body, ot[1])
        grow += b2.get_height() - body.get_height()
        body = b2
    if grow:                                                      # lienzo mas alto: piernas y agarre bajan igual
        R.h += grow * PX
        R.grip = (R.grip[0], R.grip[1] + grow * PX)
        for name in ("legl", "legr"):
            sf = getattr(base, name)
            nb = pygame.Surface((sf.get_width(), sf.get_height() + grow * PX), pygame.SRCALPHA)
            nb.blit(sf, (0, grow * PX))
            setattr(R, name, nb)
    R.body = _up(body)
    fists = wid == D.FISTS                                         # hueco de arma vacio: SIN arma en la mano
    if fists:
        R.wpn = None
    wl = weapon_layer(wid, rid, GLOW.get(base_id(glow)) if glow else None) if wid and not fists else None
    if wl is None and not fists and (rid or glow) and base.wpn is not None:
        wl = _decorate_png_weapon(base, rid, GLOW.get(base_id(glow)) if glow else None)
    if wl is not None:
        R.wpn, R.wpiv, R.wlen, R.rest = wl
    if len(_rcache) > 120:
        _rcache.clear()
    _rcache[ck] = R
    return R


def _scaled(R0, k):
    """Copia del rig ampliada x k entero (retrato del inventario y vista previa: pixel identico al del juego)."""
    if k == 1:
        return R0
    R = Rig()
    for n in Rig.__slots__:
        if n != "fx":
            setattr(R, n, getattr(R0, n))
    R.fx = {}
    up = lambda sf: pygame.transform.scale(sf, (sf.get_width() * k, sf.get_height() * k))
    R.body, R.legl, R.legr = up(R0.body), up(R0.legl), up(R0.legr)
    R.w, R.h = R0.w * k, R0.h * k
    R.grip = (R0.grip[0] * k, R0.grip[1] * k)
    if R0.wpn is not None:
        R.wpn, R.wpiv, R.wlen = up(R0.wpn), (R0.wpiv[0] * k, R0.wpiv[1] * k), R0.wlen * k
    return R


def _decorate_png_weapon(base, rid, glow):
    """Sin arma equipada pero con anillo o brillo: se decora el arma del PNG original."""
    a = _down(base.wpn)
    if glow:
        src = a.copy()
        b = pygame.Surface((a.get_width() + 2, a.get_height() + 2), pygame.SRCALPHA)
        b.blit(src, (1, 1))
        a = b
        src = a.copy()
        for y in range(a.get_height()):
            for x in range(a.get_width()):
                if src.get_at((x, y))[3] == 0:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < a.get_width() and 0 <= ny < a.get_height() and src.get_at((nx, ny))[3] > 0:
                            a.set_at((x, y), (*glow, 150))
                            break
        piv = (base.wpiv[0] + PX, base.wpiv[1] + PX)
    else:
        piv = base.wpiv
    if rid:
        px_, py_ = int(piv[0] // PX), int(piv[1] // PX)
        if 0 <= px_ - 1 < a.get_width() and 0 <= py_ < a.get_height():
            a.set_at((px_ - 1, py_), RING_COL.get(base_id(rid), (255, 220, 120)))
    return (_up(a), piv, base.wlen, base.rest)


def ring_color():
    rid = G.equipped.get("r")
    return RING_COL.get(base_id(rid)) if rid else None


def glow_color():
    g = (getattr(G, "looks", None) or {}).get("glow")
    return GLOW.get(base_id(g)) if g else None
