"""VIEJO PESCADOR (el unico humano del pueblo gnomo) y su mision OJO DE REPUESTO.

Flujo (guiones en story.py: fisher_talk / fish; el Cíclope en ciclope.py):
  1) Charla: "Que tal <nombre>" / "Que quieres de un viejo como yo"
       - "no, nada"                          -> fin, sin mision.
       - "porque eres el unico humano aqui?" -> activa OJO DE REPUESTO, regala una caña (sin duplicar) y explica
                                                como pescar (equipar la caña en el hueco de armas + ir al agua).
  2) Pesca: las picadas de la mision se cuentan en G.flags["ojo_picadas"]. 1a y 2a: pesca normal.
     3a: el viejo dice "ese parece ser grande. . . " y arranca el minijuego EPICO (ui.FishingGame(epic=True)).
     Si lo sacas -> emerge el CÍCLOPE (spawn_scene). Si se suelta, la proxima picada vuelve a ser la epica.
  3) Cíclope muerto -> cadaver (G.flags["ojo_cadaver"] = [zona, x, y, mirada]). E sobre el cuerpo -> extract_eye:
     da el Ojo de Cíclope ("zey"), desbloquea el logro OJO AJENO (logros.py) y enciende la FLECHA guia al viejo.
  4) Entrega -> mision cumplida, recompensa y la respuesta del viejo; la flecha se apaga.

Claves de guardado (todas dentro de G, se guardan solas con G.save()):
  G.quests["ojo_repuesto"] = "activa" | "hecha"
  G.flags["ojo_picadas"]   = 0..3       picadas contadas durante la mision
  G.flags["ojo_cadaver"]   = [zona, x, y, facing] | ausente   cuerpo del Cíclope con el ojo todavia puesto
  G.flags["ciclope_muerto"]= n          veces que se lo vencio (estadistica)
  G.flags["logros"]        = [...]      logros de esta partida (el global va en logros.json)
  G.sea["eye"]             = True       el ojo ya se entrego (compatibilidad con partidas viejas)
"""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G

QID = "ojo_repuesto"
WHO = "Viejo Pescador"
EPIC_AT = 3                          # la 3a picada de la mision es la del Cíclope
BIG_LINE = "ese parece ser grande. . . "
HOWTO = "para pescar debes equiparte la caña (en el hueco de armas y acercarte al agua para lanzar el señuelo)"


# ---------------------------------------------------------------- estado de la mision
def active():
    return G.quests.get(QID) == "activa"


def done():
    return G.quests.get(QID) == "hecha"


def has_eye():
    return G.count("zey") > 0


def picadas():
    return int(G.flags.get("ojo_picadas", 0) or 0)


def counting():
    """¿Las picadas cuentan para la mision? (mision activa, sin el ojo en la mochila)."""
    return active() and not has_eye()


def cyclops_alive(w):
    return any(getattr(e, "kind", "") == "ciclope" and e.alive for e in getattr(w, "enemies", ()))


def corpse_in(w):
    """Cuerpo del Cíclope (con el ojo) presente en este mundo, o None."""
    for o in getattr(w, "objs", ()):
        if getattr(o, "name", "") == "Cíclope" and getattr(o, "eye", False):
            return o
    return None


def corpse_here(game):
    """¿Hay un cuerpo con ojo guardado para la zona actual?"""
    c = G.flags.get("ojo_cadaver")
    return bool(c) and c[0] == getattr(game, "zone_name", None)


def epic_next(game):
    """¿El proximo pique es el EPICO (3a picada)? Solo si la mision esta activa, no tenes el ojo, no hay un Cíclope
    vivo ni un cuerpo esperando en ESTA zona, y ya contaste 2 picadas."""
    w = game.world
    return counting() and picadas() >= EPIC_AT - 1 and not cyclops_alive(w) and not corpse_here(game)


def add_picada():
    """Cuenta una picada normal (1a y 2a). Devuelve el numero total."""
    if counting():
        G.flags["ojo_picadas"] = min(EPIC_AT - 1, picadas() + 1)
    return picadas()


# ---------------------------------------------------------------- spawn del Cíclope (entrada dramatica)
def land_spot(w, water_xy):
    """Punto de la orilla donde aterriza el Cíclope: tierra firme (no agua, no bloqueado) a 110..330 px del heroe,
    eligiendo el lugar MAS ABIERTO (asi no cae en el muelle angosto y queda espacio para esquivar la embestida)."""
    p = w.player
    best, bs = None, -1e9
    for rr in range(110, 331, 30):
        for k in range(24):
            a = k * TAU / 24
            lx, ly = p.x + math.cos(a) * rr, p.y + math.sin(a) * rr
            if w.blocked(lx, ly, 18) or w.water_at(lx, ly):
                continue
            free = 0
            for j in range(12):                                  # cuanto lugar libre hay alrededor
                b_ = j * TAU / 12
                for rad in (50, 90):
                    qx, qy = lx + math.cos(b_) * rad, ly + math.sin(b_) * rad
                    if not w.blocked(qx, qy, 10) and not w.water_at(qx, qy):
                        free += 1
            sc = free * 10 - rr * 0.08
            if sc > bs:
                best, bs = (lx, ly), sc
    if best is not None:
        return best
    return w.free_spot(p.x, p.y - 90, 16)


def spawn_scene(game, water_xy):
    """Guion: el Cíclope emerge donde estaba la boya, salta a la orilla y ruge. Devuelve el Cyclops."""
    from .story import Wait, Until, Say
    from .ciclope import Cyclops
    w = game.world
    p = w.player
    if water_xy is None:
        water_xy = w.fish_spot(p.x, p.y) or (p.x + 60, p.y + 60)
    land = land_spot(w, water_xy)
    c = Cyclops(water_xy, land)
    w.enemies.append(c)
    G.flags["ojo_picadas"] = EPIC_AT
    game.cinematic = True
    p.locked = True
    game.cam_focus = (water_xy[0], water_xy[1] - 40)
    yield Wait(1.0)
    yield Say(WHO, "¡¡ESO NO ES UN PEZ!! ¡¡ES UN CÍCLOPE!!")
    weapon = G.rearm()                                       # guarda la caña y desenvaina el arma
    if weapon:
        game.notify("Guardás la caña y empuñás: " + D.item_name(weapon), weapon)
    yield Until(lambda: c.state != "intro" or not c.alive, 8.0)
    game.cam_focus = None
    game.cinematic = False
    p.locked = False
    music("tension")                                         # musica de pelea de jefe (vuelve a "calma" al morir)
    return c


# ---------------------------------------------------------------- extraccion del ojo
class _EyeFly:
    """FX: el Ojo de Cíclope recien arrancado vuela en arco hasta la mano del heroe, girando y dejando una estela de
    destellos dorados (pixel art: el mismo icono del objeto, desplazado por pixeles enteros, sin escalar)."""
    ui = False

    def __init__(self, x0, y0, tgt, dur=0.55):
        self.x0, self.y0, self.tgt, self.dur = x0, y0, tgt, dur
        self.x, self.y, self.t = x0, y0, 0.0
        self.trail = []

    def update(self, dt):
        self.t += dt
        k = min(1.0, self.t / self.dur)
        p = self.tgt
        tx, ty = p.x, p.y - 34
        self.x = self.x0 + (tx - self.x0) * k
        self.y = self.y0 + (ty - self.y0) * k - math.sin(math.pi * k) * 70
        self.trail.append((self.x, self.y, 0.25))
        self.trail = [(x, y, l - dt) for x, y, l in self.trail if l - dt > 0]
        return self.t < self.dur

    def draw(self, s, ox, oy):
        for x, y, l in self.trail:
            sz = 2 if l < 0.12 else 4
            pygame.draw.rect(s, (255, 226, 120), (int(x - ox) // 2 * 2, int(y - oy) // 2 * 2, sz, sz))
        from .icons import icon as icon_of
        ic = icon_of("zey", 26)
        s.blit(ic, (int(self.x - ox - ic.get_width() // 2) // 2 * 2, int(self.y - oy - ic.get_height() // 2) // 2 * 2))


class _PatchFly:
    """FX: el PARCHE del viejo, revoleado al agua: vuela en arco girando (2 cuadros de pixel art), cae al mar con
    salpicon y ondas. Se mueve por pixeles enteros."""
    ui = False

    def __init__(self, x0, y0, tx, ty, dur=0.7):
        self.x0, self.y0, self.tx, self.ty, self.dur = x0, y0, tx, ty, dur
        self.x, self.y, self.t = x0, y0, 0.0

    def update(self, dt):
        self.t += dt
        k = min(1.0, self.t / self.dur)
        self.x = self.x0 + (self.tx - self.x0) * k
        self.y = self.y0 + (self.ty - self.y0) * k - math.sin(math.pi * k) * 46
        return self.t < self.dur

    def draw(self, s, ox, oy):
        x, y = int(self.x - ox) // 2 * 2, int(self.y - oy) // 2 * 2
        if int(self.t * 14) % 2:                                      # girando: de frente / de canto
            pygame.draw.rect(s, (16, 12, 14), (x - 4, y - 2, 8, 6))
            pygame.draw.rect(s, (60, 50, 52), (x - 2, y - 2, 2, 2))
            pygame.draw.line(s, (16, 12, 14), (x - 10, y - 6), (x + 10, y + 4), 2)
        else:
            pygame.draw.rect(s, (16, 12, 14), (x - 4, y - 1, 8, 2))
            pygame.draw.line(s, (16, 12, 14), (x - 8, y + 4), (x + 8, y - 4), 2)


def throw_patch(game, fi):
    """Guion: el viejo se arranca el PARCHE y lo revolea al agua (salpicon y ondas). Desde ahi se lo ve con los DOS
    OJOS (draw_fisher: G.sea["eye"] y sin fi.patch_on)."""
    from .story import Wait
    from .entities import Ring, burst
    w = game.world
    tx, ty = fi.x + 40, fi.y + 60
    hit = None
    for dy in range(30, 260, 8):                                        # el agua mas cercana hacia el mar
        for dx in (40, 70, -40, 100, -70, 0):
            if w.water_at(fi.x + dx, fi.y + dy):
                hit = (fi.x + dx, fi.y + dy)
                break
        if hit:
            break
    if hit:
        tx, ty = hit
    sfx("swing")
    fi.patch_on = False
    fl = _PatchFly(fi.x - 2, fi.y - 46, tx, ty)
    w.fx.append(fl)
    yield Wait(fl.dur)
    sfx("splash")
    burst(w, tx, ty, (150, 210, 255), 12, 90, 3, 0.45)
    w.fx.append(Ring(tx, ty, 22, (200, 236, 255), 0.5, 2))
    w.fx.append(Ring(tx, ty, 36, (170, 220, 255), 0.8, 2))
    yield Wait(0.35)


class _Slash:
    """FX: tajo diagonal blanco de 2 pixeles (corte sobre la cuenca), dura 0.18 s."""
    ui = False

    def __init__(self, x, y, d=1):
        self.x, self.y, self.d, self.t = x, y, d, 0.0

    def update(self, dt):
        self.t += dt
        return self.t < 0.18

    def draw(self, s, ox, oy):
        k = self.t / 0.18
        n = int(10 * min(1.0, k * 2))
        x0, y0 = int(self.x - ox) // 2 * 2 - 10 * self.d, int(self.y - oy) // 2 * 2 - 10
        for i in range(n):
            col = (255, 255, 255) if i > n - 4 else (255, 214, 214)
            pygame.draw.rect(s, col, (x0 + i * 2 * self.d, y0 + i * 2, 2, 2))


def extract_eye(game, corpse):
    """Guion de E sobre el cadaver, con ANIMACION de extraccion (~2 s): el heroe se acerca a la cabeza, CORTA
    (2 tajos con chispas), da 3 TIRONES (el ojo se estira fuera de la cuenca, corpse.pull) y el ojo SALTA y vuela
    hasta su mano con un destello. Recien ahi se suma el Ojo de Cíclope a la mochila, se desbloquea el logro
    OJO AJENO y se enciende la flecha guia al Viejo Pescador."""
    from .story import Say, Wait, Until, Tween
    from . import logros
    from .entities import Ring, burst, Spark
    w = game.world
    if not getattr(corpse, "eye", False) or getattr(corpse, "busy", False):
        return
    corpse.busy = True
    corpse.fn = None                                        # no se puede volver a apretar E mientras dura
    p = w.player
    p.locked = True
    ex, ey = corpse.eye_pos()
    side = -1 if p.x < ex else 1                             # se para al costado de la cabeza que le quede cerca
    gx, gy = ex + side * 34, ey + 26
    if not w.blocked(gx, gy, getattr(p, "r", 10)):
        p.auto_to = (gx, gy, 120)
        yield Until(lambda: getattr(p, "auto_to", None) is None, timeout=1.2)
        p.auto_to = None
    # 0) SE SUBE A LA CABEZA del Cíclope de un salto: queda parado sobre la frente, al lado del ojo, y se DIBUJA
    #    DELANTE del cuerpo (p.sort_y) para que la textura del cadaver nunca lo tape.
    x0_, y0_ = p.x, p.y
    hx, hy = ex + side * 4, ey - 10                          # sobre la frente, con el ojo a sus pies
    p.sort_y = corpse.y + 2
    p.face = (-side, -0.3)
    sfx("swing")
    yield Tween(0.32, lambda k: (setattr(p, "x", x0_ + (hx - x0_) * k),
                                 setattr(p, "y", y0_ + (hy - y0_) * k - math.sin(math.pi * k) * 34)))
    p.x, p.y = hx, hy
    game.shake(2, 0.08)
    w.fx.append(Ring(hx, hy, 16, (255, 255, 255), 0.2, 2))
    p.face = (-side, -0.3)
    yield Wait(0.15)
    # 1) CORTE: dos tajos cruzados con chispas rojas
    for d_ in (1, -1):
        w.fx.append(_Slash(ex, ey, d_))
        sfx("swing")
        burst(w, ex, ey, (190, 30, 40), 6, 90, 2, 0.35)
        game.shake(2, 0.08)
        yield Wait(0.2)
    # 2) TIRONES: el ojo se estira fuera de la cuenca (y vuelve un poco) tres veces
    for to, back in ((0.45, 0.25), (0.75, 0.5), (1.0, None)):
        k0 = corpse.pull
        yield Tween(0.16, lambda k, a=k0, b=to: setattr(corpse, "pull", a + (b - a) * k))
        sfx("hit")
        game.shake(3, 0.1)
        for _ in range(4):
            w.fx.append(Spark(ex + random.uniform(-6, 6), ey - 8, (150, 200, 240), 60, 0.35, 2))
        if back is not None:
            yield Tween(0.12, lambda k, a=to, b=back: setattr(corpse, "pull", a + (b - a) * k))
        yield Wait(0.06)
    # 3) ¡PLOP!: el ojo sale y vuela hasta la mano del heroe
    corpse.eye = False
    corpse.pull = 0.0
    corpse.gone_t = 0.0
    G.flags.pop("ojo_cadaver", None)
    sfx("splash")
    game.shake(4, 0.2)
    burst(w, ex, ey, (200, 40, 50), 14, 140, 3, 0.5)
    w.fx.append(Ring(ex, ey, 30, (255, 240, 200), 0.3, 3))
    fly = _EyeFly(ex, ey - 6, p)
    w.fx.append(fly)
    yield Wait(fly.dur)
    w.fx.append(Ring(p.x, p.y - 34, 44, (255, 226, 120), 0.45, 3))
    for _ in range(10):
        w.fx.append(Spark(p.x, p.y - 34, (255, 230, 150), 120, 0.5, 3))
    # 4) se baja de la cabeza de un salto, al mismo lugar desde donde subio
    yield Tween(0.3, lambda k: (setattr(p, "x", hx + (x0_ - hx) * k),
                                setattr(p, "y", hy + (y0_ - hy) * k - math.sin(math.pi * k) * 26)))
    p.x, p.y = x0_, y0_
    p.sort_y = None
    sfx("coin")
    G.give("zey")
    game.notify("+ Ojo de Cíclope", "zey")
    logros.unlock(game, "ojo_ajeno")
    G.save()
    p.locked = False
    corpse.busy = False
    yield Say("", "Con un tirón asqueroso le arrancás el ojo al Cíclope. Todavía te mira.")
    if active():
        yield Say("", "Llevale el Ojo de Cíclope al Viejo Pescador (seguí la flecha).")


# ---------------------------------------------------------------- tick por cuadro (Game.update)
def tick(game, dt=0.0):
    """1) Vuelve a poner el cadaver si cargaste la partida / volviste a la zona antes de sacarle el ojo.
    2) FLECHA GUIA hacia el Viejo Pescador mientras tengas el ojo y la mision este activa (solo en la aldea,
       donde vive el viejo). Se apaga sola al entregar (o si el ojo ya no esta)."""
    w = game.world
    if w is None or getattr(w, "player", None) is None:
        return
    c = G.flags.get("ojo_cadaver")
    if c and c[0] == getattr(game, "zone_name", None) and corpse_in(w) is None and not cyclops_alive(w):
        from .ciclope import Corpse
        w.objs.append(Corpse(c[1], c[2], c[3] if len(c) > 3 else 1, fresh=False))
    fi = getattr(w, "fisher", None)
    want = active() and has_eye() and fi is not None and not game.cinematic
    if want:
        if game.arrow_to is None or getattr(game, "_ojo_arrow", False):
            game.arrow_to = (fi.x, fi.y - 10)
            game.arrow_icon = "zey"
            game._ojo_arrow = True
    elif getattr(game, "_ojo_arrow", False):
        game._ojo_arrow = False
        game.arrow_icon = None
        game.arrow_to = None


# ---------------------------------------------------------------- sprite: el viejo HUMANO (no gnomo)
_spr = {}
FISHER = [                      # 18 x 22 de arte (las piernas se dibujan aparte segun el paso)
    "......yyyyy.......",
    ".....yYYYYYy......",
    "....yYYYYYYYy.....",
    "..yyyyyyyyyyyyy...",
    "....wSSSSSSSw.....",
    "....wSPSSSESs.....",
    "....wSPSSSSSSs....",
    "....wWSSSSSSs.....",
    "....WWWWWWWWW.....",
    "....wWWWWWWWw.....",
    ".....wWWWWWw......",
    "...cCCwWWwCCc.....",
    "..cCCCCwwCCCCc....",
    "..cCCCCCCCCCCc....",
    "..cCCCBCCCCCCc....",
    "..sCCCCCCBCCCs....",
    "..SsCCCCCCCCsS....",
    "...cCCCCCCCCc.....",
    "...cCCCBCCCCc.....",
    "...cCCCCCCCCc.....",
    "...cccccccccc.....",
]
FISHER_PAL = {"Y": (232, 192, 64), "y": (184, 142, 40), "S": (232, 188, 150), "s": (198, 148, 116),
              "W": (222, 222, 228), "w": (176, 176, 188), "E": (30, 22, 26), "P": (16, 12, 14),
              "C": (64, 92, 132), "c": (44, 64, 98), "B": (232, 202, 96)}


def fisher_sprite(frame=0, flip=False, eyes2=False):
    """Viejo pescador HUMANO 18x28 de arte (sombrero de lluvia amarillo, parche en el ojo que perdio, barba
    canosa, impermeable azul, pipa y botas), x PX. Mas alto que los gnomos (16x23) y del tamaño de un heroe.
    frame 0..3: 0 y 2 parado, 1 y 3 paso. eyes2=True: SIN parche y con LOS DOS OJOS (ya se puso el ojo del cíclope).
    Cacheado."""
    key = (frame % 4, flip, bool(eyes2))
    sp = _spr.get(key)
    if sp is not None:
        return sp
    a = pygame.Surface((18, 29), pygame.SRCALPHA)
    bob = 1 if frame % 2 == 1 else 0
    for y, row in enumerate(FISHER):
        for x, ch in enumerate(row):
            if ch != ".":
                a.set_at((x, y - bob + 1), FISHER_PAL[ch])
    if eyes2:                                                               # el ojo nuevo donde estaba el parche
        a.set_at((6, 6 - bob), FISHER_PAL["E"])
        a.set_at((6, 7 - bob), FISHER_PAL["S"])
    else:
        pygame.draw.line(a, (16, 12, 14), (5, 5 - bob), (9, 4 - bob))      # tira del parche
    pygame.draw.line(a, (110, 70, 40), (12, 9 - bob), (15, 10 - bob))       # pipa
    a.set_at((15, 9 - bob), (90, 56, 30)); a.set_at((16, 9 - bob), (90, 56, 30))
    T, K = (96, 70, 48), (40, 34, 30)                                       # pantalon y botas de goma
    lift = {1: (1, 0), 3: (0, 1)}.get(frame % 4, (0, 0))
    for i, (lx, up) in enumerate(((5, lift[0]), (9, lift[1]))):
        y0 = 22 - bob
        pygame.draw.rect(a, T, (lx, y0, 3, 3 - up))
        pygame.draw.rect(a, K, (lx - (1 if i == 0 else 0), y0 + 3 - up, 4, 2))
    outline_art(a)
    sp = px_up(a)
    if flip:
        sp = pygame.transform.flip(sp, True, False)
    _spr[key] = sp
    return sp


def draw_fisher(npc, s, x, y):
    """Dibujo del Npc del pescador (lo llama world.Npc.draw cuando sprite == FISHER_SPRITE)."""
    fr = (int(npc.walk * 0.8) % 4) if npc.moving else 0
    sp = fisher_sprite(fr, npc.flip, bool(G.sea.get("eye")) and not getattr(npc, "patch_on", False))
    shadow(s, x - 12, y - 4, 24, 8)
    s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 4))
    if active() and has_eye():                                         # "!" dorado: tiene algo para vos
        ptext(s, "!", x, y - sp.get_height() - 14, (255, 214, 90), scale=3, center=True)


FISHER_SPRITE = "pescador_humano"     # marcador de sprite del Npc (no es un PNG: lo dibuja draw_fisher)
