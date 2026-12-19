"""Mascotas: seguimiento con zona muerta (histeresis), deambular libre, gustos fijos, Paco vuelve a casa, Lucky 'Cannonball'."""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G
from .entities import DmgText, Spark, Ring

FOLLOW_ON, FOLLOW_OFF, FOLLOW_SEP = 112.0, 84.0, 50.0


class Pet:
    r = 7
    sprite = "sprites/mascotas/paco.png"
    h = 34
    speed = 140.0
    pid = "paco"

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.mode = "follow"          # follow | free | escort | home | sleep
        self.go = False
        self.target = (x, y)
        self.home = (x, y)
        self.wander_t = 0.0
        self.flip = False
        self.walk = random.uniform(0, 6)
        self.moving = False
        self.stuck_t = 0.0
        self.lock_until = 0.0         # bloqueo temporal de caricias
        self.visible = True
        self.alive = True
        self.joy = 0.0                # animacion al comer
        self.emote = ("", 0.0)

    # ---------- IA
    def update(self, dt, w):
        if getattr(self, "scripted", False):                 # cinematica (#8): la mueve el guion, sin IA propia
            e, t = self.emote
            if t > 0:
                self.emote = (e, t - dt)
            return
        ox, oy = self.x, self.y
        self.moving = False
        p = w.player
        if self.mode == "follow":
            self.follow(p.x, p.y, dt, w)
        elif self.mode == "free":
            self.wander(dt, w)
        elif self.mode in ("escort", "home"):
            self.walk_to(self.target, self.speed * (1.8 if self.mode == "home" else 1.0), dt, w)
        self.combat(dt, w)
        self.separate(dt, w)
        self.unstuck(dt, w, ox, oy)
        self.joy = max(0, self.joy - dt)
        if getattr(self, "curl", 0) > 0:
            self.curl = max(0.0, self.curl - dt)
            self.x, self.y = ox, oy                          # acurrucado: no se mueve mientras dura
            self.moving = False
        e, t = self.emote
        if t > 0:
            self.emote = (e, t - dt)

    def follow(self, gx, gy, dt, w):
        dx, dy = gx - self.x, gy - self.y
        d = math.hypot(dx, dy)
        if d > (FOLLOW_OFF if self.go else FOLLOW_ON):      # histeresis: sin temblores
            self.go = True
            sp = self.speed * (1.5 if d > 220 else 1.0)
            nx, ny = dx / d, dy / d
            self.mv(nx * sp * dt, ny * sp * dt, w)
        else:
            self.go = False
            if d < FOLLOW_SEP and d > 0.1:                # el jugador la pisa: se aparta de costado
                nx, ny = norm(-dx, -dy)
                c, s_ = math.cos(0.9), math.sin(0.9)
                nx, ny = nx * c - ny * s_, nx * s_ + ny * c
                self.mv(nx * 60 * dt, ny * 60 * dt, w)
        if abs(dx) > 10:
            self.flip = dx < 0
        if d > 600:
            self.x, self.y = gx - 24, gy

    def wander(self, dt, w):
        self.wander_t -= dt
        if self.wander_t <= 0:
            self.wander_t = random.uniform(2, 5)
            self.target = (self.x, self.y) if random.random() < 0.4 else (self.home[0] + random.uniform(-130, 130), self.home[1] + random.uniform(-80, 80))
        self.walk_to(self.target, self.speed * 0.45, dt, w)

    def walk_to(self, goal, sp, dt, w):
        dx, dy = goal[0] - self.x, goal[1] - self.y
        d = math.hypot(dx, dy)
        if d > 6:
            self.mv(dx / d * sp * dt, dy / d * sp * dt, w)
            self.flip = dx < 0

    def mv(self, dx, dy, w):
        ox, oy = self.x, self.y
        w.move(self, dx, dy)
        self.moving = True
        self.walk += 0.3

    def separate(self, dt, w):
        for o in w.pets:
            if o is self or not o.visible:
                continue
            d = dist(self.x, self.y, o.x, o.y)
            if 0.01 < d < 22:
                nx, ny = norm(self.x - o.x, self.y - o.y)
                self.x += nx * (22 - d) * min(1, dt * 6)
                self.y += ny * (22 - d) * min(1, dt * 6)

    def unstuck(self, dt, w, ox, oy):
        """Si quiere moverse y no avanza (arbol/pared): rodea; si sigue trabada, se teletransporta junto al jugador."""
        if self.moving and dist(ox, oy, self.x, self.y) < 0.2:
            self.stuck_t += dt
        else:
            self.stuck_t = 0
        if self.stuck_t > 0.5:
            self.mv(random.uniform(-3, 3), random.uniform(-3, 3), w)
        if self.stuck_t > 1.6:
            self.stuck_t = 0
            if self.mode == "follow":
                self.x, self.y = w.player.x - 30, w.player.y + 10

    def combat(self, dt, w):
        pass

    # ---------- interaccion
    def can_pet(self):
        return pygame.time.get_ticks() / 1000.0 >= self.lock_until

    def pet_it(self):
        self.lock_until = pygame.time.get_ticks() / 1000.0 + 4.0
        G.affection[self.pid] = min(10.0, G.affection.get(self.pid, 0) + 0.3)
        self.emote = ("<3", 1.2)
        sfx("meow")

    def feed(self, item_id):
        """Devuelve 'love' | 'ok' | 'hate' | 'none'. Guarda el gusto descubierto."""
        kind = D.FOOD_KIND.get(item_id)
        if not kind or not G.take(item_id):
            return "none"
        r = D.PREF[self.pid].get(kind, "ok")
        G.known[self.pid][kind] = r
        self.lock_until = pygame.time.get_ticks() / 1000.0 + 2.6
        self.joy = 1.4
        self.emote = ({"love": "<3", "ok": ":)", "hate": ">:("}[r], 1.6)
        self.on_fed(kind, r)
        return r

    def on_fed(self, kind, r):
        pass

    # ---------- dibujo
    def draw(self, s, ox, oy, scale=1.0):
        if not self.visible:
            return
        x, y = self.x - ox, self.y - oy
        bob = abs(math.sin(self.walk)) * 3 if self.moving else math.sin(pygame.time.get_ticks() / 500 + self.x) * 0.8
        sq = 1 + (math.sin(self.joy * 14) * 0.08 if self.joy > 0 else 0)
        sp = img(self.sprite, int(self.h * scale * sq), self.flip)
        if getattr(self, "curl", 0) > 0:                     # ACURRUCADO: mas bajito y ancho, respirando, con "z"
            br = 1 + 0.04 * math.sin(pygame.time.get_ticks() / 300)
            sp = pygame.transform.scale(sp, (int(sp.get_width() * 1.18), max(4, int(sp.get_height() * 0.62 * br))))
            bob = 0
        shadow(s, x - 10 * scale, y - 4, 20 * scale, 7)
        s.blit(sp, (x - sp.get_width() / 2, y - sp.get_height() + 5 - bob))
        if getattr(self, "curl", 0) > 0:
            k = (pygame.time.get_ticks() / 900.0) % 1.0
            ptext(s, "z", x + 10 + int(k * 10), y - sp.get_height() - 4 - int(k * 14), (220, 226, 255))
        e, t = self.emote
        if t > 0:
            text(s, e, x, y - self.h * scale - 14 - (1.6 - t) * 6, 22, (255, 120, 150) if e == "<3" else (255, 220, 100) if e == ":)" else (255, 80, 80), center=True)


class Paco(Pet):
    """Acompana a la plaza a las 9:00 y despues vuelve CORRIENDO a casa. No combate ni es equipable."""
    pid, sprite, h = "paco", "sprites/mascotas/paco.png", 34

    def __init__(self, x, y):
        super().__init__(x, y)
        self.stay = 0.0

    def escort(self, plaza):
        self.mode, self.target, self.stay = "escort", plaza, 25.0

    def run_home(self):
        self.mode, self.target = "home", self.home

    # ---------------------------------------------------------------- HUIDA con la llave (persecucion del campo)
    EDGE = 280.0          # margen "peligroso": cerca del borde del mapa Paco prefiere volver al centro
    RUN, SPRINT = 168.0, 232.0

    def flee_init(self, w):
        self.fl_dir = (1.0, 0.0)
        self.fl_t = 0.0              # cada cuanto re-elige rumbo
        self.fl_sprint = 0.0         # pique corto cuando lo tenes encima
        self.fl_tired = 0.0          # despues del pique se cansa un ratito (se lo puede alcanzar)
        self.fl_pause = 0.0          # se frena a mirarte de lejos (burlon)
        self.fl_juke = 0.0

    def _flee_score(self, w, ang, p):
        """Puntaje de un rumbo: alejarse del heroe, NO acercarse a los bordes, preferir el interior y lo transitable."""
        cx_, cy_ = math.cos(ang), math.sin(ang)
        ax, ay = self.x + cx_ * 90, self.y + cy_ * 90                   # donde quedaria en ~0.5 s
        away = math.hypot(ax - p.x, ay - p.y) - math.hypot(self.x - p.x, self.y - p.y)
        sc = away * 1.0
        for look, wgt in ((90, 1.0), (180, 0.7)):                       # el borde es un callejon: lo ve venir
            bx_, by_ = self.x + cx_ * look, self.y + cy_ * look
            margin = min(bx_, by_, w.W - bx_, w.H - by_)
            if margin < self.EDGE:
                k = (self.EDGE - margin) / self.EDGE
                sc -= k * k * 420 * wgt
        mx, my = w.W / 2, w.H / 2                                       # leve tiron hacia el centro del mapa
        sc -= math.hypot(ax - mx, ay - my) * 0.08
        if w.blocked(ax, ay, 10) or w.blocked(self.x + cx_ * 40, self.y + cy_ * 40, 10):
            sc -= 120                                                   # arbol / roca: mejor por otro lado
        if getattr(self, "fl_dir", None):                               # inercia: no cambia de idea a cada rato
            sc += (cx_ * self.fl_dir[0] + cy_ * self.fl_dir[1]) * 22
        return sc

    def flee(self, dt, w, p, elapsed):
        """IA de huida: elige entre 16 rumbos el mejor puntaje (lejos del heroe, lejos de los bordes, hacia el interior
        transitable). Si lo acorralas contra el borde, hace un QUIEBRE de costado y te pasa por al lado hacia el centro.
        Pica cuando lo tenes cerca, despues se cansa; de lejos se frena a mirarte. Con el tiempo se agota (se lo
        termina atrapando: no es un bug ni un regalo)."""
        if not hasattr(self, "fl_dir"):
            self.flee_init(w)
        d = math.hypot(p.x - self.x, p.y - self.y)
        self.fl_t -= dt
        self.fl_sprint = max(0.0, self.fl_sprint - dt)
        self.fl_tired = max(0.0, self.fl_tired - dt)
        self.fl_pause = max(0.0, self.fl_pause - dt)
        self.fl_juke = max(0.0, self.fl_juke - dt)
        margin = min(self.x, self.y, w.W - self.x, w.H - self.y)
        if d < 120 and margin < self.EDGE * 0.8 and self.fl_juke <= 0:  # ACORRALADO: quiebre hacia el centro
            to_c = norm(w.W / 2 - self.x, w.H / 2 - self.y)
            side = norm(-(p.y - self.y), p.x - self.x)
            if side[0] * to_c[0] + side[1] * to_c[1] < 0:
                side = (-side[0], -side[1])
            self.fl_dir = norm(side[0] * 0.7 + to_c[0] * 0.7, side[1] * 0.7 + to_c[1] * 0.7)
            self.fl_juke, self.fl_t, self.fl_sprint = 0.7, 0.7, 0.7
            self.emote = ("!", 0.6)
        elif self.fl_t <= 0:
            self.fl_t = random.uniform(0.35, 0.7)
            best, bs = None, -1e9
            for i in range(16):
                a = i / 16.0 * TAU + random.uniform(-0.08, 0.08)
                sc = self._flee_score(w, a, p)
                if sc > bs:
                    best, bs = a, sc
            self.fl_dir = (math.cos(best), math.sin(best))
        if d < 110 and self.fl_sprint <= 0 and self.fl_tired <= 0:
            self.fl_sprint, self.fl_tired = 1.1, 2.6                    # pique, y luego se cansa un rato
        if d > 380 and self.fl_pause <= 0 and random.random() < dt * 0.5:
            self.fl_pause = random.uniform(0.6, 1.1)                   # se frena a mirarte de lejos
        fatigue = clamp(1.0 - max(0.0, elapsed - 14.0) / 40.0, 0.62, 1.0)   # se va agotando
        if self.fl_pause > 0 and d > 260:
            sp = 0.0
        elif self.fl_sprint > 0:
            sp = self.SPRINT
        elif self.fl_tired > 0:
            sp = self.RUN * 0.72
        else:
            sp = self.RUN
        sp *= fatigue
        nx, ny = self.fl_dir
        ox, oy = self.x, self.y
        if sp > 0:
            self._flee_step(w, p, nx, ny, sp * dt)
        moved = math.hypot(self.x - ox, self.y - oy)
        self.moving = moved > 0.1
        if self.moving:
            self.walk += 0.4
            self.flip = nx < 0
        else:
            self.flip = p.x < self.x                                   # quieto: te mira
        return d

    def _flee_step(self, w, p, nx, ny, step):
        """Avanza step px en (nx, ny) sin meterse en arboles ni salir del mapa. Si choca, RESBALA por el costado
        (solo x o solo y) y si tampoco puede, toma ya mismo el mejor rumbo libre: nunca se queda clavado."""
        def ok(x, y):
            return 60 <= x <= w.W - 60 and 60 <= y <= w.H - 60 and not w.blocked(x, y, 8)
        tx, ty = self.x + nx * step, self.y + ny * step
        if ok(tx, ty):
            self.x, self.y = tx, ty
            return
        if abs(nx) > 0.2 and ok(self.x + math.copysign(step, nx), self.y):
            self.x += math.copysign(step, nx)
            return
        if abs(ny) > 0.2 and ok(self.x, self.y + math.copysign(step, ny)):
            self.y += math.copysign(step, ny)
            return
        best, bs = None, -1e9
        for i in range(16):
            a = i / 16.0 * TAU
            cx_, cy_ = math.cos(a), math.sin(a)
            if not ok(self.x + cx_ * step, self.y + cy_ * step):
                continue
            sc = self._flee_score(w, a, p)
            if sc > bs:
                best, bs = (cx_, cy_), sc
        if best is not None:
            self.fl_dir = best
            self.fl_t = random.uniform(0.25, 0.45)
            self.x += best[0] * step
            self.y += best[1] * step

    def combat(self, dt, w):
        if self.mode == "escort" and dist(self.x, self.y, *self.target) < 14:
            self.stay -= dt
            if self.stay <= 0:
                self.run_home()
        elif self.mode == "home" and dist(self.x, self.y, *self.target) < 18:
            self.mode, self.visible = "sleep", False


class Zeed(Pet):
    """Independiente (corre al abrir la puerta), salvo para el Tirador: mascota oficial que persigue y ataca."""
    pid, sprite, h = "zeed", "sprites/mascotas/zeed.png", 34

    def __init__(self, x, y):
        super().__init__(x, y)
        self.official = G.cls == "tirador"
        self.mode = "follow" if (self.official or G.pet_state["zeed"] == "follow") else "free"
        self.cd = 0.0

    def combat(self, dt, w):
        self.cd -= dt
        if self.mode == "escort" and dist(self.x, self.y, *self.target) < 20:
            self.mode, self.home = "free", (self.x, self.y)          # llego corriendo a la plaza
        if self.mode != "follow" or not (self.official or G.pet_state["zeed"] == "follow"):
            return
        e = w.nearest_enemy(self.x, self.y, 220)
        if not e:
            return
        d = dist(self.x, self.y, e.x, e.y)
        if d > 30:
            nx, ny = norm(e.x - self.x, e.y - self.y)
            self.mv(nx * self.speed * 1.4 * dt, ny * self.speed * 1.4 * dt, w)
            self.flip = nx < 0
        elif self.cd <= 0:
            self.cd = 0.7
            from .entities import hit_enemy
            crit = random.random() < 0.1
            dm = (3 + G.level * 1.2) * (2 if crit else 1)
            e.hurt(w, dm, crit, *norm(e.x - self.x, e.y - self.y))
            w.fx.append(DmgText(e.x, e.y - e.r, dm, crit))


# ===================================================================== LUCKY EN BOLA (pixel art nativo, escena del muelle)
# Animacion REAL de "gato bola" estilo Cannonball: nada de rotar el PNG. Cada pose se pinta pixel a pixel en la grilla
# de arte (radio r de arte, x PX al final), con sombreado por bloques (luz arriba-izq., sombra abajo-der.), brillo fijo
# arriba a la izquierda y contorno oscuro #121015 de 1 pixel de arte:
#   ball(f)  8 cuadros de rodar: rayas, panza, orejas y cola GIRAN alrededor de la bola (la luz no gira)
#   tuck     hecho bola pero con la cara afuera (se enrosca / se desenrosca)
#   squash   aplastado contra el piso o contra el gnomo (impacto / aterrizaje)
#   loaf     echado como pancito (se acomoda en la cubierta)
#   sleep(b) enroscado durmiendo con la cola tapando las patas; b = respiracion (2 cuadros)
LK_OUT = (18, 16, 21)
LK = dict(H=(250, 190, 96), O=(226, 146, 40), D=(190, 104, 24), K=(150, 74, 16), S=(176, 84, 14),
          C=(242, 210, 160), c=(214, 170, 120), P=(232, 130, 130), E=(24, 20, 24), W=(255, 236, 200))
_lk_cache = {}


def _angd(a, b):
    return abs((a - b + 180) % 360 - 180)


def _lk_shade(dx, dy, r):
    v = -(dx + dy) / (r * 1.414)
    return LK["H"] if v > 0.45 else LK["O"] if v > -0.15 else LK["D"] if v > -0.55 else LK["K"]


def _lk_finish(a, key, flip):
    outline_art(a, LK_OUT)
    s = px_up(a)
    if flip:
        s = pygame.transform.flip(s, True, False)
    _lk_cache[key] = s
    return s


def lucky_ball_art(r, f, flip=False):
    """Bola rodando, cuadro f (0..7 = 0..315 grados)."""
    key = ("ball", r, f % 8, flip)
    if key in _lk_cache:
        return _lk_cache[key]
    N = 2 * r + 7
    c0 = (N - 1) / 2.0
    a = pygame.Surface((N, N), pygame.SRCALPHA)
    a0 = (f % 8) * 45
    for y in range(N):
        for x in range(N):
            dx, dy = x - c0, y - c0
            d = math.hypot(dx, dy)
            rel = (math.degrees(math.atan2(dy, dx)) - a0) % 360
            if d <= r + 0.3:
                col = _lk_shade(dx, dy, r)
                if d > r * 0.3 and _angd(rel, 200) < 46:                     # panza crema
                    col = LK["c"] if -(dx + dy) < -r * 0.3 else LK["C"]
                elif d > r * 0.45 and min(_angd(rel, s_) for s_ in (22, 50, 78)) < 7:
                    col = LK["K"] if -(dx + dy) < -r * 0.5 else LK["S"]      # rayas de gato atigrado
                a.set_at((x, y), col)
            elif d <= r + 2.3:
                if min(_angd(rel, 118), _angd(rel, 150)) < 9 - (d - r) * 3:  # orejas (triangulitos afuera del borde)
                    a.set_at((x, y), LK["D"] if -(dx + dy) < 0 else LK["O"])
                elif _angd(rel, 288) < 13 and d <= r + 1.6:                  # cola enroscada
                    a.set_at((x, y), LK["C"] if _angd(rel, 299) < 4 else LK["O"])
    hx, hy = int(c0 - r * 0.45), int(c0 - r * 0.5)                       # brillo fijo (luz arriba-izq.)
    a.set_at((hx, hy), LK["W"]); a.set_at((hx + 1, hy), LK["H"]); a.set_at((hx, hy + 1), LK["H"])
    return _lk_finish(a, key, flip)


def lucky_tuck_art(r, flip=False):
    """Enroscado con la CARA afuera: orejas arriba, ojos y nariz, patitas crema abajo, cola rodeando."""
    key = ("tuck", r, flip)
    if key in _lk_cache:
        return _lk_cache[key]
    N = 2 * r + 7
    c0 = (N - 1) / 2.0
    a = pygame.Surface((N, N), pygame.SRCALPHA)
    fx, fy, fr = c0 + r * 0.25, c0 - r * 0.05, r * 0.5                 # cara (mira a la derecha)
    for y in range(N):
        for x in range(N):
            dx, dy = x - c0, y - c0
            d = math.hypot(dx, dy)
            ang = math.degrees(math.atan2(dy, dx)) % 360
            if d <= r + 0.3:
                col = _lk_shade(dx, dy, r)
                if math.hypot(x - fx, y - fy) <= fr:
                    col = LK["C"] if y - fy < fr * 0.5 else LK["c"]
                elif d > r * 0.5 and min(_angd(ang, s_) for s_ in (200, 222, 244)) < 7:
                    col = LK["S"]
                elif d > r * 0.7 and _angd(ang, 90) < 30:
                    col = LK["C"]                                               # patitas crema abajo
                a.set_at((x, y), col)
            elif d <= r + 2.3:
                if min(_angd(ang, 300), _angd(ang, 248)) < 9 - (d - r) * 3:
                    a.set_at((x, y), LK["O"] if _angd(ang, 248) < 9 else LK["D"])
                elif _angd(ang, 160) < 16 and d <= r + 1.6:
                    a.set_at((x, y), LK["C"] if _angd(ang, 172) < 4 else LK["O"])
    ex = int(fx - fr * 0.45)
    for ex_ in (ex, ex + max(3, int(fr))):                                  # ojos (abiertos, con brillo)
        a.set_at((ex_, int(fy - 1)), LK["E"]); a.set_at((ex_, int(fy)), LK["E"])
    a.set_at((int(fx + 1), int(fy + 1)), LK["P"])                          # nariz
    return _lk_finish(a, key, flip)


def lucky_squash_art(r, flip=False):
    """Aplastado (impacto / aterrizaje): elipse ancha y baja apoyada en el piso, rayas y panza."""
    key = ("squash", r, flip)
    if key in _lk_cache:
        return _lk_cache[key]
    rx, ry = r * 1.35, r * 0.72
    Wd, Hd = int(2 * rx) + 6, int(2 * r) + 6
    a = pygame.Surface((Wd, Hd), pygame.SRCALPHA)
    cx, cy = (Wd - 1) / 2.0, Hd - 3 - ry
    for y in range(Hd):
        for x in range(Wd):
            ex, ey = (x - cx) / rx, (y - cy) / ry
            if ex * ex + ey * ey <= 1.0:
                col = _lk_shade(ex * r, ey * r, r)
                if ey > 0.35:
                    col = LK["C"] if ey < 0.75 else LK["c"]
                elif ey < 0.2 and min(abs(ex - s_) for s_ in (-0.35, 0.0, 0.35)) < 0.09:
                    col = LK["S"]
                a.set_at((x, y), col)
    for ox_ in (-0.45, 0.25):                                               # orejitas aplastadas
        px_ = int(cx + ox_ * rx)
        a.set_at((px_, int(cy - ry)), LK["D"]); a.set_at((px_ + 1, int(cy - ry)), LK["D"])
    return _lk_finish(a, key, flip)


def _lucky_lying(r, flip, head_y, eyes, breath, tail_front):
    """Base comun de 'echado' y 'durmiendo' (vista de costado, cabeza a la derecha)."""
    rx, ry = r * 1.35, r * 0.78 + (0.5 if breath else 0.0)
    Wd, Hd = int(2 * rx) + int(r * 1.2) + 6, int(2 * r) + 7
    a = pygame.Surface((Wd, Hd), pygame.SRCALPHA)
    cx, cy = rx + 3, Hd - 3 - ry
    hx, hy, hr = cx + rx * 0.85, cy + head_y * r, r * 0.6
    for y in range(Hd):
        for x in range(Wd):
            ex, ey = (x - cx) / rx, (y - cy) / ry
            inb = ex * ex + ey * ey <= 1.0
            inh = math.hypot(x - hx, y - hy) <= hr
            if not (inb or inh):
                continue
            if inh:
                col = _lk_shade((x - hx), (y - hy), hr)
                if y - hy > -hr * 0.1 and x - hx > -hr * 0.3:
                    col = LK["C"]                                               # hocico crema
            else:
                col = _lk_shade(ex * r, ey * r, r)
                if ey > 0.45:
                    col = LK["C"] if ey < 0.8 else LK["c"]
                elif ey < 0.25 and min(abs(ex - s_) for s_ in (-0.5, -0.15, 0.2)) < 0.08:
                    col = LK["S"]
            a.set_at((x, y), col)
    for ox_ in (-0.55, 0.15):                                               # orejas
        ex_ = int(hx + ox_ * hr * 1.4)
        ey_ = int(hy - hr)
        a.set_at((ex_, ey_), LK["O"]); a.set_at((ex_ + 1, ey_), LK["D"]); a.set_at((ex_, ey_ - 1), LK["D"])
    ey0 = int(hy - hr * 0.15)
    if eyes == "open":
        a.set_at((int(hx - 1), ey0), LK["E"]); a.set_at((int(hx + 2), ey0), LK["E"])
    else:                                                                   # ojos cerrados: rayita
        for ex_ in (int(hx - 2), int(hx + 1)):
            a.set_at((ex_, ey0), LK["E"]); a.set_at((ex_ + 1, ey0), LK["E"])
    a.set_at((int(hx + hr * 0.6), int(hy + 1)), LK["P"])                     # nariz
    if tail_front:                                                          # cola rodeando las patas
        ty = Hd - 4
        for x in range(int(cx - rx * 0.6), int(hx)):
            a.set_at((x, ty), LK["O"] if x < hx - 3 else LK["C"])
            a.set_at((x, ty - 1), LK["D"])
    else:                                                                   # cola atras
        for i in range(4):
            a.set_at((int(cx - rx) - 1 + i // 2, int(cy - i)), LK["O"])
    return a


def lucky_loaf_art(r, flip=False):
    key = ("loaf", r, flip)
    if key in _lk_cache:
        return _lk_cache[key]
    return _lk_finish(_lucky_lying(r, flip, -0.55, "half", False, False), key, flip)


def lucky_sleep_art(r, breath, flip=False):
    key = ("sleep", r, bool(breath), flip)
    if key in _lk_cache:
        return _lk_cache[key]
    return _lk_finish(_lucky_lying(r, flip, -0.1, "closed", breath, True), key, flip)


class Lucky(Pet):
    """Gato gordo. Combate 'Cannonball' (Ben 10): se agazapa, rueda, REBOTA en paredes y golpea con empuje.
    Jamon (buff 20 s): +20 % tamano, x1.6 dano, mas velocidad y estela de particulas."""
    pid, sprite, h, speed = "lucky", "sprites/mascotas/lucky_adulto.png", 46, 150.0
    BUFF = 20.0

    def __init__(self, x, y):
        super().__init__(x, y)
        self.buff = 0.0
        self.c = "idle"; self.ct = 0.0
        self.dir = (1, 0)
        self.hitlist = []
        self.scale_now = 0.7
        self.angle = 0.0

    def power(self):
        return (2.5 + G.level + G.lucky_growth * 0.9) * (1.6 if self.buff > 0 else 1.0)

    def combat(self, dt, w):
        self.buff = max(0, self.buff - dt)
        growth = clamp(G.lucky_growth / 8.0, 0, 1)
        want = (0.62 + 0.38 * growth) * (1.2 if self.buff > 0 else 1.0)
        self.scale_now += (want - self.scale_now) * min(1, dt * 5)
        self.ct -= dt
        if self.c == "idle":
            self.angle *= 0.8
            if self.mode in ("free", "sleep"):
                return
            e = w.nearest_enemy(self.x, self.y, 240)
            if e:
                self.dir = norm(e.x - self.x, e.y - self.y)
                self.c, self.ct = "charge", 0.35
        elif self.c == "charge":
            if self.ct <= 0:
                self.c, self.ct = "roll", 1.1 if self.buff <= 0 else 1.5
                self.hitlist = []
        elif self.c == "roll":
            sp = 380 * (1.25 if self.buff > 0 else 1.0)
            ox, oy = self.x, self.y
            w.move(self, self.dir[0] * sp * dt, self.dir[1] * sp * dt)
            if dist(ox, oy, self.x, self.y) < sp * dt * 0.5:        # choco: rebota
                nx_ = w.blocked(self.x + self.dir[0] * 10, self.y, 6)
                ny_ = w.blocked(self.x, self.y + self.dir[1] * 10, 6)
                self.dir = (-self.dir[0] if nx_ else self.dir[0], -self.dir[1] if ny_ else self.dir[1])
                if not nx_ and not ny_:
                    self.dir = (-self.dir[0], -self.dir[1])
                self.hitlist = []
                w.fx.append(Spark(self.x, self.y, (220, 220, 220), 90))
            self.angle += (18 if self.buff > 0 else 14) * dt
            self.moving = True
            if self.buff > 0 and random.random() < dt * 40:
                w.fx.append(Spark(self.x, self.y, (255, 150, 40), 25, 0.5, 4))
            for e in w.enemies:
                if e.alive and e not in self.hitlist and dist(self.x, self.y, e.x, e.y) < e.r + 14 * self.scale_now + 4:
                    self.hitlist.append(e)
                    e.hurt(w, self.power(), False, self.dir[0], self.dir[1])
                    w.fx.append(DmgText(e.x, e.y - e.r, self.power(), False, (255, 190, 90)))
                    w.game.shake(2.5, 0.08)
            if self.ct <= 0:
                self.c, self.ct = "cool", 1.2
        elif self.c == "cool":
            if self.ct <= 0:
                self.c = "idle"

    def on_fed(self, kind, r):
        if r == "hate":
            return
        if kind == "jamon":
            self.buff = self.BUFF
        elif kind in ("pollo", "carne"):
            G.lucky_growth = min(8.0, G.lucky_growth + (1.0 if kind == "pollo" else 0.7))

    SCENE_POSES = ("ball", "tuck", "squash", "loaf", "sleep")

    def art_r(self, scale=1.0):
        """Radio en pixeles de ARTE de la bola segun el tamaño actual de Lucky (bebe / adulto / con jamon)."""
        return int(clamp(round(8.6 * self.scale_now * scale), 6, 10))

    def draw_scene_pose(self, s, ox, oy, scale=1.0):
        """Poses de pixel art nativo de la escena del muelle (ver lucky_*_art). La sombra queda en el PISO (floor =
        altura del piso donde esta: 0 en el muelle, la cubierta en el barco) aunque Lucky vaya por el aire."""
        r = self.art_r(scale)
        lift, floor = getattr(self, "lift", 0), getattr(self, "floor", 0)
        x = int(round((self.x - ox) / PX)) * PX
        gy = self.y - oy - floor
        y = int(round((self.y - oy - lift) / PX)) * PX
        air = max(0.0, lift - floor)
        sw = max(10, 2 * r * PX - int(air * 0.4))
        shadow(s, x - sw // 2, gy - 4, sw, 7)
        c, fl = self.c, self.flip
        if c == "ball":
            sp = lucky_ball_art(r, int(getattr(self, "anim_f", 0)), fl)
        elif c == "tuck":
            sp = lucky_tuck_art(r, fl)
        elif c == "squash":
            sp = lucky_squash_art(r, fl)
        elif c == "loaf":
            sp = lucky_loaf_art(r, fl)
        else:
            sp = lucky_sleep_art(r, int(pygame.time.get_ticks() / 900) % 2, fl)       # respira
        s.blit(sp, (x - sp.get_width() // 2, y - sp.get_height() + 2 * PX))
        e, t = self.emote
        if t > 0:
            text(s, e, x, y - sp.get_height() - 10, 22, (255, 120, 150) if e == "<3" else (220, 226, 255), center=True)

    def draw(self, s, ox, oy, scale=1.0):
        if not self.visible:
            return
        if self.c in self.SCENE_POSES:
            self.draw_scene_pose(s, ox, oy, scale)
            return
        x, y = self.x - ox, self.y - oy - getattr(self, "lift", 0)   # lift: salto / arriba de la cubierta del barco (#8)
        k = self.scale_now * scale
        name = "sprites/mascotas/lucky_bebe.png" if G.lucky_growth < 2 else "sprites/mascotas/lucky_adulto.png"
        sq = {"charge": (1.25, 0.7), "cool": (0.92, 1.08)}.get(self.c, (1, 1))
        h = int(self.h * k * sq[1])
        sp = img(name, max(8, h), self.flip)
        if sq[0] != 1:
            sp = pygame.transform.scale(sp, (int(sp.get_width() * sq[0]), sp.get_height()))
        if self.c == "roll":
            sp = pygame.transform.rotate(sp, -math.degrees(self.angle))
        shadow(s, x - 14 * k, y - 4, 28 * k, 8)
        if self.c == "roll":
            s.blit(sp, (x - sp.get_width() / 2, y - 14 * k - sp.get_height() / 2))
        else:
            bob = abs(math.sin(self.walk)) * 3 if self.moving else 0
            s.blit(sp, (x - sp.get_width() / 2, y - sp.get_height() + 5 - bob))
        e, t = self.emote
        if t > 0:
            text(s, e, x, y - h - 14, 22, (255, 120, 150), center=True)
        if self.buff > 0:
            pygame.draw.circle(s, (255, 190, 80), (int(x), int(y - h / 2)), int(26 * k), 1)


PET_CLASSES = {"paco": Paco, "zeed": Zeed, "lucky": Lucky}
