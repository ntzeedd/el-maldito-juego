"""Interfaz: botones, dialogos RPG, HUD, inventario ARK, tiendas, menu de mascotas, libro de misiones, menus."""
import math, random
import pygame
from . import hudicons as HI
from .entities import shuriken_sprite, ease_out, Ring, burst
from .gear import hero_rig
from .core import *
from . import data as D
from .state import G
from .icons import icon as icon_of, skill_icon, blit_card
from .settings import S

GOLD = (224, 166, 38)
PANEL = (22, 26, 38)
EDGE = (92, 78, 50)


_panel_cache = {}
_dim_cache = {}


def panel(s, x, y, w, h, alpha=235):
    """Panel con borde. La superficie se arma UNA vez por tamano (antes se creaba en cada frame)."""
    key = (w, h, alpha)
    surf = _panel_cache.get(key)
    if surf is None:
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(surf, (*PANEL, alpha), (0, 0, w, h), border_radius=8)
        pygame.draw.rect(surf, (8, 6, 14), (0, 0, w, h), 3, border_radius=8)       # contorno oscuro exterior
        pygame.draw.rect(surf, EDGE, (1, 1, w - 2, h - 2), 2, border_radius=8)
        pygame.draw.line(surf, (255, 255, 255, 28), (8, 3), (w - 9, 3))           # brillo superior
        _panel_cache[key] = surf
    s.blit(surf, (x, y))


def dim(s, col):
    """Oscurece toda la pantalla (fondo de menus). Cacheado por color."""
    d = _dim_cache.get(col)
    if d is None:
        d = _dim_cache[col] = pygame.Surface((W, H), pygame.SRCALPHA)
        d.fill(col)
    s.blit(d, (0, 0))


# =====================================================================  BOTONES UNIFICADOS (pixel art)
# TODOS los botones del juego (menu principal, seleccion de clase, opciones, pausa, tiendas, mascotas, dialogos,
# muerte...) se dibujan con button_surf: placa de hierro con bandas de luz, borde doble, escuadras de pixel en las
# esquinas y remaches. Estados: idle / hov (dorado + sube 2 px) / sel (hundido, borde oro) / off (apagado).
# primary=True: placa de bronce/oro para la accion principal (¡Comenzar!, Aceptar...).
_btn_cache = {}


def button_surf(w, h, state="idle", primary=False):
    key = (w, h, state, primary)
    b = _btn_cache.get(key)
    if b is not None:
        return b
    b = pygame.Surface((w, h), pygame.SRCALPHA)
    if primary:
        bands = ((176, 118, 36), (156, 102, 30), (136, 88, 26)) if state != "hov" else ((214, 150, 52), (192, 132, 44), (168, 114, 36))
        edge = (255, 222, 130)
    else:
        bands = ((44, 40, 52), (36, 33, 44), (28, 26, 36)) if state != "hov" else ((64, 56, 52), (54, 47, 46), (44, 38, 40))
        edge = {"idle": (104, 96, 110), "hov": GOLD, "sel": GOLD, "off": (54, 52, 60)}[state]
    if state == "sel":
        bands = tuple(shade(c, -10) for c in bands)
    if state == "off":
        bands = ((26, 26, 32), (24, 24, 30), (22, 22, 28))
    hb = max(2, (h - 4) // 3)
    for i, c in enumerate(bands):                                   # bandas de luz (sin degradado suave: pixel)
        pygame.draw.rect(b, c, (2, 2 + i * hb, w - 4, hb if i < 2 else h - 4 - 2 * hb))
    pygame.draw.rect(b, (6, 4, 8), (0, 0, w, h), 2)                 # borde exterior oscuro
    pygame.draw.rect(b, edge, (2, 2, w - 4, h - 4), 1)              # borde interior
    hi = shade(bands[0], 40) if state != "sel" else shade(bands[2], -10)
    pygame.draw.rect(b, hi, (4, 3, w - 8, 1))                       # brillo arriba
    pygame.draw.rect(b, shade(bands[2], -14), (4, h - 4, w - 8, 1))  # sombra abajo
    L = min(6, h // 4)
    for (cx, cy, sx, sy) in ((2, 2, 1, 1), (w - 3, 2, -1, 1), (2, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
        for i in range(L):                                          # escuadras de pixel
            b.set_at((cx + sx * i, cy), edge); b.set_at((cx + sx * i, cy + sy), edge)
            b.set_at((cx, cy + sy * i), edge); b.set_at((cx + sx, cy + sy * i), edge)
    if h >= 26 and w >= 40:
        for rx in (5, w - 7):                                       # remaches
            pygame.draw.rect(b, edge, (rx, h // 2 - 1, 2, 2))
    _btn_cache[key] = b
    return b


def ui_button(s, inp, x, y, w, h, label, enabled=True, selected=False, size=20, color=None, primary=False, icon=None):
    """Dibuja un boton unificado y devuelve (clicado, hover). Sube 2 px al pasar el mouse; hundido si selected."""
    hov = enabled and inside(inp.mouse, x, y, w, h)
    st = "off" if not enabled else ("sel" if selected else ("hov" if hov else "idle"))
    lift = -2 if st == "hov" else (1 if st == "sel" else 0)
    pygame.draw.rect(s, (4, 2, 6), (x + 1, y + 3, w, h))            # sombra
    s.blit(button_surf(w, h, st, primary), (x, y + lift))
    if primary:
        tc = (40, 20, 6)
    elif not enabled:
        tc = (110, 110, 122)
    else:
        tc = color or ((255, 236, 180) if st in ("hov", "sel") else (232, 228, 218))
    tx = x + w // 2
    if icon is not None:
        ic = icon if enabled else _dim_icon(icon)
        tw = font(size, True).size(label)[0] if label else 0
        total = ic.get_width() + (8 + tw if label else 0)
        ix = x + w // 2 - total // 2
        s.blit(ic, (ix, y + lift + (h - ic.get_height()) // 2))
        tx = ix + ic.get_width() + 8 + tw // 2
    if label:
        text(s, label, tx, y + lift + h // 2 - int(tsize(size) * 0.36) - 2, size, tc, center=True, shadow=not primary, bold=True)
    ok = False
    if enabled:
        for c in inp.clicks:
            if inside(c, x, y, w, h):
                sfx("ui")
                inp.clicks.remove(c)
                ok = True
                break
    return ok, hov


def btn(s, inp, x, y, w, h, label, enabled=True, selected=False, size=22, color=None):
    """Boton inmediato (estilo unificado): responde al PRIMER clic. Devuelve True si se hizo clic."""
    return ui_button(s, inp, x, y, w, h, label, enabled, selected, size, color)[0]


def clicked(inp, x, y, w, h):
    for c in inp.clicks:
        if inside(c, x, y, w, h):
            inp.clicks.remove(c)
            return True
    return False


def draw_bar(s, x, y, w, h, frac, col, back=(30, 10, 12), border=None, ghost=None, gloss=True):
    """Barra con fondo, estela de dano (ghost), relleno con brillo y borde."""
    pygame.draw.rect(s, back, (x, y, w, h), border_radius=3)
    if ghost is not None and ghost > frac:
        pygame.draw.rect(s, (255, 235, 200), (x, y, max(2, int(w * min(1, ghost))), h), border_radius=3)
    if frac > 0:
        fw = max(3, int(w * min(1, frac)))
        pygame.draw.rect(s, col, (x, y, fw, h), border_radius=3)
        if gloss and h >= 8:                       # franja clara arriba = volumen
            light = tuple(min(255, c + 70) for c in col)
            pygame.draw.rect(s, light, (x + 2, y + 1, max(1, fw - 4), max(1, h // 3)), border_radius=2)
    if border:
        pygame.draw.rect(s, border, (x, y, w, h), 2, border_radius=3)


def perk_icon(s, k, cx, cy, n=18):
    col = D.PERKS[k][1]
    if k == "fire":
        pygame.draw.polygon(s, col, [(cx, cy - n), (cx + n * .7, cy + n * .3), (cx + n * .3, cy + n), (cx - n * .5, cy + n), (cx - n * .8, cy)])
        pygame.draw.polygon(s, (255, 230, 120), [(cx, cy - n * .2), (cx + n * .35, cy + n * .5), (cx - n * .35, cy + n * .6)])
    elif k == "elec":
        pygame.draw.polygon(s, col, [(cx + n * .2, cy - n), (cx - n * .6, cy + n * .1), (cx, cy + n * .1), (cx - n * .2, cy + n), (cx + n * .6, cy - n * .2), (cx, cy - n * .2)])
    elif k == "big":
        pygame.draw.circle(s, col, (cx, cy), n)
        pygame.draw.circle(s, (80, 60, 20), (cx, cy), n // 2)
    elif k == "bounce":
        pygame.draw.lines(s, col, False, [(cx - n, cy + n * .6), (cx - n * .3, cy - n * .5), (cx + n * .3, cy + n * .6), (cx + n, cy - n * .5)], 3)
    elif k == "multi":
        for dx in (-n * .7, 0, n * .7):
            pygame.draw.circle(s, col, (int(cx + dx), int(cy + abs(dx) * .3)), n // 3 + 1)
    elif k == "quick":
        for dx in (-n * .4, n * .3):
            pygame.draw.polygon(s, col, [(cx + dx - n * .4, cy - n * .8), (cx + dx + n * .4, cy), (cx + dx - n * .4, cy + n * .8)])
    elif k == "life":
        pygame.draw.circle(s, col, (int(cx - n * .45), int(cy - n * .2)), int(n * .55))
        pygame.draw.circle(s, col, (int(cx + n * .45), int(cy - n * .2)), int(n * .55))
        pygame.draw.polygon(s, col, [(cx - n, cy), (cx + n, cy), (cx, cy + n)])
    elif k == "area":
        for r in (n, n * .65, n * .3):
            pygame.draw.circle(s, col, (cx, cy), int(r), 2)


# =====================================================================  ICONOS DE MEJORAS (TRAGAPERRAS) EN PIXEL ART
# Grilla de arte 13x13 por mejora. Letras: D = sombra, M = color de la mejora, L = luz, W = brillo casi blanco.
# outline_art les pone el contorno oscuro de 1 pixel como al resto de los sprites.
PERK_ART = {
    "fire": (
        ".....M.......",
        "....MM.......",
        "....MML......",
        "...MMLM...M..",
        "..MMLLMM.MM..",
        "..MLLLLMMMM..",
        ".MMLLWLLMMD..",
        ".MLLWWWLLMD..",
        ".MLLWWWWLMD..",
        ".DMLLWWLLMD..",
        "..DMMLLMMD...",
        "...DDDDDD....",
    ),
    "elec": (
        "......LLLLL..",
        ".....LWMMD...",
        ".....LMMD....",
        "....LWMD.....",
        "...LWMD......",
        "..LWMMMMMMD..",
        "..DDDDLMMD...",
        ".....LMMD....",
        "....LWMD.....",
        "....LMD......",
        "...LMD.......",
        "...MD........",
        "..MD.........",
    ),
    "big": (
        "L....MMM....L",
        ".L.MMMMMMM.L.",
        "..MLLMMMMMM..",
        ".MLWWLMMMMMD.",
        ".MLWLMMMMMMD.",
        "MMLLMMMMMMMMD",
        "MMMMMMMMMMMMD",
        "MMMMMMMMMMMDD",
        ".MMMMMMMMMMD.",
        ".DMMMMMMMMDD.",
        "..DDMMMMMDD..",
        ".L.DDDDDDD.L.",
        "L...........L",
    ),
    "bounce": (
        ".LMM.........",
        "LWMMD........",
        "MMMMD...LLL..",
        ".DDD...L...L.",
        "..L...L.....L",
        "..L...L.....L",
        "...L.L.......",
        "...L.L.......",
        "....L........",
        "DDDDDDDDDDDDD",
    ),
    "multi": (
        ".....LMM.....",
        "....LWMMD....",
        "....MMMMD....",
        ".....DDD.....",
        ".............",
        ".LMM.....LMM.",
        "LWMMD...LWMMD",
        "MMMMD...MMMMD",
        ".DDD.....DDD.",
        ".............",
        "..L...L...L..",
        ".L...L...L...",
    ),
    "quick": (
        "LL.....LL....",
        ".LW.....LW...",
        "..LM.....LM..",
        "...MM.....MM.",
        "....MM.....MM",
        "...MM.....MM.",
        "..MM.....MM..",
        ".DM.....DM...",
        "DD.....DD....",
    ),
    "life": (
        ".LLL...LLL...",
        "LWWLM.LLMMM..",
        "LWLMMMMMMMMD.",
        "LLMMMMMMMMMD.",
        ".MMMMMMMMMMD.",
        "..MMMMMMMMD..",
        "...MMMMMMD...",
        "....MMMMD....",
        ".....MMD.....",
        "......D......",
    ),
    "area": (
        "...DMMMMMD...",
        ".DMM.....MMD.",
        ".M...LLL...M.",
        "M...L...L...M",
        "M..L..W..L..M",
        "M..L.WWW.L..M",
        "M..L..W..L..M",
        "M...L...L...M",
        ".M...LLL...M.",
        ".DMM.....MMD.",
        "...DMMMMMD...",
    ),
}
_perk_art_cache = {}


def perk_art(k):
    """Icono de la mejora k (pixel art 13x13 + contorno), en la grilla de ARTE (sin escalar). Cacheado."""
    a = _perk_art_cache.get(k)
    if a is None:
        c = D.PERKS[k][1]
        pal = {"D": shade(c, -80), "M": c, "L": shade(c, 55), "W": (255, 252, 236)}
        rows = PERK_ART[k]
        a = pygame.Surface((15, 15), pygame.SRCALPHA)
        oy = (13 - len(rows)) // 2
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                if ch in pal:
                    a.set_at((x + 1, y + 1 + oy), pal[ch])
        outline_art(a, (18, 12, 16))
        _perk_art_cache[k] = a
    return a


_perk_tile_cache = {}


def perk_tile(k, n, maxn=5):
    """Ficha de la mejora para el HUD (pixel art, 22x25 de arte x PX = 44x50): placa de pizarra con bisel, borde del
    color de la mejora, el icono al centro y debajo n gemas encendidas (de maxn) que marcan el nivel."""
    key = (k, n, maxn)
    t = _perk_tile_cache.get(key)
    if t is None:
        c = D.PERKS[k][1]
        a = pygame.Surface((22, 25), pygame.SRCALPHA)
        a.fill((14, 12, 20, 255), (1, 0, 20, 22))
        a.fill((14, 12, 20, 255), (0, 1, 22, 20))
        a.fill((34, 32, 46, 255), (2, 2, 18, 18))                  # fondo de pizarra
        a.fill((44, 42, 58, 255), (2, 2, 18, 1))                   # bisel claro arriba
        a.fill((24, 22, 32, 255), (2, 19, 18, 1))                  # bisel oscuro abajo
        a.fill(shade(c, -120), (3, 3, 16, 16))                     # filo interior tenue del color de la mejora
        a.fill((30, 28, 40, 255), (4, 4, 14, 14))
        edge, hi = shade(c, -30), shade(c, 40)
        for x in range(2, 20):                                     # borde del color de la mejora
            a.set_at((x, 1), edge); a.set_at((x, 20), shade(c, -70))
        for y in range(2, 20):
            a.set_at((1, y), edge); a.set_at((20, y), shade(c, -70))
        for p in ((1, 1), (20, 1), (1, 20), (20, 20)):             # remaches en las esquinas
            a.set_at(p, hi)
        a.blit(perk_art(k), (3, 3))
        gx = 11 - (maxn * 4 - 1) // 2                              # gemas de nivel
        for i in range(maxn):
            x = gx + i * 4
            on = i < n
            col = hi if on else (52, 50, 62)
            a.fill((10, 8, 14, 255), (x - 1, 21, 5, 4))
            a.fill(col, (x, 22, 3, 2))
            if on:
                a.set_at((x, 22), (255, 255, 240))
        t = _perk_tile_cache[key] = px_up(a)
    return t


_xh_cache = {}


def crosshair_art(cfg, kick=0):
    """MIRA de pixel art (estilo Streets of Rogue: 4 brazos gruesos con contorno oscuro y punto central), armada con
    la configuracion tipo Valorant de settings (color, grosor, largo, apertura, contorno, punto, opacidad).
    kick = pixeles extra de apertura (se abre al disparar). Devuelve (superficie, offset del centro). Cacheada."""
    key = (cfg, kick)
    sp = _xh_cache.get(key)
    if sp is not None:
        return sp
    col, t, L, gap, outl, dot, alpha = cfg
    gap += kick
    R = gap + L + 2
    n = 2 * R + t + 2
    sp = pygame.Surface((n, n), pygame.SRCALPHA)
    c = R + 1                                          # el centro ocupa t x t pixeles desde (c, c)
    rects = []
    if L > 0:
        rects += [(c + t + gap, c, L, t), (c - gap - L, c, L, t), (c, c + t + gap, t, L), (c, c - gap - L, t, L)]
    if dot:
        rects.append((c, c, t, t))
    if outl:
        for (x, y, w, h) in rects:
            pygame.draw.rect(sp, (18, 16, 21), (x - 1, y - 1, w + 2, h + 2))
    for r in rects:
        pygame.draw.rect(sp, col, r)
    if alpha < 1.0:
        sp.fill((255, 255, 255, int(255 * alpha)), special_flags=pygame.BLEND_RGBA_MULT)
    _xh_cache[key] = sp = (sp, c + t // 2)
    return sp


def draw_crosshair(s, pos, cfg, kick=0):
    sp, o = crosshair_art(cfg, kick)
    s.blit(sp, (int(pos[0]) - o, int(pos[1]) - o))


_sleep_layer = {}


def sleep_clock_art(h):
    """Reloj de pared de PIXEL ART (19x19 de arte x PX x 2): aro de madera, esfera crema, 12 marcas y agujas de 1 pixel
    de arte (nitidas). h = hora (0-24): la aguja larga da UNA VUELTA por hora (gira rapido al pasar la noche)."""
    R = 9
    a = pygame.Surface((2 * R + 3, 2 * R + 3), pygame.SRCALPHA)
    c = R + 1
    for yy in range(-R, R + 1):
        for xx in range(-R, R + 1):
            d = (xx * xx + yy * yy) ** 0.5
            if d <= R + 0.3:
                if d > R - 1.6:
                    col = (150, 96, 52) if xx + yy < 0 else (104, 64, 34)     # aro: luz arriba-izq.
                else:
                    col = (250, 238, 210) if xx + yy < 2 else (228, 214, 182)
                a.set_at((c + xx, c + yy), col)
    for i in range(12):                                                      # marcas de las horas
        an = i * math.pi / 6
        mx, my = c + round(math.sin(an) * (R - 2.5)), c - round(math.cos(an) * (R - 2.5))
        a.set_at((mx, my), (70, 52, 44) if i % 3 else (40, 28, 26))
    hh = (h % 12) / 12.0 * 2 * math.pi
    mm = (h % 1.0) * 2 * math.pi
    pygame.draw.line(a, (40, 28, 26), (c, c), (c + round(math.sin(hh) * 4.4), c - round(math.cos(hh) * 4.4)), 1)
    pygame.draw.line(a, (170, 40, 36), (c, c), (c + round(math.sin(mm) * 6.6), c - round(math.cos(mm) * 6.6)), 1)
    a.set_at((c, c), (30, 20, 20))
    outline_art(a, (18, 16, 21))
    sp = px_up(a)
    return pygame.transform.scale(sp, (sp.get_width() * 2, sp.get_height() * 2))


def sleep_clock_layer(fx):
    """Capa (W x H, transparente) del sueño estilo Project Zomboid: el reloj girando rapido, la hora y "Zzz", sobre
    el negro del fundido. fx = dict(h=hora mostrada, a=opacidad 0..1, day=dia)."""
    L = _sleep_layer.get("L")
    if L is None:
        L = _sleep_layer["L"] = pygame.Surface((W, H), pygame.SRCALPHA)
    L.fill((0, 0, 0, 0))
    h = fx.get("h", 0.0) % 24.0
    clk = sleep_clock_art(h)
    cx, cy = W // 2, H // 2 - 30
    L.blit(clk, (cx - clk.get_width() // 2, cy - clk.get_height() // 2))
    hh, mm = int(h), int((h % 1) * 60) // 10 * 10
    ptext(L, "%02d:%02d" % (hh, mm), cx, cy + clk.get_height() // 2 + 14, (255, 236, 180), scale=PX * 2, center=True)
    ptext(L, "Día %d" % fx.get("day", G.day), cx, cy + clk.get_height() // 2 + 50, (190, 196, 230), center=True,
          mixed=True)
    t = pygame.time.get_ticks() / 1000.0
    for i in range(3):                                                        # Zzz subiendo al costado del reloj
        k = (t * 0.7 + i / 3.0) % 1.0
        ptext(L, "z", cx + clk.get_width() // 2 + 6 + int(k * 16), cy - 20 - int(k * 34), (200, 210, 255), mixed=True)
    a_ = int(255 * max(0.0, min(1.0, fx.get("a", 1.0))))
    if a_ < 255:
        L.fill((255, 255, 255, a_), special_flags=pygame.BLEND_RGBA_MULT)
    return L


def time_card(s, game):
    """Cartel de HORA ("Son las 9:00 de la mañana."): centrado arriba, cerca del borde superior, sin tapar el HUD de
    oleadas/barras (si hay panel de oleadas o barra de jefe, va justo debajo). game.time_card = [texto, t_restante]."""
    tc = getattr(game, "time_card", None)
    if not tc:
        return
    msg, tl = tc
    a = max(0.0, min(1.0, tl / 0.35, (3.0 - tl) / 0.25 if tl < 3.0 else 1.0))
    tw = pm_width(msg)
    pw, ph_ = tw + 36, 34
    y = 10
    if game.zone_name == "campo" or getattr(game.world, "boss", None) is not None:
        y = 64
    x = W // 2 - pw // 2
    plate = pygame.Surface((pw, ph_), pygame.SRCALPHA)
    panel(plate, 0, 0, pw, ph_, 230)
    ptext(plate, msg, pw // 2, 10, (255, 236, 180), center=True, mixed=True)
    plate.set_alpha(int(255 * a))
    s.blit(plate, (x, y))


def perk_mini(k, n, maxn=5):
    """Ficha MINI de la mejora (HUD): 17x20 de arte x PX = 34x40. Placa con borde del color de la mejora, el icono
    13x13 con contorno encima y n gemas de nivel de 2 pixeles de arte abajo. Cacheada."""
    key = ("mini", k, n, maxn)
    t = _perk_tile_cache.get(key)
    if t is None:
        c = D.PERKS[k][1]
        a = pygame.Surface((17, 20), pygame.SRCALPHA)
        a.fill((12, 10, 16, 255), (1, 0, 15, 17)); a.fill((12, 10, 16, 255), (0, 1, 17, 15))
        a.fill((32, 30, 44, 255), (1, 1, 15, 15))
        a.fill((44, 42, 58, 255), (1, 1, 15, 1))
        edge = shade(c, -30)
        for x in range(1, 16):
            a.set_at((x, 0), edge); a.set_at((x, 16), shade(c, -75))
        for y in range(1, 16):
            a.set_at((0, y), edge); a.set_at((16, y), shade(c, -75))
        a.blit(perk_art(k), (1, 1))
        gx = 8 - (maxn * 3 - 1) // 2
        a.fill((10, 8, 14, 255), (gx - 1, 16, maxn * 3 + 1, 4))
        for i in range(maxn):
            on = i < n
            a.fill(shade(c, 40) if on else (52, 50, 62), (gx + i * 3, 17, 2, 2))
            if on:
                a.set_at((gx + i * 3, 17), (255, 255, 240))
        t = _perk_tile_cache[key] = px_up(a)
    return t


def perk_micro(k, n, maxn=5):
    """Ficha MICRO del HUD: 15x17 de arte x PX = 30x34 (mas chica que la mini). Marco del color de la mejora pegado
    al icono 13x13 y una tira de n puntitos de nivel de 1 pixel de arte abajo. Cacheada."""
    key = ("micro", k, n, maxn)
    t = _perk_tile_cache.get(key)
    if t is None:
        c = D.PERKS[k][1]
        a = pygame.Surface((15, 17), pygame.SRCALPHA)
        a.fill((32, 30, 44, 255), (1, 1, 13, 13))
        edge, dark = shade(c, -30), shade(c, -75)
        for x in range(1, 14):
            a.set_at((x, 0), edge); a.set_at((x, 14), dark)
        for y in range(1, 14):
            a.set_at((0, y), edge); a.set_at((14, y), dark)
        a.blit(perk_art(k), (1, 1))
        a.fill((10, 8, 14, 255), (2, 14, 11, 3))
        gx = 7 - (maxn * 2 - 1) // 2
        for i in range(maxn):
            a.set_at((gx + i * 2, 15), shade(c, 50) if i < n else (58, 56, 68))
        t = _perk_tile_cache[key] = px_up(a)
    return t


# =====================================================================  DIALOGO RPG (burbujas flotantes)
BUBBLE_TXT = 18          # tamaño de letra de los dialogos (legible: 13 px en el lienzo, 26 px a 1920x1080)
BUBBLE_MAXW = 300


def _who_color(kind):
    return {"hero": (150, 205, 255), "boss": (255, 120, 100), "npc": GOLD, "pet": (255, 180, 220)}.get(kind, GOLD)


def _wrap_like(body, lay):
    """Reparte el texto que ya se escribio (body) en los MISMOS renglones del texto completo (lay): asi las palabras
    no saltan de renglon mientras se escriben y la caja no cambia de tamaño."""
    out, i = [], 0
    for ln in lay:
        if i >= len(body):
            break
        seg = body[i:i + len(ln)]
        out.append(seg)
        i += len(ln)
        while i < len(body) and body[i] == " ":
            i += 1
    return out or [""]


_bal_cache = {}


def balanced_wrap(txt, maxw):
    """Ajuste de linea PAREJO para globos de dialogo: con la misma cantidad de renglones que el corte comun, busca el
    ancho MINIMO que la mantiene (busqueda binaria). Asi los renglones quedan de largo similar y nunca queda una
    palabra huerfana ("yo", "ciclope") sola abajo. Cacheado."""
    k = (txt, maxw)
    r = _bal_cache.get(k)
    if r is not None:
        return list(r)
    lay = pwrap(txt, maxw) or [""]
    if len(lay) >= 2 and "\n" not in txt:
        lo, hi = int(maxw * 0.45), maxw
        best = lay
        while lo <= hi:
            mid = (lo + hi) // 2
            cand = pwrap(txt, mid)
            if len(cand) <= len(lay) and max(pm_width(c) for c in cand) <= mid:
                best, hi = cand, mid - 1
            else:
                lo = mid + 1
        lay = best
    if len(_bal_cache) > 400:
        _bal_cache.clear()
    _bal_cache[k] = tuple(lay)
    return list(lay)


_keycap_cache = {}


def pix_box(s, x, y, w, h, fill, border, hi=None):
    """Caja de PIXEL ART nitida (cuadros de dialogo, respuestas, etiquetas): borde de 1 pixel de arte (PX), esquinas
    redondeadas con escalones de PX (sin curvas suaves ni anti-aliasing) y todo alineado a la grilla de arte.
    hi = brillo de 1 pixel de arte bajo el borde de arriba. Devuelve el rectangulo usado (x, y, w, h) ya alineado."""
    P = PX
    x, y = int(x) // P * P, int(y) // P * P
    w, h = max(4 * P, int(round(w / float(P))) * P), max(4 * P, int(round(h / float(P))) * P)
    pygame.draw.rect(s, border, (x + P, y, w - 2 * P, h))
    pygame.draw.rect(s, border, (x, y + P, w, h - 2 * P))
    pygame.draw.rect(s, fill, (x + 2 * P, y + P, w - 4 * P, h - 2 * P))
    pygame.draw.rect(s, fill, (x + P, y + 2 * P, w - 2 * P, h - 4 * P))
    if hi is not None:
        pygame.draw.rect(s, hi, (x + 2 * P, y + P, w - 4 * P, P))
    return x, y, w, h


def pix_tail(s, tx, y0, d, fill, border, n=5):
    """Colita de globo en ESCALONES de pixel art (vertical): punta hacia abajo (d = 1) o hacia arriba (d = -1).
    y0 = borde del globo del que sale (se superpone a su borde para que el relleno quede unido)."""
    P = PX
    tx = int(tx) // P * P
    for i in range(n):
        half = (n - i) * P
        yy = y0 + d * i * P - (P if d < 0 else 0)
        pygame.draw.rect(s, border, (tx - half, yy, 2 * half, P))
        if half > P:
            pygame.draw.rect(s, fill, (tx - half + P, yy, 2 * half - 2 * P, P))
    pygame.draw.rect(s, border, (tx - P, y0 + d * n * P - (P if d < 0 else 0), 2 * P, P))


def pix_tail_h(s, x0, ty, d, fill, border, n=4):
    """Colita lateral en escalones (respuestas del heroe): punta hacia la izquierda (d = -1) o la derecha (d = 1)."""
    P = PX
    ty = int(ty) // P * P
    for i in range(n):
        half = (n - i) * P
        xx = x0 + d * i * P - (P if d < 0 else 0)
        pygame.draw.rect(s, border, (xx, ty - half, P, 2 * half))
        if half > P:
            pygame.draw.rect(s, fill, (xx, ty - half + P, P, 2 * half - 2 * P))


def keycap_art(label, state="idle"):
    """TECLA FISICA de pixel art (10x11 de arte + contorno x PX = 24x26 px) para las respuestas 1/2/3 del dialogo: tapa clara con
    brillo arriba-izq., cara frontal oscura abajo (el BISEL que da altura) y contorno #121015.
      idle  = tecla de marfil, numero oscuro
      hov   = tapa dorada (se va a elegir esta)
      press = tecla HUNDIDA: baja 2 px de arte y el bisel desaparece
    Cacheado por (label, estado)."""
    key = (label, state)
    sp = _keycap_cache.get(key)
    if sp is not None:
        return sp
    top, top_l, side = ((236, 228, 206), (255, 252, 240), (150, 136, 112))
    if state == "hov":
        top, top_l, side = (255, 214, 120), (255, 240, 190), (176, 120, 40)
    elif state == "press":
        top, top_l, side = (226, 200, 140), (240, 220, 170), (150, 110, 50)
    aw, ah = 10, 11
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    dip = 2 if state == "press" else 0
    bev = 0 if state == "press" else 2
    fy = dip
    pygame.draw.rect(a, side, (0, fy + 1, aw, ah - fy - 1))                     # cara frontal (bisel)
    pygame.draw.rect(a, top, (0, fy, aw, ah - fy - bev - 1))                     # tapa
    pygame.draw.line(a, top_l, (1, fy), (aw - 2, fy))                            # brillo de arriba
    pygame.draw.line(a, top_l, (0, fy + 1), (0, ah - bev - 3))                   # brillo izquierdo
    pygame.draw.line(a, shade(top, -26), (aw - 1, fy + 1), (aw - 1, ah - bev - 2))
    for c in ((0, fy), (aw - 1, fy), (0, ah - 1), (aw - 1, ah - 1)):             # esquinas redondeadas
        a.set_at(c, (0, 0, 0, 0))
    b = pygame.Surface((aw + 2, ah + 2), pygame.SRCALPHA)
    b.blit(a, (1, 1))
    outline_art(b, (18, 16, 21))
    sp = px_up(b)
    num = pfont_surf(label, (44, 30, 26), PX, None, False, False, True)
    sp.blit(num, (sp.get_width() // 2 - num.get_width() // 2, PX + dip * PX + (ah - bev - 1 - dip) * PX // 2 - num.get_height() // 2 + PX))
    _keycap_cache[key] = sp
    return sp


class Dialogue:
    """Dialogos estilo RPG clasico.
    - Si quien habla esta en pantalla (gnomo, alcalde, pescador, jefe, mascota o el heroe), la linea sale en una
      BURBUJA FLOTANTE justo encima de su cabeza, con su nombre en una etiqueta y la cola apuntando a el.
      El jefe usa una burbuja oscura con borde rojo.
    - La narracion (sin hablante) o alguien fuera de pantalla usa una caja COMPACTA centrada abajo.
    - Preguntas: las RESPUESTAS salen como burbujas de chat pegadas al propio heroe (numeradas, del lado opuesto a
      la burbuja del NPC). Al elegir una, el heroe la DICE en su propia burbuja (mismo estilo que los NPC) y recien
      despues sigue la charla. Nombre: se escribe DENTRO de la burbuja.
    Avanzar: Espacio / Enter / E / clic."""

    def __init__(self):
        self.active = False
        self.kind = "say"
        self.who = ""
        self.full = ""
        self.shown = 0.0
        self.opts = []
        self.result = None
        self.done = False
        self.buf = ""
        self.at = None
        self.reply = None           # respuesta elegida que el heroe esta diciendo: {"i", "txt", "shown", "age"}

    TYPE_CPS = 40
    REPLY_HOLD = 1.3            # segundos que queda la respuesta del heroe (ya escrita) antes de seguir solo            # letras por segundo (efecto de escritura)
    PAGE_MAX = 92            # una "pagina" de dialogo nunca pasa de esto: lo largo se corta en mensajes breves
    PAGE_ONE = 124           # ...salvo UNA oracion sola de hasta esto: queda entera (no deja "señuelo)" suelto)
    PAD_X, PAD_Y = 22, 14    # margenes internos reales de las cajas (las letras nunca tocan el borde)

    @classmethod
    def paginate(cls, txt):
        """Corta un texto largo en mensajes cortos, por oraciones (y si una oracion sola es larguisima, por palabras)."""
        if len(txt) <= cls.PAGE_MAX:
            return [txt]
        import re
        parts = [p for p in re.split(r"(?<=[\.\!\?…])\s+", txt) if p]
        if len(parts) == 1 and len(txt) <= cls.PAGE_ONE:
            return [txt]
        pages, cur = [], ""
        for p in parts:
            if len(p) > cls.PAGE_MAX:                          # oracion gigante: en paginas PAREJAS, por palabras
                if cur:
                    pages.append(cur)
                    cur = ""
                pages += cls._even_split(p, cls.PAGE_MAX)
                continue
            if cur and len(cur) + 1 + len(p) > cls.PAGE_MAX:
                pages.append(cur)
                cur = p
            else:
                cur = (cur + " " + p).strip()
        if cur:
            pages.append(cur)
        return pages or [txt]

    @staticmethod
    def _even_split(p, mx):
        """Corta una oracion larga en n paginas de largo PAREJO (sin dejar 1 o 2 palabras sueltas en la ultima);
        prefiere cortar despues de una coma o antes de un parentesis."""
        words = p.split(" ")
        n = max(2, -(-len(p) // mx))
        target = len(p) / float(n)
        pages, cur = [], ""
        for i, wd in enumerate(words):
            cand = (cur + " " + wd).strip()
            left = len(words) - i
            if cur and len(pages) < n - 1 and (len(cand) > mx or (len(cur) >= target * 0.8 and (
                    cur.endswith(",") or wd.startswith("(")) ) or len(cand) > target * 1.12) and left > 2:
                pages.append(cur)
                cur = wd
            else:
                cur = cand
        if cur:
            pages.append(cur)
        return pages

    def say(self, who, txt, at=None):
        self.pages = self.paginate(str(txt))
        self.page = 0
        self.active, self.kind, self.who, self.full, self.shown, self.done, self.result = True, "say", who, self.pages[0], 0.0, False, None
        self.at = at
        self.age = 0.0
        self.blip_n = 0

    def last_page(self):
        return self.page >= len(getattr(self, "pages", [self.full])) - 1

    def ask(self, who, txt, opts, at=None):
        self.say(who, txt, at)
        self.kind, self.opts = "ask", opts
        self.reply = None

    def input(self, who, txt, default="", at=None):
        self.say(who, txt, at)
        self.kind, self.buf = "input", ""

    # ---------- quien habla
    def speaker(self, game):
        w = game.world
        if w is None:
            return None, "npc"
        if self.at is not None:
            e = self.at() if callable(self.at) else self.at
            return e, self._kind_of(e, w)
        who = self.who
        if not who:
            return None, "npc"
        p = w.player
        if who in ("__yo__", G.name):
            return p, "hero"
        for e in w.enemies:
            if (getattr(e, "kind", "") in ("jefe", "kraken")) and (who.startswith("EL MALDITO") or who == "???" or "Leviat" in who or "Tentass" in who):
                return e, "boss"
        for pt in w.pets:
            if pt.pid.capitalize() == who and getattr(pt, "visible", True):
                return pt, "pet"
        if who.startswith("Alcalde") and getattr(w, "mayor", None) is not None:
            return w.mayor, "npc"
        if ("Pescador" in who or "Pesquero" in who) and getattr(w, "fisher", None) is not None:
            return w.fisher, "npc"
        best, bd = None, 260
        key = who.split()[0].lower()
        for o in w.objs:                                         # NPC con ese nombre (o el gnomo mas cercano)
            if not hasattr(o, "wander"):
                continue
            nm = (getattr(o, "name", "") or "").lower()
            if nm and nm.split()[0] == key or (key == "gnomo" and "gnomo" in (o.sprite or "")):
                d = dist(o.x, o.y, p.x, p.y)
                if d < bd:
                    best, bd = o, d
        return best, "npc"

    def _kind_of(self, e, w):
        if e is w.player:
            return "hero"
        if getattr(e, "kind", "") in ("jefe", "kraken"):
            return "boss"
        if hasattr(e, "pid"):
            return "pet"
        return "npc"

    def anchor(self, game, e):
        if e is None:
            return None
        ox, oy = game.world.cam
        h = getattr(e, "vis_h", None) or getattr(e, "h", None) or 60
        if getattr(e, "kind", "") == "kraken":
            return W // 2, 70
        x, y = e.x - ox, e.y - oy - h - 6
        if not (10 < x < W - 10 and 30 < e.y - oy < H + 20):
            return None
        return x, max(34, y)

    def label(self):
        if self.who == "__yo__":
            return G.name if G.name != "Aventurero" else ""
        return self.who

    # ---------- dibujo
    def update_draw(self, s, inp, game):
        if not self.active:
            return
        if self.reply is not None:                               # el heroe esta diciendo la respuesta elegida
            self.update_reply(s, inp, game)
            return
        self.age = getattr(self, "age", 0.0) + game.dt_real
        self.shown = min(len(self.full), self.shown + self.TYPE_CPS * game.dt_real)
        n = int(self.shown)
        if n // 3 > getattr(self, "blip_n", 0) and n < len(self.full):   # sonidito de escritura cada 3 letras
            self.blip_n = n // 3
            if self.full[n - 1:n].strip():
                sfx("blip")
        full = n >= len(self.full)
        kind_now = self.kind if self.last_page() else "say"     # las preguntas / el nombre van en la ULTIMA pagina
        e, kind = self.speaker(game)
        anc = self.anchor(game, e)
        body = self.full[:int(self.shown)]
        if kind_now == "input" and full:
            body = self.full + " " + self.buf + ("_" if int(pygame.time.get_ticks() / 400) % 2 == 0 else " ")
        layout = self.full + (" " + "M" * 10 if kind_now == "input" else "")   # la caja se mide con el texto ENTERO
        if anc is not None:
            box = self.draw_bubble(s, anc, body, kind, layout)
        else:
            box = self.draw_box(s, body, layout)
        bx, by, bw, bh = box
        # indicador de "seguir": triangulito que late (y "1/3" si el mensaje sigue en otra pagina)
        if kind_now == "say" and full and int(pygame.time.get_ticks() / 350) % 2 == 0:
            cx, cy = bx + bw - 14, by + bh - 9
            col = (255, 200, 180) if kind == "boss" and anc else (90, 70, 60)
            pygame.draw.polygon(s, col, ((cx - 5, cy - 3), (cx + 5, cy - 3), (cx, cy + 3)))
        # la MISMA pulsacion que abrio la charla (E / clic) no puede saltarse la escritura: se ignora 0.2 s
        adv = self.age > 0.2 and (inp.hit(pygame.K_SPACE, pygame.K_RETURN, pygame.K_e) or bool(inp.clicks))
        if kind_now == "say":
            if adv:
                if not full:
                    self.shown = len(self.full)
                elif not self.last_page():                     # siguiente mensaje breve
                    self.page += 1
                    self.full, self.shown, self.age, self.blip_n = self.pages[self.page], 0.0, 0.0, 0
                else:
                    self.active, self.done = False, True
                inp.clicks.clear()
            elif self.age <= 0.2:
                inp.clicks.clear()
        elif kind_now == "ask" and full:
            self.draw_choices(s, inp, game, box)
        elif kind_now == "input" and full:
            for ch in inp.typed:
                if ch.isprintable() and len(self.buf) < 14:
                    self.buf += ch
            if inp.hit(pygame.K_BACKSPACE):
                self.buf = self.buf[:-1]
            hint = "Escribí tu nombre y apretá Enter"
            hw = pm_width(hint) + 20
            hx = max(8, min(W - hw - 8, bx + bw // 2 - hw // 2))
            hy = by + bh + 10 if anc is None else by - 46               # por ENCIMA de la etiqueta del nombre
            s.blit(_note_box(hw, 26), (hx, hy))
            ptext(s, hint, hx + hw // 2, hy + 8, (255, 235, 160), center=True, mixed=True)
            if inp.hit(pygame.K_RETURN) and self.buf.strip():
                self.result, self.active, self.done = self.buf.strip(), False, True
            inp.clicks.clear()

    # ---------- texto en la LETRA DE PIXEL del juego (misma tipografia en todas las cajas de dialogo)
    LH = 24                  # alto de renglon (la letra mixta mide 14 px de alto con descendentes)

    def _lines(self, body, layout, maxw):
        lay = balanced_wrap(layout or body, maxw)
        return lay, _wrap_like(body, lay)

    def _draw_lines(self, s, lay, lines, x, y, col, outline, typed):
        """Cada renglon se dibuja ENTERO (cacheado) y se recorta hasta la letra que ya se escribio: la caja no
        tiembla y no se re-dibuja la letra en cada frame."""
        for i, ln in enumerate(lines):
            if typed and i < len(lay) and lay[i].startswith(ln):
                ptext(s, lay[i], x, y + i * self.LH, col, mixed=True, outline=outline, shadow_=outline is not None,
                      upto=len(ln))
            else:
                ptext(s, ln, x, y + i * self.LH, col, mixed=True, outline=outline, shadow_=outline is not None)

    def _label(self, s, lab, x, y, brd, fill, col):
        """Etiqueta con el nombre de quien habla (letra de pixel)."""
        lw = pm_width(lab) + 14
        x, y, bw_, _ = pix_box(s, x, y, lw + 2, 22, fill, brd)
        ptext(s, lab, x + bw_ // 2, y + 6, col, center=True, mixed=True)
        return lw

    def draw_bubble(self, s, anc, body, kind, layout=None, lab=None, typed=None):
        ax, ay = anc
        lay, lines = self._lines(body, layout, BUBBLE_MAXW)
        if typed is None:
            typed = self.kind != "input" or not self.last_page()
        fw = max(pm_width(l) for l in lay)
        lh = self.LH
        lab = self.label() if lab is None else lab
        lab_w = (pm_width(lab) + 16) if lab else 0
        bw = max(120, fw + self.PAD_X * 2, lab_w + 24)             # la etiqueta del nombre entra sobre la burbuja
        bh = self.PAD_Y * 2 + lh * len(lay) - 6
        bx = int(max(8, min(W - bw - 8, ax - bw // 2)))
        by = int(ay - 14 - bh)
        tail_up = False
        top_room = 30 + (12 if lab else 0)                          # lugar para la etiqueta (sale 14 px por arriba)
        if by < top_room:                                           # sin lugar arriba: la burbuja va debajo
            by = int(ay + 14)
            tail_up = True
        if by + bh > OPTS_BOTTOM:                                   # nunca encima de la barra inferior
            by = OPTS_BOTTOM - bh
        hud_r, hud_b = 8 + 304 + 6, 8 + getattr(self, "hud_ph", 98) + 4   # panel de recursos (Hud)
        if bx < hud_r and by - 16 < hud_b:                          # ni el globo ni la etiqueta pisan el HUD
            if hud_r + bw <= W - 8 and ax + 40 > hud_r:
                bx = hud_r
            else:
                by = max(by, hud_b + 18)
        evil = kind == "boss"
        bg = (26, 10, 14) if evil else (246, 240, 226)
        brd = (190, 40, 30) if evil else (34, 24, 30)
        tc = (255, 222, 205) if evil else (44, 34, 40)
        bx_, by_, bw_, bh_ = pix_box(s, bx - 2, by - 2, bw + 4, bh + 4, bg, brd,
                                     None if evil else (255, 252, 244))   # borde nitido de pixel art
        tx = int(max(bx + 14, min(bx + bw - 14, ax)))
        if not tail_up:
            pix_tail(s, tx, by_ + bh_ - PX, 1, bg, brd)
        else:
            pix_tail(s, tx, by_ + PX, -1, bg, brd)
        if lab:                                                  # etiqueta con el nombre, arriba a la izquierda
            self._label(s, lab, bx + 8, by - 14, brd, (40, 30, 26) if not evil else (60, 12, 12), _who_color(kind))
        self._draw_lines(s, lay, lines, bx + self.PAD_X, by + self.PAD_Y + 2, tc,
                         (16, 4, 6) if evil else None, typed)
        return bx, by, bw, bh

    def draw_box(self, s, body, layout=None, lab=None):
        """Narracion o hablante fuera de pantalla: caja compacta, centrada abajo, con margenes internos reales."""
        maxw = 540
        lay, lines = self._lines(body, layout, maxw)
        typed = self.kind != "input" or not self.last_page()
        fw = max(pm_width(l) for l in lay)
        lh = self.LH
        bw = max(260, min(maxw + 60, fw + self.PAD_X * 2 + 8))
        bh = self.PAD_Y * 2 + lh * len(lay) - 6
        bx, by = W // 2 - bw // 2, H - bh - 24
        if self.kind == "ask":                                   # con respuestas: la caja queda sobre la barra
            by = OPTS_BOTTOM - bh
        bx, by = bx // PX * PX, by // PX * PX
        bw, bh = (bw + 1) // PX * PX, (bh + 1) // PX * PX
        s.blit(mc_slot(bw, bh), (bx, by))
        pygame.draw.rect(s, (8, 6, 12), (bx, by, bw, bh), PX)                         # borde de 1 pixel de arte
        pygame.draw.rect(s, GOLD, (bx + PX, by + PX, bw - 2 * PX, bh - 2 * PX), PX)
        for cx_, cy_ in ((bx, by), (bx + bw - PX, by), (bx, by + bh - PX), (bx + bw - PX, by + bh - PX)):
            pygame.draw.rect(s, (0, 0, 0), (cx_, cy_, PX, PX))                       # esquinas en escalon
        for cx_, cy_ in ((bx + 3 * PX, by + 3 * PX), (bx + bw - 4 * PX, by + 3 * PX), (bx + 3 * PX, by + bh - 4 * PX),
                         (bx + bw - 4 * PX, by + bh - 4 * PX)):
            pygame.draw.rect(s, GOLD, (cx_, cy_, PX, PX))                            # remaches en las esquinas
        lab = self.label() if lab is None else lab
        if lab:
            lw = pm_width(lab) + 14
            self._label(s, lab, bx + bw // 2 - lw // 2 - 1, by - 12, GOLD, (40, 32, 20), GOLD)
        self._draw_lines(s, lay, lines, bx + self.PAD_X + 4, by + self.PAD_Y + 2, (236, 232, 218), (16, 10, 14), typed)
        return bx, by, bw, bh

    # ---------- RESPUESTAS como chat del heroe
    CH_H = 32                # alto de cada burbuja de respuesta (entra la tecla 1/2 con su bisel)
    CH_TXT_W = 300           # ancho MAXIMO del texto de una respuesta: si no entra, se corta en renglones
    CH_LH = 20               # alto de cada renglon extra de una respuesta larga
    CH_GAP = 10              # aire entre burbujas
    CH_FS = 14               # letra nitida (capa de alta resolucion), sin inflar

    def _hero_label(self):
        """Nombre del jugador bien capitalizado ("felipe" -> "Felipe"); "Vos" si todavia no tiene."""
        n = (G.name or "").strip()
        if not n or n == "Aventurero":
            return "Vos"
        return " ".join(p_[:1].upper() + p_[1:] for p_ in n.split(" "))

    def _choice_layout(self, game, npc_box):
        """Rectangulos de las burbujas de respuesta: columna pegada al heroe, del lado CONTRARIO a la burbuja del NPC
        (si no hay lugar, del otro lado), centrada a la altura del torso; nunca baja de la barra inferior."""
        w = game.world
        p = w.player if w is not None else None
        lines = self.opt_lines()
        ws = [max(pm_width(t) for t in ls) + 58 for ls in lines]  # misma letra de pixel que los globos (ancho ACOTADO)
        hs = [self.CH_H + (len(ls) - 1) * self.CH_LH for ls in lines]
        ys = [sum(hs[:i]) + i * self.CH_GAP for i in range(len(hs))]
        n = len(ws)
        tot_h = sum(hs) + (n - 1) * self.CH_GAP
        anc = self.anchor(game, p) if p is not None else None
        if anc is None:                                          # heroe fuera de cuadro: columna centrada abajo
            mw = max(ws)
            y0 = OPTS_BOTTOM - tot_h
            return [(W // 2 - mw // 2, y0 + ys[i], mw, hs[i]) for i in range(n)], None
        hx, hy = p.x - w.cam[0], p.y - w.cam[1]
        cy = hy - 34                                             # altura del pecho
        nb_x = npc_box[0] + npc_box[2] / 2.0 if npc_box else W / 2
        sides = (-1, 1) if nb_x >= hx else (1, -1)               # primero el lado opuesto al NPC
        mw = max(ws)
        for side in sides:
            x0 = hx + 34 if side > 0 else hx - 34 - mw
            if 8 <= x0 and x0 + mw <= W - 8:
                break
        x0 = max(8, min(W - 8 - mw, x0))
        top_ = 44 + 28                                           # nunca pegadas arriba (lugar para la etiqueta)
        if x0 < 330:                                             # ni debajo del panel de recursos
            top_ = max(top_, 8 + getattr(game.hud, "ph", 96) + 34)
        y0 = int(max(top_, min(OPTS_BOTTOM - tot_h, cy - tot_h / 2.0)))
        if npc_box:                                              # si pisa la burbuja del NPC, baja debajo de ella
            bx, by, bw, bh = npc_box
            if x0 < bx + bw and bx < x0 + mw and y0 < by + bh + 10 and by < y0 + tot_h:
                y0 = int(min(OPTS_BOTTOM - tot_h, by + bh + 22))
        rows = []
        for i, w_ in enumerate(ws):
            x = x0 + (mw - w_ if side < 0 else 0)                # alineadas contra el heroe
            rows.append((int(x), y0 + ys[i], w_, hs[i]))
        return rows, (side, hx, cy)

    def opt_lines(self):
        """Renglones de cada respuesta: word-wrap limpio dentro de CH_TXT_W (nunca cruzan la pantalla)."""
        return [pwrap(str(o), self.CH_TXT_W) or [""] for o in self.opts]

    def _chat(self, s, x, y, w_, h_, txt, num, hov, tail, pressed=False):
        """Una burbuja de respuesta: estilo chat del dialogo (fondo crema, borde oscuro), filo azul del heroe,
        numerito a la izquierda y colita hacia el heroe."""
        brd = (236, 196, 110) if hov else (34, 24, 30)
        bg = (255, 250, 236) if hov else (246, 240, 226)
        if hov:
            y -= 2
        bx_, by_, bw_, bh_ = pix_box(s, x - 2, y - 2, w_ + 4, h_ + 4, bg, brd)               # borde nitido de pixel art
        pygame.draw.rect(s, (150, 205, 255), (bx_ + 2 * PX, by_ + 3 * PX, PX, bh_ - 6 * PX))  # filo del heroe
        if tail is not None:
            side, hx, cy = tail
            ty_ = by_ + bh_ // 2
            if side > 0:                                         # burbuja a la derecha: colita hacia la izquierda
                pix_tail_h(s, bx_ + PX, ty_, -1, bg, brd)
            else:
                pix_tail_h(s, bx_ + bw_ - PX, ty_, 1, bg, brd)
        st = "press" if pressed else ("hov" if hov else "idle")
        kc = keycap_art(str(num), st)                                                           # tecla fisica 1/2
        kh = kc.get_height()
        s.blit(kc, (bx_ + 5 * PX, by_ + (bh_ - kh) // 2 // PX * PX))                          # con aire contra los bordes
        ls = pwrap(str(txt), self.CH_TXT_W) or [""]
        ty = y + h_ // 2 - 7 - (len(ls) - 1) * self.CH_LH // 2                                 # renglones centrados
        for j, ln in enumerate(ls):
            ptext(s, ln, bx_ + 5 * PX + kc.get_width() + 10, ty + j * self.CH_LH, (44, 34, 40), mixed=True,
                  outline=None, shadow_=False)
        return y

    def draw_choices(self, s, inp, game, box):
        """Respuestas del heroe como CHATBOX junto a el. Clic o 1-9 para elegir: el heroe la dice y sigue la charla."""
        rows, tail = self._choice_layout(game, box)
        if tail is not None:                                     # etiqueta con el nombre del heroe sobre la columna
            x0 = min(r[0] for r in rows)
            self._label(s, self._hero_label(), x0 + 4, rows[0][1] - 26, (34, 24, 30), (40, 30, 26), _who_color("hero"))
        keys = pygame.key.get_pressed()
        mdown = pygame.mouse.get_pressed()[0]
        for i, (x, y, w_, h_) in enumerate(rows):
            hov = inside(inp.mouse, x, y, w_, h_)
            prs = (i < 9 and keys[pygame.K_1 + i]) or (hov and mdown)
            self._chat(s, x, y, w_, h_, self.opts[i], i + 1, hov, tail, prs)
            if clicked(inp, x, y, w_, h_) or inp.hit(pygame.K_1 + i):
                sfx("ui")
                self.reply = dict(i=i, txt=str(self.opts[i]), shown=0.0, age=0.0, blip=0)
                inp.clicks.clear()
                break

    def update_reply(self, s, inp, game):
        """El heroe DICE la respuesta elegida en su propia burbuja (escribiendose), y despues sigue el dialogo:
        con Espacio / Enter / E / clic o solo, a los REPLY_HOLD segundos."""
        r = self.reply
        dt = game.dt_real
        r["age"] += dt
        r["shown"] = min(len(r["txt"]), r["shown"] + self.TYPE_CPS * 1.5 * dt)
        n = int(r["shown"])
        if n // 3 > r["blip"] and n < len(r["txt"]):
            r["blip"] = n // 3
            sfx("blip")
        full = n >= len(r["txt"])
        if full:
            r["hold"] = r.get("hold", 0.0) + dt
        w = game.world
        p = w.player if w is not None else None
        anc = self.anchor(game, p) if p is not None else None
        body = r["txt"][:n]
        if anc is not None:
            box = self.draw_bubble(s, anc, body, "hero", r["txt"], lab=self._hero_label(), typed=True)
        else:
            box = self.draw_box(s, body, r["txt"], lab=self._hero_label())
        if full and int(pygame.time.get_ticks() / 350) % 2 == 0:
            bx, by, bw, bh = box
            pygame.draw.polygon(s, (90, 70, 60), ((bx + bw - 19, by + bh - 12), (bx + bw - 9, by + bh - 12), (bx + bw - 14, by + bh - 6)))
        adv = r["age"] > 0.25 and (inp.hit(pygame.K_SPACE, pygame.K_RETURN, pygame.K_e) or bool(inp.clicks))
        if adv and not full:
            r["shown"] = len(r["txt"])
        elif (adv and full) or r.get("hold", 0.0) >= self.REPLY_HOLD:
            self.result, self.active, self.done = r["i"], False, True
            self.reply = None
        inp.clicks.clear()


# borde inferior de las RESPUESTAS de dialogo: 14 px de margen limpio sobre la barra inferior (habilidades/pociones,
# cuya fila de pestañitas empieza en H - 84; ver Hud.hotbar)
OPTS_BOTTOM = H - 84 - 14


# =====================================================================  NOTIFICACIONES (compactas, estilo RPG)
NOTE_TXT = 16
NOTE_MAXW = 250


_skull_cache = []


def _skull_icon():
    """Calavera de pixel (9x9 de arte, x PX) para el contador de enemigos."""
    if not _skull_cache:
        rows = (".ooooooo.", "oBBBBBBBo", "oBBBBBBBo", "oBEEBEEBo", "oBEEBEEBo", "oBBBNBBBo", ".oBBBBBo.", ".oBoBoBo.", "..ooooo..")
        a = pygame.Surface((9, 9), pygame.SRCALPHA)
        for yy, r in enumerate(rows):
            for xx, ch in enumerate(r):
                if ch != ".":
                    a.set_at((xx, yy), {"o": (20, 10, 12), "B": (226, 214, 190), "E": (16, 6, 8), "N": (60, 40, 36)}[ch])
        _skull_cache.append(pygame.transform.scale(a, (18, 18)))
    return _skull_cache[0]


def boss_bar_on(game):
    """Hay barra de jefe arriba (jefe del campo o Tentass): los botones y los avisos bajan para no pisarla."""
    w = game.world
    if w is None:
        return False
    for e in w.enemies:
        if getattr(e, "dying", False):
            continue
        if getattr(e, "kind", "") == "kraken" or (type(e).__name__ == "Boss" and not getattr(e, "invulnerable", False)) \
                or getattr(e, "bossbar", None):
            return True
    return False


def award_banner(s, game):
    """Aviso COMPACTO de premio de la tragaperras: una sola placa de pixel de una linea, a la IZQUIERDA debajo del
    panel de recursos (zona libre: no tapa al heroe, ni el HUD de arriba, ni la barra de abajo). Dice que toco y que
    hace: [icono] GOLPES ELECTRICOS · Tus golpes sueltan una cadena de rayos · Nv 1/5. Entra deslizando y se
    desvanece. Siempre hay uno solo (el nuevo reemplaza al anterior)."""
    if not getattr(game, "awards", None) or game.ui:
        return
    a = game.awards[0]
    t, life, col = a["t"], a["life"], a["col"]
    k_in = min(1.0, t / 0.2)
    k_out = min(1.0, max(0.0, (life - t) / 0.6))
    if k_out <= 0.02:
        return
    hud = getattr(game, "hud", None)
    y = max(8 + getattr(hud, "ph", 96) + 10, getattr(hud, "perk_bottom", 0) + 8)   # debajo de la fila de mejoras
    name = a["title"]
    desc = a["desc"]
    sub = a.get("sub") or ""
    ico = 28 if a.get("perk") else 0
    nw = font(15, True).size(name)[0]
    sw = font(13, True).size(sub)[0] + 12 if sub else 0
    maxw = 440                                                   # nunca llega al centro (donde esta el heroe)
    room = maxw - 20 - ico - nw - 14 - sw
    while desc and font(13).size(desc)[0] > room:              # se acorta la descripcion si no entra
        desc = desc[:-2].rstrip() + "…" if len(desc) > 3 else ""
        if desc == "…":
            desc = ""
            break
    dw = font(13).size(desc)[0] if desc else 0
    bw = 20 + ico + nw + (14 + dw if desc else 0) + sw
    bh = 30
    x = 8 - int((1.0 - ease_out(k_in, 3)) * 30)
    srf = pygame.Surface((bw, bh), pygame.SRCALPHA)
    pygame.draw.rect(srf, (6, 4, 8, 230), (0, 0, bw, bh), border_radius=5)
    pygame.draw.rect(srf, (20, 16, 24, 236), (1, 1, bw - 2, bh - 2), border_radius=4)
    pygame.draw.rect(srf, col, (1, 1, 3, bh - 2), border_radius=2)                 # filo del color del premio
    pygame.draw.rect(srf, (90, 74, 50), (0, 0, bw, bh), 1, border_radius=5)
    srf.set_alpha(int(255 * k_out))
    s.blit(srf, (x, y))
    tx = x + 12
    if a.get("perk"):
        perk_icon(s, a["perk"], tx + 10, y + 15, 10)
        tx += ico
    if k_out > 0.35:                                            # texto nitido; se va con el fundido
        text(s, name, tx, y + 7, 15, col, bold=True, outline=True)
        tx += nw + 14
        if desc:
            text(s, desc, tx, y + 8, 13, (226, 224, 214))
        if sub:
            text(s, sub, x + bw - 8, y + 8, 13, GOLD, bold=True, right=True)


def notes(s, game):
    """Avisos arriba a la derecha (debajo de los botones): caja oscura con borde dorado y remaches, ancho JUSTO al
    texto (maximo NOTE_MAXW, hace salto de linea en vez de cortarse), icono a la izquierda, texto centrado en
    vertical. Entran deslizando desde la derecha y se desvanecen."""
    y = 104 if boss_bar_on(game) else 80                         # debajo de los botones (la oleada va al centro)
    for n in game.notes:
        a = int(255 * min(1, n["t"] / 0.6))
        slide = int(max(0, (n["t"] - 2.9)) * 700)
        ic = icon_of(n["icon"], 24) if n.get("icon") else None
        lines = pwrap(n["txt"], NOTE_MAXW)
        tw = max(pm_width(l) for l in lines)
        bw = tw + 24 + (30 if ic else 0)
        bh = max(32, 14 + 22 * len(lines))
        x = W - 14 - bw + slide
        box = _note_box(bw, bh)
        if a < 255:
            box = box.copy()
            box.set_alpha(a)
        s.blit(box, (x, y))
        tx = x + 12
        if ic:
            s.blit(ic, (x + 8, y + bh // 2 - 12))
            tx += 30
        for i, ln in enumerate(lines):
            ptext(s, ln, tx, y + bh // 2 - 22 * len(lines) // 2 + 6 + i * 22, (246, 240, 226), mixed=True)
        y += bh + 6


_note_cache = {}


def _note_box(w, h):
    b = _note_cache.get((w, h))
    if b is None:
        b = pygame.Surface((w, h), pygame.SRCALPHA)
        b.fill((18, 16, 24, 232))
        pygame.draw.rect(b, (8, 6, 12), (0, 0, w, h), 1)
        pygame.draw.rect(b, (*GOLD, 255), (1, 1, w - 2, h - 2), 1)
        pygame.draw.rect(b, (255, 226, 130, 50), (2, 2, w - 4, 1))
        for cx, cy in ((3, 3), (w - 5, 3), (3, h - 5), (w - 5, h - 5)):
            pygame.draw.rect(b, (255, 226, 130), (cx, cy, 2, 2))
        _note_cache[(w, h)] = b
    return b


# =====================================================================  HUD
def prompt_plate(s, t, cx, y):
    """Aviso de interaccion integrado: plaquita oscura con borde dorado, la TECLA de pixel y el texto en letra de pixel
    (antes era texto suelto flotando con otra tipografia)."""
    key = S.label("interact")
    if ": " in t and len(t.split(": ", 1)[0]) <= 6:                # "E: Entrar a la cabaña" -> [E] Entrar a la cabaña
        key, t = t.split(": ", 1)
    kc = key_cap(key)
    tw = ptext_w(t)
    pw, ph = kc.get_width() + tw + 26, 36
    x = cx - pw // 2
    s.blit(_note_box(pw, ph), (x, y))
    s.blit(kc, (x + 8, y + 5))
    ptext(s, t, x + 16 + kc.get_width(), y + 12, (255, 240, 180))


def U_INV(): return InventoryUI()
def U_CHAR(): return CharacterUI()
def U_QUEST(): return QuestBook()
def U_PAUSE(): return Pause()


class Hud:
    """HUD con ICONOS de pixel art (hudicons.py): corazones de vida, gotas de maná o rayos de aguante,
    llamas de furia para la habilidad [Q], carcaj de flechas del Tirador y barra de XP segmentada.
    Todo en la misma grilla de arte que el mundo (x PX), con contorno oscuro."""
    HEARTS = 10           # 10 corazones = vida máxima (cada uno vale max/10, se vacía por columnas)
    ORBS = 10             # 10 gotas / rayos = maná o aguante máximo
    FLAMES = 5            # 5 llamas = 100 de furia (cada una 20; la habilidad cuesta 40 = 2 llamas)

    def __init__(self):
        self.ghost = 1.0          # vida "fantasma" que baja despacio tras un golpe (se ve en blanco)
        self.last_hp = None
        self.hit_t = 0.0          # sacudida del HUD al recibir daño
        self.heal_t = 0.0         # brillo al curarse
        self.t = 0.0
        self.jit = [0] * self.HEARTS
        self.jit_t = 0.0

    def row(self, s, kind, x, y, n, frac, ghost=0.0, glow=False, gap=2, bob=None):
        """Dibuja n iconos en fila. frac/ghost en 0..1 del recurso total. Devuelve la x final."""
        iw, ih = HI.size(kind)
        tot, gt = frac * n, max(frac, ghost) * n
        for i in range(n):
            f = HI.fill_of(tot, i, kind)
            gfull = HI.fill_of(gt, i, kind)
            dy = bob[i] if bob else 0
            s.blit(HI.icon(kind, f, gfull - f, glow), (x + i * (iw + gap), y + dy))
        return x + n * (iw + gap)

    def draw(self, s, game):
        p = game.world.player
        dt = game.dt_real
        self.t += dt
        mhp = max(1, G.max_hp())
        frac = max(0.0, p.hp / mhp)
        if self.last_hp is not None:
            if p.hp < self.last_hp:
                self.hit_t = 0.35
            elif p.hp > self.last_hp + 0.5:
                self.heal_t = 0.4
        self.last_hp = p.hp
        self.hit_t = max(0.0, self.hit_t - dt)
        self.heal_t = max(0.0, self.heal_t - dt)
        self.ghost = max(frac, self.ghost - dt * 0.6)
        # con poca vida los corazones tiemblan (1 pixel de arte), como en Minecraft
        self.jit_t -= dt
        if self.jit_t <= 0:
            self.jit_t = 0.07
            low = frac <= 0.25
            self.jit = [(random.choice((-PX, 0, PX)) if low else 0) for _ in range(self.HEARTS)]
        tir = G.cls == "tirador"
        war = G.cls == "guerrero"
        # PANEL SUPERIOR IZQUIERDO = solo RECURSOS (vida, mana/aguante, furia, flechas, XP, clase y oro).
        # Las habilidades van en la barra de abajo, junto a las rapidas.
        ph = 98 + (24 if war else 0) + (26 if tir else 0)        # la fila de clase/oro queda ADENTRO, con margen
        self.ph = ph
        shx = int(math.sin(self.t * 70) * 3) if self.hit_t > 0 else 0          # sacudida corta al recibir daño
        panel(s, 8, 8, 304, ph, 190)
        x0 = 16 + shx
        # --- VIDA: corazones (blanco = lo que se acaba de perder; parpadea)
        blink = self.hit_t > 0 or int(self.t * 8) % 2 == 0
        y = 16
        ex = self.row(s, "heart", x0, y, self.HEARTS, frac, self.ghost if blink else frac, bob=self.jit)
        hc = (255, 120, 120) if frac <= 0.25 else ((170, 255, 170) if self.heal_t > 0 else (255, 225, 225))
        ptext(s, "%d/%d" % (max(0, p.hp), mhp), ex + 4, y + 2, hc)
        # --- MANÁ (mago: gotas) o AGUANTE (resto: rayos) -> disparos del mago y dash de todos
        mm = max(1, G.mana_max())
        kind = "drop" if G.cls == "mago" else "bolt"
        y = 40
        low_res = p.mana < (G.mana_cost() if G.cls == "mago" else G.dash_cost())
        ex = self.row(s, kind, x0, y, self.ORBS, p.mana / mm)
        ptext(s, "%d" % p.mana, ex + 4, y + 2, (255, 140, 120) if low_res else ((170, 205, 255) if kind == "drop" else (255, 225, 140)))
        y = 64
        if war:                                                     # --- FURIA (solo Guerrero): es un recurso
            ready = p.rage >= 40
            pulse = ready and int(self.t * 4) % 2 == 0
            ex = self.row(s, "flame", x0, y, self.FLAMES, p.rage / 100.0, glow=pulse)
            ptext(s, "%d" % int(p.rage), ex + 4, y + 2, (255, 200, 120) if ready else (190, 150, 130))
            y += 24
        # --- CARCAJ (tirador): una flecha por proyectil; al recargar se rellenan de abajo hacia arriba
        if tir:
            am = max(1, G.ammo_max())
            aw = max(6, min(12, 268 // am))
            if p.reload_t > 0:
                k = 1 - p.reload_t / max(0.01, G.reload_time())
                for i in range(am):
                    f = HI.fill_of(k * am, i, "arrow")
                    s.blit(HI.icon("arrow", f), (x0 + i * aw, y))
                ptext(s, "Recargando...", x0 + am * aw + 4, y + 4, (200, 200, 220))
            else:
                n = HI.steps("arrow")
                for i in range(am):
                    s.blit(HI.icon("arrow", n if i < p.ammo else 0), (x0 + i * aw, y))
            y += 26
        # --- XP: barra segmentada con el nivel a la derecha (sin nada encima)
        y += 2
        HI.xp_bar(s, x0, y, 100, G.xp / max(1, G.xp_needed(max(1, G.level))))
        ptext(s, "Nv %d" % G.level, 304, y - 2, (150, 255, 110), right=True)
        y += 16
        ptext(s, D.CLASSES[G.cls]["n"], 16, y, GOLD)
        ptext(s, "Oro %d" % G.gold, 304, y, (255, 215, 80), right=True)
        if game.zone_name == "aldea":
            self.clock(s)
        elif game.zone_name == "campo":
            self.wave_panel(s, game)
        self.shortcuts(s, game)
        self.hotbar(s, game)
        self.perk_row(s, game)
        t = game.prompt_text
        if t and not game.ui and not game.dlg.active:
            prompt_plate(s, t, W // 2, H - 112)
        notes(s, game)
        time_card(s, game)
        award_banner(s, game)

    PERK_PER_ROW = 5         # fichas por fila: si hay mas, la fila nueva se apila ENCIMA de la anterior

    def perk_row(self, s, game):
        """Mejoras de la TRAGAPERRAS (solo G.perks) en fichas MICRO de pixel art (15x17 de arte x PX = 30x34),
        SIEMPRE ancladas ABAJO A LA DERECHA, a la derecha de la barra inferior (sin tocarla) y con margen: filas de
        hasta 5 que crecen hacia ARRIBA (la 6.a mejora abre una fila nueva encima), nunca hacia la izquierda ni hacia
        el HUD de arriba. self.perk_top = borde superior del bloque (0 si no hay mejoras)."""
        self.perk_bottom = 0
        self.perk_top = 0
        got = [(k, G.perks.get(k, 0)) for k in D.PERKS if G.perks.get(k, 0) > 0]
        if not got:
            return
        tw, th, gp, n_ = 30, 34, 4, self.PERK_PER_ROW
        right, bottom = W - 12, H - 10
        for i, (k, n) in enumerate(got):
            x = right - (i % n_ + 1) * tw - (i % n_) * gp            # la 1.a mejora va pegada al borde derecho
            y = bottom - (i // n_ + 1) * th - (i // n_) * gp
            s.blit(perk_micro(k, min(n, 5)), (x, y))
        self.perk_top = bottom - ((len(got) - 1) // n_ + 1) * (th + gp) + gp

    def clock(self, s):
        """Dia y hora (reloj ESTRICTO de 24 h: 00:00 a 23:59) en una plaquita de pixel con sol o luna."""
        h = G.hour % 24.0
        hh, mm = int(h), int((h % 1) * 60)
        label = "Día %d  %02d:%02d" % (G.day, hh, mm)
        tw = ptext_w(label)
        pw, ph_ = tw + 44, 30
        x, y = W - 14 - pw, 8
        panel(s, x, y, pw, ph_, 200)
        night = h >= 19 or h < 6.5
        cx, cy = x + 16, y + 15
        if night:                                                   # luna en cuarto
            pygame.draw.circle(s, (236, 232, 200), (cx, cy), 7)
            pygame.draw.circle(s, (34, 30, 46), (cx + 4, cy - 2), 6)
        else:                                                       # sol de pixel
            pygame.draw.rect(s, (255, 210, 80), (cx - 5, cy - 5, 10, 10))
            for dx, dy in ((0, -9), (0, 7), (-9, 0), (7, 0)):
                pygame.draw.rect(s, (255, 230, 120), (cx + dx - 1, cy + dy - 1, 4, 4))
        ptext(s, label, x + 32, y + 9, (255, 240, 200))

    SLOT = 52            # casillas de la barra inferior (habilidades + rapidas): mismo tamaño y mismo marco

    @staticmethod
    def _tab(s, txt, x, y, col, right=False):
        """Pestañita de pixel (tecla o cantidad) montada SOBRE el borde de la casilla: no tapa el icono."""
        w_ = ptext_w(txt) + 10
        x_ = x - w_ if right else x
        pygame.draw.rect(s, (8, 6, 14), (x_ - 1, y - 1, w_ + 2, 20), border_radius=4)
        pygame.draw.rect(s, (30, 30, 46), (x_, y, w_, 18), border_radius=3)
        pygame.draw.rect(s, EDGE, (x_, y, w_, 18), 1, border_radius=3)
        ptext(s, txt, x_ + 5, y + 2, col)

    def _slot(self, s, x, y, ready):
        S_ = self.SLOT
        panel(s, x, y, S_, S_, 200)
        if ready:                                                   # lista: filo dorado
            pygame.draw.rect(s, GOLD, (x + 2, y + 2, S_ - 4, S_ - 4), 1, border_radius=6)

    def hotbar(self, s, game):
        """BARRA INFERIOR: habilidades de la clase (Q, X...) | rapidas 1-2-3 (ver _hotbar_draw). Se dibuja en una
        banda aparte para poder: (a) abrir un HUECO al centro en zonas que lo piden (World.hud_gap: la puerta de la
        cabaña queda despejada) y (b) volverse translucida cuando el heroe camina por detras de una casilla."""
        S_ = self.SLOT
        bh = S_ + 34
        by = H - bh
        band = getattr(self, "_band", None)
        if band is None or band.get_size() != (W, bh):
            band = self._band = pygame.Surface((W, bh), pygame.SRCALPHA)
        band.fill((0, 0, 0, 0))
        rects = self._hotbar_draw(band, game, bh - S_ - 22, getattr(game.world, "hud_gap", 0))
        w = game.world
        p = w.player
        px_, py_ = p.x - w.cam[0], p.y - w.cam[1]
        hx0, hy0 = px_ - 15, py_ - 49 - by                           # el heroe (con margen), en coords de la banda
        behind = any(hx0 < r.x + r.w and r.x < hx0 + 30 and hy0 < r.y + r.h and r.y < hy0 + 58 for r in rects)
        a_ = getattr(self, "_band_a", 255.0)
        a_ += ((80 if behind else 255) - a_) * 0.25
        self._band_a = a_
        band.set_alpha(min(255, int(a_ + 0.5)))
        s.blit(band, (0, by))

    def _hotbar_draw(self, s, game, y, gap_c=0):
        """BARRA INFERIOR unificada, centrada: habilidades de la clase (Q, X...) | rapidas 1-2-3. Todas las casillas
        con el mismo marco y el icono centrado; la TECLA va en una pestañita arriba a la izquierda y la CANTIDAD
        (o el costo / la recarga) en otra abajo a la derecha, montadas sobre el borde: nada tapa el icono."""
        p = game.world.player
        S_, gap, sep = self.SLOT, 12, 26
        sks = D.SKILLS.get(G.cls, [])
        n_sk, n_po = len(sks), len(G.potion_slots)
        sep = max(sep, gap_c)                                       # hueco central pedido por la zona
        tot = n_sk * S_ + max(0, n_sk - 1) * gap + (sep if n_sk else 0) + n_po * S_ + max(0, n_po - 1) * gap
        if gap_c and n_sk:                                          # el hueco queda CENTRADO en pantalla
            x = W // 2 - sep // 2 - (n_sk * S_ + (n_sk - 1) * gap)
        else:
            x = W // 2 - tot // 2
        rects = []
        for n_, sk_ in enumerate(sks, 1):
            ok_ = p.skill_ready(n_)
            cd_ = p.skill_cd(n_)
            self._slot(s, x, y, ok_)
            rects.append(pygame.Rect(x, y, S_, S_))
            ic = skill_icon(G.cls, n_, 36)
            if ic is not None:
                if not ok_:
                    ic = ic.copy(); ic.set_alpha(95)
                s.blit(ic, (x + S_ // 2 - ic.get_width() // 2, y + S_ // 2 - ic.get_height() // 2))
            self._tab(s, S.label(sk_[0]), x - 4, y - 8, (255, 236, 180) if ok_ else (176, 176, 196))
            if G.cls == "asesino" and n_ == 2:                      # stock de shurikens en su casilla
                self._tab(s, "%d/%d" % (p.shuriken, D.SHURIKEN_MAX), x + S_ + 4, y + S_ - 10,
                          (240, 236, 226) if p.shuriken else (255, 130, 110), right=True)
            elif cd_ > 0.05:                                       # recarga: segundos grandes al centro
                ptext(s, "%d" % math.ceil(cd_), x + S_ // 2, y + S_ // 2 - 7, (255, 236, 180), scale=PX + 1, center=True)
            elif sk_[3]:                                            # costo (rojo si no alcanza)
                self._tab(s, "%d" % sk_[3], x + S_ + 4, y + S_ - 10, (255, 236, 180) if ok_ else (255, 130, 110), right=True)
            x += S_ + gap
        if n_sk and not gap_c:                                      # separador entre habilidades y rapidas
            cx_ = x - gap + sep // 2
            pygame.draw.line(s, (110, 84, 44), (cx_, y + 8), (cx_, y + S_ - 8), 2)
            pygame.draw.polygon(s, GOLD, [(cx_, y + S_ // 2 - 4), (cx_ + 4, y + S_ // 2), (cx_, y + S_ // 2 + 4), (cx_ - 4, y + S_ // 2)])
        if n_sk:
            x += sep - gap
        for i, pid in enumerate(G.potion_slots):
            n = G.count(pid)
            self._slot(s, x, y, False)
            rects.append(pygame.Rect(x, y, S_, S_))
            ic = icon_of(pid, 36)
            if ic:
                if n == 0:
                    ic = ic.copy(); ic.set_alpha(80)
                s.blit(ic, (x + S_ // 2 - ic.get_width() // 2, y + S_ // 2 - ic.get_height() // 2))
            self._tab(s, str(i + 1), x - 4, y - 8, (210, 210, 228))
            self._tab(s, "x%d" % n, x + S_ + 4, y + S_ - 10, (240, 236, 226) if n else (150, 140, 140), right=True)
            x += S_ + gap
        return rects

    def wave_panel(self, s, game):
        """OLEADA N + ENEMIGOS RESTANTES arriba AL CENTRO (estilo incursion): titulo en letra de pixel, calavera,
        numero y barra que se vacia. Entre oleadas muestra la cuenta regresiva. No pisa el panel ni los botones."""
        w = game.world
        if getattr(w, "boss_wave", False):
            return
        alive = sum(1 for e in w.enemies if e.alive)
        tot = max(1, getattr(w, "wave_total", alive) or alive)
        pw, ph = 236, 50
        x, y = W // 2 - pw // 2, 8
        s.blit(gframe(pw, ph, "idle"), (x, y))
        ptext(s, "Oleada %d" % G.wave, W // 2, y + 8, GOLD, center=True, mixed=True)
        if getattr(w, "wave_on", False):
            col = (255, 120, 100) if alive <= 3 else (240, 236, 226)
            bx_ = x + 12
            s.blit(_skull_icon(), (bx_, y + 27))
            lab = ("%d · ¡Últimos!" % alive) if 0 < alive <= 3 else ("%d enemigo%s" % (alive, "" if alive == 1 else "s"))
            ptext(s, lab, bx_ + 24, y + 30, col, mixed=True)
            HI.xp_bar(s, x + pw - 12 - 64, y + 31, 32, alive / float(tot), col=(200, 50, 40), hi=(255, 120, 100),
                      bg=(36, 14, 14), segs=6)
        else:
            t_ = max(0.0, getattr(w, "wave_t", 0.0))
            ptext(s, "Próxima en %d s" % math.ceil(t_), W // 2, y + 30, (176, 220, 176), center=True, mixed=True)

    def shortcuts(self, s, game):
        """Botones clicables arriba a la derecha (Inventario / Misiones / Pausa): alternativa al teclado, con la tecla actual."""
        p, inp = game.world.player, game.inp
        free = game.ui is None and not game.dlg.active and game.pending is None and game.death is None and not p.locked and not game.cinematic
        items = (("Inv", "inventory", U_INV), ("Mis", "quests", U_QUEST), ("Pausa", "pause", U_PAUSE))
        x = W - 14
        for lab, act, mk in reversed(items):
            txt = "%s [%s]" % (lab, S.label(act).replace("Esc", "P") if act == "pause" else S.label(act))
            w_ = font(15, True).size(txt)[0] + 16
            x -= w_
            inp_ = inp if free else type("I", (), {"mouse": (-99, -99), "clicks": []})()
            if ui_button(s, inp_, x, 70 if boss_bar_on(game) else 44, w_, 26, txt, True, False, 15)[0]:
                game.ui = mk()
            x -= 6


# =====================================================================  INVENTARIO ESTILO ARK
FOCUS_KEYS = {"guerrero": [("armor", "Reduc. %"), ("knock", "Derribo")], "mago": [("mana", "Maná"), ("aoe", "Área")],
              "druida": [("regen", "Regen/s"), ("ls", "Robo %")], "asesino": [("crit", "Crít %"), ("critx", "Daño crít")],
              "tirador": [("ammo", "Flechas"), ("reload", "Recarga")]}


_cell_cache = {}


def cell_bg(w, h, edge, sel=False, hov=False):
    """Casilla translucida estilo ARK (cacheada): fondo oscuro semitransparente, borde por rareza, brillo al pasar."""
    key = (w, h, edge, sel, hov)
    c = _cell_cache.get(key)
    if c is None:
        c = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(c, (34, 46, 62, 190) if hov else (12, 18, 28, 165), (0, 0, w, h), border_radius=5)
        pygame.draw.rect(c, (255, 255, 255, 30), (2, 2, w - 4, 1))
        pygame.draw.rect(c, (*edge, 255) if (sel or edge != EDGE) else (70, 86, 110, 200), (0, 0, w, h), 2 if sel or edge != EDGE else 1, border_radius=5)
        _cell_cache[key] = c
    return c


SLOT_HINT = {"w": "Arma", "a": "Armadura", "r": "Anillo", "t": "Herram."}
SLOT_NAME = {"w": "Arma (vacío)", "a": "Armadura (vacío)", "r": "Anillo (vacío)"}
SLOT_GHOST = {"w": "e1", "a": "ar1", "r": "r1"}
_ghost_cache = {}


def _ghost_icon(sl):
    """Silueta apagada del tipo de objeto para una casilla de equipo vacia (cacheada)."""
    g = _ghost_cache.get(sl)
    if g is None and sl in SLOT_GHOST:
        ic = icon_of(SLOT_GHOST[sl], 36)
        if ic is not None:
            g = ic.copy()
            g.fill((70, 78, 100, 255), special_flags=pygame.BLEND_RGBA_MULT)
            g.set_alpha(110)
            _ghost_cache[sl] = g
    return g


def _hint_tip(s, label, x, y):
    """Cartelito con el nombre de la casilla vacia (letra de pixel, con margen)."""
    w_ = font(14).size(label)[0] + 20
    s.blit(rpg_slot(w_, 26), (x, y))
    text(s, label, x + 10, y + 6, 14, (220, 224, 236))


_mc_cache = {}


def mc_slot(w, h, edge=None, sel=False, hov=False):
    """Casilla estilo MINECRAFT (cacheada): fondo oscuro translucido con bisel hundido (borde oscuro arriba-izq,
    claro abajo-der). edge = color de rareza (linea inferior), sel = marco dorado, hov = brillo."""
    key = (w, h, edge, sel, hov)
    c = _mc_cache.get(key)
    if c is None:
        c = pygame.Surface((w, h), pygame.SRCALPHA)
        c.fill((16, 18, 26, 195))
        pygame.draw.rect(c, (4, 4, 8, 255), (0, 0, w, 2)); pygame.draw.rect(c, (4, 4, 8, 255), (0, 0, 2, h))
        pygame.draw.rect(c, (96, 100, 118, 230), (0, h - 2, w, 2)); pygame.draw.rect(c, (96, 100, 118, 230), (w - 2, 0, 2, h))
        if edge and edge != (230, 230, 230):
            pygame.draw.rect(c, (*edge, 255), (3, h - 5, w - 6, 2))
        if hov:
            pygame.draw.rect(c, (255, 255, 255, 42), (2, 2, w - 4, h - 4))
        if sel:
            pygame.draw.rect(c, (255, 214, 90, 255), (0, 0, w, h), 2)
        _mc_cache[key] = c
    return c


_rpg_cache = {}


def rpg_slot(w, h, edge=None, sel=False, hov=False):
    """Casilla del INVENTARIO en la estetica del HUD (cacheada): fondo oscuro OPACO, bisel hundido de pixel, filo de
    bronce; hov = filo dorado claro; sel = doble marco dorado; edge = color de rareza (filete inferior + esquinas)."""
    key = (w, h, edge, sel, hov)
    c = _rpg_cache.get(key)
    if c is None:
        c = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(c, (6, 4, 8), (0, 0, w, h), border_radius=4)                 # contorno oscuro
        pygame.draw.rect(c, (20, 18, 26), (1, 1, w - 2, h - 2), border_radius=3)      # fondo
        pygame.draw.rect(c, (10, 9, 14), (2, 2, w - 4, 2))                             # sombra interna arriba
        pygame.draw.rect(c, (10, 9, 14), (2, 2, 2, h - 4))                             # y a la izquierda
        pygame.draw.rect(c, (40, 36, 50), (3, h - 3, w - 6, 1))                        # luz abajo
        rim = (236, 196, 110) if hov else (86, 68, 44)
        pygame.draw.rect(c, rim, (0, 0, w, h), 1, border_radius=4)                     # filo de bronce
        if edge and edge != (230, 230, 230):
            pygame.draw.rect(c, edge, (4, h - 5, w - 8, 2))
            for ex, ey in ((3, 3), (w - 5, 3)):
                pygame.draw.rect(c, edge, (ex, ey, 2, 2))
        if sel:
            pygame.draw.rect(c, GOLD, (0, 0, w, h), 2, border_radius=4)
            pygame.draw.rect(c, (255, 236, 160), (3, 3, w - 6, h - 6), 1, border_radius=2)
        _rpg_cache[key] = c
    return c


def _well(s, x, y, w, h):
    """Pozo hundido para agrupar una columna del inventario (fondo mas oscuro + filo fino)."""
    key = ("well", w, h)
    c = _rpg_cache.get(key)
    if c is None:
        c = pygame.Surface((w, h), pygame.SRCALPHA)
        c.fill((8, 7, 12, 150))
        pygame.draw.rect(c, (44, 38, 52), (0, 0, w, h), 1)
        pygame.draw.rect(c, (4, 3, 6, 160), (1, 1, w - 2, 2))
        _rpg_cache[key] = c
    s.blit(c, (x, y))


_zebra_cache = {}


def _zebra(w, h):
    z = _zebra_cache.get((w, h))
    if z is None:
        z = _zebra_cache[(w, h)] = pygame.Surface((w, h), pygame.SRCALPHA)
        z.fill((255, 255, 255, 10))
    return z


class InventoryUI:
    """INVENTARIO estilo MINECRAFT hibrido con panel de ESTADISTICAS integrado (I / Tab / C).

      [equipo + personaje]   [mochila 9x4 + detalle del objeto]   [atributos (+1) + estadisticas]
      [rapidas 1-2-3]

    Fondo oscuro translucido (se ve el mundo), casillas con bisel hundido, borde de color por rareza, tooltip.
    En el panel derecho se reparten los puntos de nivel y se ve en verde cuanto cambia cada estadistica.
    Con cofre: estilo cofre de Minecraft (cofre arriba 9x3, mochila abajo 9x4, clic = pasar)."""
    C, GP = 48, 4                       # casilla y separacion

    def __init__(self, chest=None):
        self.sel = None
        self.sel_from = "bag"
        self.chest = chest
        self.tip = None
        self.hold = None                # objeto AGARRADO con clic: (id, grilla de origen, casilla de origen)
        self.t = 0.0
        import types
        from .rig import Pose
        self.pose, self.buf = Pose(), types.SimpleNamespace()
        if chest is None:
            self.x0, self.y0, self.ww, self.hh = 14, 30, 932, 480
        else:
            self.ww, self.hh = 9 * 52 - 4 + 24, 512
            self.x0, self.y0 = (W - self.ww) // 2, 14

    # ------------------------------------------------------------------ marco
    def update_draw(self, s, inp, game):
        self.t += game.dt_real
        self.tip = None
        self.hov_bag = None
        dim(s, (4, 6, 12, 200))                                    # el mundo queda atras, oscuro (no distrae)
        x0, y0 = self.x0, self.y0
        s.blit(gframe(self.ww, self.hh, "idle"), (x0, y0))          # marco gotico del resto del juego
        cx_ = x0 + self.ww // 2                                     # filete dorado con rombo bajo el titulo
        ly_ = y0 + (36 if self.chest is None else 33)
        pygame.draw.line(s, (150, 100, 40), (x0 + 12, ly_), (cx_ - 10, ly_), 2)
        pygame.draw.line(s, (150, 100, 40), (cx_ + 10, ly_), (x0 + self.ww - 12, ly_), 2)
        pygame.draw.polygon(s, (255, 160, 40), [(cx_, ly_ - 5), (cx_ + 5, ly_), (cx_, ly_ + 5), (cx_ - 5, ly_)])
        if self.chest is None:                                     # tres columnas en "pozos" hundidos
            for wx, ww_ in ((x0 + 6, 198), (x0 + 206, 476), (x0 + 686, self.ww - 692)):
                _well(s, wx, y0 + 44, ww_, self.hh - 50)
        if self.hold is not None:                                   # lo agarrado sigue existiendo?
            hid_, hsrc_, _hi = self.hold
            inv_ = G.inv if hsrc_ == "bag" else self.chest
            if inv_ is None or inv_.get(hid_, 0) <= 0:
                self.hold = None
        if self.hold is not None and (inp.hit(pygame.K_ESCAPE) or inp.rclicks):
            self.hold = None                                        # Esc / clic derecho: vuelve a su casilla
            inp.pressed.discard(pygame.K_ESCAPE)
            del inp.rclicks[:]
            sfx("ui")
        if inp.hit(pygame.K_ESCAPE, pygame.K_TAB):
            return "close"
        text(s, "COFRE" if self.chest is not None else "INVENTARIO", x0 + 16, y0 + 8, 22, GOLD, bold=True)
        text(s, "Oro %d" % G.gold, x0 + self.ww - 58, y0 + 10, 18, (255, 215, 80), right=True, outline=True)
        if btn(s, inp, x0 + self.ww - 46, y0 + 5, 36, 26, "X", size=18):
            return "close"
        if self.chest is not None:
            text(s, "Cofre  (clic: a la mochila)", x0 + 12, y0 + 40, 17, (200, 205, 220))
            if btn(s, inp, x0 + self.ww - 128, y0 + 38, 116, 22, "Tomar todo", bool(self.chest), size=15):
                for k, n in list(self.chest.items()):
                    G.give(k, n)
                self.chest.clear()
            self.grid(s, inp, self.chest, x0 + 12, y0 + 62, "chest", 9, 3)
            text(s, "Mochila", x0 + 12, y0 + 220, 17, (200, 205, 220))
            self.grid(s, inp, G.inv, x0 + 12, y0 + 240, "bag", 9, 4)
            self.detail(s, inp, game, x0 + 12, y0 + 450, self.ww - 24, 52, compact=True)
        else:
            self.character(s, inp, game)
            text(s, "Mochila", x0 + 212, y0 + 42, 17, (200, 205, 220))
            self.grid(s, inp, G.inv, x0 + 212, y0 + 64, "bag", 9, 4)
            self.detail(s, inp, game, x0 + 212, y0 + 284, 464, 184)
            self.stats(s, inp)
        self.equip_key(game, inp)
        if self.hold is not None:
            if inp.clicks:                                          # clic fuera de toda casilla: vuelve a su lugar
                self.hold = None
                del inp.clicks[:]
            else:                                                   # el objeto agarrado sigue al cursor
                hid_ = self.hold[0]
                mx_, my_ = inp.mouse
                cnt_ = (G.inv if self.hold[1] == "bag" else self.chest).get(hid_, 0)
                self.tip = None

                def _held(o, i_=hid_, x_=mx_, y_=my_, n_=cnt_):
                    ic_ = icon_of(i_, 36)
                    o.blit(ic_, (x_ - ic_.get_width() // 2 + 6, y_ - ic_.get_height() // 2 + 6))
                    if n_ > 1:
                        text(o, "%d" % n_, x_ + 24, y_ + 14, 15, right=True, outline=True, bold=True)
                overlay(s, _held)
        self.tooltip(s, inp)
        return None

    def equip_key(self, game, inp):
        """[E] equipa el objeto BAJO EL MOUSE en la mochila (o, si no hay, el SELECCIONADO). Al instante: ranura,
        estadisticas y aspecto del heroe (retrato y mundo) se actualizan; la ranura destella."""
        if self.t < 0.2 or not inp.a_hit("interact"):              # (la misma E que abrio el cofre no cuenta)
            return
        i = self.hov_bag or self.sel
        if not i or G.count(i) == 0:
            return
        it = D.item(i)
        sl = D.slot_of(i)
        if it["t"] == "k":                                          # aspectos: E = ponerse / quitarse
            G.wear(i)
            sfx("ui")
            return
        if not sl:
            return
        if not G.can_use(i):
            sfx("hurt")
            game.notify("%s no es para tu clase" % it["n"])
            return
        if self._equip(game, i):
            self.sel, self.sel_from = i, "bag"
            self.eq_flash = {sl: 0.45}

    def _equip(self, game, i):
        """Equipar con aviso claro: si el hueco estaba ocupado, lo de antes se SACA primero y va a la mochila
        ("Guardaste Arco corto en la mochila"); si la mochila esta llena, no se toca nada y se avisa."""
        sl = D.slot_of(i)
        old = G.equipped.get(sl)
        if G.equip(i):
            sfx("ui")
            if old and old != i:
                game.notify(G.equip_msg, old)
                self.eq_flash = {sl: 0.45}
            return True
        sfx("hurt")
        if G.equip_msg:
            game.notify(G.equip_msg, old)
        return False

    # ------------------------------------------------------------------ izquierda: equipo + personaje + rapidas
    def character(self, s, inp, game):
        from .rig import rig, draw_rig
        x0, y0 = self.x0 + 12, self.y0
        for i, sl in enumerate(("w", "a", "r")):                    # ranuras de equipo (sin Herramienta: la caña sale sola al pescar)
            sx, sy = x0, y0 + 46 + i * 52
            iid = G.equipped.get(sl)
            edge = D.RARITY_COL[D.item(iid)["r"]] if iid and D.item(iid)["r"] else None
            hov = inside(inp.mouse, sx, sy, 48, 48)
            fl_ = getattr(self, "eq_flash", {}).get(sl, 0.0)
            s.blit(rpg_slot(48, 48, edge, fl_ > 0, hov), (sx, sy))
            if fl_ > 0:                                             # recien equipado: destello dorado
                self.eq_flash[sl] = fl_ - game.dt_real
                g_ = pygame.Surface((44, 44), pygame.SRCALPHA)
                g_.fill((255, 220, 120, int(120 * fl_ / 0.45)))
                s.blit(g_, (sx + 2, sy + 2))
            hold_ = self.hold
            if hold_ is not None and hold_[1] == "bag" and clicked(inp, sx, sy, 48, 48):
                if D.slot_of(hold_[0]) == sl and G.can_use(hold_[0]):                       # soltar = equipar
                    if self._equip(game, hold_[0]):
                        self.eq_flash = {sl: 0.45}
                        self.sel, self.sel_from = hold_[0], "bag"
                else:
                    sfx("hurt")
                    game.notify("%s no va en esa ranura" % D.item(hold_[0])["n"] if D.slot_of(hold_[0]) != sl
                                else "%s no es para tu clase" % D.item(hold_[0])["n"])
                self.hold = None
                iid = G.equipped.get(sl)
            if iid:
                ic = icon_of(iid, 36)
                s.blit(ic, (sx + 24 - ic.get_width() // 2, sy + 24 - ic.get_height() // 2))
                if hov:
                    self.tip = (iid, "Clic: quitar")
                if clicked(inp, sx, sy, 48, 48):
                    if G.unequip(sl):
                        sfx("ui")
                    else:
                        sfx("hurt")
                        game.notify(G.equip_msg)
            else:                                                   # vacia: silueta del tipo de objeto (el nombre,
                gh = _ghost_icon(sl)                                    # que no entraba en 48 px, va al pasar el mouse)
                if gh is not None:
                    s.blit(gh, (sx + 24 - gh.get_width() // 2, sy + 24 - gh.get_height() // 2))
                if hov:
                    lab_, mx_, my_ = SLOT_NAME[sl], sx + 52, sy + 12
                    overlay(s, lambda o, l=lab_, x_=mx_, y_=my_: _hint_tip(o, l, x_, y_))
        bx, by = x0 + 56, y0 + 46                                   # retrato animado
        s.blit(rpg_slot(130, 204), (bx, by))
        P = self.pose
        P.bdy = 1.0 if math.sin(self.t * 2.4) > 0.5 else 0.0
        P.wa = 0.0 if G.kind() == "bow" else -76 + math.sin(self.t * 1.6) * 5
        rod_ = G.rod()                                                     # caña equipada: en la mano (como en el mundo)
        _fr, (piv_, _tip) = draw_rig(s, hero_rig(104), bx + 65, by + 192, P, weapon=rod_ is None, owner=self.buf)   # retrato CON el equipo puesto
        if rod_ is None and G.unarmed():                                    # sin arma: el puño en la mano
            from .entities import draw_fist
            from .gear import LOOK_H
            draw_fist(s, piv_, 0.0, 0.0, 255, max(1, round(104 / float(LOOK_H))))
        if rod_ is not None:
            from .icons import rod_held
            from .gear import LOOK_H
            spr_, hand_, _tp = rod_held(rod_, False)
            k_ = max(1, round(104 / float(LOOK_H)))
            if k_ > 1:
                spr_ = pygame.transform.scale(spr_, (spr_.get_width() * k_, spr_.get_height() * k_))
            s.blit(spr_, (round(piv_[0]) // 2 * 2 - hand_[0] * k_, round(piv_[1]) // 2 * 2 - hand_[1] * k_))
        y = y0 + 262
        text(s, "%s · Nivel %d" % (D.CLASSES[G.cls]["n"], G.level), x0, y, 18, GOLD, bold=True)
        draw_bar(s, x0, y + 24, 186, 8, G.xp / max(1, G.xp_needed(max(1, G.level))), (120, 230, 90), (10, 20, 10), (60, 120, 50))
        text(s, "XP %d / %d" % (G.xp, G.xp_needed(max(1, G.level))), x0, y + 36, 14, (160, 200, 150))
        y += 64                                                     # barra de acceso rapido (teclas 1-2-3)
        text(s, "Rápidas (1-2-3)", x0, y, 15, (200, 205, 220))
        for k in range(3):
            sx, sy = x0 + k * 52, y + 20
            iid = G.potion_slots[k] if k < len(G.potion_slots) else None
            hov = inside(inp.mouse, sx, sy, 48, 48)
            s.blit(rpg_slot(48, 48, None, False, hov), (sx, sy))
            hold_ = self.hold
            if hold_ is not None and hold_[1] == "bag" and clicked(inp, sx, sy, 48, 48):
                if D.item(hold_[0])["t"] in ("p", "f"):                # soltar una pocion/comida = asignar a la rapida
                    ps_ = list(G.potion_slots)
                    hid_ = hold_[0]
                    if k >= len(ps_):
                        if hid_ in ps_:
                            ps_.remove(hid_)
                        ps_.append(hid_)
                    elif hid_ in ps_:                                   # ya estaba en otra rapida: intercambian
                        j_ = ps_.index(hid_)
                        ps_[j_], ps_[k] = ps_[k], ps_[j_]
                    else:
                        ps_[k] = hid_
                    G.potion_slots = ps_[:3]
                    sfx("ui")
                else:
                    sfx("hurt")
                self.hold = None
                iid = G.potion_slots[k] if k < len(G.potion_slots) else None
            text(s, str(k + 1), sx + 4, sy + 2, 13, (255, 220, 120), outline=True)
            if iid and G.count(iid):
                ic = icon_of(iid, 36)
                s.blit(ic, (sx + 24 - ic.get_width() // 2, sy + 26 - ic.get_height() // 2))
                text(s, "%d" % G.count(iid), sx + 44, sy + 30, 14, right=True, outline=True, bold=True)
                if hov:
                    self.tip = (iid, "Tecla %d: usar" % (k + 1))
        text_block(s, "Elegí una poción o comida y tocá \"A rápida\".", x0, y + 74, 13, 186, (130, 136, 155))

    # ------------------------------------------------------------------ rejilla
    # ---- ORDEN de las casillas: lo elige el JUGADOR (agarrar / soltar) y se GUARDA en la partida
    def _order_ref(self, src):
        return "inv_order" if src == "bag" else "chest_order"

    def stable_ids(self, inv, src):
        """Orden de la grilla PERSISTENTE (G.inv_order / G.chest_order). La primera vez se ordena por tipo y nombre;
        despues: lo que se va deja su hueco, lo que llega ocupa el primer hueco (o va al final) y lo que el jugador
        movio con clic se queda donde lo dejo (tambien al cerrar y volver a abrir, y al guardar)."""
        ref = self._order_ref(src)
        order = list(getattr(G, ref, None) or [])
        if not order:
            order = sorted(inv.keys(), key=lambda k: (D.item(k)["t"], D.item(k)["n"]))
        seen = set()
        clean = []
        for k in order:                                            # limpia: sin repetidos y sin lo que ya no esta
            if k is not None and inv.get(k, 0) > 0 and k not in seen:
                clean.append(k); seen.add(k)
            else:
                clean.append(None)
        order = clean
        for k in sorted(inv.keys(), key=lambda k: (D.item(k)["t"], D.item(k)["n"])):
            if inv.get(k, 0) > 0 and k not in seen:
                if None in order:
                    order[order.index(None)] = k
                else:
                    order.append(k)
                seen.add(k)
        while order and order[-1] is None:
            order.pop()
        setattr(G, ref, order)
        return order

    @staticmethod
    def _set_at(order, i, k):
        while len(order) <= i:
            order.append(None)
        order[i] = k

    def _inv_of(self, src):
        return G.inv if src == "bag" else self.chest

    def drop_held(self, src, i, target):
        """Suelta lo AGARRADO en la casilla i de la grilla src. target = lo que habia en esa casilla (o None).
        Misma grilla: se MUEVE al hueco o se INTERCAMBIA con lo que habia. Otra grilla (cofre <-> mochila): pasa la
        pila entera; si la casilla estaba ocupada, lo que habia vuelve a la casilla de origen (intercambio)."""
        hid, hsrc, hi = self.hold
        self.hold = None
        if hsrc == src:
            order = getattr(G, self._order_ref(src))
            self._set_at(order, hi, target)
            self._set_at(order, i, hid)
            sfx("ui")
            return
        a_inv, b_inv = self._inv_of(hsrc), self._inv_of(src)
        if a_inv is None or b_inv is None or a_inv.get(hid, 0) <= 0:
            return
        n = a_inv.pop(hid)
        merged = hid in b_inv
        b_inv[hid] = b_inv.get(hid, 0) + n
        a_ord, b_ord = getattr(G, self._order_ref(hsrc)), getattr(G, self._order_ref(src))
        self._set_at(a_ord, hi, None)
        if not merged:                                             # si ya habia una pila igual, se suma alli
            if target is not None and target != hid and b_inv.get(target, 0) > 0:
                m = b_inv.pop(target)                              # intercambio: lo de la casilla vuelve al origen
                a_inv[target] = a_inv.get(target, 0) + m
                self._set_at(a_ord, hi, target)
            self._set_at(b_ord, i, hid)
        self.sel, self.sel_from = hid, src
        sfx("ui")

    def grid(self, s, inp, inv, x0, y0, src, cols, rows):
        ids = self.stable_ids(inv, src)
        C, Gp = self.C, self.GP
        held = getattr(self, "hold", None)
        for i in range(cols * rows):
            x, y = x0 + (i % cols) * (C + Gp), y0 + (i // cols) * (C + Gp)
            hov = inside(inp.mouse, x, y, C, C)
            iid = ids[i] if i < len(ids) else None
            lifted = held is not None and held[1] == src and held[2] == i      # casilla de donde se agarro
            if iid is None or lifted:
                s.blit(rpg_slot(C, C, None, False, hov and held is not None), (x, y))
                if lifted:                                           # queda la silueta tenue en el lugar de origen
                    gh_ = icon_of(iid, 36).copy()
                    gh_.set_alpha(70)
                    s.blit(gh_, (x + C // 2 - gh_.get_width() // 2, y + C // 2 - gh_.get_height() // 2))
                if hov and held is not None:
                    self.tip = None
                if clicked(inp, x, y, C, C) and held is not None:
                    self.drop_held(src, i, None if lifted else iid)
                    held = None
                continue
            it = D.item(iid)
            sel = self.sel == iid and self.sel_from == src
            s.blit(rpg_slot(C, C, D.RARITY_COL.get(it["r"]) if it["r"] else None, sel, hov), (x, y))
            ic = icon_of(iid, 36)
            s.blit(ic, (x + C // 2 - ic.get_width() // 2, y + C // 2 - ic.get_height() // 2 - (2 if hov else 0)))
            if inv[iid] > 1:
                text(s, "%d" % inv[iid], x + C - 4, y + C - 18, 15, right=True, outline=True, bold=True)
            if iid in G.potion_slots and src == "bag":
                text(s, "%d" % (G.potion_slots.index(iid) + 1), x + 4, y + 2, 13, (255, 220, 120), outline=True)
            if hov and held is None:
                if src == "bag":
                    self.hov_bag = iid
                    hint_ = "Clic: agarrar y mover · E: equipar" if D.slot_of(iid) else "Clic: agarrar y mover"
                else:
                    hint_ = "Clic: agarrar · Shift+clic: a la mochila"
                self.tip = (iid, hint_)
            if clicked(inp, x, y, C, C):
                if held is not None:                                 # ya tenes algo en la mano: intercambio
                    self.drop_held(src, i, iid)
                    held = None
                elif src == "chest" and inp.key(pygame.K_LSHIFT, pygame.K_RSHIFT):   # atajo: pasar 1 a la mochila
                    inv[iid] -= 1
                    if inv[iid] <= 0:
                        del inv[iid]
                    G.give(iid)
                    sfx("ui")
                else:                                                # AGARRAR: queda en la mano hasta el proximo clic
                    self.hold = (iid, src, i)
                    held = self.hold
                    self.sel, self.sel_from = iid, src
                    sfx("ui")
        extra = len([k for k in ids if k is not None]) - cols * rows
        if extra > 0:
            text(s, "+%d más" % extra, x0 + cols * (C + Gp) - 6, y0 - 20, 14, (255, 200, 120), right=True)

    # ------------------------------------------------------------------ detalle del objeto + acciones
    def detail(self, s, inp, game, x, y, w, h, compact=False):
        s.blit(rpg_slot(w, h), (x, y))
        i = self.sel
        if not i or G.count(i) == 0:
            self.sel = None
            text(s, "Elegí un objeto de la mochila para verlo y usarlo.", x + 12, y + (16 if compact else 14), 16, (150, 156, 175))
            return
        it = D.item(i)
        ic = icon_of(i, 36 if compact else 54)
        s.blit(ic, (x + 8, y + (h - ic.get_height()) // 2 if compact else y + 10))
        tx = x + 18 + ic.get_width()
        col = D.RARITY_COL.get(it["r"], (255, 255, 255))
        text(s, it["n"], tx, y + 6, 19, col, bold=True)
        rar = {"raro": "Raro", "epico": "Épico", "legendario": "Legendario"}.get(it["r"], "Común")
        tipo = {"w": "Arma", "a": "Armadura", "r": "Anillo", "t": "Caña de pescar", "p": "Poción", "f": "Comida", "k": "Aspecto",
                "m": "Mascota", "q": "Objeto especial", "x": "Material"}.get(it["t"], "Objeto")
        if not compact:
            text(s, "%s · %s · vale %d de oro" % (tipo, rar, it.get("pr", 0)), tx, y + 32, 14, (150, 156, 175))
            yy = text_block(s, D.describe(i), tx, y + 54, 16, w - (tx - x) - 12, (215, 220, 232))
            sl_ = D.slot_of(i)
            if sl_ and it.get("bn"):                               # comparacion con lo que tenes equipado
                cur = D.item(G.equipped.get(sl_)).get("bn", {}) if G.equipped.get(sl_) else {}
                names = {"dm": "daño", "hp": "vida", "ar": "armadura %", "cr": "crítico %", "spd": "velocidad"}
                text(s, "Contra lo equipado:" if cur else "Nada equipado en esa ranura:", tx, yy + 6, 14, (150, 156, 175))
                cx_ = tx
                for k in ("dm", "hp", "ar", "cr", "spd"):
                    d_ = it["bn"].get(k, 0) - cur.get(k, 0)
                    if abs(d_) > 1e-6:
                        col_ = (130, 255, 130) if d_ > 0 else (255, 120, 110)
                        cx_ += text(s, "%+g %s %s" % (d_, names[k], "▲" if d_ > 0 else "▼"), cx_, yy + 26, 15, col_, bold=True) + 14
        else:
            text(s, D.describe(i)[:60], tx, y + 32, 14, (190, 195, 210))
        bx, by = x + w - 104, y + h - 34
        sl = D.slot_of(i)
        if sl:
            ok = G.can_use(i)
            bx -= 16
            if btn(s, inp, bx, by, 112, 28, "Equipar [%s]" % S.label("interact") if ok else "No (clase)", ok, size=16):
                if self._equip(game, i):
                    self.eq_flash = {sl: 0.45}
            bx -= 102
        if it["t"] == "k":                                          # skins: se ponen y se sacan (se ven en el heroe)
            on = i in (G.looks.get("outfit"), G.looks.get("glow"))
            if btn(s, inp, bx, by, 96, 28, "Quitarse" if on else "Ponerse", size=16):
                G.wear(i)
                sfx("ui")
            bx -= 102
        if it["t"] in ("p", "f"):                                    # pociones y comida (#35)
            if btn(s, inp, bx, by, 96, 28, "Comer" if it["t"] == "f" else "Usar", size=16):
                game.use_item(i)
            bx -= 102
            lab = "Rápida %d" % (G.potion_slots.index(i) + 1) if i in G.potion_slots else "A rápida"
            if btn(s, inp, bx, by, 96, 28, lab, i not in G.potion_slots, size=16):
                G.potion_slots = [i] + [q for q in G.potion_slots if q != i][:2]
            bx -= 102
        if self.chest is not None and self.sel_from == "bag":
            if btn(s, inp, bx, by, 96, 28, "Al cofre", size=16):
                if G.take(i):
                    self.chest[i] = self.chest.get(i, 0) + 1

    # ------------------------------------------------------------------ derecha: mejoras de nivel + estadisticas
    def stats(self, s, inp):
        """Panel derecho con dos PESTAÑAS:
          - Estadisticas: las 7 fundamentales + combate (como siempre).
          - Mejoras: CARTAS elegidas por nivel (rejilla de iconos de pixel art: apagadas si no las subiste, valor
            acumulado debajo; elementales con nivel romano) y MEJORAS DE LA TRAGAPERRAS (ficha + nombre + nivel x/5).
        Al pasar el mouse por una carta o mejora: que hace y cuanto llevas."""
        x, y0 = self.x0 + 692, self.y0
        w = 226
        tab = getattr(self, "rtab", "stats")
        tw_ = (w - 6) // 2
        for i_, (key_, lab_) in enumerate((("stats", "Estadísticas"), ("perks", "Mejoras"))):
            if btn(s, inp, x + i_ * (tw_ + 6), y0 + 44, tw_, 26, lab_, True, tab == key_, size=15):
                self.rtab = tab = key_
                sfx("ui")
        if tab == "perks":
            self.upgrades(s, inp, x, y0 + 80, w)
            return
        y = y0 + 80
        rows = [(k, lb, val) for k, lb, val in G.core_stats()] + [r for r in G.stat_sheet()
                                                                    if r[0] in ("aspd", "crit", "critx", "phys", "mag", "dodge")]
        for i, (k, lb, val) in enumerate(rows):
            if i % 2 == 0:                                          # cebra sutil: se lee mejor
                zb = _zebra(w, 18)
                s.blit(zb, (x, y - 1))
            vw_ = font(14, True).size(val)[0]
            if font(14).size(lb)[0] + vw_ + 22 > w:                    # que la etiqueta nunca pise el valor
                lb = lb.replace("Regeneración", "Regen.").replace("Velocidad de movimiento", "Velocidad")
            text(s, lb, x + 6, y, 14, (190, 196, 212))
            text(s, val, x + w - 6, y, 14, (255, 235, 160), right=True, bold=True)
            y += 18

    def upgrades(self, s, inp, x, y, w):
        """Pestaña MEJORAS: cartas de nivel + mejoras de la tragaperras, ordenadas y claras."""
        text(s, "Cartas de nivel", x, y, 15, GOLD, bold=True)
        y += 22
        tiles = [(k, False) for k in D.LEVEL_CARDS if G.cls in D.CARD_CLASSES.get(k, (G.cls,))] + \
                [(k, True) for k in D.EPIC_CARDS]
        TW, TH = 42, 54
        per = max(5, (w + 4) // (TW + 4))
        for i_, (k, elem) in enumerate(tiles):
            tx, ty = x + (i_ % per) * (TW + 4), y + (i_ // per) * (TH + 4)
            v_ = G.u(k)
            col = D.EPIC_CARDS[k][2] if elem else D.LEVEL_CARDS[k][4]
            hov = inside(inp.mouse, tx, ty, TW, TH)
            s.blit(rpg_slot(TW, TH, col if v_ else None, False, hov), (tx, ty))
            blit_card(s, k, col, tx + TW // 2, ty + 20, 2, grey=not v_)
            if elem:
                lab = ("I", "II", "III")[min(2, v_ - 1)] if v_ else "—"
            else:
                lab = (D.LEVEL_CARDS[k][3] % v_) if v_ else "—"
            text(s, lab, tx + TW // 2, ty + TH - 17, 13, (255, 235, 160) if v_ else (110, 114, 130), center=True, bold=True)
            if hov:
                if elem:
                    nm, ds = D.EPIC_CARDS[k][0], D.EPIC_CARDS[k][1]
                    tip_ = "%s (elemental) · nivel %d/%d · %s" % (nm, v_, D.EPIC_MAX, ds)
                else:
                    nm, what = D.LEVEL_CARDS[k][0], D.LEVEL_CARDS[k][1]
                    tip_ = "%s · %s %s" % (nm, (D.LEVEL_CARDS[k][3] % v_) if v_ else "+0", what)
                mx_, my_ = inp.mouse
                overlay(s, lambda o, l=tip_, x_=mx_, y_=my_: _hint_tip(o, l, max(4, min(W - 8 - font(14).size(l)[0] - 20, x_ - 120)), y_ + 18))
        y += ((len(tiles) + per - 1) // per) * (TH + 4) + 6
        text(s, "Tragaperras", x, y, 15, GOLD, bold=True)
        y += 22
        got = [(k, G.perks.get(k, 0)) for k in D.PERKS if G.perks.get(k, 0) > 0]
        if not got:
            text_block(s, "Todavía no ganaste mejoras en la tragaperras.", x + 2, y + 4, 13, w - 4, (130, 136, 155))
            return
        cw_ = (w - 4) // 2
        for i_, (k, n) in enumerate(got):
            tx, ty = x + (i_ % 2) * (cw_ + 4), y + (i_ // 2) * 44
            s.blit(perk_mini(k, min(n, 5)), (tx, ty))
            nm = D.PERKS[k][0]
            text(s, nm, tx + 38, ty + 4, 14, (230, 232, 240), bold=True)
            text(s, "Nv %d/5" % n, tx + 38, ty + 22, 13, D.PERKS[k][1])
            if inside(inp.mouse, tx, ty, cw_, 40):
                tip_ = "%s · %s" % (D.PERK_BANNER[k][0].title(), D.PERK_BANNER[k][1])
                mx_, my_ = inp.mouse
                overlay(s, lambda o, l=tip_, x_=mx_, y_=my_: _hint_tip(o, l, max(4, min(W - 8 - font(14).size(l)[0] - 20, x_ - 120)), y_ + 18))

    def tooltip(self, s, inp):
        if not self.tip:
            return
        tip, mouse = self.tip, inp.mouse
        shift = inp.key(pygame.K_LSHIFT, pygame.K_RSHIFT)
        overlay(s, lambda o: self._tooltip(o, tip, mouse, shift))

    # nombres y formato de las estadisticas de equipo (orden fijo en el tooltip)
    BN_ROWS = (("dm", "Daño", "%+g"), ("hp", "Vida", "%+g"), ("ar", "Armadura", "%+g%%"), ("cr", "Crítico", "%+g%%"),
               ("spd", "Velocidad", "%+g"))

    def _tip_box(self, s, mouse, w, h, edge):
        mx, my = mouse
        x = mx + 16 if mx + 16 + w <= W - 4 else max(4, mx - 16 - w)   # si no entra a la derecha, va a la izquierda
        y = min(H - h - 4, max(4, my + 14))
        s.blit(rpg_slot(w, h, edge), (x, y))
        return x, y

    def _tooltip(self, s, tip, mouse, shift=False):
        iid, hint = tip
        it = D.item(iid)
        rc = D.RARITY_COL.get(it["r"], (255, 255, 255)) if it["r"] else (240, 236, 226)
        sl = D.slot_of(iid)
        if not sl:                                                   # objetos comunes: descripcion + ayuda
            lines = wrap(D.describe(iid), 15, 214)
            th = 30 + len(lines) * 17 + 18
            x, y = self._tip_box(s, mouse, 230, th, D.RARITY_COL.get(it["r"]) if it["r"] else None)
            text(s, it["n"], x + 8, y + 6, 17, rc, bold=True)
            yy = y + 28
            for ln in lines:
                text(s, ln, x + 8, yy, 15, (205, 210, 225)); yy += 17
            text(s, hint, x + 8, yy + 1, 13, (150, 156, 175))
            return
        bn = it.get("bn", {}) or {}
        eq = G.equipped.get(sl)
        eq = eq if eq != iid else None                               # el mismo objeto no se compara consigo
        cur = (D.item(eq).get("bn", {}) or {}) if eq else {}
        rar = {"raro": "Raro", "epico": "Épico", "legendario": "Legendario"}.get(it["r"], "Común")
        if not shift:
            # --- tooltip de equipable: nombre, tipo, estadisticas en filas, clase y la ayuda de SHIFT
            rows = [(lab, fm % bn[k]) for k, lab, fm in self.BN_ROWS if bn.get(k)]
            extra = wrap(it["d"], 14, 236) if not rows else []
            w = 252
            h = 50 + 19 * len(rows) + 16 * len(extra) + (18 if it.get("c") else 0) + 44
            x, y = self._tip_box(s, mouse, w, h, D.RARITY_COL.get(it["r"]) if it["r"] else None)
            text(s, it["n"], x + 10, y + 7, 17, rc, bold=True)
            text(s, "%s · %s" % (D.SLOT_NAMES.get(sl, "Equipo"), rar), x + 10, y + 28, 13, (150, 156, 175))
            yy = y + 50
            for lab, val in rows:
                text(s, lab, x + 12, yy, 15, (205, 210, 225))
                text(s, val, x + w - 12, yy, 15, (255, 226, 150), bold=True, right=True)
                yy += 19
            for ln in extra:
                text(s, ln, x + 12, yy, 14, (205, 210, 225)); yy += 16
            if it.get("c"):
                okc = G.can_use(iid)
                text(s, "Clase: %s" % D.CLASSES[it["c"]]["n"], x + 12, yy, 13, (150, 220, 150) if okc else (255, 130, 110))
                yy += 18
            pygame.draw.line(s, (60, 52, 44), (x + 10, yy + 3), (x + w - 10, yy + 3))
            text(s, hint, x + 10, yy + 8, 13, (150, 156, 175))
            text(s, "Mantené SHIFT para comparar", x + 10, yy + 25, 13, GOLD, bold=True)
            return
        # --- SHIFT: doble columna (este objeto | lo equipado en esa ranura) + diferencia en verde / rojo
        keys = [(k, lab, fm) for k, lab, fm in self.BN_ROWS if bn.get(k) or cur.get(k)]
        cw = 150
        w = 104 + cw * 2 + 70
        h = 74 + 20 * max(1, len(keys)) + 32
        x, y = self._tip_box(s, mouse, w, h, D.RARITY_COL.get(it["r"]) if it["r"] else None)
        c1, c2, c3 = x + 104, x + 104 + cw, x + w - 12
        text(s, "Comparando: %s" % D.SLOT_NAMES.get(sl, "Equipo"), x + 10, y + 7, 13, GOLD, bold=True)
        text(s, "Este objeto", c1, y + 28, 13, (150, 156, 175))
        text(s, "Equipado", c2, y + 28, 13, (150, 156, 175))
        nm1 = it["n"] if font(14, True).size(it["n"])[0] <= cw - 8 else it["n"][:14] + "…"
        text(s, nm1, c1, y + 46, 14, rc, bold=True)
        if eq:
            ie = D.item(eq)
            nm2 = ie["n"] if font(14, True).size(ie["n"])[0] <= cw - 8 else ie["n"][:14] + "…"
            text(s, nm2, c2, y + 46, 14, D.RARITY_COL.get(ie["r"], (240, 236, 226)) if ie["r"] else (240, 236, 226), bold=True)
        else:
            text(s, "(nada)", c2, y + 46, 14, (130, 134, 150))
        text(s, "Cambio", c3, y + 28, 13, (150, 156, 175), right=True)
        pygame.draw.line(s, (60, 52, 44), (x + 10, y + 66), (x + w - 10, y + 66))
        yy = y + 74
        if not keys:
            text(s, "Sin estadísticas para comparar", x + 12, yy, 14, (150, 156, 175))
        for k, lab, fm in keys:
            a_, b_ = bn.get(k, 0), cur.get(k, 0)
            d_ = a_ - b_
            text(s, lab, x + 12, yy, 15, (205, 210, 225))
            text(s, fm % a_ if a_ else "—", c1, yy, 15, (240, 236, 226), bold=True)
            text(s, fm % b_ if b_ else "—", c2, yy, 15, (190, 190, 204), bold=True)
            if abs(d_) > 1e-6:
                up = d_ > 0
                text(s, (fm % d_) + (" ▲" if up else " ▼"), c3, yy, 15, (120, 240, 120) if up else (255, 110, 100), bold=True, right=True)
            else:
                text(s, "=", c3, yy, 15, (150, 156, 175), bold=True, right=True)
            yy += 20
        text(s, "Soltá SHIFT para volver", x + 10, y + h - 22, 13, (150, 156, 175))


# =====================================================================  CARTAS DE NIVEL (roguelite)
def card_info(k, epic=False):
    """(nombre, linea de valor, descripcion, color tema, es_elemental) de una carta."""
    if k in D.EPIC_CARDS:
        name, desc, col, _ = D.EPIC_CARDS[k]
        lv = G.card_value(k, True)
        return name, "Nivel %s" % ("I", "II", "III", "IV")[min(3, lv - 1)], desc, col, True
    name, what, val, fm, col = D.LEVEL_CARDS[k]
    return name, fm % G.card_value(k, epic), what, col, False


def card_color(k):
    return D.EPIC_CARDS[k][2] if k in D.EPIC_CARDS else D.LEVEL_CARDS[k][4]


_vign = {}


def _vignette():
    """Viñeta suave (solo los bordes se oscurecen): el mundo se sigue viendo en el centro."""
    v = _vign.get("v")
    if v is None:
        v = pygame.Surface((W, H), pygame.SRCALPHA)
        for i in range(24):                                     # anillos desde el borde hacia adentro
            pygame.draw.rect(v, (4, 4, 12, max(0, 110 - i * 5)), (i * 5, i * 5, W - i * 10, H - i * 10), 5)
        _vign["v"] = v
    return v


_card_bg = {}


def _card_surface(k, epic, w, h, hov):
    """Fondo de la carta TEMATICO (cacheado): degradado del color de la carta, halo detras del icono, marco del
    color tema. Las EPICAS: doble marco dorado + violeta, fondo mas rico y esquinas de oro."""
    key = (k, epic, w, h, hov)
    c = _card_bg.get(key)
    if c is not None:
        return c
    col = card_color(k)
    c = pygame.Surface((w, h), pygame.SRCALPHA)
    top = tuple(int(v * 0.30 + 14) for v in col)
    bot = (14, 12, 20)
    R_ = 10
    for y in range(h):                                          # degradado vertical: color tema -> oscuro
        t_ = min(1.0, y / (h * 0.85))
        rc = tuple(int(top[i] * (1 - t_) + bot[i] * t_) for i in range(3))
        dy_ = R_ - y if y < R_ else (y - (h - 1 - R_) if y > h - 1 - R_ else 0)
        ins = int(R_ - math.sqrt(max(0, R_ * R_ - dy_ * dy_))) if dy_ > 0 else 0     # esquinas redondeadas
        pygame.draw.line(c, (*rc, 238), (ins, y), (w - 1 - ins, y))
    glow = pygame.Surface((w, 130), pygame.SRCALPHA)            # halo del color tema detras del icono
    for i in range(14, 0, -1):
        pygame.draw.circle(glow, (*col, 9 + (14 - i) * 3 if not hov else 14 + (14 - i) * 4), (w // 2, 70), 8 + i * 4)
    c.blit(glow, (0, 0))
    pygame.draw.line(c, (*col, 120), (18, 136), (w - 18, 136))
    pygame.draw.polygon(c, col, [(w // 2, 132), (w // 2 + 4, 136), (w // 2, 140), (w // 2 - 4, 136)])
    if epic:
        pygame.draw.rect(c, (255, 206, 90), (0, 0, w, h), 3, border_radius=10)
        pygame.draw.rect(c, D.EPIC_COL, (4, 4, w - 8, h - 8), 2, border_radius=8)
        for cx_, cy_ in ((10, 10), (w - 14, 10), (10, h - 14), (w - 14, h - 14)):
            pygame.draw.rect(c, (255, 226, 130), (cx_, cy_, 4, 4))
    else:
        pygame.draw.rect(c, col if hov else tuple(int(v * 0.75) for v in col), (0, 0, w, h), 2, border_radius=10)
        pygame.draw.rect(c, (0, 0, 0, 120), (3, 3, w - 6, h - 6), 1, border_radius=8)
    _card_bg[key] = c
    return c


class LevelUpUI:
    """SUBISTE DE NIVEL: el mundo queda CONGELADO (es un modal: enemigos, proyectiles y timers quietos) pero se sigue
    VIENDO detras (fondo translucido con viñeta suave). 3 cartas tematicas (color e icono segun lo que dan); en el
    hito de cada 5 niveles, 4 cartas: 2 normales + 2 EPICAS ELEMENTALES (Ignicion, Escarcha, Tormenta,
    Vampirismo) con marco dorado, particulas de su elemento y efecto real sobre tus golpes.
    Clic o teclas 1-4: se aplica al instante, las cartas se van y el combate sigue."""
    CW, CH, GAP = 200, 322, 16
    LOCK = 0.45            # medio segundo sin entrada: un clic de ataque no elige una carta sin querer
    OUT = 0.28             # salida suave

    def __init__(self, level, rnd=random):
        self.level = level
        self.hand = G.roll_cards(level, rnd)
        self.milestone = len(self.hand) == 4
        self.t = 0.0
        self.pick = None
        self.out_t = 0.0
        self.parts = []
        sfx("win")

    def _rects(self):
        n = len(self.hand)
        tot = n * self.CW + (n - 1) * self.GAP
        x0 = W // 2 - tot // 2
        return [(x0 + i * (self.CW + self.GAP), 124, self.CW, self.CH) for i in range(n)]

    def _particles(self, s, k, x, y, w, dt):
        """Particulas del ELEMENTO alrededor del icono de una carta epica (brasas, copos, chispas, gotas)."""
        col = card_color(k)
        if random.random() < dt * 22:
            if k == "ignite":
                self.parts.append([x + w / 2 + random.uniform(-40, 40), y + 110, random.uniform(-8, 8), random.uniform(-60, -30), 0.9, (255, random.randint(110, 200), 40)])
            elif k == "frost":
                self.parts.append([x + w / 2 + random.uniform(-60, 60), y + 20, random.uniform(-6, 6), random.uniform(18, 34), 1.6, (220, 244, 255)])
            elif k == "storm":
                self.parts.append([x + w / 2 + random.uniform(-50, 50), y + 70 + random.uniform(-40, 40), 0, 0, 0.18, (255, 246, 170)])
            elif k in D.EPIC_CARDS:
                self.parts.append([x + w / 2 + random.uniform(-36, 36), y + 30, 0, random.uniform(30, 55), 1.0, col])
            else:                                               # estadistica epica: destellos dorados
                self.parts.append([x + w / 2 + random.uniform(-60, 60), y + 70 + random.uniform(-40, 40), 0, -12, 0.6, (255, 226, 130)])

    def _card(self, s, k, epic, x, y, w, h, hov, num, chosen, dt):
        name, val, desc, col, elem = card_info(k, epic)
        lift = -10 if hov or chosen else 0
        y += lift
        sh = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 110), (0, 0, w, h), border_radius=10)
        s.blit(sh, (x + 5, y + 8 - lift))                       # sombra
        s.blit(_card_surface(k, epic, w, h, hov or chosen), (x, y))
        if epic:
            self._particles(s, k, x, y, w, dt)
            pulse = 0.5 + 0.5 * math.sin(self.t * 5 + x)
            rb = "ÉPICA · ELEMENTAL" if elem else "ÉPICA"
            rw_ = font(13, True).size(rb)[0] + 22
            pygame.draw.rect(s, (6, 4, 8), (x + w // 2 - rw_ // 2 - 1, y - 12, rw_ + 2, 24), border_radius=5)
            pygame.draw.rect(s, D.EPIC_COL, (x + w // 2 - rw_ // 2, y - 11, rw_, 22), border_radius=4)
            pygame.draw.rect(s, (255, 214, 120) if pulse > 0.5 else (240, 200, 255), (x + w // 2 - rw_ // 2, y - 11, rw_, 22), 1, border_radius=4)
            text(s, rb, x + w // 2, y - 8, 13, (255, 255, 255), center=True, bold=True)
        bob = (int(round(math.sin(self.t * 3 + x * 0.05) * 1.5)) * PX)      # flota de a 1 pixel de arte
        blit_card(s, k, col, x + w // 2, y + 70 + bob, 4)                  # pixel art 18x18 x4 (nitido)
        text(s, name, x + w // 2, y + 146, 20, _lt_col(col), center=True, bold=True, outline=True)
        text(s, val, x + w // 2, y + 172, 30 if not elem else 24, (255, 244, 214), center=True, bold=True, outline=True)
        for j, ln in enumerate(wrap(desc, 13, w - 36)[:3]):              # 18 px de margen a cada lado
            text(s, ln, x + w // 2, y + 206 + j * 18, 13, (214, 214, 228), center=True)
        kl = str(num)                                                   # tecla: con aire bajo la descripcion
        pygame.draw.rect(s, (8, 6, 10), (x + w // 2 - 15, y + h - 40, 30, 24), border_radius=5)
        pygame.draw.rect(s, col, (x + w // 2 - 15, y + h - 40, 30, 24), 1, border_radius=5)
        text(s, kl, x + w // 2, y + h - 36, 15, (255, 236, 180), center=True, bold=True)

    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        if self.pick is not None:
            self.out_t += dt
        k_out = 1.0 - min(1.0, self.out_t / self.OUT) if self.pick is not None else 1.0
        dim(s, (6, 6, 14, int(50 * k_out)))                       # velo MUY suave: el mundo se sigue viendo
        if k_out > 0.3:
            s.blit(_vignette(), (0, 0))
        cx = W // 2
        if k_out > 0.3:
            ttl = "¡NIVEL %d!" % self.level
            text(s, ttl, cx, 26, 38, GOLD, center=True, outline=True, bold=True)
            sub = "¡Hito! Dos cartas ÉPICAS elementales" if self.milestone else "Elegí una mejora"
            text(s, sub, cx, 76, 17, D.EPIC_COL if self.milestone else (240, 236, 222), center=True, bold=True, outline=True)
            pygame.draw.line(s, (150, 100, 40), (cx - 240, 104), (cx - 12, 104), 2)
            pygame.draw.line(s, (150, 100, 40), (cx + 12, 104), (cx + 240, 104), 2)
            pygame.draw.polygon(s, (255, 160, 40), [(cx, 98), (cx + 6, 104), (cx, 110), (cx - 6, 104)])
        rects = self._rects()
        ready = self.t >= self.LOCK and self.pick is None
        for i, ((k, epic), (x, y, w, h)) in enumerate(zip(self.hand, rects)):
            ent = min(1.0, max(0.0, (self.t - i * 0.07) / 0.3))       # entran de a una, cayendo
            yy = y - int((1.0 - ease_out(ent, 3)) * 60)
            if self.pick is not None:                                   # salida: la elegida sube, las otras caen
                yy += int(-40 * (self.out_t / self.OUT)) if i == self.pick else int(90 * (self.out_t / self.OUT))
            if ent <= 0 or (self.pick is not None and k_out <= 0.02):
                continue
            hov = ready and inside(inp.mouse, x, y, w, h)
            if k_out > 0.3:
                self._card(s, k, epic, x, yy, w, h, hov, i + 1, i == self.pick, dt)
            if ready and (clicked(inp, x, y, w, h) or inp.hit(pygame.K_1 + i)):
                self.choose(game, i)
                break
        live = []                                                       # particulas de las epicas
        for p_ in self.parts:
            p_[0] += p_[2] * dt; p_[1] += p_[3] * dt; p_[4] -= dt
            if p_[4] > 0 and k_out > 0.3:
                live.append(p_)
                pygame.draw.rect(s, p_[5], (int(p_[0]) // 2 * 2, int(p_[1]) // 2 * 2, 3, 3))
        self.parts = live[-160:]
        if k_out > 0.3 and self.pick is None:
            text(s, "Clic o teclas 1-%d para elegir · el combate está en pausa" % len(self.hand), cx, H - 34, 14,
                 (232, 232, 240), center=True, outline=True)
        if self.pick is not None and self.out_t >= self.OUT:
            return "close"
        return None

    def choose(self, game, i):
        k, epic = self.hand[i]
        G.take_card(k, epic)
        self.pick = i
        name = card_info(k, epic)[0]
        if k in D.EPIC_CARDS:
            game.notify("%s nivel %d: %s" % (name, G.u(k), D.EPIC_CARDS[k][1]))
        else:
            game.notify("%s%s: %s %s" % (name, " (épica)" if epic else "", D.LEVEL_CARDS[k][3] % G.card_value(k, epic),
                                          D.LEVEL_CARDS[k][1]))
        sfx("coin")
        w = game.world
        if w is not None and w.player is not None:
            col = card_color(k)
            w.fx.append(Ring(w.player.x, w.player.y, 70, col, 0.6, 5))
            burst(w, w.player.x, w.player.y - 20, col, 22, 140, 3, 0.7)


def _lt_col(c):
    return tuple(min(255, int(v + (255 - v) * 0.25)) for v in c)


CharacterUI = InventoryUI          # la tecla C abre el mismo inventario (las estadisticas estan integradas)


# =====================================================================  TIENDA / EMPENOS
class ShopUI:
    def __init__(self, stock, title, sell=False):
        self.stock, self.title, self.sell = stock, title, sell
        self.msg = ""
        self.scroll = 0

    def update_draw(self, s, inp, game):
        dim(s, (6, 8, 14, 225))
        panel(s, 120, 22, 720, 496)
        text(s, self.title, 480, 34, 32, GOLD, center=True)
        text(s, "Tu oro: %d" % G.gold, 780, 38, 22, (255, 215, 80), right=True)
        if btn(s, inp, 794, 28, 38, 32, "X") or inp.hit(pygame.K_ESCAPE):
            return "close"
        ids = self.stock if not self.sell else sorted(G.inv.keys(), key=lambda k: D.item(k)["n"])
        ids = [i for i in ids if (not self.sell) or D.sell_price(i) > 0]
        if not ids:
            text(s, "No hay nada para mostrar.", 480, 200, 24, (180, 180, 200), center=True)
        self.scroll = clamp(self.scroll - inp.wheel, 0, max(0, len(ids) - 6))
        y = 78
        for i in ids[self.scroll:self.scroll + 6]:
            it = D.item(i)
            pygame.draw.rect(s, (14, 16, 26), (136, y, 688, 66), border_radius=6)
            pygame.draw.rect(s, D.RARITY_COL.get(it["r"], EDGE) if it["r"] else EDGE, (136, y, 688, 66), 2, border_radius=6)
            ic = icon_of(i, 52)
            if ic:
                s.blit(ic, (146, y + 7))
            text(s, it["n"] + ("  x%d" % G.count(i) if self.sell else ""), 214, y + 8, 24, D.RARITY_COL.get(it["r"], (255, 255, 255)))
            text(s, D.describe(i), 214, y + 36, 18, (190, 195, 210))
            price = D.sell_price(i) if self.sell else it["pr"]
            can = (G.gold >= price) if not self.sell else True
            if btn(s, inp, 704, y + 12, 110, 42, ("Vender %d" if self.sell else "%d oro") % price, can, size=20):
                if self.sell:
                    G.take(i)
                    G.gold += price
                    self.msg = "Vendiste %s" % it["n"]
                else:
                    G.gold -= price
                    G.give(i)
                    self.msg = "Compraste %s" % it["n"]
                sfx("coin")
            y += 72
        if self.msg:
            text(s, self.msg, 480, 494, 20, (180, 255, 180), center=True)


# =====================================================================  MENU DE MASCOTAS (panel unificado)
# ---------------------------------------------------------------------  componentes de interfaz estilo inventario
_pbtn_cache = {}


def _pbtn_surf(w, h, state):
    """Boton estilo inventario (cacheado): celda oscura translucida con bisel.
    idle = relieve sutil · hov = borde dorado + brillo · sel/down = hundido con borde dorado · off = apagado."""
    key = (w, h, state)
    b = _pbtn_cache.get(key)
    if b is None:
        b = pygame.Surface((w, h), pygame.SRCALPHA)
        inset = state in ("sel", "down")
        b.fill((14, 16, 24, 230) if inset else ((30, 33, 46, 235) if state == "hov" else (22, 24, 34, 225)))
        if state == "off":
            b.fill((16, 18, 26, 190))
        lt, dk = (86, 92, 118, 255), (6, 6, 10, 255)
        if inset:
            lt, dk = dk, lt
        if state == "off":
            lt, dk = (44, 47, 60, 255), (8, 8, 12, 255)
        pygame.draw.rect(b, lt, (0, 0, w, 2)); pygame.draw.rect(b, lt, (0, 0, 2, h))
        pygame.draw.rect(b, dk, (0, h - 2, w, 2)); pygame.draw.rect(b, dk, (w - 2, 0, 2, h))
        if state in ("hov", "sel"):
            pygame.draw.rect(b, (*GOLD, 255), (0, 0, w, h), 2)
            if state == "hov":
                pygame.draw.rect(b, (255, 226, 130, 40), (2, 2, w - 4, h // 2 - 2))
        _pbtn_cache[key] = b
    return b


def pbtn(s, inp, x, y, w, h, label, icon=None, enabled=True, sel=False, prog=None, size=17):
    """Boton de accion con icono (mismo estilo unificado). Si esta deshabilitado y prog (0..1) no es None,
    muestra la recarga como barra fina dorada."""
    ok, hov = ui_button(s, inp, x, y, w, h, label, enabled, sel, size, None, False, icon)
    if prog is not None and not enabled:
        pygame.draw.rect(s, (8, 8, 12), (x + 6, y + h - 7, w - 12, 4))
        pygame.draw.rect(s, (210, 170, 70), (x + 6, y + h - 7, int((w - 12) * max(0.0, min(1.0, prog))), 4))
    return ok


_dimicon_cache = {}


def _dim_icon(ic):
    d = _dimicon_cache.get(id(ic))
    if d is None:
        d = ic.copy()
        d.fill((90, 90, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
        _dimicon_cache[id(ic)] = d
    return d


def close_btn(s, inp, x, y):
    """Boton cerrar cuadrado de 26x26 (estilo unificado) con una X de pixeles."""
    hov = inside(inp.mouse, x, y, 26, 26)
    lift = -2 if hov else 0
    pygame.draw.rect(s, (4, 2, 6), (x + 1, y + 3, 26, 26))
    s.blit(button_surf(26, 26, "hov" if hov else "idle"), (x, y + lift))
    c = (255, 235, 160) if hov else (200, 204, 220)
    for i in range(6):                                           # X de pixeles (2x2) para que no dependa de la fuente
        pygame.draw.rect(s, c, (x + 7 + i * 2, y + lift + 7 + i * 2, 2, 2))
        pygame.draw.rect(s, c, (x + 17 - i * 2, y + lift + 7 + i * 2, 2, 2))
    return clicked(inp, x, y, 26, 26)


def _art(rows, pal, k):
    """Plantilla de texto -> superficie ampliada x k ('.' transparente, 'o' contorno)."""
    h, w = len(rows), len(rows[0])
    a = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != ".":
                a.set_at((x, y), (30, 20, 22) if ch == "o" else pal[ch])
    return pygame.transform.scale(a, (w * k, h * k))


HAND = ("...oooooo...",
        "..oSSSSSSo..",
        ".oSHHSSSSSo.",
        ".oSHSSSSSSoo",
        ".oSSSSSSSSDo",
        ".oSSSSSSSSo.",
        ".oSoSoSoSSo.",
        ".oSoSoSoSo..",
        "..o.o.o.o...")
PAW = (".oo...oo.",
       "oPPo.oPPo",
       "oPPo.oPPo",
       ".oo.o.oo.",
       "...oPo...",
       "..oPPPo..",
       ".oPPPPPo.",
       ".oPPPPPo.",
       "..ooooo..")
_pm_art = {}


def _pm(name, k=PX):
    key = (name, k)
    if key not in _pm_art:
        if name == "hand":
            _pm_art[key] = _art(HAND, {"S": (240, 198, 160), "H": (255, 228, 200), "D": (200, 150, 118)}, k)
        elif name == "paw":
            _pm_art[key] = _art(PAW, {"P": (236, 214, 190)}, k)
    return _pm_art[key]


FOOD_REP = {"churu": "ch", "pescado": "zf1", "pollo": "f1", "carne": "f2", "jamon": "f3"}
FOOD_NAME = {"churu": "Churu", "pescado": "Pescado", "pollo": "Pollo", "carne": "Carne", "jamon": "Jamón"}
PREF_TXT = {"love": ("Le encanta", (255, 130, 170)), "ok": ("Le da igual", (232, 222, 140)), "hate": ("No le gusta", (255, 110, 100))}


# =====================================================================  MENU DE MASCOTA (rework completo)
class PetMenu:
    """Panel de mascota estilo inventario.
    Izquierda: 'escenario' con la mascota en pixel art (escala ENTERA, respira) y una MANO de pixel art que la
    acaricia siguiendo el contorno real del lomo (se calcula de la silueta del sprite: nunca la atraviesa).
    Se acaricia con el boton o ARRASTRANDO el mouse sobre el lomo. La mascota se agacha bajo la mano, ronronea
    y suelta corazones; Zeed bufa y da un zarpazo (la mano se retira).
    Derecha: nombre + estado de animo, cariño en corazones, (Lucky) tamaño, gustos descubiertos en tarjetas,
    acciones con botones de icono y bandeja de comida (la comida vuela hasta la boca)."""
    STAGE = (118, 84, 300, 330)          # escenario de la mascota (x, y, w, h)

    def __init__(self, pet):
        self.pet = pet
        self.feeding = False
        self.msg = ""                    # compatibilidad: ultimo resultado
        self.t = 0.0
        self.bubble = ("", 0.0)          # globo de dialogo (texto, segundos)
        self.parts = []                  # corazones / destellos / polvo
        self.stroke = None               # caricia automatica: progreso 0..2 (dos pasadas)
        self.hand = None                 # (x, y) de la mano en pantalla o None
        self.press = 0.0                 # la mascota se agacha bajo la mano
        self.shake = 0.0                 # Zeed: sacudida al bufar
        self.drag_len = 0.0
        self.drag_last = None
        self.touch_t = 0.0
        self.fly = None                  # comida volando: (iid, x0, y0, t)
        self.chomp = 0.0
        self._portrait = None

    # ---------- retrato: sprite del mundo bajado a la grilla de arte y ampliado por un factor ENTERO
    def portrait(self):
        pt = self.pet
        key = (pt.sprite, pt.h)
        if self._portrait and self._portrait[0] == key:
            return self._portrait[1]
        base = img(pt.sprite, pt.h)
        aw, ah = max(1, base.get_width() // PX), max(1, base.get_height() // PX)
        art = pygame.transform.scale(base, (aw, ah))
        k = max(3, min(8, 200 // ah))
        # perfil superior (fila del primer pixel opaco por columna de arte): la mano se apoya ahi
        top = []
        for x in range(aw):
            yy = ah
            for y in range(ah):
                if art.get_at((x, y))[3] > 60:
                    yy = y
                    break
            top.append(yy)
        self._portrait = (key, (art, k, top))
        return self._portrait[1]

    def pet_rect(self, art, k):
        sx, sy, sw, sh = self.STAGE
        w, h = art.get_width() * k, art.get_height() * k
        return sx + sw // 2 - w // 2, sy + sh - 54 - h, w, h

    def back_y(self, art, k, top, x):
        """Altura del lomo (pantalla) en la columna de pantalla x."""
        px_, py_, w, h = self.pet_rect(art, k)
        col = int((x - px_) // k)
        col = max(0, min(len(top) - 1, col))
        # suaviza con los vecinos para que la mano no salte entre orejas
        vals = [top[c] for c in range(max(0, col - 1), min(len(top), col + 2)) if top[c] < art.get_height()]
        t = min(vals) if vals else art.get_height() // 2
        return py_ + t * k

    def say(self, txt, secs=2.4):
        self.bubble = (txt, secs)

    def hearts(self, x, y, n=1):
        for _ in range(n):
            self.parts.append({"k": "heart", "x": x + random.uniform(-10, 10), "y": y, "vx": random.uniform(-14, 14), "vy": random.uniform(-60, -40), "t": 1.2})
        for _ in range(2):
            self.parts.append({"k": "spark", "x": x + random.uniform(-16, 16), "y": y + random.uniform(-6, 6), "vx": 0, "vy": -20, "t": 0.5})

    def start_pet(self):
        pt = self.pet
        pt.pet_it()
        self.msg = "pet"
        self.stroke = 0.0
        if pt.pid == "zeed":
            self.say("¡Fsss! A Zeed no le agrada el contacto físico... meow.", 3.0)
        else:
            self.say(random.choice(("Prrrr... prrrr...", "*ronronea fuerte*", "Mrrrau ♥")), 2.4)

    # ---------- dibujo y logica
    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        pt = self.pet
        dim(s, (6, 8, 14, 225))
        panel(s, 100, 26, 760, 488)
        if close_btn(s, inp, 822, 38) or inp.hit(pygame.K_ESCAPE):
            return "close"
        self.draw_stage(s, inp, dt)
        self.draw_info(s, inp, dt)
        self.draw_actions(s, inp, dt)
        if self.feeding:
            self.draw_tray(s, inp)
        self.draw_fly(s, dt)
        self.draw_parts(s, dt)
        self.draw_bubble(s, dt)
        if pt.emote[1] > 0:
            pt.emote = (pt.emote[0], pt.emote[1] - dt)

    def draw_stage(self, s, inp, dt):
        pt = self.pet
        sx, sy, sw, sh = self.STAGE
        s.blit(mc_slot(sw, sh), (sx, sy))
        glow = _stage_glow(sw - 8, sh - 8)
        s.blit(glow, (sx + 4, sy + 4))
        art, k, top = self.portrait()
        px_, py_, w, h = self.pet_rect(art, k)
        # piso y sombra
        pygame.draw.rect(s, (40, 34, 30), (sx + 4, sy + sh - 54, sw - 8, 2))
        sh_ = pygame.Surface((w, k * 3), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_, (0, 0, 0, 110), (0, 0, w, k * 3))
        s.blit(sh_, (px_, py_ + h - k * 2))
        # --- interaccion con el mouse: arrastrar sobre el lomo
        mx, my = inp.mouse
        over = px_ <= mx <= px_ + w and py_ - 30 <= my <= py_ + h * 0.7
        self.hand = None
        if self.stroke is not None:                                  # caricia automatica (boton)
            self.stroke += dt / 0.9
            p = self.stroke % 1.0
            hx = px_ + w * (0.22 + 0.56 * p)
            lift = (1 - math.sin(p * math.pi)) * 14
            if pt.pid == "zeed" and self.stroke > 0.35:              # zarpazo: la mano sale volando
                q = min(1.0, (self.stroke - 0.35) / 0.25)
                self.hand = (hx - q * 40, self.back_y(art, k, top, hx) - q * 90)
                if self.shake <= 0 and q < 0.2:
                    self.shake = 0.45
                    for _ in range(6):
                        self.parts.append({"k": "dust", "x": hx, "y": self.back_y(art, k, top, hx), "vx": random.uniform(-60, 60), "vy": random.uniform(-70, -20), "t": 0.45})
                if self.stroke > 0.6:
                    self.stroke = None
            else:
                by = self.back_y(art, k, top, hx)
                self.hand = (hx, by - lift)
                if lift < 4:
                    self.press = 0.12
                    if random.random() < dt * 7:
                        self.hearts(hx, by - 10)
                if self.stroke >= 2.0:
                    self.stroke = None
        elif over:
            by = self.back_y(art, k, top, mx)
            if inp.mdown and pt.can_pet():
                self.hand = (mx, by)
                self.press = 0.12
                if self.drag_last is not None:
                    self.drag_len += abs(mx - self.drag_last)
                self.drag_last = mx
                self.touch_t += dt
                if pt.pid == "zeed" and self.touch_t > 0.3:
                    self.start_pet()
                    self.stroke = 0.36                               # directo al zarpazo
                elif pt.pid != "zeed" and self.drag_len > 30:
                    self.hearts(mx, by - 10)
                    self.drag_len = 0.0
                    self.touch_t += 0.2
                    if self.touch_t > 1.4:                           # una caricia completa cuenta como 'Acariciar'
                        self.start_pet()
                        self.stroke = None
                        self.touch_t = 0.0
            else:
                self.drag_last, self.drag_len, self.touch_t = None, 0.0, 0.0
                self.hand = ("ghost", mx, by)                        # mano translucida: 'se puede acariciar'
        else:
            self.drag_last, self.drag_len, self.touch_t = None, 0.0, 0.0
        # --- mascota: respira (1 pixel de arte), se agacha bajo la mano, mastica, Zeed se sacude
        self.press = max(0.0, self.press - dt)
        self.shake = max(0.0, self.shake - dt)
        self.chomp = max(0.0, self.chomp - dt)
        breath = 1 if math.sin(self.t * 2.4) > 0.55 else 0
        aw, ah = art.get_size()
        rows = ah - (1 if self.press > 0 else 0) + (1 if (self.chomp > 0 and int(self.chomp * 10) % 2 == 0) else 0)
        body = art if rows == ah else pygame.transform.scale(art, (aw, rows))
        spr = pygame.transform.scale(body, (aw * k, rows * k))
        dx = (k if int(self.shake * 30) % 2 else -k) if self.shake > 0 else 0
        s.blit(spr, (px_ + dx, py_ + h - rows * k - breath * k))
        # --- la mano (siempre APOYADA sobre el contorno, por delante de la mascota)
        if self.hand:
            hd = _pm("hand", k if k <= 4 else 4)
            if self.hand[0] == "ghost":
                g = hd.copy()
                g.set_alpha(110)
                s.blit(g, (self.hand[1] - hd.get_width() // 2, self.hand[2] - hd.get_height() + 6))
            else:
                hx, hy = self.hand
                s.blit(hd, (hx - hd.get_width() // 2, hy - hd.get_height() + 6))
        text(s, "Mantené el clic y pasá la mano por el lomo", sx + sw // 2, sy + sh - 40, 13, (150, 154, 172), center=True)
        nm = {"paco": "Paco", "zeed": "Zeed", "lucky": "Lucky"}.get(pt.pid, pt.pid.capitalize())
        text(s, nm, sx + sw // 2, sy + sh - 22, 18, GOLD, center=True, bold=True)

    def mood(self):
        pt = self.pet
        a = G.affection.get(pt.pid, 0)
        if self.chomp > 0:
            return "Comiendo", (255, 200, 110)
        if self.stroke is not None or self.press > 0:
            return ("Molesto", (255, 110, 100)) if pt.pid == "zeed" else ("Ronroneando", (255, 150, 190))
        if pt.pid == "lucky" and getattr(pt, "buff", 0) > 0:
            return "¡Gigante!", (255, 170, 60)
        if pt.pid == "zeed" and a < 8:
            return "Gruñón", (230, 150, 120)
        if a >= 8:
            return "Te adora", (255, 130, 170)
        if a >= 5:
            return "Contento", (150, 230, 140)
        if a >= 2:
            return "Tranquilo", (170, 200, 240)
        return "Desconfiado", (180, 180, 200)

    def draw_info(self, s, inp, dt):
        pt = self.pet
        x = 446
        text(s, {"paco": "Paco", "zeed": "Zeed", "lucky": "Lucky"}.get(pt.pid, pt.pid.capitalize()), x, 40, 30, GOLD, bold=True)
        sub = {"paco": "Gato esmoquin de la cabaña", "zeed": "Gato esmoquin independiente", "lucky": "Gato naranja redondo"}.get(pt.pid, "")
        text(s, sub, x, 76, 14, (150, 156, 175))
        md, mc = self.mood()                                         # estado de animo (pildora)
        mw = font(15, True).size(md)[0] + 34
        pygame.draw.rect(s, (20, 22, 32), (812 - mw, 46, mw, 24), border_radius=12)
        pygame.draw.rect(s, mc, (812 - mw, 46, mw, 24), 2, border_radius=12)
        pygame.draw.circle(s, mc, (812 - mw + 13, 58), 4 + (1 if int(self.t * 3) % 2 else 0))
        text(s, md, 812 - mw + 22, 49, 15, mc, bold=True)
        # cariño en corazones (el corazon que acaba de llenarse destella en blanco)
        y = 104
        text(s, "Cariño", x, y, 16, (200, 205, 220), bold=True)
        aff = G.affection.get(pt.pid, 0) / 10.0
        ghost_on = getattr(self, "_aff_prev", aff) < aff
        if ghost_on:
            self._aff_flash = 0.5
        self._aff_prev = aff
        self._aff_flash = max(0.0, getattr(self, "_aff_flash", 0.0) - dt)
        fl = self._aff_flash > 0 and int(self._aff_flash * 10) % 2 == 0
        n = 10
        for i in range(n):
            f = HI.fill_of(aff * n, i, "heart")
            s.blit(HI.icon("heart", f, 0, fl and f > 0 and HI.fill_of(aff * n, i + 1, "heart") == 0), (x + 70 + i * 22, y))
        text(s, "%d%%" % int(aff * 100), 812, y + 1, 15, (255, 170, 200), right=True, bold=True)
        y += 30
        if pt.pid == "lucky":
            text(s, "Tamaño", x, y, 16, (200, 205, 220), bold=True)
            HI.xp_bar(s, x + 70, y + 4, 110, G.lucky_growth / 8.0, col=(255, 160, 50), hi=(255, 220, 140), bg=(44, 30, 10), segs=8)
            if getattr(pt, "buff", 0) > 0:
                text(s, "Buff %ds" % pt.buff, 812, y + 1, 15, (255, 200, 90), right=True, bold=True)
            y += 28
        # gustos: tarjetas (las no descubiertas quedan en silueta con '?')
        text(s, "Gustos", x, y + 4, 16, (200, 205, 220), bold=True)
        text(s, "se descubren dándole de comer", x + 64, y + 6, 13, (130, 136, 155))
        y += 28
        known = G.known[pt.pid]
        for i, kind in enumerate(("churu", "pescado", "pollo", "carne", "jamon")):
            cx = x + i * 74
            r = known.get(kind)
            col = PREF_TXT[r][1] if r else None
            s.blit(mc_slot(68, 84, col, False, inside(inp.mouse, cx, y, 68, 84)), (cx, y))
            ic = icon_of(FOOD_REP[kind], 36)
            if ic:
                s.blit(ic if r else _dim_icon(ic), (cx + 16, y + 8))
            text(s, FOOD_NAME[kind], cx + 34, y + 48, 13, (220, 224, 236) if r else (120, 124, 140), center=True)
            if r:
                text(s, PREF_TXT[r][0], cx + 34, y + 64, 12, col, center=True, bold=True)
            else:
                text(s, "?", cx + 34, y + 62, 15, (120, 124, 140), center=True, bold=True)

    def draw_actions(self, s, inp, dt):
        pt = self.pet
        x, y = 446, 300
        now = pygame.time.get_ticks() / 1000.0
        cd = max(0.0, pt.lock_until - now)
        busy = self.stroke is not None or self.fly is not None
        heart = HI.icon("heart", HI.steps("heart"))
        if pbtn(s, inp, x, y, 180, 44, "Acariciar", heart, pt.can_pet() and not busy, prog=1 - cd / 4.0):
            self.start_pet()
        food = icon_of("f1", 24)
        if pbtn(s, inp, x + 186, y, 180, 44, "Alimentar", food, not busy, sel=self.feeding):
            self.feeding = not self.feeding
        if pt.pid != "paco":
            follow = G.pet_state[pt.pid] == "follow"
            if pbtn(s, inp, x, y + 52, 366, 40, "Que quede deambulando" if follow else "Seguirme", _pm("paw"), not busy, size=16):
                G.pet_state[pt.pid] = "free" if follow else "follow"
                pt.mode = "free" if follow else "follow"
                pt.home = (pt.x, pt.y)
                self.say("*se va a pasear*" if follow else "*te sigue moviendo la cola*", 1.8)
        if not pt.can_pet() and not busy:
            text(s, "Necesita un respiro (%ds)" % int(math.ceil(cd)), x, y + 100 if pt.pid == "paco" else y + 98, 13, (150, 154, 172))

    def draw_tray(self, s, inp):
        """Bandeja de comida de la mochila: celdas de inventario; la comida vuela hasta la boca de la mascota."""
        x, y = 446, 412
        text(s, "Elegí qué darle (de tu mochila):", x, y, 15, GOLD, bold=True)
        foods = [i for i in G.inv if i in D.FOOD_KIND]
        if not foods:
            text(s, "No tenés comida. Comprá en la feria o pescá.", x, y + 26, 15, (170, 174, 190))
            return
        for j, i in enumerate(foods[:8]):
            cx = x + j * 46
            hov = inside(inp.mouse, cx, y + 22, 42, 42)
            s.blit(mc_slot(42, 42, None, False, hov), (cx, y + 22))
            ic = icon_of(i, 32)
            if ic:
                s.blit(ic, (cx + 5, y + 27))
            text(s, "%d" % G.count(i), cx + 39, y + 46, 13, (255, 255, 255), right=True, outline=True)
            if hov:
                text(s, D.item_name(i), x + 368, y, 14, (210, 215, 228), right=True)
            if self.fly is None and clicked(inp, cx, y + 22, 42, 42):
                self.fly = (i, cx + 21, y + 43, 0.0)

    def mouth(self):
        art, k, top = self.portrait()
        px_, py_, w, h = self.pet_rect(art, k)
        return px_ + w * 0.32, py_ + h * 0.42

    def draw_fly(self, s, dt):
        if not self.fly:
            return
        iid, x0, y0, t = self.fly
        t += dt / 0.5
        mx, my = self.mouth()
        if t >= 1.0:
            self.fly = None
            r = self.pet.feed(iid)
            self.msg = {"love": "¡Le encantó!", "ok": "Lo comió.", "hate": "Lo rechazó...", "none": ""}[r]
            if r != "none":
                self.chomp = 0.9
                for _ in range(6):
                    self.parts.append({"k": "crumb", "x": mx, "y": my, "vx": random.uniform(-50, 50), "vy": random.uniform(-80, -20), "t": 0.6})
                if r == "love":
                    self.hearts(mx, my - 20, 3)
                    self.say("¡Ñam ñam! ¡Le encantó!", 2.2)
                elif r == "ok":
                    self.say("*mastica sin mucho entusiasmo*", 2.0)
                else:
                    self.say("*lo escupe y te mira ofendido*", 2.2)
            return
        self.fly = (iid, x0, y0, t)
        e = t * t * (3 - 2 * t)
        fx = x0 + (mx - x0) * e
        fy = y0 + (my - y0) * e - math.sin(t * math.pi) * 90           # arco
        ic = icon_of(iid, 28)
        if ic:
            s.blit(ic, (int(fx) - 14, int(fy) - 14))

    def draw_parts(self, s, dt):
        keep = []
        for p in self.parts:
            p["t"] -= dt
            if p["t"] <= 0:
                continue
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            if p["k"] in ("crumb", "dust"):
                p["vy"] += 260 * dt
            keep.append(p)
            x, y = int(p["x"]) // PX * PX, int(p["y"]) // PX * PX
            if p["k"] == "heart":
                if p["t"] > 0.3 or int(p["t"] * 20) % 2:             # parpadea al desaparecer (sin alfa: pixel art)
                    s.blit(HI.icon("heart", HI.steps("heart")), (x - 9, y - 9))
            elif p["k"] == "spark":
                c = (255, 240, 180)
                pygame.draw.rect(s, c, (x, y - PX, PX, PX * 3)); pygame.draw.rect(s, c, (x - PX, y, PX * 3, PX))
            elif p["k"] == "crumb":
                pygame.draw.rect(s, (214, 170, 110), (x, y, PX * 2, PX * 2))
            else:
                pygame.draw.rect(s, (190, 186, 176), (x, y, PX * 2, PX * 2))
        self.parts = keep

    def draw_bubble(self, s, dt):
        txt, t = self.bubble
        if t <= 0 or not txt:
            return
        self.bubble = (txt, t - dt)
        art, k, top = self.portrait()
        px_, py_, w, h = self.pet_rect(art, k)
        lines = wrap(txt, 15, 240)
        bw = max(font(15).size(l)[0] for l in lines) + 24
        bh = 14 + 18 * len(lines)
        bx = max(110, min(px_ + w // 2 - bw // 2, 410 - bw))
        by = max(34, py_ - bh - 26)
        pygame.draw.rect(s, (30, 20, 22), (bx - 2, by - 2, bw + 4, bh + 4), border_radius=8)
        pygame.draw.rect(s, (246, 242, 230), (bx, by, bw, bh), border_radius=7)
        tx = min(max(bx + 16, px_ + w // 2), bx + bw - 20)
        pygame.draw.polygon(s, (30, 20, 22), ((tx - 8, by + bh), (tx + 8, by + bh), (tx, by + bh + 12)))
        pygame.draw.polygon(s, (246, 242, 230), ((tx - 5, by + bh - 1), (tx + 5, by + bh - 1), (tx, by + bh + 7)))
        for j, l in enumerate(lines):
            text(s, l, bx + 12, by + 7 + j * 18, 15, (44, 34, 40), shadow=False)


_glow_cache = {}


def _stage_glow(w, h):
    """Fondo del escenario: luz calida radial en anillos (tramado por bandas, estilo pixel)."""
    g = _glow_cache.get((w, h))
    if g is None:
        g = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, cy = w // 2, int(h * 0.62)
        for i in range(8, 0, -1):
            r = int(min(w, h) * 0.08 * i)
            pygame.draw.ellipse(g, (255, 200, 120, 6 + (8 - i) * 3), (cx - r, cy - int(r * 0.7), r * 2, int(r * 1.4)))
        _glow_cache[(w, h)] = g
    return g


# =====================================================================  LIBRO DE MISIONES
QUEST_INFO = {
    "llave": ("Atrapa la llave", "kq", "Paco robó la llave del Maldito Jefe. ¡Atrapalo!"),
    "aldea": ("Bienvenida gnoma", "e1", "Conocé la aldea y a su alcalde."),
    "ojo_repuesto": ("OJO DE REPUESTO", "zey",
                     "El Viejo Pescador quiere un ojo de cíclope. Equipá la caña en el hueco de armas, acercate al agua y "
                     "pescá: lo grande pica al final. Sacale el ojo al Cíclope (E) y llevaselo al viejo (seguí la flecha)."),
    "cueva": ("La cueva del bosque", "x3",
              "Detrás de la alcaldía, siguiendo el sendero hacia el bosque, hay una cueva: la primera mazmorra. "
              "Explorala para hacerte más fuerte (arañas, murciélagos, serpientes y esqueletos)."),
    "baba": ("Baba venenosa", "zbb", "Llevale la botella con baba venenosa de BaBouss al Viejo Pescador."),
    "barco": ("Máxima Potencia", "h2", "Subí al barco desde la punta del muelle y navegá hacia lo desconocido (recomendado nivel 6)."),
    "kraken": ("Tentass", "zt6", "Derrotá a Tentass, el calamar gigante que custodia el mar."),
    "princesa": ("Rescata a la princesa de esos traviesos", "zt6",
                 "Unos gnomos se llevaron a una princesa de San Diego para hacerla su reina. Seguí a Elgomez (y la flecha); "
                 "si se cansa, esperalo: no pelea."),
    "explorar": ("Explorá los alrededores de la fortaleza", "kq",
                 "Los guardias acorazados no te dejan pasar. Recorré con Elgomez los costados de la muralla (oeste y este)."),
    "campamento": ("El campamento gnomo", "e1",
                   "Hay un campamento de gnomos a unos metros de la fortaleza. Capaz ahí está la forma de infiltrarse."),
    "disfraz": ("Disfrazate de gnomo", "s5",
                "Desnudá a un gnomo vencido del campamento (E) y equipate la Ropa de gnomo desde el inventario [I] (Skins)."),
    "gigante": ("Vencé al Gigante Gnomo", "ar4",
                "El General te encadenó y te tiró a la arena. El Gigante pelea sucio y cambia de forma en cada fase."),
}


def _desc_tip(s, mouse, desc):
    lines = wrap(desc, 15, 300)
    bw = max(font(15).size(l)[0] for l in lines) + 22
    bh = 14 + 19 * len(lines)
    mx, my = mouse
    x, y = min(W - bw - 6, mx + 14), min(H - bh - 6, my + 14)
    s.blit(_note_box(bw, bh), (x, y))
    for i, l in enumerate(lines):
        text(s, l, x + 11, y + 7 + i * 19, 15, (240, 236, 222))


class QuestBook:
    """Libro de misiones compacto: primero las ACTIVAS, despues las CUMPLIDAS; filas de 52 px con icono, titulo,
    descripcion (2 lineas max) y estado. Si no entran, se desplaza con la rueda del mouse."""
    X, Y, WD, HT = 210, 46, 540, 448

    def __init__(self):
        self.scroll = 0

    def update_draw(self, s, inp, game):
        dim(s, (6, 8, 14, 215))
        x, y0, w, h = self.X, self.Y, self.WD, self.HT
        panel(s, x, y0, w, h)
        text(s, "Misiones", x + w // 2, y0 + 12, 30, GOLD, center=True, bold=True)
        if close_btn(s, inp, x + w - 38, y0 + 12) or inp.hit(pygame.K_ESCAPE, pygame.K_j):
            return "close"
        act = [(q, st) for q, st in G.quests.items() if st != "hecha"]
        done = [(q, st) for q, st in G.quests.items() if st == "hecha"]
        rows = []
        if act:
            rows.append(("hdr", "En curso (%d)" % len(act)))
            rows += [("q", q) for q, _ in act]
        if done:
            rows.append(("hdr", "Cumplidas (%d)" % len(done)))
            rows += [("q", q) for q, _ in done]
        if not rows:
            text(s, "Todavía no tenés misiones.", x + w // 2, y0 + 200, 18, (170, 175, 190), center=True)
            return None
        heights = [24 if k == "hdr" else 56 for k, _ in rows]
        total = sum(heights)
        view = h - 70
        self.scroll = clamp(self.scroll - inp.wheel * 40, 0, max(0, total - view))
        y = y0 + 56 - self.scroll
        for (k, v), hh in zip(rows, heights):
            if y < y0 + 50 or y + hh > y0 + h - 10:                 # filas fuera de la ventana: no se dibujan
                y += hh
                continue
            if k == "hdr":
                text(s, v, x + 22, y + 4, 15, (170, 176, 196), bold=True)
                pygame.draw.line(s, (70, 74, 96), (x + 22 + font(15, True).size(v)[0] + 10, y + 13), (x + w - 22, y + 13))
            else:
                st = G.quests[v]
                nm, icon, desc = QUEST_INFO.get(v, (v, "", ""))
                ok = st == "hecha"
                s.blit(mc_slot(w - 44, 50, (110, 190, 110) if ok else None, False, inside(inp.mouse, x + 22, y, w - 44, 50)), (x + 22, y))
                ic = icon_of(icon, 32) if icon else None
                if ic:
                    s.blit(ic if not ok else _dim_icon(ic), (x + 31, y + 9))
                text(s, nm, x + 72, y + 6, 17, (150, 230, 150) if ok else (246, 240, 226), bold=True)
                dl = wrap(desc, 14, w - 210)
                text(s, dl[0] + ("…" if len(dl) > 1 else ""), x + 72, y + 28, 14, (170, 176, 196))
                if len(dl) > 1 and inside(inp.mouse, x + 22, y, w - 44, 50):       # descripcion completa al pasar el mouse
                    mouse, full_ = inp.mouse, desc
                    overlay(s, lambda o, m=mouse, d=full_: _desc_tip(o, m, d))
                pill = "Cumplida" if ok else "En curso"
                pw = font(14, True).size(pill)[0] + 18
                pc = (110, 190, 110) if ok else GOLD
                pygame.draw.rect(s, (20, 22, 30), (x + w - 34 - pw, y + 15, pw, 20), border_radius=10)
                pygame.draw.rect(s, pc, (x + w - 34 - pw, y + 15, pw, 20), 1, border_radius=10)
                text(s, pill, x + w - 34 - pw // 2, y + 17, 14, pc, center=True, bold=True)
            y += hh
        if total > view:
            text(s, "Rueda del mouse para ver más", x + w // 2, y0 + h - 22, 14, (130, 136, 155), center=True)
        return None


# =====================================================================  MENUS
class Pause:
    """Pausa: continuar, guardar, opciones, pantalla completa y salir. (Misma tecla de pausa = cerrar.)"""

    def __init__(self):
        self.sub = None                       # pantalla de Opciones abierta desde aqui

    def update_draw(self, s, inp, game):
        if self.sub is not None:
            if self.sub.update_draw(s, inp, game) == "close":
                self.sub = None
            return None
        dim(s, (6, 8, 14, 200))
        panel(s, 340, 130, 280, 330)
        text(s, "PAUSA", 480, 144, 36, GOLD, center=True)
        if btn(s, inp, 370, 194, 220, 44, "Continuar") or inp.hit(pygame.K_ESCAPE):
            return "close"
        if btn(s, inp, 370, 248, 220, 44, "Guardar partida"):
            game.save_now()
            game.notify("Partida guardada")
        if btn(s, inp, 370, 302, 220, 44, "Opciones"):
            from .options import Options
            self.sub = Options()
        if btn(s, inp, 370, 356, 220, 44, "Pantalla completa (F11)"):
            S.fullscreen = not S.fullscreen
            S.apply_display(game)
            S.save()
        if btn(s, inp, 370, 410, 220, 44, "Salir al menú"):
            game.to_menu()
            return "close"


def _build_menu_bg():
    """Fondo estatico del menu (se arma una sola vez): degradado, luna roja, silueta del jefe y heroes."""
    bg = pygame.Surface((W, H))
    for y in range(H):
        k = y / H
        pygame.draw.line(bg, (int(10 + 26 * k), int(8 + 8 * k), int(18 + 4 * k)), (0, y), (W, y))
    pygame.draw.circle(bg, (70, 18, 22), (680, 270), 170)               # luna roja
    pygame.draw.circle(bg, (96, 24, 26), (680, 270), 170, 3)
    boss = fx_img("sprites/enemigos/jefe_fase3.png", 470, True, "dark")
    bg.blit(boss, (680 - boss.get_width() // 2, H - 130 - boss.get_height() + 40))
    pygame.draw.rect(bg, (12, 9, 16), (0, H - 130, W, 130))               # suelo oscuro
    for x in range(0, W, 6):                                             # textura del suelo
        pygame.draw.line(bg, (18, 13, 22), (x, H - 130), (x + 40, H), 1)
    pygame.draw.line(bg, (60, 30, 34), (0, H - 130), (W, H - 130), 2)   # borde iluminado por la luna
    vig = pygame.Surface((W, H), pygame.SRCALPHA)
    for i in range(30):
        pygame.draw.rect(vig, (0, 0, 0, int(160 * (1 - i / 30) ** 2)), (i * 3, i * 3, W - i * 6, H - i * 6), 3)
    bg.blit(vig, (0, 0))
    return bg


def keycap(s, x, y, label, action):
    """Tecla dibujada + accion. Devuelve el ancho total ocupado."""
    f = font(17, True)
    kw = f.size(label)[0] + 18
    pygame.draw.rect(s, (24, 26, 36), (x, y + 3, kw, 28), border_radius=6)
    pygame.draw.rect(s, (62, 66, 88), (x, y, kw, 28), border_radius=6)
    pygame.draw.rect(s, (130, 134, 160), (x, y, kw, 28), 1, border_radius=6)
    text(s, label, x + kw // 2, y + 5, 17, (240, 240, 250), center=True, shadow=False, bold=True)
    aw = text(s, action, x + kw + 8, y + 5, 19, (200, 205, 220))
    return kw + 8 + aw


TIPS = [
    "El Asesino hace +60% de daño si golpea por la espalda. ¡Rodeá a tu presa!",
    "El Mago gasta maná en cada disparo: si se te acaba, retrocedé y dejá que se recargue.",
    "Las esferas del Mago explotan al impactar: apuntá al centro de los grupos.",
    "El Tirador recarga solo al vaciar el carcaj. Mirá las muescas de la barra.",
    "El Druida se regenera y roba vida: es el rey de las peleas largas.",
    "El Guerrero empuja y aturde. Usá el Escudo (Q) cuando te rodeen.",
    "Shift hace un dash que te vuelve invulnerable por un instante.",
    "La barra naranja se llena pegando: con 40 de furia podés usar tu habilidad (Q).",
    "R toma tu mejor poción de vida; F, una poción de efecto.",
    "Los enemigos sueltan pociones, y si tenés poca vida caen el doble.",
    "En la tragaperras, tres símbolos iguales dan una mejora permanente.",
    "Cada 5 oleadas cae el Maldito Jefe. Llegá con pociones.",
    "Los orbes verdes son experiencia: acercate y vuelan solos hacia vos.",
    "Cada nivel da 1 punto. El atributo azul es el propio de tu clase.",
    "La muerte es permanente: guardá pociones para las emergencias.",
    "El toro y el elefante avisan con un \"!\" antes de embestir: esquivá de costado.",
    "De noche la aldea se ilumina con farolas; el bosque, con luciérnagas.",
    "Podés cambiar todas las teclas en Opciones > Controles.",
]


# ---------------------------------------------------------------------  piezas del menu de seleccion de clase
_gframe_cache = {}


def gframe(w, h, state="idle"):
    """Marco gotico (cacheado): fondo oscuro translucido, doble borde, esquinas con escuadras de pixel y un rombo
    arriba al centro. idle = hierro gris · hov = bronce · sel = oro brillante."""
    key = (w, h, state)
    b = _gframe_cache.get(key)
    if b is None:
        edge = {"idle": (92, 86, 98), "hov": (176, 130, 70), "sel": GOLD}[state]
        b = pygame.Surface((w, h), pygame.SRCALPHA)
        b.fill((16, 14, 22, 236) if state != "sel" else (34, 26, 18, 240))
        pygame.draw.rect(b, (6, 4, 8), (0, 0, w, h), 2)
        pygame.draw.rect(b, edge, (2, 2, w - 4, h - 4), 1)
        pygame.draw.rect(b, (*edge[:3], 70), (4, 4, w - 8, h - 8), 1)
        if state == "sel":
            pygame.draw.rect(b, (255, 226, 130, 40), (5, 5, w - 10, 3))
        L = 10
        for (cx, cy, sx, sy) in ((2, 2, 1, 1), (w - 3, 2, -1, 1), (2, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
            for i in range(L):
                b.set_at((cx + sx * i, cy), edge); b.set_at((cx + sx * i, cy + sy), edge)
                b.set_at((cx, cy + sy * i), edge); b.set_at((cx + sx, cy + sy * i), edge)
            pygame.draw.rect(b, edge, (cx + sx * 4 - (1 if sx < 0 else 0), cy + sy * 4 - (1 if sy < 0 else 0), 2, 2))
        m = w // 2
        pygame.draw.polygon(b, edge, [(m, 0), (m + 4, 4), (m, 8), (m - 4, 4)])
        pygame.draw.polygon(b, (6, 4, 8), [(m, 2), (m + 2, 4), (m, 6), (m - 2, 4)])
        _gframe_cache[key] = b
    return b


_fish_icon_cache = []


def _fish_icon():
    """Pececito de pixel (10x6 art px) del medidor de pesca: cuerpo azul, panza clara, ojo y cola en V."""
    if not _fish_icon_cache:
        rows = ("..##......",
                ".#bbb#..#.",
                "#bwbbbb##.",
                "#bllllb##.",
                ".#lll#..#.",
                "..##......")
        pal = {"#": (14, 20, 34), "b": (96, 156, 210), "l": (196, 226, 240), "w": (250, 250, 250)}
        a = pygame.Surface((10, 6), pygame.SRCALPHA)
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch in pal:
                    a.set_at((9 - i, j), pal[ch])                      # mira a la derecha (hacia donde avanza)
        _fish_icon_cache.append(pygame.transform.scale(a, (10 * PX, 6 * PX)))
    return _fish_icon_cache[0]


_aura_cache = {}


def _aura(col):
    """Luz de la clase detras del heroe: anillos concentricos en bandas (pixel, sin degradado suave)."""
    a = _aura_cache.get(col)
    if a is None:
        a = pygame.Surface((220, 220), pygame.SRCALPHA)
        for i in range(7, 0, -1):
            r = 15 * i
            pygame.draw.circle(a, (*col, 10 + (7 - i) * 6), (110, 110), r)
        _aura_cache[col] = a
    return a


_swatch_cache = {}


def _swatch_s(col, sel, hov):
    """Muestra de color CHICA (26x26) para la personalizacion: gema de pixel con marco."""
    key = ("s", col, sel, hov)
    b = _swatch_cache.get(key)
    if b is None:
        b = pygame.Surface((26, 26), pygame.SRCALPHA)
        b.fill((10, 10, 16, 255))
        pygame.draw.rect(b, GOLD if sel else ((150, 140, 120) if hov else (70, 70, 86)), (0, 0, 26, 26), 2 if sel else 1)
        dark = tuple(int(v * 0.6) for v in col)
        light = tuple(min(255, int(v * 1.15) + 30) for v in col)
        pygame.draw.rect(b, dark, (4, 4, 18, 18))
        pygame.draw.rect(b, col, (4, 4, 16, 14))
        pygame.draw.rect(b, light, (6, 6, 6, 2))
        pygame.draw.rect(b, light, (6, 8, 2, 2))
        pygame.draw.rect(b, (8, 6, 10), (4, 4, 18, 18), 1)
        _swatch_cache[key] = b
    return b


def _swatch(col, sel, hov):
    """Muestra de color (44x44) como gema de pixel art: luz arriba a la izquierda, sombra abajo, marco de celda."""
    key = (col, sel, hov)
    b = _swatch_cache.get(key)
    if b is None:
        b = pygame.Surface((44, 44), pygame.SRCALPHA)
        b.fill((10, 10, 16, 255))
        pygame.draw.rect(b, GOLD if sel else ((150, 140, 120) if hov else (70, 70, 86)), (0, 0, 44, 44), 2 if sel else 1)
        dark = tuple(int(v * 0.6) for v in col)
        light = tuple(min(255, int(v * 1.15) + 30) for v in col)
        pygame.draw.rect(b, dark, (6, 6, 32, 32))
        pygame.draw.rect(b, col, (6, 6, 30, 26))
        pygame.draw.rect(b, light, (8, 8, 10, 4))
        pygame.draw.rect(b, light, (8, 12, 4, 4))
        pygame.draw.rect(b, (8, 6, 10), (6, 6, 32, 32), 1)
        if sel:
            pygame.draw.rect(b, (255, 255, 255), (14, 18, 4, 4)); pygame.draw.rect(b, (255, 255, 255), (18, 22, 4, 4))
            pygame.draw.rect(b, (255, 255, 255), (22, 18, 4, 4)); pygame.draw.rect(b, (255, 255, 255), (26, 14, 4, 4))
        _swatch_cache[key] = b
    return b


_gray_cache = {}


def _grayed(sp):
    """Copia en grises oscuros (tarjeta bloqueada). Cacheada por superficie."""
    g = _gray_cache.get(id(sp))
    if g is None:
        g = sp.copy()
        for y in range(g.get_height()):
            for x in range(g.get_width()):
                r, gg, b, a = g.get_at((x, y))
                if a:
                    v = int((r * 0.3 + gg * 0.59 + b * 0.11) * 0.55) + 20
                    g.set_at((x, y), (v, v, v + 6, a))
        _gray_cache[id(sp)] = g
    return g


class Menu:
    """Menu principal: UN solo titulo, subtitulo, botones y panel de controles sin solaparse."""

    def __init__(self):
        self.stage = "main"
        self.cls = "guerrero"
        self.tint = 0                   # color del TRAJE (indice de D.TINTS)
        self.head = 0                   # diseño de cabeza (0..2, ver D.LOOK_HEADS)
        self.suit = 0                   # diseño de traje (0..2, ver D.LOOK_SUITS)
        self.hat_i = 0                  # color del sombrero/accesorio (D.TINTS; 0 = Original)
        self.hair_i = 0                 # color de pelo (D.HAIR_COLS)
        self.part = "traje"             # que parte colorean las muestras: traje | sombrero | pelo
        self.t = 0.0
        self.bg = None
        self.embers = [self.new_ember(True) for _ in range(55)]
        self.hover = {}
        self.tip = random.randrange(len(TIPS))
        self.tip_t = 0.0
        from .rig import Pose
        self.poses = [Pose() for _ in D.CLASS_ORDER]
        import types
        self.bufs = [types.SimpleNamespace() for _ in D.CLASS_ORDER]   # lienzos reutilizables del rig

    @staticmethod
    def new_ember(initial=False):
        return dict(x=random.uniform(0, W), y=random.uniform(0, H) if initial else H + 5, vy=random.uniform(18, 55),
                    ph=random.uniform(0, 6), life=random.uniform(0.4, 1.0), sz=random.choice((2, 2, 3)))

    def update_embers(self, s, dt):
        for e in self.embers:
            e["y"] -= e["vy"] * dt
            e["x"] += math.sin(self.t * 1.5 + e["ph"]) * 14 * dt
            if e["y"] < -6:
                e.update(self.new_ember())
            k = clamp(e["y"] / H, 0, 1) * e["life"]
            col = (int(255 * k), int(150 * k * k + 20), int(30 * k))
            pygame.draw.rect(s, col, (e["x"], e["y"], e["sz"], e["sz"]))

    # =================================================================  SELECCION DE CLASE (rediseño)
    ROLE = {"guerrero": "Tanque · cuerpo a cuerpo", "mago": "Magia de área", "druida": "Cambiaformas",
            "asesino": "Sigilo · críticos", "tirador": "A distancia", "nigromante": "Invocador"}
    # dificultad por clase: melee = Dificil (rojo), druida/mago = Media (amarillo), tirador = Facil (verde)
    DIFF = {"guerrero": ("Difícil", (236, 64, 52)), "asesino": ("Difícil", (236, 64, 52)),
            "druida": ("Media", (240, 200, 50)), "mago": ("Media", (240, 200, 50)),
            "tirador": ("Fácil", (90, 210, 90))}

    @staticmethod
    def diff_tag(s, txt, col, x, y, size=13, right=True):
        """Etiqueta de dificultad: plaquita oscura con filo y letra del color de la dificultad (+ rombo)."""
        tw = font(size, True).size(txt)[0]
        w_, h_ = tw + 24, size + 9
        x_ = x - w_ if right else x
        pygame.draw.rect(s, (6, 4, 8), (x_ - 1, y - 1, w_ + 2, h_ + 2), border_radius=4)
        pygame.draw.rect(s, (24, 18, 22), (x_, y, w_, h_), border_radius=3)
        pygame.draw.rect(s, col, (x_, y, w_, h_), 1, border_radius=3)
        cy_ = y + h_ // 2
        pygame.draw.polygon(s, col, [(x_ + 8, cy_ - 3), (x_ + 11, cy_), (x_ + 8, cy_ + 3), (x_ + 5, cy_)])
        text(s, txt, x_ + 16, y + 4, size, col, bold=True)
        return w_

    CCOL = {"guerrero": (255, 210, 90), "mago": (150, 190, 255), "druida": (130, 230, 120), "asesino": (200, 130, 255),
            "tirador": (255, 200, 140), "nigromante": (120, 230, 140)}

    def class_menu(self, s, inp, game):
        """Pantalla de seleccion de personaje:
        [tarjetas de las 5 clases]
        [heroe animado sobre pedestal] [ficha: rasgo, 6 estadisticas en barras, habilidades con su tecla]
        [color del atuendo (11 muestras, incluido ROSA)]            [Volver] [¡Comenzar!]
        Teclado: flechas = clase, arriba/abajo = color, Enter = comenzar, Esc = volver."""
        dim(s, (6, 6, 12, 215))
        free = game.pending is None
        cx = W // 2
        text(s, "Elegí tu clase", cx, 10, 34, GOLD, center=True, outline=True, bold=True)
        pygame.draw.line(s, (150, 100, 40), (cx - 230, 52), (cx - 12, 52), 2)
        pygame.draw.line(s, (150, 100, 40), (cx + 12, 52), (cx + 230, 52), 2)
        pygame.draw.polygon(s, (255, 160, 40), [(cx, 46), (cx + 6, 52), (cx, 58), (cx - 6, 52)])
        order = D.CLASS_ORDER
        if free:
            i = order.index(self.cls)
            if inp.hit(pygame.K_RIGHT):
                self.cls = order[(i + 1) % len(order)]; sfx("ui")
            if inp.hit(pygame.K_LEFT):
                self.cls = order[(i - 1) % len(order)]; sfx("ui")
            if inp.hit(pygame.K_DOWN):
                self._cycle_color(1); sfx("ui")
            if inp.hit(pygame.K_UP):
                self._cycle_color(-1); sfx("ui")
            if inp.hit(pygame.K_TAB):
                parts_ = ("traje", "sombrero", "pelo")
                self.part = parts_[(parts_.index(self.part) + 1) % 3]; sfx("ui")
        tint = D.TINTS[self.tint][1]
        # --- tarjetas: las 5 jugables + las BLOQUEADAS (Nigromante: "Próximamente", gris, candado, no se elige)
        for i, c in enumerate(order + D.LOCKED_CLASSES):
            x, y, w, h = 24 + i * 153, 66, 145, 70
            locked = c in D.LOCKED_CLASSES
            sel = self.cls == c and not locked
            hov = free and inside(inp.mouse, x, y, w, h)
            lift = -3 if (sel or (hov and not locked)) else 0
            s.blit(gframe(w, h, "sel" if sel else ("hov" if hov and not locked else "idle")), (x, y + lift))
            sp = img("sprites/heroes/%s.png" % c, 50, tint=tint if sel else None)
            if locked:
                sp = _grayed(sp)                                          # dibujo apagado en grises
            s.blit(sp, (x + 25 - sp.get_width() // 2, y + lift + 10))
            role = self.ROLE[c]
            rl = [role] if font(13).size(role)[0] <= w - 50 - 6 else [p_.strip() for p_ in role.split("·")]
            ny = y + lift + (14 if len(rl) == 1 else 9)
            ncol = (120, 120, 130) if locked else (self.CCOL[c] if (sel or hov) else (220, 216, 206))
            text(s, D.CLASSES[c]["n"], x + 50, ny, 16, ncol, bold=True)
            for j_, ln_ in enumerate(rl[:2]):                             # el subtitulo nunca se sale de la tarjeta
                text(s, ln_, x + 50, ny + 22 + j_ * 15, 13, (110, 110, 122) if locked else (160, 162, 178))
            if locked:
                veil = pygame.Surface((w - 8, h - 8), pygame.SRCALPHA)
                veil.fill((10, 10, 16, 110))
                s.blit(veil, (x + 4, y + lift + 4))
                lx, ly = x + 18, y + lift + 30                            # candado sobre la silueta
                pygame.draw.rect(s, (8, 8, 10), (lx - 1, ly + 5, 16, 13), border_radius=2)
                pygame.draw.rect(s, (150, 150, 160), (lx, ly + 6, 14, 11), border_radius=2)
                pygame.draw.arc(s, (150, 150, 160), (lx + 2, ly - 2, 10, 14), 0, math.pi, 2)
                pygame.draw.rect(s, (40, 40, 48), (lx + 6, ly + 9, 2, 4))
                self.diff_tag(s, "Próximamente", (170, 170, 182), x + w - 6, y + lift + h - 11, 12)   # abajo: no tapa el nombre
                if hov:
                    tip_ = "Nigromante: brujo oscuro que invoca muertos (no disponible todavía)"
                    tw_ = font(13).size(tip_)[0] + 16
                    tx_ = min(W - tw_ - 6, max(6, x + w // 2 - tw_ // 2))
                    pygame.draw.rect(s, (14, 12, 20), (tx_, y + h + 18, tw_, 22), border_radius=4)   # debajo del cartelito
                    pygame.draw.rect(s, (90, 90, 100), (tx_, y + h + 18, tw_, 22), 1, border_radius=4)
                    text(s, tip_, tx_ + 8, y + h + 22, 13, (200, 200, 210))
                if free and clicked(inp, x, y, w, h):
                    sfx("blip")                                           # no se puede elegir: solo avisa
                    game.notify("Nigromante: próximamente")
                continue
            dn_, dc_ = self.DIFF[c]                                       # dificultad: plaquita sobre el filo
            self.diff_tag(s, dn_, dc_, x + w - 6, y + lift - 9, 12)
            if free and clicked(inp, x, y, w, h):
                self.cls = c
                sfx("ui")
        c = self.cls
        col = self.CCOL[c]
        # --- vista previa: heroe animado sobre pedestal con aura del color de la clase
        px, py, pw, ph = 30, 148, 300, 280
        s.blit(gframe(pw, ph, "idle"), (px, py))
        s.blit(_aura(col), (px + pw // 2 - 110, py + 30))
        bx, by = px + pw // 2, py + ph - 52
        pygame.draw.ellipse(s, (20, 18, 26), (bx - 76, by - 10, 152, 32))
        pygame.draw.ellipse(s, (60, 52, 46), (bx - 70, by - 12, 140, 26))
        pygame.draw.ellipse(s, (96, 84, 72), (bx - 62, by - 10, 124, 18))
        pygame.draw.ellipse(s, (60, 52, 46), (bx - 62, by - 10, 124, 18), 2)
        from .rig import draw_rig as _draw_rig
        from .gear import hero_rig as _hero_rig, preview_key as _pkey
        i = order.index(c)
        P = self.poses[i]
        ph_ = self.t * 2.2
        P.bdy = 1.0 if math.sin(ph_) > 0.4 else 0.0
        P.wa = (0.0 if c == "tirador" else -90 + 14 + math.sin(ph_ * 0.7) * 6)
        P.wdx, P.wdy = 0, P.bdy
        P.sx = 1.0 + 0.012 * math.sin(ph_)
        P.sy = 1.0 - 0.012 * math.sin(ph_)
        # vista previa EN VIVO: el mismo sprite del juego (cabeza, traje y colores elegidos) ampliado x3 entero
        if c == "tirador":                                                # Zeed, sentado en el pedestal a su lado
            zs = img("sprites/mascotas/zeed.png", 68, True)
            zb = 2 if math.sin(self.t * 3.0) > 0.6 else 0
            s.blit(zs, (bx + 112 - zs.get_width() // 2, by + 10 - zs.get_height() - zb))
        _draw_rig(s, _hero_rig(186, key=_pkey(c, tint, self.look())), bx, by + 4, P, owner=self.bufs[i])
        text(s, D.CLASSES[c]["n"], bx, py + ph - 30, 22, col, center=True, outline=True, bold=True)
        if c == "tirador":
            self.companion_note(s, px + 8, py + 8, pw - 16)
        # --- ficha: rasgo, estadisticas y habilidades
        ix, iy, iw, ih = 342, 148, 588, 280
        s.blit(gframe(iw, ih, "idle"), (ix, iy))
        cs = D.CLASS_STATS[c]
        lines = wrap(cs["trait"], 15, iw - 36)
        for j, ln in enumerate(lines[:2]):
            text(s, ln, ix + 18, iy + 12 + j * 19, 15, (226, 222, 210))
        y = iy + 16 + 19 * len(lines[:2]) + 10                           # la ficha sube si el rasgo ocupa 1 renglon
        stats = self.class_stats(c)
        for k, (lab, val, txt) in enumerate(stats):
            sx = ix + 18 + (k % 2) * 286
            sy = y + (k // 2) * 21
            text(s, lab, sx, sy, 14, (176, 178, 196))
            from . import hudicons as HIc
            HIc.xp_bar(s, sx + 92, sy + 3, 60, val, col=col, hi=tuple(min(255, v + 60) for v in col),
                       bg=(30, 28, 36), segs=10)
            text(s, txt, sx + 92 + 126, sy, 14, (232, 228, 214), bold=True)
        y += 3 * 21 + 6
        pygame.draw.line(s, (70, 64, 70), (ix + 18, y), (ix + iw - 18, y))
        text(s, "Habilidades", ix + 18, y + 6, 15, GOLD, bold=True)
        dn_, dc_ = self.DIFF[c]                                         # dificultad, a la derecha del titulo
        self.diff_tag(s, "Dificultad: " + dn_, dc_, ix + iw - 18, y + 4, 14)
        y += 26
        sks = D.SKILLS.get(c, [])
        # cada habilidad ocupa lo que NECESITA su descripcion (sin cortar con "…" si entra en la ficha)
        need = []
        for act, nm, short, cost, desc in sks:
            kw_ = max(30, font(15, True).size(S.label(act))[0] + 14)
            need.append(22 + 16 * len(wrap(desc, 14, iw - (26 + kw_) - 18)) + 4)
        avail = iy + ih - 8 - y
        rows_h = need if sum(need) <= avail else [max(40, int(avail * n_ / sum(need))) for n_ in need]
        for (act, nm, short, cost, desc), rowh in zip(sks, rows_h):
            key = S.label(act)
            kw = max(30, font(15, True).size(key)[0] + 14)
            pygame.draw.rect(s, (8, 8, 12), (ix + 18, y + 2, kw, 24), border_radius=5)
            pygame.draw.rect(s, (40, 36, 30), (ix + 18, y, kw, 24), border_radius=5)
            pygame.draw.rect(s, col, (ix + 18, y, kw, 24), 1, border_radius=5)
            text(s, key, ix + 18 + kw // 2, y + 5, 15, (255, 240, 210), center=True, bold=True)
            tx = ix + 26 + kw
            nw = text(s, nm, tx, y + 2, 15, col, bold=True)
            if cost:
                text(s, "%d %s" % (cost, D.SKILL_RES[c]), tx + nw + 10, y + 3, 14, (200, 140, 110))
            dl = wrap(desc, 14, iw - (tx - ix) - 18)
            maxl = max(1, (rowh - 26) // 16)
            for j, ln in enumerate(dl[:maxl]):
                text(s, ln + ("…" if j == maxl - 1 and len(dl) > maxl else ""), tx, y + 22 + j * 16, 14, (196, 198, 212))
            y += rowh
        # --- PERSONALIZACION: diseño de traje y de cabeza (3 por clase) + color de traje / sombrero / pelo
        cx0, cy0, cw, chh = 30, 436, 580, 98
        s.blit(gframe(cw, chh, "idle"), (cx0, cy0))
        heads, suits = D.LOOK_HEADS[c], D.LOOK_SUITS[c]
        d_ = self._selector(s, inp, free, cx0 + 14, cy0 + 9, 270, "Traje", suits[self.suit][0])
        if d_:
            self.suit = (self.suit + d_) % len(suits); sfx("ui")
        d_ = self._selector(s, inp, free, cx0 + 296, cy0 + 9, 270, "Cabeza", heads[self.head][0])
        if d_:
            self.head = (self.head + d_) % len(heads); sfx("ui")
        # pestañas: que parte se pinta con las muestras
        tx_ = cx0 + 14
        for pt, lab in (("traje", "Traje"), ("sombrero", "Sombrero"), ("pelo", "Pelo")):
            tw_ = 70
            sel = self.part == pt
            hov = free and inside(inp.mouse, tx_, cy0 + 42, tw_, 26)
            pygame.draw.rect(s, (8, 6, 10), (tx_ - 1, cy0 + 41, tw_ + 2, 28), border_radius=5)
            pygame.draw.rect(s, (52, 40, 22) if sel else (26, 24, 32), (tx_, cy0 + 42, tw_, 26), border_radius=4)
            pygame.draw.rect(s, GOLD if sel else ((150, 130, 90) if hov else (70, 68, 82)), (tx_, cy0 + 42, tw_, 26), 1, border_radius=4)
            text(s, lab, tx_ + tw_ // 2, cy0 + 47, 14, (255, 236, 180) if sel else (200, 200, 214), center=True, bold=sel)
            if free and clicked(inp, tx_, cy0 + 42, tw_, 26):
                self.part = pt; sfx("ui")
            tx_ += tw_ + 4
        pal, cur = self._palette()
        sx0 = cx0 + 238
        for i_, (nm, tcol) in enumerate(pal):
            x, y = sx0 + i_ * 30, cy0 + 42
            sel = cur == i_
            hov = free and inside(inp.mouse, x, y, 26, 26)
            s.blit(_swatch_s(tcol, sel, hov), (x, y - (2 if sel else 0)))
            if hov:
                tw_ = font(14).size(nm)[0] + 14
                pygame.draw.rect(s, (14, 12, 20), (x + 13 - tw_ // 2, y - 24, tw_, 20), border_radius=4)
                text(s, nm, x + 13, y - 22, 14, (240, 236, 222), center=True)
            if free and clicked(inp, x, y, 26, 26):
                self._set_color(i_); sfx("ui")
        # resumen de lo elegido (con espacio despues de cada ":")
        summ = "Traje: %s   ·   Sombrero: %s   ·   Pelo: %s" % (D.TINTS[self.tint][0], D.TINTS[self.hat_i][0],
                                                               D.HAIR_COLS[self.hair_i][0])
        text(s, summ, cx0 + 14, cy0 + 76, 13, (170, 172, 188))
        # --- botones
        if self.menu_btn(s, inp, game, 626, 452, 140, 54, "Volver", "v", False) or (free and inp.hit(pygame.K_ESCAPE)):
            self.stage = "main"
        if (self.menu_btn(s, inp, game, 776, 452, 154, 54, "¡Comenzar!", "go", True) or (free and inp.hit(pygame.K_RETURN))) \
                and self.cls not in D.LOCKED_CLASSES:                      # una clase bloqueada nunca arranca partida
            cls_, tint_, look_ = self.cls, D.TINTS[self.tint][1], self.look()
            game.transition(lambda: (game.new_game(cls_, tint_, look_), setattr(self, "stage", "main")))

    def companion_note(self, s, x, y, w):
        """AVISO EXPLICITO al elegir el Tirador: tiene un compañero, ZEED, que va con el a TODAS partes."""
        h = 44
        s.blit(gframe(w, h, "sel"), (x, y))
        ic = img("sprites/mascotas/zeed.png", 30)
        s.blit(ic, (x + 10, y + h // 2 - ic.get_height() // 2))
        tx = x + 10 + ic.get_width() + 8                                    # el texto arranca DESPUES del dibujo
        text(s, "COMPAÑERO: ZEED", tx, y + 6, 15, GOLD, bold=True)
        text(s, "Va con vos a todas partes y ataca.", tx, y + 24, 13, (232, 226, 214))

    # ---- personalizacion (pantalla de creacion)
    def look(self):
        """Lo elegido, en el formato de G.looks (se guarda en partida.json)."""
        return dict(head=self.head, suit=self.suit, hair=list(D.HAIR_COLS[self.hair_i][1]),
                    hat=list(D.TINTS[self.hat_i][1]) if self.hat_i else None)

    def _palette(self):
        if self.part == "pelo":
            return D.HAIR_COLS, self.hair_i
        return D.TINTS, (self.hat_i if self.part == "sombrero" else self.tint)

    def _set_color(self, i):
        if self.part == "pelo":
            self.hair_i = i
        elif self.part == "sombrero":
            self.hat_i = i
        else:
            self.tint = i

    def _cycle_color(self, d):
        pal, cur = self._palette()
        self._set_color((cur + d) % len(pal))

    def _selector(self, s, inp, free, x, y, w, label, value):
        """'Etiqueta:  <  valor  >' con flechas de pixel. Devuelve -1 / +1 si se toco una flecha."""
        lw = font(14).size(label + ":")[0]
        text(s, label + ":", x, y + 6, 14, (176, 178, 196))
        ax0, ax1 = x + lw + 8, x + w - 26
        res_ = 0
        for ax, dirn in ((ax0, -1), (ax1, 1)):
            hov = free and inside(inp.mouse, ax, y, 26, 26)
            pygame.draw.rect(s, (8, 6, 10), (ax - 1, y - 1, 28, 28), border_radius=5)
            pygame.draw.rect(s, (40, 34, 28) if hov else (26, 24, 32), (ax, y, 26, 26), border_radius=4)
            pygame.draw.rect(s, GOLD if hov else (110, 96, 72), (ax, y, 26, 26), 1, border_radius=4)
            cx_, cy_ = ax + 13, y + 13
            pts = [(cx_ + 4, cy_ - 6), (cx_ - 4, cy_), (cx_ + 4, cy_ + 6)] if dirn < 0 else [(cx_ - 4, cy_ - 6), (cx_ + 4, cy_), (cx_ - 4, cy_ + 6)]
            pygame.draw.polygon(s, (255, 226, 150) if hov else (200, 186, 150), pts)
            if free and clicked(inp, ax, y, 26, 26):
                res_ = dirn
        text(s, value, (ax0 + 26 + ax1) // 2, y + 5, 15, GOLD, center=True, bold=True)
        return res_

    def class_stats(self, c):
        """6 estadisticas comparables entre clases: (etiqueta, 0..1 para la barra, texto)."""
        cd, cs = D.CLASSES[c], D.CLASS_STATS[c]
        allc = [D.CLASSES[k] for k in D.CLASS_ORDER]
        alls = [D.CLASS_STATS[k] for k in D.CLASS_ORDER]
        mx = lambda f: max(f(v) for v in allc)
        dps = lambda d: d["dmg"] / d["cd"]
        res = "Maná" if c == "mago" else "Aguante"
        return [
            ("Vida", cd["hp"] / mx(lambda d: d["hp"]), "%d" % cd["hp"]),
            ("Daño/s", dps(cd) / mx(dps), "%.0f" % dps(cd)),
            ("Velocidad", cd["spd"] / mx(lambda d: d["spd"]), "%d" % cd["spd"]),
            ("Armadura", (1.05 - cd["arm"]) / max(1.05 - d["arm"] for d in allc), "%d%%" % round((1 - cd["arm"]) * 100)),
            ("Crítico", cs["crit"] / max(v["crit"] for v in alls), "%d%%" % round(cs["crit"] * 100)),
            (res, cs["mana"] / max(v["mana"] for v in alls), "%d" % cs["mana"]),
        ]

    def menu_btn(self, s, inp, game, x, y, w, h, label, key, primary):
        """Boton de la seleccion de clase (estilo unificado); el principal es de bronce."""
        if game.pending is not None:
            inp = type("I", (), {"mouse": (-99, -99), "clicks": []})()
        return ui_button(s, inp, x, y, w, h, label, True, False, 22, None, primary)[0]

    def fancy_btn(self, s, inp, game, x, y, w, h, label, key):
        """Boton del menu principal (estilo unificado, grande); con hover aparece una flecha dorada a la izquierda."""
        free = game.pending is None
        if not free:
            inp_ = type("I", (), {"mouse": (-99, -99), "clicks": []})()
        else:
            inp_ = inp
        ok, hov = ui_button(s, inp_, x, y, w, h, label, True, False, 26)
        if hov:
            m = y + h // 2
            for i in range(5):                                     # flecha de pixeles
                pygame.draw.rect(s, GOLD, (x - 20 + i * 2, m - 5 + i, 2, 10 - 2 * i))
        return ok

    def title(self, s):
        cx = W // 2
        pulse = 0.5 + 0.5 * math.sin(self.t * 2.0)
        for d in (6, 4, 2):                                                   # extrusion oscura detras
            text(s, "EL MALDITO JUEGO", cx, 62 + d, 76, (110, 26, 20), center=True, shadow=False, bold=True)
        text(s, "EL MALDITO JUEGO", cx, 62, 76, (255, int(150 + 30 * pulse), 40), center=True, outline=True, bold=True)
        pygame.draw.line(s, (150, 100, 40), (cx - 250, 150), (cx - 14, 150), 2)
        pygame.draw.line(s, (150, 100, 40), (cx + 14, 150), (cx + 250, 150), 2)
        pygame.draw.polygon(s, (255, 160, 40), [(cx, 143), (cx + 7, 150), (cx, 157), (cx - 7, 150)])
        text(s, "RPG de acción en mundo abierto", cx, 166, 22, (220, 200, 170), center=True)

    def heroes(self, s):
        """Los 5 heroes a COLOR, animados con su rig: respiran, balancean el arma y miran al jefe."""
        from .rig import rig, draw_rig
        for i, c in enumerate(D.CLASS_ORDER):
            x, y = 70 + i * 66, H - 34
            P = self.poses[i]
            ph = self.t * 2.2 + i * 1.3
            P.bdy = 1.0 if math.sin(ph) > 0.4 else 0.0
            P.wa = (0.0 if c == "tirador" else -90 + 14 + math.sin(ph * 0.7) * 6)
            P.wdx, P.wdy = 0, P.bdy
            sh = pygame.Surface((44, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(sh, (0, 0, 0, 120), (0, 0, 44, 12))
            s.blit(sh, (x - 22, y - 6))
            draw_rig(s, rig("sprites/heroes/%s.png" % c, 86), x, y, P, owner=self.bufs[i])

    def tip_panel(self, s, inp, game):
        """'Consejo del Dia': rota cada 8 s con fundido; clic para el siguiente."""
        self.tip_t += game.dt_real
        if self.tip_t > 8.0:
            self.tip_t, self.tip = 0.0, (self.tip + 1) % len(TIPS)
        x, y, w, h = 390, H - 100, 540, 80
        panel(s, x, y, w, h, 210)
        pygame.draw.rect(s, (255, 160, 40), (x + 8, y + 12, 4, h - 24), border_radius=2)
        ptext(s, "Consejo del Día:", x + 22, y + 12, GOLD, mixed=True)
        a = min(1.0, self.tip_t / 0.35, (8.0 - self.tip_t) / 0.35)
        a = round(max(0.0, a) * 8) / 8.0                                   # pocos tonos: la letra queda cacheada
        col = tuple(int(v * a) for v in (232, 228, 214))
        for i, ln in enumerate(pwrap(TIPS[self.tip], w - 22 - 26)[:2]):    # margen real a ambos lados
            ptext(s, ln, x + 22, y + 38 + i * 22, col, mixed=True)
        if game.pending is None and clicked(inp, x, y, w, h):
            self.tip_t, self.tip = 0.0, (self.tip + 1) % len(TIPS)

    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        if self.bg is None:
            self.bg = _build_menu_bg()
        s.blit(self.bg, (0, 0))
        self.update_embers(s, dt)
        if self.stage == "main":
            self.title(s)
            y = 196                                                    # 3-4 botones de 46 px con paso 54: terminan antes del panel de controles
            if G.has_save():
                if self.fancy_btn(s, inp, game, W // 2 - 150, y, 300, 46, "Continuar", "c"):
                    game.transition(game.continue_game)
                y += 54
            if self.fancy_btn(s, inp, game, W // 2 - 150, y, 300, 46, "Nueva partida", "n"):
                # #9: si ya hay una partida guardada, se pide confirmacion ANTES de pisarla (muerte permanente)
                self.stage = "confirm_new" if G.has_save() else "class"
                self.save_info = self.read_save_info() if G.has_save() else None
            y += 54
            if self.fancy_btn(s, inp, game, W // 2 - 150, y, 300, 46, "Opciones", "o"):
                from .options import Options
                self.stage = "options"
                self.options = Options()
            y += 54
            if self.fancy_btn(s, inp, game, W // 2 - 150, y, 300, 46, "Salir", "s"):
                game.transition(game.quit)
            self.heroes(s)
            self.tip_panel(s, inp, game)
            text(s, "v" + VERSION, W - 14, 8, 14, (130, 134, 150), right=True)
        elif self.stage == "options":
            if self.options.update_draw(s, inp, game) == "close":
                self.stage = "main"
        elif self.stage == "confirm_new":
            self.title(s)
            self.heroes(s)
            self.confirm_new(s, inp, game)
        else:
            self.class_menu(s, inp, game)

    @staticmethod
    def read_save_info():
        """Resumen de la partida guardada (sin cargarla): nombre, clase, nivel, dia y oro."""
        import json
        try:
            with open(G.path(), encoding="utf-8") as f:
                d = json.load(f)
            nm = str(d.get("name") or "Aventurero")
            cls = D.CLASSES.get(d.get("cls"), {}).get("n", d.get("cls", "?"))
            return "%s · %s nivel %s · día %s · %s de oro" % (nm[:1].upper() + nm[1:], cls, d.get("level", 1),
                                                               d.get("day", 1), d.get("gold", 0))
        except (OSError, ValueError, AttributeError):
            return None

    def confirm_new(self, s, inp, game):
        """Ventana de confirmacion antes de empezar una partida nueva encima de una guardada."""
        dim(s, (4, 4, 10, 200))
        bw, bh = 560, 220
        bx, by = W // 2 - bw // 2, H // 2 - bh // 2 + 10
        s.blit(gframe(bw, bh, "idle"), (bx, by))
        ptext(s, "¿Empezar una partida nueva?", W // 2, by + 22, GOLD, scale=3, center=True, mixed=True)
        ptext(s, "Ya tenés una partida guardada:", W // 2, by + 70, (210, 206, 196), center=True, mixed=True)
        info = getattr(self, "save_info", None)
        if info:
            ptext(s, info, W // 2, by + 96, (255, 236, 180), center=True, mixed=True)
        ptext(s, "Si seguís, se borra para siempre.", W // 2, by + 124, (255, 120, 100), center=True, mixed=True)
        free = game.pending is None
        inp_ = inp if free else type("I", (), {"mouse": (-99, -99), "clicks": []})()
        if ui_button(s, inp_, bx + 30, by + bh - 66, 230, 46, "Cancelar", True, False, 20)[0] or (free and inp.hit(pygame.K_ESCAPE)):
            self.stage = "main"
        elif ui_button(s, inp_, bx + bw - 260, by + bh - 66, 230, 46, "Sí, empezar de nuevo", True, False, 20, None, True)[0]:
            self.stage = "class"


# =====================================================================  PANTALLA DE MUERTE
DEATH_TAUNTS = (
    "El Maldito ni se enteró de que existías.",
    "Los gnomos ya rifan tus botas en la feria. Salieron baratas.",
    "Moriste como viviste: sin pena ni gloria.",
    "Los orcos van a usar tu capa de trapo de piso.",
    "Tu tumba no tiene nombre. A nadie le importó escribirlo.",
    "El Maldito Juego siempre gana.",
    "Felicitaciones: hoy comen bien los cuervos.",
    "Ni el viejo pescador vio venir algo tan patético.",
    "Zeed ya se comió tu cena. Y no te extraña.",
    "Te dieron un arma y elegiste morir con ella en la mano.",
)
# CONSEJO SEGUN LA BUILD (G.build_profile): reemplaza a la burla al azar cuando hay mejoras para analizar.
# Cada rubro cuenta ELECCIONES reales (cartas, tragaperras, puntos viejos); nunca se inventa una build que no fue.
BUILD_ADVICE = {
    "cristal": (                                      # casi todo daño / critico y nada (o casi) de vida y defensa
        "La fuerza sin control no sirve de nada.",
        "A veces tener más cerebro que fuerza puede ser mejor: probá subirte la vida la próxima.",
        "Pegás duro, pero durás un suspiro: metele algo de vida.",
        "Cañón de cristal: un golpe y a juntar los pedazos. Vida, regeneración o coraza, elegí una.",
    ),
    "fragil": (                                       # descuido el aguante sin ser full daño
        "Nada de vida, nada de coraza: cualquier golpe te dobla. Subí aguante antes de pelear.",
        "Sin regeneración no hay segunda vuelta: curate entre fase y fase o llevá pociones a mano.",
        "Tu cuerpo no aguanta lo que tu ego promete. Vida máxima o coraza, la próxima.",
    ),
    "lento": (                                        # sin movilidad contra un jefe / pelea exigente
        "Te quedaste quieto frente a un jefe. Moverse también es atacar: esquivá con el dash.",
        "Demasiado lento para leer el golpe: un poco de Celeridad y esos ataques no te tocan.",
        "Los jefes avisan antes de pegar. Mirá la marca, salí de la zona y recién ahí contraatacá.",
    ),
    "tanque": (                                       # casi todo aguante y casi nada de daño
        "Aguantás como una roca, pero pegás como una almohada: metele daño para cerrar la pelea.",
        "Sobrevivir no alcanza si el enemigo dura más que vos. Subí daño o velocidad de ataque.",
    ),
    "recurso": (                                      # se lo gasto casi todo en mana / aguante
        "Maná para tirar al techo y nada más: mezclá con vida o daño, que el recurso solo no mata.",
        "Mucho aguante en la barra azul, poco en la roja. Repartí mejor las cartas.",
    ),
    "pareja": (                                       # build equilibrada: el problema fue la pelea, no los numeros
        "Tu build estaba pareja: esta vez fue la lectura del enemigo, no los números.",
        "Repartiste bien las mejoras. Ahora toca aprender los patrones: mirá antes de pegar.",
        "Nada que reprocharle a tu build. Al Maldito Juego se le gana con paciencia.",
    ),
    "verde": (                                        # casi sin mejoras elegidas
        "Moriste casi sin mejoras: subí de nivel y elegí cartas antes de buscar pelea.",
        "Sin cartas no hay milagros. Juntá experiencia y armate antes de seguir.",
    ),
}
BOSS_KINDS = ("jefe", "kraken", "ink", "tentaculo", "gigante")


def build_advice(prof, kind, rnd=None):
    """(rubro, consejo, resumen) para la pantalla de muerte segun lo que REALMENTE subio el jugador.
    Prioridad: verde (casi nada) > cristal (>= 75 % daño y aguante <= 10 %) > tanque > recurso > fragil (aguante
    < 20 %) > lento (jefe y 0 movilidad) > pareja."""
    rnd = rnd or random
    off, sur, mov, res = prof["ofensa"], prof["aguante"], prof["movilidad"], prof["recurso"]
    tot = off + sur + mov + res
    if tot < 2:
        cat = "verde"
    else:
        so, ss, sr = off / tot, sur / tot, res / tot
        if so >= 0.75 and ss <= 0.10:
            cat = "cristal"
        elif ss >= 0.75 and so <= 0.15:
            cat = "tanque"
        elif sr >= 0.5:
            cat = "recurso"
        elif ss < 0.20:
            cat = "fragil"
        elif kind in BOSS_KINDS and mov == 0:
            cat = "lento"
        else:
            cat = "pareja"
    parts = []
    for name, n in (("daño", off), ("vida/defensa", sur), ("celeridad", mov), ("maná", res)):
        parts.append("%s %s" % (("%g" % n), name))
    summary = "Tus mejoras: " + "  ·  ".join(parts)
    return cat, rnd.choice(BUILD_ADVICE[cat]), summary


KILLERS = {
    "orco": "un orco con olor a pantano", "arquero": "la flecha de un arquero orco", "brujo": "la maldición de un brujo",
    "toro": "los cuernos de un orco toro", "elefante": "la pisada de un orco elefante", "jefe": "EL MALDITO",
    "kraken": "Tentass",
}

# Letra gotica de pixel (estilo textura) SOLO para el titulo: trazos de 2 pixeles, remates en rombo y espolones.
# Cada letra es una grilla de arte; '#' = trazo. Se pinta con degradado de sangre, luz a la izquierda y contorno negro.
BLACKLETTER = {
    "H": ("#........", "##....#..", ".##..##..", ".##..##..", ".##..##..", ".######..", ".##..##..", ".##..##..",
          ".##..##..", ".##..##..", ".##..###.", ".#....##."),
    "A": ("....#....", "...###...", "..##.##..", "..##.##..", ".##..##..", ".##..##..", ".######..", ".##..##..",
          ".##..##..", ".##..##..", ".##..###.", "#.....##."),
    "S": ("...####..", "..##..##.", ".##......", ".##......", "..###....", "...###...", "....###..", ".....##..",
          "......##.", "#.....##.", ".##..##..", "..####..."),
    "M": ("#..........", "##.#...#...", ".####.###..", ".##.###.##.", ".##..#..##.", ".##.....##.", ".##.....##.",
          ".##.....##.", ".##.....##.", ".##.....##.", ".##.....###", "#.......##."),
    "U": ("#.....#..", "##...##..", ".##..##..", ".##..##..", ".##..##..", ".##..##..", ".##..##..", ".##..##..",
          ".##..##..", ".##..##..", "..##.###.", "...###.#."),
    "E": ("...#####.", "..##...#.", ".##......", ".##......", ".##..#...", ".#####...", ".##..#...", ".##......",
          ".##......", ".##......", "..##...#.", "...#####."),
    "R": ("#####....", ".##.##...", ".##..##..", ".##..##..", ".##.##...", ".####....", ".##.##...", ".##..##..",
          ".##..##..", ".##..##..", ".##..###.", "#.....##."),
    "T": ("########.", "#..##..#.", "...##....", "...##....", "...##....", "...##....", "...##....", "...##....",
          "...##....", "...##....", "...###...", "..#.##..."),
    "O": ("...###...", "..##.##..", ".##...##.", ".##...##.", ".##...##.", ".##...##.", ".##...##.", ".##...##.",
          ".##...##.", ".##...##.", "..##.##..", "...###..."),
    " ": (".....",),
}
_bl_cache = {}


def blackletter(word, scale):
    """Palabra en letra gotica de pixel, ampliada x scale (entero). Devuelve (superficie, pies, sombra) donde pies =
    columnas (en pixeles de pantalla) de los remates inferiores, de donde chorrea la sangre del titulo, y sombra = la
    misma palabra en negro."""
    key = (word, scale)
    r = _bl_cache.get(key)
    if r is None:
        gl = [BLACKLETTER.get(c, BLACKLETTER[" "]) for c in word]
        aw = sum(len(g[0]) + 1 for g in gl) + 2
        a = pygame.Surface((aw, 14), pygame.SRCALPHA)
        sh = pygame.Surface((aw, 14), pygame.SRCALPHA)
        feet = []
        x = 1
        for g in gl:
            for y, row in enumerate(g):
                for i, ch in enumerate(row):
                    if ch != "#":
                        continue
                    k = y / 11.0
                    c = (int(214 - 124 * k), int(38 - 32 * k), int(34 - 28 * k))
                    if i == 0 or row[i - 1] != "#":                    # luz fria del lado izquierdo del trazo
                        c = (min(255, c[0] + 38), c[1] + 26, c[2] + 18)
                    a.set_at((x + i, 1 + y), c)
                    sh.set_at((x + i, 1 + y), (0, 0, 0))
                    if y == len(g) - 1:
                        feet.append(x + i)
            x += len(g[0]) + 1
        outline_art(a, (8, 0, 0))
        outline_art(sh, (0, 0, 0))
        r = _bl_cache[key] = (pygame.transform.scale(a, (aw * scale, 14 * scale)), [f * scale + scale // 2 for f in feet],
                              pygame.transform.scale(sh, (aw * scale, 14 * scale)))
    return r


def _crack(rnd, x, y, ang, steps, spread=0.55):
    """Grieta irregular (lista de puntos) que avanza desde (x, y) en angulo ang, con ramas cortas."""
    pts, branches = [(x, y)], []
    for i in range(steps):
        ang += rnd.uniform(-spread, spread)
        d = rnd.uniform(10, 20)
        x, y = x + math.cos(ang) * d, y + math.sin(ang) * d
        pts.append((int(x) // 2 * 2, int(y) // 2 * 2))
        if i > 2 and rnd.random() < 0.18:
            b = _crack(rnd, x, y, ang + rnd.choice((-1, 1)) * rnd.uniform(0.6, 1.1), rnd.randint(3, 6), 0.4)[0]
            branches.append((i, b))
    return pts, branches


class BetaEndScreen:
    """FIN DE LA BETA PUBLICA (tras Tentass y la llegada a la nueva isla). Cuadro in-game con el tono del juego:
    una escena de pixel art NATIVO de 480x270 ampliada x PX (cielo de madrugada en bandas, estrellas que titilan,
    luna arriba a la izquierda = de donde viene la luz, la isla nueva en el horizonte con palmeras, el barco a la
    deriva meciendose 1 pixel de arte, olas en pasos de pixel) y los textos en la letra de pixel / gotica del juego.
    0.0 s  la escena aparece en 4 pasos
    1.0 s  "FIN DE LA BETA PÚBLICA" + "El Maldito Juego"
    2.2 s  "Próximamente nuevas aventuras llegarán en la nueva isla."
    3.0 s  resumen del heroe y "Gracias por jugar"
    3.8 s  E, Esc o Enter: CIERRE DEFINITIVO -> menu principal. Es lo ultimo de esta version: al aparecer marca la partida
           como cerrada (G.flags["beta_closed"]; State.save la BORRA en vez de guardarla) y al confirmar corta todos
           los guiones y vuelve al menu sin "Continuar". No hay forma de seguir la historia desde aca."""
    AW, AH = W // PX, H // PX
    SEA_Y = 176                                                  # horizonte (en pixeles de arte)
    SHOW_BTN = 3.8

    def __init__(self, game=None):
        self.t = 0.0
        self._bg = None
        self._chime = False
        self._done = False
        G.flags["beta_closed"] = True                            # la partida termina aca (ver State.save)
        G.delete_save()                                          # ...y la guardada tambien: nada que continuar
        cls = D.CLASSES[G.cls]["n"] if G.cls in D.CLASSES else "Aventurero"
        self.summary = "%s  ·  %s nivel %d  ·  Día %d" % (G.name or "Forastero", cls, G.level, getattr(G, "day", 1))
        rnd = random.Random(5)
        self.stars = [(rnd.randrange(4, self.AW - 4), rnd.randrange(4, self.SEA_Y - 40), rnd.random()) for _ in range(70)]

    # ---------------------------------------------------------------- arte
    def _bg_art(self):
        """Fondo estatico (cacheado) en la grilla de arte: cielo en BANDAS de color (sin degradado), luna, isla."""
        if self._bg is not None:
            return self._bg
        AW, AH, SY = self.AW, self.AH, self.SEA_Y
        a = pygame.Surface((AW, AH))
        bands = ((22, 18, 40), (30, 24, 54), (44, 32, 70), (70, 44, 84), (112, 60, 88), (168, 92, 84), (214, 140, 92))
        bh = SY // len(bands) + 1
        for i, c in enumerate(bands):                            # madrugada: de noche arriba a amanecer en el horizonte
            a.fill(c, (0, i * bh, AW, bh))
            if i:                                                # borde dentado entre bandas (dither de 2 filas)
                for x in range(0, AW, 2):
                    a.set_at((x + (i % 2), i * bh), bands[i - 1])
        a.fill((30, 44, 78), (0, SY, AW, AH - SY))               # mar
        for i, c in enumerate(((44, 62, 102), (36, 52, 90))):
            a.fill(c, (0, SY + 3 + i * 26, AW, 26))
        mx, my = 70, 46                                          # luna (la fuente de luz: arriba a la izquierda)
        moon = pygame.Surface((24, 24), pygame.SRCALPHA)
        for y in range(24):
            for x in range(24):
                d = math.hypot(x - 11.5, y - 11.5)
                if d <= 10:
                    v = -(x - 11.5 + y - 11.5)
                    moon.set_at((x, y), (252, 240, 206) if v > 4 else (232, 214, 170) if v > -6 else (196, 174, 132))
        for cx_, cy_ in ((8, 9), (14, 14), (12, 6)):             # crateres
            moon.set_at((cx_, cy_), (196, 174, 132)); moon.set_at((cx_ + 1, cy_), (176, 154, 116))
        outline_art(moon, (18, 16, 21))
        a.blit(moon, (mx - 12, my - 12))
        isle = pygame.Surface((180, 60), pygame.SRCALPHA)       # la NUEVA ISLA en el horizonte (silueta con volumen)
        for x in range(180):
            hgt = int(14 + 22 * math.sin(x / 179.0 * math.pi) ** 1.4 + 5 * math.sin(x * 0.13) + 3 * math.sin(x * 0.41))
            for y in range(60 - hgt, 60):
                col = (40, 34, 60) if x < 90 - (60 - y) else (28, 24, 44)          # ladera iluminada / en sombra
                if y == 60 - hgt:
                    col = (70, 56, 84)                                             # canto de luz arriba
                isle.set_at((x, y), col)
        for px_, ph in ((22, 20), (48, 30), (120, 34), (150, 22)):              # palmeras recortadas
            base = 60 - int(14 + 22 * math.sin(px_ / 179.0 * math.pi) ** 1.4 + 5 * math.sin(px_ * 0.13) + 3 * math.sin(px_ * 0.41))
            for k in range(ph // 2):
                isle.set_at((px_ + k // 6, base - k), (28, 24, 44))
            tx, ty = px_ + ph // 12, base - ph // 2
            for dx, dy in ((-5, 1), (-4, 0), (-3, -1), (-2, -1), (-1, 0), (1, 0), (2, -1), (3, -1), (4, 0), (5, 1),
                           (-3, 1), (3, 1), (0, -1), (-4, 2), (4, 2)):
                isle.set_at((tx + dx, ty + dy), (28, 24, 44))
        outline_art(isle, (18, 16, 21))
        a.blit(isle, (AW - 230, SY - 58))
        self._bg = a
        return a

    def _scene(self, t):
        a = self._bg_art().copy()
        SY = self.SEA_Y
        for x, y, ph in self.stars:                              # estrellas: 2 cuadros de titileo
            on = int(t * 2 + ph * 7) % 5 != 0
            if a.get_at((x, y))[:3] in ((22, 18, 40), (30, 24, 54), (44, 32, 70)):
                a.set_at((x, y), (236, 232, 255) if on else (120, 116, 160))
        sh = int(t * 6)                                          # olas en pasos de pixel de arte
        for row in range(5):
            y = SY + 6 + row * 18
            for x in range(-16, self.AW + 16, 16):
                xx = x + (sh + row * 5) % 16 * (1 if row % 2 else -1)
                for i in range(6):
                    if 0 <= xx + i < self.AW:
                        a.set_at((xx + i, y), (96, 130, 176) if i < 4 else (64, 92, 140))
        for x in range(0, 140, 2):                               # reflejo de la luna en bandas cortadas
            if (x // 2 + int(t * 3)) % 3:
                for y in range(SY + 2, self.AH - 4, 9):
                    w_ = 6 - (y - SY) // 20
                    if w_ > 0 and (y // 9 + x // 2) % 4 == 0:
                        a.fill((150, 156, 190), (40 + x // 2 - w_ // 2 + 30, y, w_, 1))
        bob = 1 if int(t * 1.6) % 2 else 0                       # el barco a la deriva: se mece 1 pixel de arte
        a.blit(self._boat_art(), (150, SY - 14 + bob))
        return px_up(a)

    def _boat_art(self):
        if getattr(self, "_boat", None) is None:
            b = pygame.Surface((46, 30), pygame.SRCALPHA)
            for x in range(4, 42):                               # casco
                d = 0 if 8 <= x <= 38 else 1
                for y in range(22 + d, 28 - d):
                    b.set_at((x, y), (140, 92, 52) if y < 24 else (104, 66, 38) if y < 26 else (76, 48, 30))
            for y in range(4, 22):                               # mastil
                b.set_at((22, y), (90, 60, 36))
            for y in range(6, 20):                               # vela rota (luz a la izquierda)
                for x in range(23, 23 + (y - 4) // 2 + 2):
                    if not (y in (11, 12) and x > 26):           # desgarro
                        b.set_at((x, y), (236, 226, 200) if x < 26 else (196, 186, 162))
            outline_art(b, (18, 16, 21))
            self._boat = b
        return self._boat

    # ---------------------------------------------------------------- frame
    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        t = self.t
        k = int(clamp(t / 0.8, 0, 1) * 4) / 4.0                  # la escena aparece en 4 pasos
        sc = self._scene(t)
        if k < 1:
            sc.set_alpha(int(255 * k))
        s.blit(sc, (0, 0))
        tk = int(clamp((t - 1.0) / 0.5, 0, 1) * 4) / 4.0
        if tk > 0:
            if not self._chime:
                self._chime = True
                sfx("win")
            gs = gothic_surf("Fin de la beta pública", 4, (255, 226, 160), (196, 70, 40), (18, 16, 21))
            ns = pfont_surf("EL MALDITO JUEGO", (236, 222, 200), PX * 2, (18, 16, 21), True, False, True)
            for sf_ in (gs, ns):
                sf_.set_alpha(int(255 * tk))
            s.blit(ns, (W // 2 - ns.get_width() // 2, 40))
            s.blit(gs, (W // 2 - gs.get_width() // 2, 40 + ns.get_height() + 14))
            ly = 40 + ns.get_height() + 14 + gs.get_height() + 10
            ln = int(tk * 180) // PX * PX                         # filete dorado con rombos
            s.fill((18, 16, 21), (W // 2 - ln - PX, ly - PX, 2 * ln + 2 * PX, 3 * PX))
            s.fill(GOLD, (W // 2 - ln, ly, 2 * ln, PX))
            for sf_ in (gs, ns):
                sf_.set_alpha(255)
        pk = int(clamp((t - 2.2) / 0.6, 0, 1) * 4) / 4.0
        if pk > 0:
            for i, ln_ in enumerate(("Próximamente nuevas aventuras", "llegarán en la nueva isla.")):
                ps = gothic_surf(ln_, 2, (236, 232, 255), (140, 150, 210), (18, 16, 21))
                ps.set_alpha(int(255 * pk))
                s.blit(ps, (W // 2 - ps.get_width() // 2, 196 + i * (ps.get_height() + 6)))
                ps.set_alpha(255)
        sk = int(clamp((t - 3.0) / 0.5, 0, 1) * 4) / 4.0
        if sk > 0:
            for txt_, col, yy in ((self.summary, (214, 206, 190), H - 112), ("Gracias por jugar.", GOLD, H - 88)):
                ss = pfont_surf(txt_, col, PX, (18, 16, 21), True, True)
                ss.set_alpha(int(255 * sk))
                s.blit(ss, (W // 2 - ss.get_width() // 2, yy))
                ss.set_alpha(255)
        if t > self.SHOW_BTN and game.pending is None and not self._done:
            if int(t * 2) % 2 == 0:
                hint = pfont_surf("E / Esc / Enter: volver al menú principal", (255, 240, 200), PX, (18, 16, 21), True, True)
                s.blit(hint, (W // 2 - hint.get_width() // 2, H - 52))
            inp.clicks.clear()                                   # el clic NO cierra: solo E, Esc o Enter
            if inp.hit(pygame.K_e, pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self._done = True
                game.scripts = []                                # ningun guion sigue (no hay desembarco ni nada)
                game.transition(self._to_menu(game))             # fundido a negro -> menu principal
        return None

    @staticmethod
    def _to_menu(game):
        def go():
            G.delete_save()                                      # por las dudas: la partida de la beta queda cerrada
            game.delete_and_menu()                               # menu principal, estado limpio, sin "Continuar"
            game.ui = None
        return go


class DeathScreen:
    """MUERTE con la identidad de El Maldito Juego (oscura, cinica, pixel art):
    0.0 s  golpe seco: la pantalla se TIÑE de rojo negro y se RASGA (grietas que avanzan desde los bordes, con brillo
           de sangre por dentro); cae CENIZA gris y algunas brasas; la sangre CHORREA desde el borde de arriba.
    1.3 s  "HAS MUERTO" en letra gotica de PIXEL cae de golpe (se achica de x8 a x6), sacude la pantalla, y desde
           los remates de las letras empiezan a gotear hilos de sangre.
    2.2 s  ornamento con calavera, epitafio con el nombre del heroe, QUIEN lo mato y una frase cruel.
    3.2 s  "Aceptar la derrota" (o Enter): borra la partida (muerte permanente) y vuelve al menu."""
    SHOW_BTN = 3.2
    TITLE = "HAS MUERTO"

    def __init__(self, game=None):
        self.t = 0.0
        rnd = random.Random()
        self.taunt = rnd.choice(DEATH_TAUNTS)
        p = game.world.player if game is not None and getattr(game, "world", None) is not None else None
        kind = getattr(p, "killer", None)
        if kind is None and game is not None and getattr(game, "zone_name", "") == "mar":
            kind = "kraken"
        # CONSEJO segun la build real (ver build_advice); con un heroe de nivel 1 sin nada elegido queda la burla
        self.build_cat, advice, self.build_sum = build_advice(G.build_profile(), kind, rnd)
        if self.build_cat == "verde" and G.level <= 1:
            advice = self.taunt
        self.advice_lines = self._wrap_advice("«%s»" % advice)
        who = KILLERS.get(kind, "algo que nunca viste venir")
        name = G.name or "un forastero sin nombre"
        cls = D.CLASSES[G.cls]["n"] if G.cls in D.CLASSES else "aventurero"
        self.epitaph = "Aquí yace %s, %s de nivel %d." % (name, cls.lower(), G.level)
        self.killer = "Lo despedazó %s." % who if kind != "kraken" else "Tentass lo arrastró al fondo del mar."
        if kind == "jefe":
            self.killer = "EL MALDITO lo aplastó como a un insecto."
        self.ash = [[rnd.uniform(0, W), rnd.uniform(-H, H), rnd.uniform(16, 42), rnd.uniform(-14, 4), rnd.uniform(0, TAU),
                     rnd.choice((2, 2, 2, 4)), rnd.choice(((92, 88, 90), (120, 114, 112), (70, 64, 66), (150, 60, 40)))]
                    for _ in range(110)]
        self.cracks = []                                         # la pantalla se RASGA desde los bordes hacia el centro
        for i in range(7):
            side = i % 4
            if side == 0:
                x, y, a = rnd.uniform(80, W - 80), -4, math.pi / 2
            elif side == 1:
                x, y, a = rnd.uniform(80, W - 80), H + 4, -math.pi / 2
            elif side == 2:
                x, y, a = -4, rnd.uniform(60, H - 60), 0.0
            else:
                x, y, a = W + 4, rnd.uniform(60, H - 60), math.pi
            self.cracks.append(_crack(rnd, x, y, a + rnd.uniform(-0.4, 0.4), rnd.randint(9, 15)))
        self.drips = [[rnd.uniform(20, W - 20) // 2 * 2, 0.0, rnd.uniform(6, 18), rnd.uniform(24, 96), rnd.choice((4, 4, 6, 8))]
                      for _ in range(11)]
        tw, feet, _ = blackletter(self.TITLE, 6)
        self.title_drips = [[f, 0.0, rnd.uniform(5, 12), rnd.uniform(14, 40)] for f in rnd.sample(feet, min(4, len(feet)))]
        self.thud = False
        self.slam = False
        self._veil = None

    ADVICE_W = W - 80                                            # ancho maximo de una linea del consejo

    @staticmethod
    def _wrap_advice(txt):
        """Parte el consejo en lineas que ENTRAN con la letra gotica x2 (nunca se re-escala: escala entera siempre)."""
        lines, cur = [], ""
        for word in txt.split():
            probe = (cur + " " + word).strip()
            if cur and gothic_surf(probe, 2).get_width() > DeathScreen.ADVICE_W:
                lines.append(cur)
                cur = word
            else:
                cur = probe
        if cur:
            lines.append(cur)
        return lines[:2]                                         # todas las frases entran en 2 lineas

    # ---------------------------------------------------------------- capas
    def _veil_surf(self):
        if self._veil is None:                                   # viñeta en anillos (pixel, sin degradado suave)
            v = pygame.Surface((W, H), pygame.SRCALPHA)
            v.fill((12, 0, 2, 255))
            for i in range(16):                                  # de 250 en el borde a 196 en el centro
                rw, rh = int(W * (1.3 - i * 0.07)), int(H * (1.3 - i * 0.07))
                if rw <= 0 or rh <= 0:
                    break
                pygame.draw.ellipse(v, (22 + i, 1, 3, 250 - (i + 1) * 3), (W // 2 - rw // 2, H // 2 - rh // 2, rw, rh))
            self._veil = v
        return self._veil

    def _draw_cracks(self, s, k):
        for pts, branches in self.cracks:
            n = max(0, min(len(pts), int(len(pts) * k) + 1))
            if n < 2:
                continue
            seg = pts[:n]
            pygame.draw.lines(s, (96, 8, 8), False, [(x + 2, y + 2) for x, y in seg], 7)       # carne viva del corte
            pygame.draw.lines(s, (170, 26, 20), False, [(x + 1, y + 1) for x, y in seg], 4)    # brillo de sangre
            pygame.draw.lines(s, (4, 0, 0), False, seg, 4)                                     # el corte negro
            for i, b in branches:
                if i < n - 1:
                    m = max(2, min(len(b), int(len(b) * k)))
                    pygame.draw.lines(s, (110, 12, 10), False, [(x + 1, y + 1) for x, y in b[:m]], 2)
                    pygame.draw.lines(s, (6, 0, 0), False, b[:m], 1)

    def _draw_drips(self, s, dt):
        for d in self.drips:
            x, ln, sp, mx, wd = d
            d[1] = ln = min(mx, ln + sp * dt)
            if ln < 2:
                continue
            pygame.draw.rect(s, (92, 0, 6), (x, 0, wd, int(ln)))
            pygame.draw.rect(s, (150, 14, 18), (x, 0, 2, int(ln)))
            pygame.draw.rect(s, (92, 0, 6), (x - 1, int(ln) - 2, wd + 2, 4 + wd // 2))            # gota gorda al final
            pygame.draw.rect(s, (190, 40, 40), (x, int(ln) - 1, 2, 2))

    def _draw_ash(self, s, dt, k):
        for a in self.ash:
            a[1] += a[2] * dt
            a[0] += (a[3] + math.sin(a[4]) * 10) * dt
            a[4] += dt * 1.7
            if a[1] > H + 8:
                a[0], a[1] = random.uniform(0, W), random.uniform(-40, -8)
            col = a[6]
            if col[0] > 140 and int(a[4] * 4) % 3 == 0:            # las brasas titilan
                col = (230, 110, 50)
            c = tuple(int(v * k) for v in col)
            pygame.draw.rect(s, c, (int(a[0]) // 2 * 2, int(a[1]) // 2 * 2, a[5], a[5] // 2 if a[5] > 2 else 2))

    def _ornament(self, s, cx, y, k):
        w = int(190 * k)
        if w < 6:
            return
        col = (120, 22, 18)
        pygame.draw.rect(s, (10, 0, 0), (cx - w, y - 2, w * 2, 5))
        pygame.draw.rect(s, col, (cx - w, y - 1, w * 2, 2))
        for sx in (-1, 1):                                       # rombos en las puntas
            px_ = cx + sx * w
            pygame.draw.polygon(s, col, [(px_, y - 5), (px_ + 5, y), (px_, y + 5), (px_ - 5, y)])
        sk = _skull_icon()
        pygame.draw.rect(s, (10, 0, 0), (cx - sk.get_width() // 2 - 6, y - sk.get_height() // 2 - 4, sk.get_width() + 12, sk.get_height() + 8))
        s.blit(sk, (cx - sk.get_width() // 2, y - sk.get_height() // 2))

    # ---------------------------------------------------------------- frame
    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        t = self.t
        if not self.thud:                                        # golpe seco al morir
            self.thud = True
            sfx("kill_big")
            game.shake(10, 0.5)
        # 1) se apaga y se tiñe de rojo negro
        veil = self._veil_surf()
        veil.set_alpha(int(240 * clamp(t / 1.4, 0, 1)))
        s.blit(veil, (0, 0))
        # 2) la pantalla se rasga, chorrea sangre del borde y cae ceniza
        self._draw_cracks(s, clamp(t / 1.1, 0, 1) ** 0.6)
        if t > 0.3:
            self._draw_drips(s, dt)
        self._draw_ash(s, dt, clamp(t / 1.0, 0, 1))
        # 3) franja negra donde se apoya el titulo
        cy = H // 2 - 70
        bk = clamp((t - 0.8) / 0.6, 0, 1)
        if bk > 0:
            bh = int(150 * bk)
            band = pygame.Surface((W, max(2, bh)), pygame.SRCALPHA)
            band.fill((0, 0, 0, 200))
            for i in range(5):                                   # bordes deshilachados en bandas de pixel
                band.fill((0, 0, 0, 200 - (i + 1) * 34), (0, i * 2, W, 2))
                band.fill((0, 0, 0, 200 - (i + 1) * 34), (0, max(0, bh - (i + 1) * 2), W, 2))
            s.blit(band, (0, cy - bh // 2))
        # 4) HAS MUERTO: cae de golpe en letra gotica de pixel (x8 -> x7 -> x6) y gotea sangre
        tt = t - 1.3
        if tt > 0:
            sc = 8 if tt < 0.05 else 7 if tt < 0.1 else 6
            if sc == 6 and not self.slam:
                self.slam = True
                sfx("crit")
                game.shake(14, 0.35)
            tw, feet, sh = blackletter(self.TITLE, sc)
            alpha = int(255 * clamp(tt / 0.1, 0, 1))
            tx, ty = W // 2 - tw.get_width() // 2, cy - tw.get_height() // 2
            sh.set_alpha(int(alpha * 0.8))
            s.blit(sh, (tx + 6, ty + 6))
            tw.set_alpha(alpha)
            s.blit(tw, (tx, ty))
            tw.set_alpha(255)
            if sc == 6:
                for d in self.title_drips:                      # hilos de sangre desde los remates de las letras
                    d[1] = min(d[3], d[1] + d[2] * dt)
                    if d[1] >= 2:
                        x0, y0 = tx + d[0] - 2, ty + tw.get_height() - 8
                        pygame.draw.rect(s, (110, 4, 8), (x0, y0, 4, int(d[1])))
                        pygame.draw.rect(s, (110, 4, 8), (x0 - 1, y0 + int(d[1]) - 1, 6, 5))
                        pygame.draw.rect(s, (200, 50, 46), (x0, y0 + int(d[1]), 2, 2))
            sub = clamp((tt - 0.4) / 0.6, 0, 1)
            if sub > 0:
                sf = pfont_surf("EL MALDITO JUEGO TE RECLAMA", (176, 140, 128), PX, (10, 2, 4))
                sf.set_alpha(int(255 * sub))
                s.blit(sf, (W // 2 - sf.get_width() // 2, ty - 30))
                sf.set_alpha(255)
        # 5) ornamento, epitafio, quien lo mato y la frase cruel
        ek = clamp((t - 2.2) / 0.8, 0, 1)
        if ek > 0:
            y0 = cy + 92
            self._ornament(s, W // 2, y0, ek)
            # letra GOTICA de pixel (epica, oscura): epitafio en hueso, el asesino en sangre, la frase en brasa
            # el CONSEJO segun la build va en brasa, partido en lineas que entran (escala entera, sin re-escalar);
            # debajo, la linea de oleada/nivel y el resumen REAL de mejoras elegidas. Todo termina antes del boton.
            rows = [(self.epitaph, (240, 228, 210), (150, 120, 104), y0 + 10),
                    (self.killer, (255, 120, 100), (130, 16, 14), y0 + 38)]
            ya = y0 + 66
            for ln_ in self.advice_lines:                            # paso de 26 px (la letra mide ~20 de alto)
                rows.append((ln_, (255, 214, 150), (176, 70, 32), ya))
                ya += 26
            for txt_, top_, bot_, yy in rows:
                gs = gothic_surf(txt_, 2, top_, bot_)
                gs.set_alpha(int(255 * ek))
                s.blit(gs, (W // 2 - gs.get_width() // 2, yy))
                gs.set_alpha(255)
            ys = ya + 4
            for txt_, col_ in (("Oleada %d  ·  Nivel %d  ·  %d de oro  ·  Muerte permanente" % (G.wave, G.level, G.gold),
                                (156, 140, 134)), (self.build_sum, (214, 176, 120))):
                st = pfont_surf(txt_, col_, PX, (10, 2, 4), True, True)
                st.set_alpha(int(255 * ek))
                s.blit(st, (W // 2 - st.get_width() // 2, ys))
                st.set_alpha(255)
                ys += 20
        # 6) recien ahora se puede aceptar la derrota
        if t > self.SHOW_BTN and game.pending is None:
            if btn(s, inp, W // 2 - 140, H - 64, 280, 50, "Aceptar la derrota", size=22) or (t > self.SHOW_BTN + 0.3 and inp.hit(pygame.K_RETURN)):
                game.transition(game.delete_and_menu)


# =====================================================================  TELE: NOTICIERO GNOMO A PANTALLA COMPLETA
class NewsTV:
    """El Noticiero Gnomo a PANTALLA COMPLETA, como si te sentaras frente al televisor de tubo:
    marco de TV de madera con perillas, estatica al prender, estudio con el conductor gnomo detras del escritorio,
    logo, cartel "EN VIVO" que titila, el titular escribiendose letra por letra en el zocalo, cinta de ultimo momento
    que corre abajo, lineas de barrido y parpadeo de tubo. [E] / Esc / clic = apagar."""
    SX, SY, SW, SH = 150, 54, 660, 380          # pantalla dentro del marco (lienzo virtual)
    EVERY = 6.0                                  # segundos que queda cada titular COMPLETO (ciclo total ~7,5 s)
    ZAP = 0.3                                    # corte de estatica entre noticia y noticia

    def __init__(self, headline, fake=False, ticker=(), next_fn=None):
        self.next_fn = next_fn
        self.t = 0.0
        self.off = 0.0
        self.zap = 0.0
        self._set(headline, fake, ticker)

    def _set(self, headline, fake, ticker):
        self.head = headline
        self.fake = fake
        self.ticker = "   ·   ".join(ticker) if ticker else headline
        self.shown = 0.0
        self.hold = 0.0                          # tiempo con el titular ya escrito completo
        rnd = random.Random(len(headline))
        self.noise = [(rnd.randrange(0, self.SW, 4), rnd.randrange(0, self.SH, 4), rnd.choice((40, 90, 160, 220))) for _ in range(900)]

    def _bezel(self, s):
        x, y, w, h = self.SX, self.SY, self.SW, self.SH
        s.fill((10, 8, 10))
        pygame.draw.rect(s, (40, 24, 14), (x - 54, y - 38, w + 168, h + 80))         # mueble de madera
        pygame.draw.rect(s, (96, 62, 36), (x - 50, y - 34, w + 160, h + 72))
        for yy in range(y - 30, y + h + 36, 8):                                       # vetas
            pygame.draw.line(s, (84, 54, 30), (x - 48, yy), (x + w + 108, yy))
        pygame.draw.rect(s, (30, 30, 34), (x - 14, y - 14, w + 28, h + 28))          # marco del tubo
        pygame.draw.rect(s, (70, 70, 78), (x - 10, y - 10, w + 20, h + 20))
        kx = x + w + 40                                                               # perillas y parlante
        for i, yy in enumerate((y + 30, y + 110)):
            pygame.draw.circle(s, (20, 20, 24), (kx + 18, yy), 22)
            pygame.draw.circle(s, (150, 150, 160), (kx + 18, yy), 18)
            ang = self.t * (0.3 if i else -0.2) + i
            pygame.draw.line(s, (40, 40, 46), (kx + 18, yy), (kx + 18 + math.cos(ang) * 14, yy + math.sin(ang) * 14), 4)
        for yy in range(y + 170, y + h - 10, 10):
            pygame.draw.rect(s, (60, 38, 22), (kx + 2, yy, 34, 4))
        pygame.draw.circle(s, (255, 60, 50) if int(self.t * 2) % 2 else (120, 30, 26), (kx + 18, y + h - 2), 5)   # luz de encendido

    def _studio(self, s):
        from .world import gnome_sprite                                               # (import tardio: world importa ui)
        x, y, w, h = self.SX, self.SY, self.SW, self.SH
        pygame.draw.rect(s, (34, 52, 96), (x, y, w, h))                               # fondo del estudio
        for i in range(10, w - 70, 40):                                               # skyline de la aldea (casitas)
            hh = 40 + (i * 37) % 50
            pygame.draw.ellipse(s, (46, 70, 120), (x + i - 10, y + h - 150 - hh // 2, 70, hh))
        pygame.draw.rect(s, (24, 36, 70), (x, y + h - 150, w, 150))
        for i in range(6):                                                            # focos del estudio
            pygame.draw.circle(s, (255, 240, 180), (x + 60 + i * 110, y + 18), 5)
        gn = gnome_sprite(3, 0)
        big = pygame.transform.scale(gn, (gn.get_width() * 3, gn.get_height() * 3))   # el conductor, grande
        bx_, by_ = x + 290 - big.get_width() // 2, y + h - 128 - big.get_height() + 30
        s.blit(big, (bx_, by_))
        if self.shown < len(self.head) and int(self.t * 8) % 2:                       # habla (mueve la boca)
            pygame.draw.rect(s, (60, 20, 20), (bx_ + big.get_width() // 2 - 6, by_ + big.get_height() * 0.52, 12, 6))
        pygame.draw.rect(s, (16, 10, 8), (x + 120, y + h - 132, 340, 70))            # escritorio
        pygame.draw.rect(s, (120, 80, 44), (x + 124, y + h - 128, 332, 62))
        pygame.draw.rect(s, (150, 104, 62), (x + 124, y + h - 128, 332, 6))
        ptext(s, "NOTICIERO GNOMO", x + 180, y + h - 106, (255, 230, 150))
        pygame.draw.circle(s, (70, 150, 220), (x + 34, y + 38), 16)                   # logo: mundo
        pygame.draw.circle(s, (100, 190, 110), (x + 29, y + 34), 7)
        ptext(s, "NOTICIERO", x + 60, y + 24, (255, 255, 255))
        ptext(s, "GNOMO", x + 60, y + 42, (255, 214, 90))
        if int(self.t * 2) % 2 == 0:                                                  # EN VIVO
            pygame.draw.rect(s, (200, 30, 30), (x + w - 112, y + 18, 96, 26))
            ptext(s, "EN VIVO", x + w - 102, y + 25, (255, 255, 255))
        # zocalo con el titular
        zy = y + h - 60
        pygame.draw.rect(s, (200, 30, 30) if not self.fake else (190, 120, 20), (x, zy - 26, 190, 26))
        ptext(s, "ÚLTIMO MOMENTO" if not self.fake else "EXCLUSIVO", x + 10, zy - 19, (255, 255, 255))
        pygame.draw.rect(s, (240, 236, 226), (x, zy, w, 40))
        body = self.head[:int(self.shown)]
        lines = _pwrap(body, w - 24)[:2]
        for i, ln in enumerate(lines):
            ptext(s, ln, x + 12, zy + 6 + i * 18, (30, 24, 36), outline=None)
        tk = "   " + self.ticker.upper() + "   ·"                                # cinta que corre (recortada a la pantalla)
        sf = pfont_surf(tk, (255, 214, 90), PX, None)
        if getattr(self, "_tick", None) is None or self._tick.get_width() != w:
            self._tick = pygame.Surface((w, 20))
        tick = self._tick
        tick.fill((20, 20, 30))
        self.off = (self.off + 70 * (1 / 60.0)) % max(1, sf.get_width())
        x0 = -int(self.off)
        while x0 < w:
            tick.blit(sf, (x0, -1))
            x0 += sf.get_width()
        s.blit(tick, (x, zy + 40))

    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        self._bezel(s)
        x, y, w, h = self.SX, self.SY, self.SW, self.SH
        if self.t < 0.55:                                                            # estatica al prender
            pygame.draw.rect(s, (20, 20, 24), (x, y, w, h))
            for nx, ny, c in self.noise:
                if random.random() < 0.5:
                    pygame.draw.rect(s, (c, c, c), (x + nx, y + ny, 4, 4))
            if self.t < 0.08:
                pygame.draw.rect(s, (255, 255, 255), (x, y + h // 2 - 2, w, 4))
        else:
            self.shown = min(len(self.head), self.shown + 38 * dt)
            if self.shown >= len(self.head) and self.next_fn is not None:
                self.hold += dt
                if self.hold >= self.EVERY:                                           # pasa sola a la siguiente noticia
                    self._set(*self.next_fn())
                    self.zap = self.ZAP
                    sfx("ui")
            self._studio(s)
            for yy in range(y, y + h, 4):                                             # lineas de barrido del tubo
                pygame.draw.line(s, (0, 0, 0), (x, yy), (x + w, yy))
            if int(self.t * 9) % 7 == 0:                                              # parpadeo
                pygame.draw.rect(s, (255, 255, 255), (x, y + int(self.t * 160) % h, w, 2))
            if self.zap > 0:                                                          # corte de canal (estatica)
                self.zap -= dt
                for nx, ny, c in self.noise:
                    if random.random() < 0.6:
                        pygame.draw.rect(s, (c, c, c), (x + nx, y + ny, 4, 4))
            if self.next_fn is not None and self.shown >= len(self.head):             # barrita: cuanto falta
                k_ = min(1.0, self.hold / self.EVERY)
                pygame.draw.rect(s, (60, 20, 20), (x, y + h - 3, w, 3))
                pygame.draw.rect(s, (255, 214, 90), (x, y + h - 3, int(w * k_), 3))
        hint = "[%s] o [Esc] para apagar la tele" % S.label("interact")
        ptext(s, hint, W // 2, H - 22, (200, 190, 170), center=True)
        if self.t > 0.4 and (inp.hit(pygame.K_ESCAPE) or inp.a_hit("interact") or inp.clicks):
            if self.shown < len(self.head) and self.t > 0.55:
                self.shown = len(self.head)                                           # primero termina de escribir
                inp.clicks.clear()
                return None
            sfx("ui")
            return "close"
        return None


def _pwrap(txt, width):
    """Corta el texto en renglones que entren en 'width' con la letra de pixel."""
    out, cur = [], ""
    for wd in txt.split(" "):
        t = (cur + " " + wd).strip()
        if ptext_w(t) <= width or not cur:
            cur = t
        else:
            out.append(cur)
            cur = wd
    if cur:
        out.append(cur)
    return out


# =====================================================================  PESCA: lanzar la caña + minijuego de tension
class FishingGame:
    """Minijuego de pesca (hace falta una caña en la mochila; el heroe la toma en la mano y guarda el arma):
    1) LANZAR: el heroe tira la caña; la boya vuela en arco y cae al agua con salpicadura.
    2) ESPERAR: la boya flota. Si apretas antes de tiempo, espantas al pez.
    3) ¡PICÓ!: la boya se hunde con un "!" -> apreta [E]/[Espacio]/clic a tiempo para CLAVAR.
    4) RECOGER: MANTENE apretado para recoger (sube el progreso) pero la TENSION sube; solta para aflojar.
       El pez da tirones. Si la tension llega al tope se corta la tanza; si el progreso cae a cero, se escapa.
    Las cañas mejores dan mas tiempo para clavar y aguantan mas tension.
    epic=True (3a picada de OJO DE REPUESTO, ver pescador.py): al picar se congela un instante y el Viejo Pescador
    dice "ese parece ser grande. . . "; despues la pelea es FRENETICA: tirones mas seguidos y fuertes pero siempre
    AVISADOS ("¡TIRÓN!" en rojo 0.45 s antes), sacudon de pantalla, gotas de agua y sonido de carrete forzado."""
    EPIC_INTRO = 2.6                        # segundos de la frase del viejo (todo congelado)
    EPIC_TELL = 0.45                        # aviso antes de cada tiron en modo epico

    def __init__(self, rod, epic=False):
        self.rod = rod
        self.epic = epic
        self.bit = False                    # llego a picar (cuenta como "picada" de la mision)
        self.tell = 0.0                     # aviso de tiron en curso (modo epico)
        self.drops = []                     # gotas de agua del modo epico (pantalla)
        self.reel_sfx = 0.0
        k = {"zr1": 0, "zr2": 1, "zr3": 2}.get(rod, 0)
        self.window = 0.9 + 0.15 * k            # tiempo para clavar
        self.tough = 1.0 - 0.15 * k             # cuanto sube la tension al recoger
        self.phase = "cast"
        self.t = 0.0
        self.wait = random.uniform(1.4, 3.6) - 0.4 * k
        self.progress = 30.0
        self.tension = 10.0
        self.surge = 0.0
        self.surge_t = random.uniform(0.6, 1.3)
        self.caught = False
        self.fail_msg = ""
        self.done_t = 0.0
        self.target = None
        self.splash = []

    def _pos(self, game):
        """Puntera REAL de la caña que el heroe tiene en la mano (entities.Player.draw -> rod_tip) y la boya, que cae
        en el agua de verdad: mas alla del punto de agua que se detecto delante del heroe."""
        w = game.world
        p = w.player
        ox, oy = w.cam
        fx = 1 if p.face[0] >= 0 else -1
        tip = getattr(p, "rod_tip", None) or (p.x - ox + fx * 40, p.y - oy - 70)
        hand = tip
        if self.target is None:
            spot = w.fish_spot(p.x, p.y) if hasattr(w, "fish_spot") else None
            if spot is not None:
                nx, ny = norm(spot[0] - p.x, spot[1] - p.y)
                d0 = dist(p.x, p.y, spot[0], spot[1])
                self.target = spot
                for extra in (70, 50, 30, 10):                            # lo mas lejos posible, pero SIEMPRE en agua
                    tx, ty = p.x + nx * (d0 + extra), p.y + ny * (d0 + extra)
                    if w.water_at(tx, ty):
                        self.target = (tx, ty)
                        break
            else:
                self.target = (p.x + fx * 110, p.y + 80)
        bx, by = self.target[0] - ox, self.target[1] - oy
        return hand, tip, (bx, by), fx

    @staticmethod
    def _panel_rect(pw, ph):
        """Panel del minijuego SIEMPRE arriba de la banda de la barra inferior (no la pisa)."""
        band_top = H - (Hud.SLOT + 34)
        return W // 2 - pw // 2, band_top - ph - 8

    def _key_cap(self, s, x, y, label, on):
        """Tecla de pixel ([E], [Clic]...) con borde y sombra de 2 px."""
        w_ = ptext_w(label) + 14
        edge = (255, 214, 96) if on else (150, 144, 164)
        pygame.draw.rect(s, (6, 4, 8), (x, y, w_, 22))                 # contorno
        pygame.draw.rect(s, edge, (x + 2, y + 2, w_ - 4, 18))           # borde de la tecla
        pygame.draw.rect(s, (52, 40, 30) if on else (40, 36, 50), (x + 4, y + 4, w_ - 8, 12))   # cara
        pygame.draw.rect(s, shade(edge, -70), (x + 2, y + 16, w_ - 4, 4))   # canto inferior (relieve)
        ptext(s, label, x + 7, y + 3, (255, 240, 190) if on else (236, 232, 244))
        return w_

    def _hint_panel(self, s, title, col, key=None, tail="", blink=False):
        """Aviso del minijuego en marco de pixel (mismo marco que la oleada): titulo + tecla + accion."""
        tw = ptext_w(title)
        kw = (ptext_w(key) + 12 + 8) if key else 0
        aw = ptext_w(tail) if tail else 0
        pw = max(200, tw + kw + aw + 40) // 2 * 2
        x, y = self._panel_rect(pw, 40)
        s.blit(gframe(pw, 40, "sel" if blink else "idle"), (x, y))
        cx = x + (pw - (tw + kw + aw + (8 if tail else 0))) // 2
        if not blink or int(self.t * 6) % 2 == 0:
            ptext(s, title, cx, y + 12, col)
        cx += tw + 8
        if key:
            cx += self._key_cap(s, cx, y + 9, key, blink) + 8
        if tail:
            ptext(s, tail, cx, y + 12, (230, 226, 236))

    def _reel(self, inp):
        return inp.a_down("attack") or inp.a_down("interact") or bool(pygame.mouse.get_pressed()[0])

    def _hit(self, inp):
        return inp.a_hit("attack") or inp.a_hit("interact") or bool(inp.clicks)

    def update_draw(self, s, inp, game):
        dt = game.dt_real
        self.t += dt
        hand, tip, bob, fx = self._pos(game)
        ph = self.phase
        # ---- la CAÑA la dibuja el heroe en su mano (pixel art, sin el arma); aca va la tanza y la boya
        if ph == "cast":
            k = min(1.0, self.t / 0.7)
            bx = tip[0] + (bob[0] - tip[0]) * k
            by = tip[1] + (bob[1] - tip[1]) * k - math.sin(k * math.pi) * 90
            if k >= 1:
                self.phase, self.t = "wait", 0.0
                sfx("swing")
                for i in range(3):
                    self.splash.append([bob[0], bob[1], i * 0.08])
        else:
            bx, by = bob
            if ph == "wait":
                by += 2 if int(self.t * 2) % 2 else 0
            elif ph == "bite":
                by += 6 + (2 if int(self.t * 20) % 2 else 0)          # se HUNDE
            elif ph == "epic":
                by += 10 + (4 if int(self.t * 30) % 2 else 0)            # el monstruo la arrastra al fondo
                bx += math.sin(self.t * 23) * 4
            elif ph == "fight":
                amp = 10 * (1 + self.surge) * (1.8 if self.epic else 1.0)
                bx += math.sin(self.t * (13 if self.epic else 7)) * amp
                by += 4 + math.sin(self.t * 11) * 3 * (2 if self.epic else 1)
        col = (240, 240, 240) if ph not in ("fight", "epic") else (255, max(40, int(240 - self.tension * 1.6)), max(40, int(240 - self.tension * 2)))
        # tanza de PIXEL: puntos de 2x2 en la grilla del juego (tensa = recta; floja = curva que cuelga)
        n_ = max(8, int(dist(tip[0], tip[1], bx, by) / 4))
        for u in range(n_ + 1):
            k_ = u / float(n_)
            lx = tip[0] + (bx - tip[0]) * k_
            ly = tip[1] + (by - tip[1]) * k_ + (0 if ph in ("fight", "epic") else math.sin(k_ * math.pi) * 14)
            pygame.draw.rect(s, col, (int(lx) // 2 * 2, int(ly) // 2 * 2, 2, 2))
        from .icons import bobber_sprite
        bs = bobber_sprite(1 if ph == "bite" else 0)
        s.blit(bs, (int(bx) // 2 * 2 - bs.get_width() // 2, int(by) // 2 * 2 - 12))
        for sp in self.splash:                                            # ondas de pixel en el agua
            sp[2] += dt
            if sp[2] > 0:
                r = int(sp[2] * 40) // 2 * 2
                if r < 40:
                    cx_, cy_ = int(sp[0]) // 2 * 2, int(sp[1]) // 2 * 2
                    for a_ in range(0, 360, 30):
                        ex_ = cx_ + int(math.cos(math.radians(a_)) * r) // 2 * 2
                        ey_ = cy_ + int(math.sin(math.radians(a_)) * r * 0.35) // 2 * 2
                        pygame.draw.rect(s, (220, 240, 255), (ex_, ey_, 2, 2))
        self.splash = [sp for sp in self.splash if sp[2] < 1.0]
        # ---- logica por fase
        if ph == "wait":
            if int(self.t * 3) % 3 == 0 and random.random() < 0.05:
                self.splash.append([bx, by + 4, 0.0])
            if self._hit(inp) and self.t > 0.25:
                return self._fail("Lo espantaste: esperá a que pique.")
            if self.t >= self.wait:
                self.bit = True
                for i in range(2):
                    self.splash.append([bx, by + 4, i * 0.1])
                if self.epic:                                             # 3a picada: "ese parece ser grande. . . "
                    self.phase, self.t = "epic", 0.0
                    sfx("splash")
                    sfx("boss")
                    game.shake(8, 0.5)
                    self._spray(bx, by, 26)
                else:
                    self.phase, self.t = "bite", 0.0
                    sfx("coin")
        elif ph == "epic":
            game.shake(3 + 3 * min(1.0, self.t), 0.1)
            if random.random() < dt * 14:
                self._spray(bx, by, 4)
            self._epic_say(s, game)
            if self.t >= self.EPIC_INTRO:
                self.phase, self.t = "bite", 0.0
                self.window = max(self.window, 1.2)                       # justo: hay tiempo para clavar
                self.progress, self.tension = 22.0, 18.0
                self.surge_t = 1.0
                sfx("coin")
        elif ph == "bite":
            ex_, ey_ = int(bx) // 2 * 2, int(by) // 2 * 2 - 40                # "!" de pixel sobre la boya
            if int(self.t * 10) % 2 == 0:
                pygame.draw.rect(s, (20, 12, 16), (ex_ - 4, ey_ - 2, 8, 18))
                pygame.draw.rect(s, (255, 226, 90), (ex_ - 2, ey_, 4, 8))
                pygame.draw.rect(s, (255, 226, 90), (ex_ - 2, ey_ + 10, 4, 4))
            self._hint_panel(s, "¡¡PICÓ ALGO ENORME!!" if self.epic else "¡PICÓ!", (255, 90, 70) if self.epic else (255, 226, 90),
                             S.label("interact"), "CLAVAR", blink=True)
            if self._hit(inp):
                self.phase, self.t = "fight", 0.0
                sfx("hit")
                game.shake(9 if self.epic else 3, 0.25 if self.epic else 0.12)
                if self.epic:
                    sfx("quake")
                    self._spray(bx, by, 20)
            elif self.t > self.window:
                return self._fail("Se escapó... (hay que clavar apenas pica)")
        elif ph == "fight":
            reel = self._reel(inp)
            self.surge_t -= dt
            if self.epic and self.tell <= 0 and 0 < self.surge_t <= self.EPIC_TELL:
                self.tell = self.surge_t                                  # AVISO: el tiron llega en 0.45 s
                sfx("ui")
            if self.surge_t <= 0:                                         # tiron del pez
                self.surge = 1.45 if self.epic else 1.0
                self.surge_t = random.uniform(1.2, 2.0) if self.epic else random.uniform(0.7, 1.5)
                self.tell = 0.0
                sfx("swing")
                if self.epic:
                    sfx("splash")
                    game.shake(7, 0.22)
                    self._spray(bx, by, 14)
            self.tell = max(0.0, self.tell - dt)
            self.surge = max(0.0, self.surge - dt * (2.0 if self.epic else 1.6))
            if self.epic:                                                 # FRENETICO: mas lento de traer, mas tension
                if reel:
                    self.progress += 22 * dt
                    self.tension += (38 + 90 * self.surge) * self.tough * dt
                    self.reel_sfx -= dt
                    if self.reel_sfx <= 0:                                # carrete forzado (feedback de fuerza)
                        self.reel_sfx = max(0.06, 0.16 - self.tension / 1000.0)
                        sfx("reel")
                    if self.tension > 70:
                        game.shake(1 + (self.tension - 70) / 12.0, 0.05)
                else:
                    self.tension -= 80 * dt
                    self.progress -= (4 + 8 * self.surge) * dt
                if random.random() < dt * 6:
                    self._spray(bx, by, 2)
            elif reel:
                self.progress += 22 * dt
                self.tension += (34 + 70 * self.surge) * self.tough * dt
            else:
                self.tension -= 60 * dt
                self.progress -= (6 + 16 * self.surge) * dt
            self.tension = max(0.0, self.tension)
            self.draw_meter(s, reel)
            if self.epic and self.tell > 0 and int(self.t * 14) % 2 == 0:
                self._tell_panel(s)
            if self.tension >= 100:
                sfx("hurt")
                return self._fail("¡CRAC! Se cortó la tanza. Aflojá cuando grita ¡TIRÓN!" if self.epic
                                  else "¡Se cortó la tanza! Aflojá cuando el pez tira.")
            if self.progress <= 0:
                return self._fail("Lo enorme se soltó y se hundió en lo oscuro." if self.epic
                                  else "El pez se soltó y se fue nadando.")
            if self.progress >= 100:
                self.caught = True
                self.phase, self.t = "done", 0.0
                sfx("win")
                for i in range(4):
                    self.splash.append([bx, by, i * 0.06])
        elif ph == "done":
            if self.caught:
                if self.epic:
                    self._hint_panel(s, "¡¡ALGO GIGANTE SALE DEL AGUA!!", (255, 120, 90), blink=True)
                    game.shake(6, 0.1)
                    if random.random() < dt * 20:
                        self._spray(bx, by, 6)
                else:
                    self._hint_panel(s, "¡LO SACASTE!", (150, 255, 140))
            if self.t > (1.2 if self.epic else 0.7):
                return "close"
        elif ph == "failed":
            if self.t > 0.5:
                return "close"
        if ph in ("cast", "wait"):
            self._hint_panel(s, "ESPERÁ EL PIQUE...", (230, 226, 236), S.label("interact"), "PARA CLAVAR")
        self._draw_spray(s, dt)
        return None

    # ---- modo EPICO: gotas, frase del viejo y aviso de tiron
    def _spray(self, x, y, n):
        """Gotas de agua (pixel 2x2 / 4x4) que saltan desde la boya."""
        for _ in range(n):
            a = random.uniform(math.pi * 1.1, math.pi * 1.9)
            v = random.uniform(120, 300)
            self.drops.append([x, y, math.cos(a) * v, math.sin(a) * v, random.uniform(0.4, 0.8), random.choice((2, 2, 4))])
        del self.drops[:-120]

    def _draw_spray(self, s, dt):
        for d in self.drops:
            d[0] += d[2] * dt
            d[1] += d[3] * dt
            d[3] += 700 * dt
            d[4] -= dt
            if d[4] > 0:
                c = (230, 245, 255) if d[5] == 2 else (120, 180, 235)
                pygame.draw.rect(s, c, (int(d[0]) // 2 * 2, int(d[1]) // 2 * 2, d[5], d[5]))
        self.drops = [d for d in self.drops if d[4] > 0]

    def _epic_say(self, s, game=None):
        """La frase del Viejo Pescador (texto EXACTO: pescador.BIG_LINE) como BURBUJA DE DIALOGO SOBRE EL, letra por
        letra (mismo globo que los dialogos). Si el viejo quedo fuera de cuadro, el globo sale del borde de la pantalla
        del lado donde esta el (nunca como cartel abajo)."""
        from .pescador import BIG_LINE, WHO
        n = min(len(BIG_LINE), int(self.t * 22))
        w = game.world if game is not None else None
        fi = getattr(w, "fisher", None) if w is not None else None
        if game is None or fi is None:
            return
        d = game.dlg
        anc = d.anchor(game, fi)
        if anc is None:                                            # fuera de cuadro: desde el borde, hacia el
            ox, oy = w.cam
            anc = (max(70, min(W - 70, fi.x - ox)), max(60, min(H - 160, fi.y - oy - 64)))
        d.draw_bubble(s, anc, BIG_LINE[:n], "npc", layout=BIG_LINE, lab=WHO, typed=True)

    def _tell_panel(self, s):
        pw = 180
        x, y = self._panel_rect(pw, 30)
        y -= 104
        s.blit(gframe(pw, 30, "sel"), (x, y))
        ptext(s, "¡TIRÓN! ¡AFLOJÁ!", x + pw // 2, y + 8, (255, 70, 50), center=True)

    def _fail(self, msg):
        self.fail_msg = msg
        self.phase, self.t = "failed", 0.0
        return None

    def draw_meter(self, s, reel):
        """Panel del minijuego: PROGRESO (verde, con el pez) y TENSION (amarillo -> rojo, zona de corte a la derecha)."""
        """Panel del minijuego (marco de pixel, arriba de la barra inferior): PROGRESO con el pececito de pixel que
        avanza y TENSION segmentada (amarillo -> rojo) con la zona de CORTE marcada a la derecha."""
        pw, ph = 340, 96
        x, y = self._panel_rect(pw, ph)
        s.blit(gframe(pw, ph, "sel" if self.tension > 80 else "idle"), (x, y))
        ptext(s, "¡ES ENORME! ¡AGUANTÁ!" if self.epic else "¡A RECOGER!", x + 14, y + 10,
              (255, 120, 90) if self.epic else (255, 230, 120))
        w_art = (pw - 28) // PX
        pr = max(0.0, min(1.0, self.progress / 100.0))
        HI.xp_bar(s, x + 14, y + 32, w_art, pr, col=(110, 210, 90), hi=(190, 255, 160), bg=(24, 44, 26), segs=20)
        fs = _fish_icon()
        fxp = x + 14 + PX + int((w_art - 2) * pr) * PX
        s.blit(fs, (fxp - fs.get_width() // 2, y + 28 - fs.get_height() // 2 + 4))
        k = max(0.0, min(1.0, self.tension / 100.0))
        col = (255, 220, 90) if k < 0.6 else ((255, 150, 60) if k < 0.8 else (255, 60, 50))
        ty_ = y + 54
        HI.xp_bar(s, x + 14, ty_, w_art, k, col=col, hi=shade(col, 60), bg=(44, 30, 24), segs=20)
        cut_x = x + 14 + PX + int((w_art - 2) * 0.8) * PX                       # zona de corte (rayitas rojas)
        for i in range(0, int((w_art - 2) * 0.2) * PX, 4):
            pygame.draw.rect(s, (200, 40, 40), (cut_x + i, ty_ - 4, 2, 2))
        ptext(s, "TENSIÓN", x + 14, y + 72, (200, 190, 200))
        kw = ptext_w("MANTENER")
        cap_x = x + pw - 14 - kw - 8 - (ptext_w(S.label("attack")) + 12)
        self._key_cap(s, cap_x, y + 68, S.label("attack"), reel)
        ptext(s, "MANTENER", x + pw - 14 - kw, y + 72, (255, 240, 180) if reel else (170, 160, 170))
