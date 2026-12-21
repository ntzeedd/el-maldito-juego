"""Entidades: efectos, proyectiles, drops, Jugador (maquina de estados de ataque), Mobs y Jefe."""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G
from .settings import S
from .rig import rig, draw_rig, Pose
from .gear import hero_rig, ring_color, glow_color


# =====================================================================  HELPERS DE ANIMACION
def ease_out(k, p=3):
    return 1 - (1 - clamp(k, 0, 1)) ** p


def smooth(k):
    k = clamp(k, 0, 1)
    return k * k * (3 - 2 * k)


def ang_lerp(a, b, k):
    """Interpola angulos en grados por el camino corto."""
    d = (b - a + 180) % 360 - 180
    return a + d * k


def walk_legs(P, gait, amp, art, face):
    """Ciclo de caminata: cada pierna avanza/retrocede y se LEVANTA solo mientras va hacia adelante;
    el cuerpo baja 1 px en el apoyo. amp (0..1) entra y sale suave al arrancar y frenar."""
    stride, lift = 1.4 * art * amp, 1.2 * art * amp
    P.lx = math.sin(gait) * stride * face
    P.ly = -max(0.0, math.cos(gait)) * lift
    P.rx = -P.lx
    P.ry = -max(0.0, -math.cos(gait)) * lift
    P.bdy = 1.0 if abs(math.sin(gait)) * amp > 0.6 else 0.0


# =====================================================================  EFECTOS
class Fx:
    life = 0.4
    ui = False                 # True = se dibuja por encima de la oscuridad (textos)

    def __init__(self, x, y):
        self.x, self.y, self.t = x, y, 0.0

    def update(self, dt):
        self.t += dt
        return self.t < self.life

    def draw(self, s, ox, oy):
        pass


class Ring(Fx):
    def __init__(self, x, y, radius, color, life=0.35, width=4):
        super().__init__(x, y)
        self.radius, self.color, self.life, self.width = radius, color, life, width

    def draw(self, s, ox, oy):
        k = self.t / self.life
        r = max(2, int(self.radius * k))
        a = int(255 * (1 - k))
        surf = pygame.Surface((r * 2 + 8, r * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(surf, (*self.color, a), (r + 4, r + 4), r, max(2, int(self.width)))
        s.blit(surf, (self.x - ox - r - 4, self.y - oy - r - 4))


class Bolt(Fx):
    life = 0.2

    def __init__(self, x, y, x2, y2):
        super().__init__(x, y)
        self.pts = [(x + (x2 - x) * i / 6 + (random.uniform(-9, 9) if 0 < i < 6 else 0),
                     y + (y2 - y) * i / 6 + (random.uniform(-9, 9) if 0 < i < 6 else 0)) for i in range(7)]

    def draw(self, s, ox, oy):
        pts = [(px - ox, py - oy) for px, py in self.pts]
        pygame.draw.lines(s, (150, 230, 255), False, pts, 3)
        pygame.draw.lines(s, (255, 255, 255), False, pts, 2)


class Trail(Fx):
    """Estela de un golpe de arma: arco que se desvanece. Critico = dorado y mas ancho."""
    life = 0.2

    def __init__(self, x, y, a0, a1, radius, crit):
        super().__init__(x, y)
        self.a0, self.a1, self.radius, self.crit = a0, a1, radius, crit

    def draw(self, s, ox, oy):
        k = self.t / self.life
        sweep = self.a0 + (self.a1 - self.a0) * min(1.0, k * 2.2)
        col = (255, 210, 70) if self.crit else (215, 235, 255)
        th = 0.6 if self.crit else 0.4
        n = 18
        outer, inner = [], []
        for i in range(n + 1):
            f = i / n
            a = self.a0 + (sweep - self.a0) * f
            outer.append((self.x - ox + math.cos(a) * self.radius, self.y - oy + math.sin(a) * self.radius))
            inner.append((self.x - ox + math.cos(a) * self.radius * (1 - th * f), self.y - oy + math.sin(a) * self.radius * (1 - th * f)))
        poly = outer + inner[::-1]
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        x0, y0 = int(min(xs)) - 2, int(min(ys)) - 2
        surf = pygame.Surface((int(max(xs)) - x0 + 4, int(max(ys)) - y0 + 4), pygame.SRCALPHA)
        pygame.draw.polygon(surf, (*col, int(210 * (1 - k))), [(px - x0, py - y0) for px, py in poly])
        s.blit(surf, (x0, y0))


class Impact(Fx):
    """Destello de impacto en el PUNTO de contacto: estrella de 4 puntas + anillo. Critico = dorado y mas grande."""
    life = 0.12

    def __init__(self, x, y, color=(255, 255, 255), size=12, angle=0.0):
        super().__init__(x, y)
        self.color, self.size, self.angle = color, size, angle

    def draw(self, s, ox, oy):
        k = self.t / self.life
        x, y = self.x - ox, self.y - oy
        n = self.size * (0.6 + 0.8 * k)
        th = max(2, int(4 * (1 - k)))
        for i in range(4):
            a = self.angle + i * math.pi / 2
            pygame.draw.line(s, self.color, (x, y), (x + math.cos(a) * n, y + math.sin(a) * n), th)
        if k < 0.5:
            pygame.draw.circle(s, (255, 255, 255), (round(x), round(y)), max(2, int(self.size * 0.35 * (1 - k * 2))))
        pygame.draw.circle(s, self.color, (round(x), round(y)), max(2, int(self.size * (0.4 + 1.1 * k))), 2)


def body_y(e):
    """Altura del centro del cuerpo de una entidad (para efectos): la colision es en el suelo (e.x, e.y)."""
    return e.y - getattr(e, "vis_h", e.r * 2) * 0.5


class DmgText(Fx):
    ui = True
    def __init__(self, x, y, amount, crit, color=None):
        super().__init__(x + random.uniform(-10, 10), y - 24)
        self.txt = ("%d!" % round(amount)) if crit else str(int(round(amount))) if isinstance(amount, (int, float)) else str(amount)
        self.crit = crit
        self.life = 0.8
        self.color = color or ((255, 215, 60) if crit else (255, 255, 255))

    def draw(self, s, ox, oy):
        k = self.t / self.life
        y = self.y - oy - k * (44 if self.crit else 28)
        text(s, self.txt, self.x - ox, y, 30 if self.crit else 20, self.color, center=True, outline=True, bold=True)


class Spark(Fx):
    def __init__(self, x, y, color, speed=80, life=0.45, size=3):
        super().__init__(x, y)
        a = random.uniform(0, TAU)
        sp = random.uniform(0.3, 1) * speed
        self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp
        self.color, self.life, self.size = color, life, size

    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        self.vx *= 0.92; self.vy *= 0.92
        return super().update(dt)

    def draw(self, s, ox, oy):
        sz = max(2, int(self.size * (1 - self.t / self.life)))
        pygame.draw.rect(s, self.color, (self.x - ox, self.y - oy, sz, sz))


class PowerOrb(Fx):
    """ROBO DE PODERES: chispa de poder que sale del heroe y viaja en curva hasta la boca del jefe (que la absorbe).
    Si lleva texto (nombre de una habilidad), el nombre viaja con ella y se apaga al llegar."""

    def __init__(self, x, y, tx, ty, color, delay=0.0, label=None, dur=1.1):
        super().__init__(x, y)
        self.x0, self.y0, self.tx, self.ty = x, y, tx, ty
        self.color, self.delay, self.label, self.dur = color, delay, label, dur
        self.life = delay + dur
        self.bend = random.uniform(-160, 160)
        self.trail = []

    def update(self, dt):
        self.t += dt
        k = (self.t - self.delay) / self.dur
        if 0 <= k <= 1:
            e = k * k                                                   # acelera al ser absorbida
            nx_, ny_ = norm(-(self.ty - self.y0), self.tx - self.x0)
            b = math.sin(k * math.pi) * self.bend
            self.x = self.x0 + (self.tx - self.x0) * e + nx_ * b
            self.y = self.y0 + (self.ty - self.y0) * e + ny_ * b - math.sin(k * math.pi) * 60
            self.trail = ([(self.x, self.y)] + self.trail)[:6]
        return self.t < self.life

    def draw(self, s, ox, oy):
        if self.t < self.delay:
            return
        for i, (tx, ty) in enumerate(self.trail):
            sz = max(2, 6 - i)
            c = tuple(min(255, v + 40 * (i == 0)) for v in self.color)
            pygame.draw.rect(s, c, (int(tx - ox) // 2 * 2 - sz // 2, int(ty - oy) // 2 * 2 - sz // 2, sz, sz))
        if self.label:
            k = (self.t - self.delay) / self.dur
            if k < 0.85:
                ptext(s, self.label, self.x - ox, self.y - oy - 18, self.color, center=True)


class AfterImage(Fx):
    """Estela del dash: copia semitransparente del sprite que se desvanece."""
    life = 0.28

    def __init__(self, x, y, rel, h, flip, tint, color=(150, 190, 255), surf=None):
        super().__init__(x, y)
        self.rel, self.h, self.flip, self.tint, self.color = rel, h, flip, tint, color
        base = fx_surface(surf, "white") if surf is not None else fx_img(rel, h, flip, "white", tint)
        self.c = base.copy()
        self.c.fill((*color, 255), special_flags=pygame.BLEND_RGBA_MULT)   # se colorea UNA vez, no por frame

    def draw(self, s, ox, oy):
        k = self.t / self.life
        self.c.set_alpha(int(150 * (1 - k)))
        s.blit(self.c, (round(self.x - ox - self.c.get_width() / 2), round(self.y - oy - self.c.get_height() + 6)))


class Ghost(Fx):
    """Cadaver que se desvanece: el mob se encoge, sube y se apaga (en vez de desaparecer de golpe)."""
    life = 0.45

    def __init__(self, x, y, rel, h, flip, surf=None):
        super().__init__(x, y)
        self.rel, self.h, self.flip = rel, h, flip
        self.wh = fx_surface(surf, "white") if surf is not None else None
        self.dk = fx_surface(surf, "dark") if surf is not None else None

    def draw(self, s, ox, oy):
        k = self.t / self.life
        if self.wh is not None:
            sp = self.wh if k < 0.25 else self.dk
        else:
            sp = fx_img(self.rel, self.h, self.flip, "white" if k < 0.25 else "dark")
        w = max(2, int(sp.get_width() * (1 - 0.5 * k)))
        hh = max(2, int(sp.get_height() * (1 - 0.7 * k)))
        c = pygame.transform.scale(sp, (w, hh))
        c.set_alpha(int(255 * (1 - k)))
        s.blit(c, (self.x - ox - w / 2, self.y - oy - hh + 6 - 10 * k))


class Debris(Fx):
    """Escombro de roca: sale disparado, cae con gravedad, rebota y se apaga. En la rejilla de pixel (2-6 px)."""
    life = 1.4

    def __init__(self, x, y, sp=260, col=None):
        super().__init__(x, y)
        a = random.uniform(0, TAU)
        v = random.uniform(sp * 0.3, sp)
        self.vx, self.vy = math.cos(a) * v, math.sin(a) * v * 0.55
        self.z, self.vz = 0.0, -random.uniform(160, 380)
        self.size = random.choice((2, 4, 4, 6))
        self.col = col or random.choice(((92, 74, 60), (120, 100, 80), (70, 56, 48), (150, 130, 104)))

    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        self.z += self.vz * dt; self.vz += 900 * dt
        if self.z > 0:
            self.z, self.vz = 0.0, -self.vz * 0.3
            self.vx *= 0.6; self.vy *= 0.6
        return super().update(dt)

    def draw(self, s, ox, oy):
        k = self.t / self.life
        if k > 0.8 and int(self.t * 20) % 2:
            return
        x, y = round(self.x - ox), round(self.y - oy)
        shadow(s, x - self.size / 2, y - 1, self.size + 2, 3, 90)
        top = y + round(self.z) - self.size
        pygame.draw.rect(s, (24, 18, 18), (x - self.size // 2 - 1, top - 1, self.size + 2, self.size + 2))
        pygame.draw.rect(s, self.col, (x - self.size // 2, top, self.size, self.size))


class Shard(Fx):
    """Esquirla de hielo (Nova del Mago): linea que sale disparada y se apaga."""
    life = 0.45

    def __init__(self, x, y, a, sp=260, col=(190, 235, 255)):
        super().__init__(x, y)
        self.a, self.sp, self.col = a, sp, col

    def update(self, dt):
        self.x += math.cos(self.a) * self.sp * dt; self.y += math.sin(self.a) * self.sp * dt
        self.sp *= 0.9
        return super().update(dt)

    def draw(self, s, ox, oy):
        k = self.t / self.life
        L = 10 * (1 - k) + 3
        x, y = self.x - ox, self.y - oy
        ex, ey = x - math.cos(self.a) * L, y - math.sin(self.a) * L
        pygame.draw.line(s, (90, 150, 220), (ex, ey + 1), (x, y + 1), 3)
        pygame.draw.line(s, self.col, (ex, ey), (x, y), 2)
        s.set_at((round(x), round(y)), (255, 255, 255)) if 0 <= x < s.get_width() and 0 <= y < s.get_height() else None


class Leaf(Fx):
    """Hojita / chispa de curacion que sube girando (Druida)."""
    life = 1.0

    def __init__(self, x, y, col=(120, 230, 110)):
        super().__init__(x, y)
        self.col, self.ph = col, random.uniform(0, TAU)
        self.vy = random.uniform(-60, -30)

    def update(self, dt):
        self.y += self.vy * dt
        self.x += math.sin(self.t * 6 + self.ph) * 30 * dt
        return super().update(dt)

    def draw(self, s, ox, oy):
        k = self.t / self.life
        if k > 0.85 and int(self.t * 30) % 2:
            return
        x, y = round(self.x - ox), round(self.y - oy)
        w_ = 1 + int(2 * abs(math.sin(self.t * 8 + self.ph)))
        pygame.draw.rect(s, (40, 110, 40), (x - w_, y - 1, w_ * 2 + 1, 4))
        pygame.draw.rect(s, self.col, (x - w_ + 1, y - 1, max(1, w_ * 2 - 1), 3))


class Banner(Fx):
    """Nombre de la habilidad que salta sobre el heroe al usarla."""
    life = 1.0
    ui = True

    def __init__(self, x, y, txt, col):
        super().__init__(x, y)
        self.txt, self.col = txt, col

    def draw(self, s, ox, oy):
        k = self.t / self.life
        sc = 1.0 + 0.4 * max(0.0, 0.15 - self.t) / 0.15
        y = self.y - oy - 30 * ease_out(min(1, k * 2), 2)
        if k > 0.75 and int(self.t * 24) % 2:
            return
        ptext(s, self.txt, self.x - ox, y, self.col, scale=4 if sc > 1.2 else PX, center=True)   # letra de pixel


class Shatter(Fx):
    """Muerte "juicy": el ultimo frame del enemigo se parte en trozos de pixel art que saltan, caen y se apagan."""
    life = 0.7

    def __init__(self, x, y, surf, facing=1):
        super().__init__(x, y)
        self.parts = []
        if surf is None:
            return
        fw, fh = surf.get_size()
        sz = 9 if S.quality > 0 else 14
        for py in range(0, fh, sz):
            for px in range(0, fw, sz):
                r = pygame.Rect(px, py, min(sz, fw - px), min(sz, fh - py)) if hasattr(pygame, "Rect") else (px, py, min(sz, fw - px), min(sz, fh - py))
                piece = surf.subsurface(r).copy()
                if piece.get_bounding_rect().w == 0:
                    continue
                cx, cy = px + sz / 2 - fw / 2, py + sz / 2 - fh
                a = math.atan2(cy + fh * 0.5, cx) if (cx or cy) else -1.57
                v = random.uniform(60, 170)
                self.parts.append([x - fw / 2 + px, y - fh + 6 + py, math.cos(a) * v + random.uniform(-30, 30),
                                   math.sin(a) * v - random.uniform(80, 170), piece])
        random.shuffle(self.parts)
        del self.parts[40:]

    def update(self, dt):
        for p in self.parts:
            p[0] += p[2] * dt; p[1] += p[3] * dt
            p[3] += 520 * dt
            p[2] *= 0.98
        return super().update(dt)

    def draw(self, s, ox, oy):
        k = self.t / self.life
        a = 255 if k < 0.55 else int(255 * (1 - (k - 0.55) / 0.45))
        for px, py, _, _, piece in self.parts:
            piece.set_alpha(a)
            s.blit(piece, (round(px - ox), round(py - oy)))


class Mote(Fx):
    """Particula de ambiente (polvo, polen, luciernaga, brasa) que deriva suavemente."""
    def __init__(self, x, y, color, life=3.0, size=2, rise=-8.0):
        super().__init__(x, y)
        self.color, self.life, self.size, self.rise = color, life, size, rise
        self.ph = random.uniform(0, 6)

    def update(self, dt):
        self.x += math.sin(self.t * 1.3 + self.ph) * 10 * dt
        self.y += self.rise * dt
        return super().update(dt)

    def draw(self, s, ox, oy):
        k = self.t / self.life
        a = min(1.0, k * 4, (1 - k) * 2)
        c = tuple(int(v * a) for v in self.color)            # se apaga hacia negro: sin superficies alpha por particula
        pygame.draw.rect(s, c, (self.x - ox, self.y - oy, max(2, self.size), max(2, self.size)))


_dots = {}


def _dot(r, col, a):
    key = (r, col, a)
    d = _dots.get(key)
    if d is None:
        d = _dots[key] = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(d, (*col, a), (r + 1, r + 1), r)
    return d


class Puff(Fx):
    """Nubecita de polvo (pasos, dash, aterrizajes)."""
    life = 0.35

    def __init__(self, x, y, color=(190, 175, 140)):
        super().__init__(x, y)
        self.color = color
        self.vx, self.vy = random.uniform(-14, 14), random.uniform(-14, -2)

    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        return super().update(dt)

    def draw(self, s, ox, oy):
        k = self.t / self.life
        r = int(2 + 4 * k)
        dot = _dot(r, self.color, int(150 * (1 - k)) // 16 * 16)            # se DESVANECE (cacheado)
        s.blit(dot, (round(self.x - ox - r - 1), round(self.y - oy - r - 1)))


def burst(w, x, y, color, n=10, speed=120, size=3, life=0.5):
    """Chorro de chispas. La cantidad se escala con la calidad grafica (Bajo 30% / Medio 70% / Alto 100%)."""
    for _ in range(max(1, round(n * S.quality_k()))):
        w.fx.append(Spark(x, y, color, speed, life, size))


class Warn(Fx):
    """Telegrafo de ataque enemigo: circulo rojo que se llena."""
    def __init__(self, x, y, radius, life, col=(255, 60, 40)):
        super().__init__(x, y)
        self.radius, self.life, self.col = radius, life, col

    def draw(self, s, ox, oy):
        k = self.t / self.life
        r = int(self.radius)
        c = self.col
        surf = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(surf, (*c, 50), (r + 2, r + 2), r)
        pygame.draw.circle(surf, (*c, 150), (r + 2, r + 2), max(2, int(r * k)))
        pygame.draw.circle(surf, (min(255, c[0] + 30), min(255, c[1] + 30), min(255, c[2] + 20), 220), (r + 2, r + 2), r, 2)
        s.blit(surf, (self.x - ox - r - 2, self.y - oy - r - 2))


# =====================================================================  COMBATE (formulas reales)
_fist_cache = {}


def fist_art():
    """PUÑO cerrado de pixel art (3x3 de arte x PX + contorno = 10x10 px): del tamaño de la mano del heroe (nunca
    como la cabeza): piel con luz arriba-izq., nudillo marcado y contorno oscuro."""
    sp = _fist_cache.get("f")
    if sp is None:
        rows = ("LLM", "MDM", "MMD")
        pal = {"L": (246, 206, 166), "M": (226, 176, 134), "D": (176, 124, 90)}
        a = pygame.Surface((5, 5), pygame.SRCALPHA)
        for yy, r in enumerate(rows):
            for xx, ch in enumerate(r):
                if ch != ".":
                    a.set_at((xx + 1, yy + 1), pal[ch])
        outline_art(a, (18, 16, 21))
        sp = _fist_cache["f"] = px_up(a)
    return sp


def draw_fist(s, piv, aim, jab, alpha=255, k=1):
    """Dibuja el puño en la mano (pivote del rig). jab: -0.35 (recogido) .. 1 (brazo estirado, piña). Devuelve la
    punta (donde pega) en pantalla. Se mueve por pixeles enteros (nitido)."""
    reach = (3 + 12 * max(-0.35, jab)) * k
    fx = piv[0] + math.cos(aim) * reach
    fy = piv[1] + math.sin(aim) * reach * 0.7
    sp = fist_art()
    if k > 1:                                                       # retrato del inventario: x k entero
        sp = pygame.transform.scale(sp, (sp.get_width() * k, sp.get_height() * k))
    if math.cos(aim) < 0:
        sp = pygame.transform.flip(sp, True, False)
    if alpha < 255:
        sp = sp.copy()
        sp.set_alpha(alpha)
    s.blit(sp, (round(fx - sp.get_width() / 2) // 2 * 2, round(fy - sp.get_height() / 2) // 2 * 2))
    if jab > 0.6:                                                   # rayitas de impacto en la punta de la piña
        ex, ey = fx + math.cos(aim) * 7, fy + math.sin(aim) * 5
        for da in (-0.6, 0.0, 0.6):
            a = aim + da
            pygame.draw.line(s, (255, 250, 230), (ex + math.cos(a) * 2, ey + math.sin(a) * 2),
                             (ex + math.cos(a) * 5, ey + math.sin(a) * 5), 2)
    return fx + math.cos(aim) * 5, fy + math.sin(aim) * 4


def roll(is_proj=False):
    crit = random.random() < G.crit_chance()
    a = G.damage() * (G.crit_mult() if crit else 1.0)
    return a * (0.9 if is_proj else 1.0), crit


def hit_enemy(w, target, amount, crit, dx, dy, depth=0, at=None, color=None):
    """TODO ataque del jugador pasa por aqui: dano, numeros, hit-stop, efectos de impacto y perks.
    at = punto de contacto en pantalla-mundo (si no, el centro del cuerpo); color = color del impacto (magia)."""
    if not target.alive:
        return
    p = w.player
    back = False
    if depth == 0 and G.cls == "asesino" and hasattr(target, "facing") and (p.x - target.x) * target.facing < 0:
        amount *= G.back_mult()                               # ASESINO: golpe por la espalda
        back = True
    kn = (1.35 if crit else 1.0) * (G.knock() if depth == 0 else 1.0)    # GUERRERO: derribo
    target.hurt(w, amount, crit, dx * kn, dy * kn)
    if depth == 0 and kn > 1.2 and hasattr(target, "stun"):
        target.stun = max(target.stun, 0.22 * kn)             # mas derribo = aturdido mas tiempo
    if back:
        w.fx.append(DmgText(target.x, body_y(target) - 26, "¡Por la espalda!", False, (255, 120, 220)))
    ls = G.lifesteal()                                        # DRUIDA: robo de vida
    if ls > 0 and depth == 0:
        p.heal(amount * ls)
    by = body_y(target)
    hx, hy = at if at else (target.x - dx * target.r * 0.6, by - dy * target.r * 0.3)
    w.fx.append(DmgText(target.x, by - 6, amount, crit))
    col = (255, 215, 90) if crit else (color or (255, 255, 255))
    if depth == 0:
        w.fx.append(Impact(hx, hy, col, 18 if crit else 12, random.uniform(0, 0.8)))
        if crit:
            w.fx.append(Ring(hx, hy, 34, (255, 215, 90), 0.25, 3))
    # chispas que salen HACIA ATRAS del golpe (direccion del impacto), no en todas direcciones
    for _ in range(max(1, round((9 if crit else 5) * S.quality_k()))):
        sp = Spark(hx, hy, col, 150 if crit else 110, 0.35)
        a = math.atan2(dy, dx) + random.uniform(-0.9, 0.9)
        v = random.uniform(60, 170 if crit else 130)
        sp.vx, sp.vy = math.cos(a) * v, math.sin(a) * v
        w.fx.append(sp)
    sfx("crit" if crit else "hit")
    if depth == 0:
        w.game.hitstop(0.09 if crit else 0.035)
        w.game.shake(5 if crit else 1.5, 0.12)
        G_rage(w, 8)
    f = G.perk("fire")
    if f > 0:
        target.ignite(2.0 + 1.5 * f, 3.0)
        if depth == 0 and G.u("ignite"):                       # Ignicion (carta epica): brasas al pegar
            burst(w, target.x, target.y - 18, (255, 120, 30), 7, 110, 3, 0.45)
    ic = G.perk("ice")                                         # Escarcha (carta epica): ralentiza y escarcha
    if ic > 0 and hasattr(target, "slow_t"):
        target.slow_t = max(target.slow_t, 1.2 + 0.6 * ic)
        if depth == 0:
            burst(w, target.x, target.y - 18, (190, 235, 255), 8, 120, 3, 0.5)
            w.fx.append(Ring(target.x, target.y, 26 + 6 * ic, (150, 220, 255), 0.35, 3))
    if depth > 0:
        return
    l = G.perk("life")
    if l > 0:
        w.player.heal(amount * 0.04 * l)
        if G.u("vamp") and random.random() < 0.5:              # Vampirismo: gotitas que vuelan al heroe
            burst(w, target.x, target.y - 18, (230, 40, 70), 4, 70, 3, 0.4)
    a = G.perk("area")
    if a > 0:
        rad = 45 + 22 * a
        w.fx.append(Ring(target.x, target.y, rad, (255, 140, 50)))
        for e in list(w.enemies):
            if e is not target and e.alive and dist(e.x, e.y, target.x, target.y) <= rad:
                hit_enemy(w, e, amount * 0.5, False, *norm(e.x - target.x, e.y - target.y), depth=1)
    el = G.perk("elec")
    if el > 0:
        cur, seen = target, [target]
        for _ in range(1 + el):
            best, bd = None, 90 + 25 * el
            for e in w.enemies:
                if e.alive and e not in seen and dist(e.x, e.y, cur.x, cur.y) < bd:
                    best, bd = e, dist(e.x, e.y, cur.x, cur.y)
            if not best:
                break
            w.fx.append(Bolt(cur.x, cur.y - 10, best.x, best.y - 10))
            hit_enemy(w, best, amount * 0.4, False, *norm(best.x - cur.x, best.y - cur.y), depth=1)
            seen.append(best)
            cur = best


def G_rage(w, n):
    if G.cls == "guerrero":                                   # la FURIA es del Guerrero; el resto usa su recurso
        w.player.rage = min(100, w.player.rage + n)


# =====================================================================  PROYECTILES
class Proj:
    """Proyectil. (x, y) es su posicion SOBRE EL SUELO (el mismo plano que los pies de todos); `h` es solo la altura
    a la que se dibuja. Asi la colision es coherente en cualquier direccion (360 grados) y a quemarropa.
    La colision es BARRIDA: se prueba el segmento recorrido en el frame, no solo el punto final (no atraviesa a nadie)."""

    def __init__(self, x, y, dx, dy, speed, dmg, friendly, kind="arrow", r=6, life=1.2, crit=False, bounces=0, big=1.0,
                 h=0.0, origin=None):
        self.x, self.y, self.dx, self.dy, self.speed = x, y, dx, dy, speed
        self.dmg, self.friendly, self.kind, self.r, self.life = dmg, friendly, kind, r * big, life
        self.crit, self.bounces, self.big, self.h = crit, bounces, big, h
        self.px, self.py = origin if origin else (x, y)     # inicio del primer barrido (centro del tirador)
        self.alive = True
        self.seen = []
        self.spin = 0.0
        self.trail = []

    def update(self, dt, w):
        if self.px is None:
            self.px, self.py = self.x, self.y
        self.x += self.dx * self.speed * dt
        self.y += self.dy * self.speed * dt
        self.spin += dt * 10
        self.life -= dt
        x0, y0, self.px, self.py = self.px, self.py, None, None
        if self.kind in ("arcane", "arrow", "orb", "fire", "venom") and S.quality_k() > 0.5:
            self.trail.append((self.x, self.y))
            del self.trail[:-6]
        if self.friendly:
            best, bt = None, 1e9
            for e in w.enemies:                                  # el enemigo MAS CERCANO a lo largo del recorrido
                if e.alive and e not in self.seen:
                    d, cx, cy = seg_point_dist(x0, y0, self.x, self.y, e.x, e.y)
                    if d <= e.r + self.r + 3:
                        t = dist(x0, y0, cx, cy)
                        if t < bt:
                            best, bt, hit_at = e, t, (cx, cy)
            if best is not None:
                e = best
                self.seen.append(e)
                col = (190, 140, 255) if self.kind == "arcane" else ((150, 240, 90) if self.kind == "venom" else None)
                hx, hy = hit_at
                if self.kind == "venom":                         # salpicadura de veneno al impactar
                    burst(w, hx, hy - self.h, (132, 232, 70), 8, 120, 2, 0.35)
                if self.kind == "fire":                          # BOLA DE FUEGO: estalla en area
                    self.x, self.y = hx, hy
                    self.explode(w, e)
                    return
                hit_enemy(w, e, self.dmg, self.crit, self.dx, self.dy, at=(hx, hy - self.h), color=col)
                if self.kind == "arcane":                       # MAGO: la esfera explota y dana alrededor
                    rad = G.aoe_radius()
                    w.fx.append(Ring(hx, hy - self.h, rad, (190, 140, 255), 0.25, 3))
                    for o in w.enemies:
                        if o is not e and o.alive and dist(o.x, o.y, hx, hy) <= rad + o.r:
                            hit_enemy(w, o, self.dmg * 0.35, False, *norm(o.x - hx, o.y - hy), depth=1, color=(190, 140, 255))
                if self.bounces > 0:
                    self.bounces -= 1
                    nb, bd = None, 230
                    for o in w.enemies:
                        if o.alive and o not in self.seen and dist(o.x, o.y, self.x, self.y) < bd:
                            nb, bd = o, dist(o.x, o.y, self.x, self.y)
                    if nb:
                        self.x, self.y = hx, hy
                        self.dx, self.dy = norm(nb.x - hx, nb.y - hy)
                        self.life = 0.8
                        return
                self.alive = False
                return
        else:
            p = w.player
            if p.alive:
                d, cx, cy = seg_point_dist(x0, y0, self.x, self.y, p.x, p.y)
                if d < p.r + self.r:
                    if hasattr(p, "mirror_on") and p.mirror_on() and p.inv <= 0:
                        p.reflect_proj(w, self)                  # ESPEJITO REBOTADOR
                        return
                    p.hurt(w, self.dmg, self.dx, self.dy, getattr(self, "owner", None))
                    if self.kind == "sand":                      # arena a los ojos: la vista se nubla un rato
                        p.blind_t = 2.2
                    self.alive = False
                    return
        if self.life <= 0 or (not getattr(w, "proj_free", False) and w.blocked(self.x, self.y, 3)):
            if self.friendly and self.kind == "fire":
                self.explode(w, None)
                return
            if self.friendly and self.kind == "arcane":
                burst(w, self.x, self.y - self.h, (190, 140, 255), 5, 70, 2, 0.25)
            self.alive = False

    def explode(self, w, first):
        """Bola de fuego del Mago: explosion de 95 px, daño completo al golpeado y 60% alrededor, y quemadura."""
        self.alive = False
        R = 95
        for e in w.enemies:
            if e.alive and not getattr(e, "held", False) and dist(e.x, e.y, self.x, self.y) <= R + e.r:
                k = 1.0 if e is first else 0.6
                hit_enemy(w, e, self.dmg * k, self.crit and e is first, *norm(e.x - self.x, e.y - self.y),
                          depth=0 if e is first else 1, color=(255, 140, 50))
                if e.alive and hasattr(e, "ignite"):
                    e.ignite(G.damage(True) * 0.6 + 3, 3.0)
        w.fx.append(Ring(self.x, self.y - self.h, R, (255, 150, 50), 0.4, 7))
        w.fx.append(Ring(self.x, self.y - self.h, R * 0.6, (255, 240, 170), 0.25, 4))
        burst(w, self.x, self.y - self.h, (255, 140, 40), 26, 260, 4, 0.7)
        burst(w, self.x, self.y - self.h, (255, 230, 140), 12, 160, 3, 0.4)
        for _ in range(8):
            pf = Puff(self.x + random.uniform(-30, 30), self.y - random.uniform(0, 20), (70, 50, 40))
            pf.vy = -random.uniform(30, 70)
            w.fx.append(pf)
        w.game.shake(7, 0.25)
        w.game.hitstop(0.05)
        sfx("quake")

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy - self.h
        k = self.big
        if self.h > 4:                                                   # sombra en el suelo: se lee la trayectoria
            shadow(s, x - 4 * k, self.y - oy - 2, 8 * k, 4)
        if self.kind == "shuriken":                                      # estrella de 4 puntas que gira (pixel)
            fr = int(pygame.time.get_ticks() / 50) % 2
            s.blit(shuriken_sprite(fr), (round(x) - 7 * PX // 2 - 1, round(y) - 7 * PX // 2 - 1))
            return
        if self.kind == "fire":                                          # bola de fuego: nucleo + llamas + estela
            t = pygame.time.get_ticks() / 1000.0
            for i, (tx, ty) in enumerate(self.trail[:-1]):
                rr = 3 + i
                pygame.draw.circle(s, (200, 70, 20), (round(tx - ox), round(ty - oy - self.h)), rr)
            for i in range(6):
                a = t * 12 + i * TAU / 6
                pygame.draw.circle(s, (255, 120, 30), (round(x + math.cos(a) * 7 - self.dx * 4), round(y + math.sin(a) * 7 - self.dy * 4)), 5)
            pygame.draw.circle(s, (255, 170, 50), (round(x), round(y)), 11)
            pygame.draw.circle(s, (255, 240, 170), (round(x), round(y)), 6)
            return
        if self.kind == "venom":                                         # #11 gota de veneno (pixel) con estela de gotitas
            for i, (tx, ty) in enumerate(self.trail[:-1]):
                sz = 2 if i < 3 else 4
                pygame.draw.rect(s, VENOM_D if i % 2 else VENOM, (round(tx - ox) // 2 * 2, round(ty - oy - self.h) // 2 * 2, sz, sz))
            bx, by = round(x) // 2 * 2, round(y) // 2 * 2
            pygame.draw.rect(s, SNK_OUT, (bx - 6, by - 4, 12, 8))
            pygame.draw.rect(s, SNK_OUT, (bx - 4, by - 6, 8, 12))
            pygame.draw.rect(s, VENOM_D, (bx - 4, by - 4, 8, 8))
            pygame.draw.rect(s, VENOM, (bx - 4, by - 4, 6, 6))
            pygame.draw.rect(s, VENOM_HI, (bx - 2, by - 4, 2, 2))
            if self.crit:
                pygame.draw.rect(s, (255, 215, 80), (bx - 8, by - 8, 16, 16), 2)
            return
        if self.kind == "arcane":
            n = len(self.trail)
            for i, (tx, ty) in enumerate(self.trail[:-1]):                # estela que se afina
                rr = max(1, int((2 + 4 * i / max(1, n)) * k))
                pygame.draw.circle(s, (120, 70, 200), (round(tx - ox), round(ty - oy - self.h)), rr)
            pygame.draw.circle(s, (170, 110, 255), (round(x), round(y)), int(7 * k))
            pygame.draw.circle(s, (235, 215, 255), (round(x), round(y)), int(3 * k))
            if self.crit:
                pygame.draw.circle(s, (255, 215, 80), (round(x), round(y)), int(10 * k), 2)
            return
        if self.kind == "arrow":
            ex, ey = x - self.dx * 16 * k, y - self.dy * 16 * k
            pygame.draw.line(s, (225, 200, 150), (ex, ey), (x, y), 2)
            hx, hy = x + self.dx * 6, y + self.dy * 6
            px, py = -self.dy * 3, self.dx * 3
            pygame.draw.polygon(s, (235, 235, 245), [(hx + self.dx * 6, hy + self.dy * 6), (hx + px, hy + py), (hx - px, hy - py)])
        elif self.kind == "orb":
            pygame.draw.circle(s, (170, 110, 255), (int(x), int(y)), int(8 * k))
            pygame.draw.circle(s, (230, 200, 255), (int(x), int(y)), int(4 * k))
        elif self.kind == "tree":
            from .world import make_tree                     # import tardio (world importa entities)
            im = make_tree(2, 60, "verde")
            r_ = pygame.transform.rotate(im, math.degrees(self.spin))
            s.blit(r_, (x - r_.get_width() / 2, y - r_.get_height() / 2))
        elif self.kind == "tent":
            pygame.draw.circle(s, (60, 200, 150), (int(x), int(y)), int(self.r))
        elif self.kind == "rock":                                         # piedra de honda (pixel, gira)
            fr = int(self.spin) % 2
            pygame.draw.rect(s, (20, 14, 12), (round(x) - 5, round(y) - 5, 10, 10))
            pygame.draw.rect(s, (138, 132, 124), (round(x) - 4, round(y) - 4, 8, 8))
            pygame.draw.rect(s, (186, 180, 170), (round(x) - 4 + fr * 4, round(y) - 4, 4, 4))
        elif self.kind == "sand":                                         # punado de arena a los ojos (Gigante)
            for i in range(7):
                a_ = self.spin + i * 0.9
                pygame.draw.rect(s, (226, 200, 140) if i % 2 else (196, 168, 110),
                                 (round(x + math.cos(a_) * 7 * k) // 2 * 2, round(y + math.sin(a_) * 5 * k) // 2 * 2, 4, 4))
        elif self.kind == "anvil":                                        # yunque arrojado (Gigante)
            pygame.draw.rect(s, (16, 14, 18), (round(x) - 15, round(y) - 11, 30, 22))
            pygame.draw.rect(s, (92, 96, 108), (round(x) - 13, round(y) - 9, 26, 8))
            pygame.draw.rect(s, (60, 62, 72), (round(x) - 7, round(y) - 1, 14, 8))
            pygame.draw.rect(s, (150, 156, 170), (round(x) - 13, round(y) - 9, 26, 2))
        else:
            pygame.draw.circle(s, (255, 120, 60), (int(x), int(y)), int(7 * k))
        if self.crit and self.friendly:
            pygame.draw.circle(s, (255, 215, 80), (int(x), int(y)), int(10 * k), 2)


class FallingArrow:
    """Flecha de la Lluvia de flechas: cae desde el cielo sobre (x, y) con su sombra creciendo; al tocar el suelo hace
    dano en un radio chico, levanta polvo y deja la flecha clavada un instante."""
    kind = "fall"
    friendly = True
    crit = False
    parryable = False
    r = 8                     # radio (lo usa la perla de Tentass al chocar con proyectiles del heroe)

    def __init__(self, x, y, delay, dmg, crit):
        self.x, self.y, self.delay, self.dmg, self.crit = x, y, delay, dmg, crit
        self.z = 260.0
        self.h = 0
        self.alive = True
        self.stuck = 0.0

    def update(self, dt, w):
        if self.delay > 0:
            self.delay -= dt
            return
        if self.stuck > 0:
            self.stuck -= dt
            if self.stuck <= 0:
                self.alive = False
            return
        self.z -= 900 * dt
        if self.z <= 0:
            self.z = 0
            self.stuck = 0.35
            for e in w.enemies:
                if e.alive and dist(e.x, e.y, self.x, self.y) < 26 + e.r:
                    hit_enemy(w, e, self.dmg, self.crit, *norm(e.x - self.x, e.y - self.y), depth=1)
            if S.quality_k() > 0.5:
                for _ in range(2):
                    w.fx.append(Puff(self.x + random.uniform(-5, 5), self.y))
            w.fx.append(Spark(self.x, self.y - 2, (255, 230, 170), 70, 0.25, 2))

    def draw(self, s, ox, oy):
        if self.delay > 0:
            return
        x, y = self.x - ox, self.y - oy
        k = 1 - self.z / 260.0
        sw = 4 + 8 * k
        shadow(s, x - sw / 2, y - 2, sw, 4)
        top = y - self.z
        pygame.draw.line(s, (60, 40, 20), (x + 1, top - 22), (x + 1, top), 2)
        pygame.draw.line(s, (225, 200, 150), (x, top - 22), (x, top), 2)
        pygame.draw.polygon(s, (235, 235, 245), [(x, top + 5), (x - 3, top - 1), (x + 3, top - 1)])
        pygame.draw.line(s, (220, 60, 60), (x - 3, top - 22), (x + 3, top - 22), 2)


# =====================================================================  DROPS
class Drop:
    """Botin en el suelo estilo Minecraft: salta al aparecer, flota arriba/abajo, GIRA (efecto 3D: se achica en X y se
    da vuelta), tiene sombra que se encoge con la altura, brillo segun rareza y un iman que lo lleva al jugador.
    what = "gold" | "xp" | id de item."""

    def __init__(self, x, y, what, n=1):
        self.x, self.y, self.what, self.n = x, y, what, n
        self.t = random.uniform(0, 6)
        a = random.uniform(0, TAU)
        sp = random.uniform(30, 90) if what != "xp" else random.uniform(40, 120)
        self.vx, self.vy = math.cos(a) * sp, math.sin(a) * sp * 0.6     # salto de salida con dispersion
        self.vz = -random.uniform(150, 210)
        self.z = 0.0
        self.alive = True
        self.age = 0.0
        self.spin = random.uniform(0, TAU)
        self.landed = False

    def glow_col(self):
        if self.what in ("gold", "xp"):
            return (255, 210, 90)
        r = D.item(self.what)["r"]
        return {"raro": (110, 170, 255), "epico": (200, 120, 255), "legendario": (255, 170, 40)}.get(r, (255, 235, 200))

    def update(self, dt, w):
        self.t += dt
        self.age += dt
        self.spin += dt * (5.0 if self.what == "gold" else 2.4)
        if not self.landed:                                   # arco de salida con rebote
            self.x += self.vx * dt; self.y += self.vy * dt
            self.z += self.vz * dt
            self.vz += 620 * dt
            if self.z >= 0:
                self.z = 0.0
                if self.vz > 120:
                    self.vz *= -0.35                         # pequeno rebote
                    self.vx *= 0.5; self.vy *= 0.5
                else:
                    self.landed, self.vz = True, 0.0
        p = w.player
        d = dist(p.x, p.y, self.x, self.y)
        mag = 120 if self.what == "xp" else 85
        if self.age > 0.45 and d < mag:                       # iman: acelera cuanto mas cerca
            nx, ny = norm(p.x - self.x, p.y - self.y)
            v = (420 if self.what == "xp" else 300) * (1.2 - d / mag)
            self.x += nx * v * dt; self.y += ny * v * dt
        if self.age > 0.45 and d < 18:
            self.pick(w, p)

    def pick(self, w, p):
        self.alive = False
        col = self.glow_col()
        burst(w, self.x, self.y - 12, col, 7, 80, 2, 0.35)
        if self.what == "gold":
            G.gold += self.n
            sfx("coin")
            w.fx.append(DmgText(p.x, p.y - 30, "+%d oro" % self.n, False, (255, 215, 60)))
        elif self.what == "xp":
            w.game.gain_xp(self.n)
            sfx("ui")
        else:
            G.give(self.what, self.n)
            w.game.notify("+ " + D.item_name(self.what), self.what)
            w.fx.append(Ring(p.x, p.y - 20, 30, col, 0.3, 2))
            sfx("coin")

    def icon(self, h):
        from .icons import icon as icon_of                   # TODOS los objetos tienen icono (icons.py)
        return icon_of(self.what, h)

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        hover = 10 + math.sin(self.t * 3.2) * 3                   # flota arriba y abajo
        top = y - hover + self.z
        lift = clamp(-self.z / 40.0, 0, 1)
        sw = (14 if self.what != "xp" else 9) * (1 - 0.4 * lift) * (0.9 + 0.1 * math.sin(self.t * 3.2))
        shadow(s, round(x - sw / 2), round(y - 2), round(sw), 5)
        if self.what == "gold":                                  # moneda: giro 3D (ancho = |cos|), canto oscuro, brillo
            c = math.cos(self.spin)
            wd = max(2, int(12 * abs(c)))
            r_ = (round(x - wd / 2), round(top - 6), wd, 12)
            pygame.draw.ellipse(s, (120, 76, 10), (r_[0] - 1, r_[1] - 1, r_[2] + 2, r_[3] + 2))
            pygame.draw.ellipse(s, (232, 176, 40) if c > 0 else (210, 150, 30), r_)
            if wd > 5:
                pygame.draw.ellipse(s, (255, 226, 110), (r_[0] + 2, r_[1] + 2, max(1, wd - 5), 7))
                pygame.draw.line(s, (180, 120, 20), (round(x), r_[1] + 3), (round(x), r_[1] + 8))
            if int(self.t * 3) % 4 == 0:
                s.set_at((round(x - wd / 4), round(top - 4)), (255, 255, 255))
        elif self.what == "xp":                                  # orbe de experiencia: late y cambia de verde a amarillo
            k = 0.5 + 0.5 * math.sin(self.t * 8)
            col = (int(140 + 100 * k), 255, int(80 + 40 * (1 - k)))
            r_ = 4 + int(k * 1.5)
            pygame.draw.circle(s, (40, 90, 20), (round(x), round(top)), r_ + 1)
            pygame.draw.circle(s, col, (round(x), round(top)), r_)
            pygame.draw.circle(s, (255, 255, 230), (round(x - 1), round(top - 1)), 2)
        else:
            col = self.glow_col()
            rare = D.item(self.what)["r"]
            if rare:                                             # haz de luz vertical segun rareza
                beam = beam_surf(col)
                beam.set_alpha(int(110 + 50 * math.sin(self.t * 4)))
                s.blit(beam, (round(x - beam.get_width() / 2), round(y - beam.get_height() + 2)))
            ic = self.icon(30)
            c = math.cos(self.spin)                              # giro 3D: se achica y se da vuelta
            wd = max(3, int(ic.get_width() * (0.25 + 0.75 * abs(c))))
            sp = scaled_cached(ic, wd, c < 0)
            s.blit(sp, (round(x - wd / 2), round(top - ic.get_height() / 2 - 4)))


_beam_cache = {}
_scaled_cache = {}


def beam_surf(col):
    b = _beam_cache.get(col)
    if b is None:
        b = pygame.Surface((14, 70), pygame.SRCALPHA)
        for yy in range(70):
            a = int(150 * (yy / 70) ** 1.5)
            pygame.draw.line(b, (*col, a), (3, yy), (10, yy))
            pygame.draw.line(b, (255, 255, 255, a // 2), (6, yy), (7, yy))
        _beam_cache[col] = b
    return b


def scaled_cached(sf, w, flip):
    key = (id(sf), w, flip)
    r = _scaled_cache.get(key)
    if r is None:
        if len(_scaled_cache) > 2000:
            _scaled_cache.clear()
        r = pygame.transform.scale(sf, (w, sf.get_height()))
        if flip:
            r = pygame.transform.flip(r, True, False)
        _scaled_cache[key] = r
    return r


# =====================================================================  JUGADOR
class Player:
    r = 10

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.hp = G.hp if G.hp else G.max_hp()
        self.alive = True
        self.fx_dir = 1
        self.face = (1.0, 0.0)
        self.state = "idle"
        self.st = 0.0
        self.dur = (0.1, 0.1, 0.1)
        self.aim = 0.0
        self.crit = False
        self.amount = 0.0
        self.dash_t = 0.0; self.dash_cd = 0.0; self.inv = 0.0
        self.walk = 0.0
        self.moving = False
        self.rage = 0.0
        self.shield = 0.0; self.invis = 0.0; self.charge = 0.0
        # habilidades nuevas
        self.guard_t = 0.0                   # GUERRERO: Guardia de hierro / Espejito rebotador
        self.buda = 0.0; self.buda_cd = 0.0  # MAGO: Pose Buda
        self.form = None; self.form_t = 0.0  # DRUIDA: None / "rino" / "anaconda"
        self.rino = None; self.rcharge = 0.0; self.rdash = 0.0; self.rspeed = 0.0; self.rdmg = 0.0; self.raim = None
        self.rdir = (1, 0); self.rhit = []
        self.belly = None; self.lunge_t = 0.0
        self.shuriken = D.SHURIKEN_MAX; self.shur_t = 0.0   # ASESINO: stock de shurikens
        self.rain_cd = 0.0                                   # TIRADOR: recarga de la Lluvia de flechas
        self.locked = False
        self.hurt_t = 0.0
        self.noclip = False
        self.trail_t = 0.0; self.step_t = 0.0; self.squash_t = 0.0; self.flip_now = False; self.hit_flash = 0.0
        # --- animacion suave: velocidad interpolada, knockback y pose (escala/inclinacion/desplazamiento) con amortiguacion
        self.mvx = self.mvy = 0.0            # velocidad de caminata suavizada (aceleracion y frenado)
        self.kvx = self.kvy = 0.0            # knockback al recibir dano (decae rapido)
        self.gait = 0.0                      # fase de la caminata (avanza con la velocidad real)
        self.hit_t = 0.0                     # resorte de squash al ser golpeado
        self.stop_t = 0.0                    # "aterrizaje" al frenar
        self.was_moving = False
        self.psx = self.psy = 1.0; self.prot = 0.0; self.pox = self.poy = 0.0
        self.step_i = 0
        self.amp = 0.0                       # intensidad de la caminata (entra y sale suave)
        self.wa = -90.0                      # angulo actual del arma (grados de pantalla)
        self.swish = []                      # estela REAL de la hoja: [(base, punta, edad)] en coords de mundo
        self.pose = Pose()
        self.frame = None
        self.tip_world = None
        # recursos de clase
        self.mana = float(G.mana_max())      # MAGO
        self.ammo = G.ammo_max()             # TIRADOR
        self.reload_t = 0.0
        self.warn_t = 0.0                    # evita repetir "Sin mana" cada frame

    # --- utilidades
    def heal(self, n):
        self.hp = min(G.max_hp(), self.hp + n)

    def hurt(self, w, amount, dx=0, dy=0, src=None):
        if self.inv > 0 or self.locked or not self.alive:
            return
        if random.random() < G.dodge():                          # ESQUIVA (sobre todo Asesino)
            self.inv = 0.25
            w.fx.append(DmgText(self.x, self.y - 40, "¡Esquiva!", False, (140, 230, 255)))
            if self.frame is not None:
                w.fx.append(AfterImage(self.x - (dx or 0) * 10, self.y - (dy or 0) * 10, "", HERO_H, self.flip_now, None,
                                       (140, 230, 255), surf=self.frame))
            sfx("swing")
            return
        if self.mirror_on():                                     # ESPEJITO REBOTADOR: el golpe vuelve al que lo dio
            self.inv = 0.2
            w.fx.append(Ring(self.x, self.y - 26, 40, (230, 245, 255), 0.22, 3))
            if src is not None and getattr(src, "alive", False) and hasattr(src, "hurt"):
                hit_enemy(w, src, amount * 1.5, False, *norm(src.x - self.x, src.y - self.y), depth=1, color=(220, 240, 255))
                w.fx.append(DmgText(self.x, self.y - 58, "¡Rebote!", False, (220, 240, 255)))
            else:
                w.fx.append(DmgText(self.x, self.y - 58, "¡Bloqueo!", False, (220, 240, 255)))
            sfx("crit")
            return
        if self.buda > 0:                                        # MAGO: un golpe corta la meditacion al instante
            self.end_buda(w, "¡Meditación interrumpida!")
        amount *= G.armor_mult()
        if G.cls == "guerrero" and self.guard_t > 0:             # GUARDIA DE HIERRO: resiste 60% y cura 30% de lo absorbido
            ab = amount * 0.6
            amount -= ab
            self.heal(ab * 0.3)
            w.fx.append(DmgText(self.x + 16, self.y - 44, "+%d" % max(1, round(ab * 0.3)), False, (140, 255, 140)))
            w.fx.append(Ring(self.x, self.y - 20, 30, (190, 196, 210), 0.18, 3))
        if self.shield > 0:
            amount *= 0.3
            w.fx.append(Ring(self.x, self.y - 26, 34, (255, 230, 140), 0.18, 3))
            burst(w, self.x - (dx or 0) * 20, self.y - 26 - (dy or 0) * 20, (255, 230, 140), 6, 140, 2, 0.3)
            w.fx.append(DmgText(self.x, self.y - 56, "¡Bloqueo!", False, (255, 230, 140)))
        self.hp -= amount
        self.inv = 0.5
        self.hurt_t = 0.25
        self.hit_flash = 0.1
        self.hit_t = 0.3                                  # squash en resorte
        if dx or dy:                                      # empujon alejandose del golpe
            n = norm(dx, dy)
            self.kvx, self.kvy = n[0] * 260, n[1] * 260
        w.game.vignette()
        burst(w, self.x, self.y - 14, (255, 70, 60), 8, 110, 3, 0.4)
        w.fx.append(DmgText(self.x, self.y - 10, amount, False, (255, 90, 90)))
        w.game.shake(4, 0.15)
        sfx("hurt")
        self.killer = getattr(src, "kind", None) if src is not None else None   # para la pantalla de muerte
        if self.hp <= 0:
            self.hp = 0
            self.alive = False

    # =================================================================  HABILIDADES (Q / X / V)
    # Definidas en data.SKILLS (nombre, coste de furia, descripcion). Cada clase tiene 1 a 3:
    #   GUERRERO  Q Escudo (estado; Q otra vez lo baja)  ·  X Guardia de hierro / Espejito rebotador (si el escudo esta arriba)
    #   MAGO      Q Bola de fuego (explota en area y quema)  ·  X Pose Buda (mana x6.5 hasta 5 s; un golpe la corta)
    #   DRUIDA    Q Rinoceronte (mantener = cargar, soltar = embestir)  ·  X Anaconda (tragar / escupir)  ·  V Avestruz
    #   ASESINO / TIRADOR: su habilidad de siempre en Q.
    COL = {"guerrero": (255, 210, 90), "mago": (150, 210, 255), "druida": (120, 230, 110), "asesino": (190, 110, 255),
           "tirador": (255, 220, 150)}

    def skill(self, w):                     # compatibilidad: la vieja "habilidad de clase" = Habilidad 1
        self.skill_press(w, 1)

    def skill_info(self, n):
        lst = D.SKILLS.get(G.cls, [])
        return lst[n - 1] if 0 < n <= len(lst) else None

    def res(self):
        """Recurso propio de la clase: Furia (guerrero) o la barra de Mana / Aguante (p.mana) para el resto."""
        return self.rage if G.cls == "guerrero" else self.mana

    def skill_cd(self, n):
        """Segundos de recarga que le faltan a la habilidad n (0 = lista)."""
        c = G.cls
        if c == "mago" and n == 2:
            return 0.0 if self.buda > 0 else self.buda_cd
        if c == "tirador" and n == 1:
            return self.rain_cd
        if c == "asesino" and n == 2:
            return 0.0 if self.shuriken > 0 else 1.0 - self.shur_t
        return 0.0

    def skill_ready(self, n):
        """Para el HUD: True si la habilidad n se puede usar ahora."""
        sk = self.skill_info(n)
        if sk is None:
            return False
        if self.skill_cd(n) > 0:
            return False
        if G.cls == "guerrero" and n == 1 and self.shield > 0:
            return True
        if G.cls == "druida" and n == 2 and self.form == "anaconda":
            return True
        return self.res() >= sk[3]

    def pay(self, w, n):
        """Cobra la habilidad con el recurso de la clase (data.SKILL_RES). Avisa si no alcanza."""
        cost = self.skill_info(n)[3]
        if self.res() < cost:
            if self.warn_t <= 0:
                self.warn_t = 0.7
                w.fx.append(DmgText(self.x, self.y - 50, "Falta %s" % D.SKILL_RES[G.cls], False, (255, 150, 120)))
            return False
        if G.cls == "guerrero":
            self.rage -= cost
        else:
            self.mana -= cost
        return True

    def fanfare(self, w, name, col=None, big=True):
        col = col or self.COL.get(G.cls, (255, 255, 255))
        g = w.game
        if big:
            g.hitstop(0.06)
            g.shake(5, 0.22)
            g.pulse(col)
            sfx("boss")
        w.fx.append(Banner(self.x, self.y - 70, name + "!", col))
        self.squash_t = 0.2

    def aim_dir(self, w):
        inp = w.game.inp                                         # cursor de ESTE frame (no el del frame anterior)
        mx, my = inp.mouse[0] + w.cam[0], inp.mouse[1] + w.cam[1]
        my += AIM_H
        dx, dy = mx - self.x, my - self.y
        if dx * dx + dy * dy < 16:
            return self.face
        return norm(dx, dy)

    def skill_press(self, w, n):
        if self.locked or not self.alive or self.skill_info(n) is None:
            return
        c = G.cls
        if c == "guerrero":
            self.sk_shield(w) if n == 1 else self.sk_guard(w)
        elif c == "mago":
            self.sk_fireball(w) if n == 1 else self.sk_buda(w)
        elif c == "druida":
            (self.sk_rhino_start, self.sk_anaconda)[n - 1](w)
        elif c == "asesino" and n == 2:
            self.sk_shuriken(w)
        elif n == 1:
            self.sk_classic(w)

    # ---------- GUERRERO
    def sk_shield(self, w):
        col = self.COL["guerrero"]
        if self.shield > 0:                                    # doble activacion: Q otra vez = bajar el escudo
            self.shield = 0.0
            w.fx.append(DmgText(self.x, self.y - 50, "Escudo abajo", False, (200, 190, 150)))
            sfx("swing")
            return
        if not self.pay(w, 1):
            return
        self.fanfare(w, "Escudo")
        self.shield = 4.0                                      # onda de choque que empuja + burbuja
        w.fx.append(Ring(self.x, self.y - 20, 120, col, 0.4, 8))
        w.fx.append(Ring(self.x, self.y - 20, 70, (255, 255, 255), 0.25, 4))
        for e in w.enemies:
            if e.alive and dist(e.x, e.y, self.x, self.y) < 120:
                hit_enemy(w, e, G.damage() * 0.6, False, *norm(e.x - self.x, e.y - self.y), depth=1)
                e.vx, e.vy = norm(e.x - self.x, e.y - self.y)[0] * 520, norm(e.x - self.x, e.y - self.y)[1] * 520
                e.stun = max(getattr(e, "stun", 0), 0.6)
        burst(w, self.x, self.y - 24, col, 22, 220, 3, 0.6)

    def sk_guard(self, w):
        if self.guard_t > 0:
            return
        if not self.pay(w, 2):
            return
        self.guard_t = 3.0
        if self.shield > 0:
            self.fanfare(w, "Espejito rebotador", (220, 240, 255))
            w.fx.append(Ring(self.x, self.y - 26, 46, (230, 245, 255), 0.4, 4))
        else:
            self.fanfare(w, "Guardia de hierro", (190, 196, 210))
            w.fx.append(Ring(self.x, self.y - 20, 40, (190, 196, 210), 0.35, 5))

    def mirror_on(self):
        return G.cls == "guerrero" and self.guard_t > 0 and self.shield > 0

    def reflect_proj(self, w, pr):
        """ESPEJITO: el proyectil vuelve hacia quien lo disparo (o por donde vino), del lado del heroe y +50% de daño."""
        o = getattr(pr, "owner", None)
        if o is not None and getattr(o, "alive", False):
            pr.dx, pr.dy = norm(o.x - self.x, o.y - self.y)
        else:
            pr.dx, pr.dy = -pr.dx, -pr.dy
        pr.friendly = True
        pr.dmg *= 1.5
        pr.seen = []
        pr.life = max(pr.life, 1.4)
        pr.x, pr.y = self.x + pr.dx * (self.r + pr.r + 4), self.y + pr.dy * (self.r + pr.r + 4)
        pr.px = pr.py = None
        w.fx.append(Ring(self.x, self.y - 26, 40, (230, 245, 255), 0.2, 3))
        w.fx.append(DmgText(self.x, self.y - 58, "¡Rebote!", False, (220, 240, 255)))
        sfx("crit")

    # ---------- MAGO
    def sk_fireball(self, w):
        if not self.pay(w, 1):
            return
        self.fanfare(w, "Bola de fuego", (255, 150, 60), big=False)
        dx, dy = self.aim_dir(w)
        self.aim = math.atan2(dy, dx)
        pr = Proj(self.x + dx * 14, self.y + dy * 14, dx, dy, 340, G.damage(True) * 3.2, True, "fire", 12, 1.6,
                  random.random() < G.crit_chance(), 0, 1.0, h=AIM_H, origin=(self.x, self.y))
        w.projs.append(pr)
        w.game.shake(3, 0.1)
        sfx("shoot")

    def sk_buda(self, w):
        if self.buda > 0:                                      # X otra vez: termina la meditacion
            self.end_buda(w, "")
            return
        if self.buda_cd > 0:
            if self.warn_t <= 0:
                self.warn_t = 0.7
                w.fx.append(DmgText(self.x, self.y - 50, "Pose Buda en %ds" % math.ceil(self.buda_cd), False, (150, 210, 255)))
            return
        self.buda = 5.0
        self.state = "idle"
        self.mvx = self.mvy = 0.0
        self.fanfare(w, "Pose Buda", (150, 210, 255), big=False)
        w.fx.append(Ring(self.x, self.y - 10, 60, (150, 210, 255), 0.5, 3))

    def end_buda(self, w, why):
        if self.buda <= 0:
            return
        self.buda = 0.0
        self.buda_cd = 10.0
        if why:
            w.fx.append(DmgText(self.x, self.y - 56, why, False, (255, 160, 140)))

    # ---------- DRUIDA: transformaciones
    def set_form(self, w, form, secs=0.0):
        if self.form == form:
            return
        if self.form == "anaconda" and self.belly is not None:
            return
        if "anaconda" in (self.form, form):                        # TRANSICION de la serpiente (ver draw_morph)
            self.start_morph(self.form, form)
        self.form = form
        self.form_t = secs
        col = (120, 230, 110)
        for _ in range(int(14 * S.quality_k()) + 4):
            w.fx.append(Leaf(self.x + random.uniform(-20, 20), self.y - random.uniform(0, 40)))
        w.fx.append(Ring(self.x, self.y - 16, 44, col, 0.3, 3))
        burst(w, self.x, self.y - 18, col, 10, 140, 2, 0.4)

    MORPH = 0.42                                                   # duracion de la transicion humano <-> serpiente

    def _form_still(self, form):
        """Cuadro quieto de una forma (para la transicion): el heroe tal cual se vio por ultima vez, o la serpiente."""
        flip = self.face[0] < 0
        if form is None:
            fr = getattr(self, "_human_frame", None) or getattr(self, "frame", None)
            if fr is None:
                fr = img("sprites/heroes/%s.png" % G.cls, HERO_H, flip, G.tint)
            return fr, 6                                           # (superficie, ancla desde abajo)
        return form_sprite(form, 0, flip, idle=True) if form == "anaconda" else form_sprite(form, 0, flip), 4

    def start_morph(self, old, new):
        """Guarda el cuadro de origen y de destino: la figura se APLASTA y se llena de luz verde, y del destello sale la
        otra figura estirandose (en vez de cambiar de golpe de un cuadro al siguiente)."""
        if old is None and getattr(self, "frame", None) is not None:
            self._human_frame = self.frame.copy()                 # como se veia el heroe (equipo, colores, lado)
        self.morph = [self._form_still(old), self._form_still(new), 0.0]     # [origen, destino, tiempo de juego]

    def draw_morph(self, s, x, y, t):
        """Dibuja la transicion. Devuelve False cuando ya termino (y se dibuja la forma normal)."""
        m = getattr(self, "morph", None)
        if m is None:
            return False
        (src, sa), (dst, da), el = m
        k = el / self.MORPH
        if k >= 1.0 or k < 0:
            self.morph = None
            return False
        if k < 0.5:                                                # 1) la figura de origen se aplasta y se ilumina
            a_ = k / 0.5
            surf, anc = src, sa
            sx_, sy_ = 1.0 + 0.30 * a_, 1.0 - 0.70 * a_
            glow = a_
        else:                                                      # 2) la de destino brota del destello y se estira
            b_ = (k - 0.5) / 0.5
            surf, anc = dst, da
            sx_, sy_ = 1.30 - 0.30 * b_, 0.30 + 0.70 * b_
            glow = 1.0 - b_
        w_ = max(PX, int(surf.get_width() * sx_) // PX * PX)
        h_ = max(PX, int(surf.get_height() * sy_) // PX * PX)
        body = pygame.transform.scale(surf, (w_, h_))
        if glow > 0.05:
            lit = fx_surface(body, "white")
            lit.fill((170, 255, 150, 255), special_flags=pygame.BLEND_RGBA_MULT)       # luz verde del druida
            lit.set_alpha(int(255 * min(1.0, glow * 1.2)))
            body = body.copy()
            body.blit(lit, (0, 0))
        shadow(s, x - w_ * 0.4, y - 6, w_ * 0.8, 10)
        s.blit(body, (round(x - w_ / 2) // PX * PX, round(y - h_ + anc) // PX * PX))
        r_ = int(10 + 40 * k)                                      # anillo de pixel que se abre a los pies
        for i in range(16):
            a = i * TAU / 16 + t * 2
            pygame.draw.rect(s, (170, 255, 150), (int(x + math.cos(a) * r_) // PX * PX,
                                                  int(y - 6 + math.sin(a) * r_ * 0.35) // PX * PX, PX, PX))
        return True

    def sk_rhino_start(self, w):
        if self.rino or (self.form == "anaconda" and self.belly is not None):
            return
        if not self.pay(w, 1):
            return
        self.set_form(w, "rino")
        self.rino = "charge"
        self.rcharge = 0.0
        self.raim = self.rhino_aim(w)
        self.state = "idle"
        w.fx.append(Banner(self.x, self.y - 70, "Rinoceronte!", (190, 196, 210)))
        sfx("boss")

    RHINO_AIM_H = 18                                               # centro del cuerpo del rino (sobre los pies)

    def rhino_aim(self, w):
        """Direccion de la embestida: desde el centro del cuerpo del rinoceronte hasta el cursor del mouse."""
        inp = w.game.inp
        mx, my = inp.mouse[0] + w.cam[0], inp.mouse[1] + w.cam[1]
        dx, dy = mx - self.x, my - (self.y - self.RHINO_AIM_H)
        if dx * dx + dy * dy < 16:
            return getattr(self, "raim", None) or self.face
        return norm(dx, dy)

    @staticmethod
    def rhino_reach(k):
        """Distancia que recorre la embestida con carga k (0..1): velocidad x duracion."""
        return (380 + 520 * k) * (0.32 + 0.28 * k)

    def rhino_update(self, dt, w, inp):
        """Carga mientras se mantiene la tecla (hasta 1.5 s); al soltar sale disparado. Devuelve True si controla el movimiento."""
        if self.rino == "charge":
            self.rcharge = min(1.5, self.rcharge + dt)
            self.raim = self.rhino_aim(w)                          # apunta AL CURSOR todo el tiempo que carga
            if random.random() < dt * 14:
                w.fx.append(Puff(self.x - self.face[0] * 18 + random.uniform(-6, 6), self.y))      # escarba el suelo
            if self.rcharge >= 1.5 and int(self.rcharge * 20) % 4 == 0:
                w.game.shake(1.5, 0.05)
            if not inp.a_down("skill"):
                k = self.rcharge / 1.5
                self.rdir = self.rhino_aim(w)                      # sale EXACTAMENTE hacia el cursor
                self.face = self.rdir
                self.rdash = 0.32 + 0.28 * k
                self.rspeed = 380 + 520 * k
                self.rdmg = 100.0 * (1 + k)                        # 100 de daño base, hasta 200 con carga completa
                self.rhit = []
                self.rino = "dash"
                w.game.shake(5 + 6 * k, 0.2)
                w.fx.append(Ring(self.x, self.y - 10, 50 + 40 * k, (210, 210, 220), 0.3, 4))
                sfx("quake")
            return False                                           # cargando: camina lento (lo maneja update)
        if self.rino == "dash":
            self.rdash -= dt
            dx, dy = self.rdir
            px, py = self.x, self.y
            self.mvx, self.mvy = dx * self.rspeed, dy * self.rspeed
            w.move(self, dx * self.rspeed * dt, dy * self.rspeed * dt)
            self.inv = max(self.inv, 0.1)
            if random.random() < dt * 40:
                w.fx.append(Puff(self.x - dx * 20 + random.uniform(-8, 8), self.y + random.uniform(-4, 4)))
            for e in w.enemies:
                if e.alive and e not in self.rhit and not getattr(e, "held", False) and dist(e.x, e.y, self.x, self.y) < e.r + 26:
                    self.rhit.append(e)
                    hit_enemy(w, e, self.rdmg, self.rdmg >= 150, dx, dy, color=(230, 230, 240))
                    if not e.alive and hasattr(e, "t") and getattr(e, "kind", "") not in ("jefe",):
                        w.projs.append(FlyingCorpse(e, dx, dy, self.rspeed))     # sale volando por el aire
                        w.fx.append(DmgText(e.x, e.y - 60, "¡Atropellado!", False, (255, 230, 150)))
                    elif e.alive and getattr(e, "kind", "") not in ("jefe", "kraken"):
                        e.vx, e.vy = dx * 600 + (e.x - self.x) * 3, dy * 600 + (e.y - self.y) * 3
                        e.stun = max(getattr(e, "stun", 0), 0.7)
                    w.game.hitstop(0.04)
            moved = dist(px, py, self.x, self.y)
            if self.rdash <= 0 or moved < self.rspeed * dt * 0.25:     # termino o choco contra algo
                if moved < self.rspeed * dt * 0.25:
                    w.game.shake(8, 0.25)
                    w.fx.append(Ring(self.x + dx * 16, self.y - 10, 40, (255, 255, 255), 0.25, 4))
                    burst(w, self.x + dx * 18, self.y - 14, (200, 190, 170), 12, 160, 3, 0.4)
                self.rino = "end"
                self.form_t = 0.35
            return True
        return False

    def sk_anaconda(self, w):
        if self.rino:
            return
        if self.form == "anaconda":
            if self.belly is not None:
                self.spit(w)
            else:
                self.swallow(w)                                      # sin presa: vuelve a intentar (gratis)
            return
        if not self.pay(w, 2):
            return
        self.set_form(w, "anaconda", 8.0)
        w.fx.append(Banner(self.x, self.y - 70, "Anaconda!", (120, 230, 110)))
        sfx("boss")
        self.swallow(w)

    def swallow(self, w):
        """Se traga entero al enemigo mas cercano DELANTE, si es del tamaño de un orco o menor (no jefes ni monturas)."""
        self.lunge_t = 0.25
        dx, dy = self.aim_dir(w)
        self.face = (dx, dy)
        best, bd = None, 1e9
        for e in w.enemies:
            if not e.alive or getattr(e, "held", False) or not hasattr(e, "t") or e.r > 12:
                continue
            d = dist(e.x, e.y, self.x, self.y)
            if d > e.r + 70:
                continue
            if d > 20 and abs(ang_diff(math.atan2(dy, dx), math.atan2(e.y - self.y, e.x - self.x))) > 1.25:
                continue
            if d < bd:
                best, bd = e, d
        if best is None:
            w.fx.append(DmgText(self.x, self.y - 50, "Nada que tragar", False, (170, 220, 150)))
            sfx("swing")
            return
        e = best
        e.held = True
        e.stun = 0
        self.belly = e
        burst(w, e.x, e.y - 20, (120, 230, 110), 14, 160, 3, 0.4)
        e.x, e.y = -99999, -99999                                   # adentro de la serpiente (fuera del mapa)
        w.fx.append(DmgText(self.x, self.y - 60, "¡Glup!", False, (170, 255, 140)))
        w.game.shake(4, 0.15)
        sfx("hit")

    def spit(self, w):
        e = self.belly
        self.belly = None
        dx, dy = self.aim_dir(w)
        self.face = (dx, dy)
        e.x, e.y = self.x + dx * 26, self.y + dy * 26
        w.projs.append(SpitBody(e, dx, dy))
        w.fx.append(Banner(self.x, self.y - 70, "¡Escupitajo ácido!", (150, 255, 90)))
        burst(w, self.x + dx * 24, self.y - 14, (150, 255, 90), 16, 200, 3, 0.4)
        w.game.shake(5, 0.18)
        sfx("shoot")
        self.form_t = min(self.form_t, 0.5)

    VENOM_CD = 0.42
    VENOM_ANIM = 0.24                                              # solo animacion (no cambia la cadencia: 0.42 s)

    def spit_venom(self, w):
        """#11: transformado en anaconda, el CLICK (o la tecla de ataque) escupe un chorro de VENENO hacia el cursor.
        Sale de la boca (abre la mandibula un instante), daño 85 % del ataque, puede ser critico."""
        dx, dy = self.aim_dir(w)
        self.face = (dx, dy)
        self.venom_cd = self.VENOM_CD
        self.venom_anim = self.VENOM_ANIM                          # latigazo (boca abierta) + recupera: ver draw_form
        sx, sy = self.x + dx * 36, self.y + dy * 10
        pr = Proj(sx, sy, dx, dy, 470, G.damage(True) * 0.85, True, "venom", 6, 0.75,
                  random.random() < G.crit_chance(), 0, 1.0, h=30, origin=(self.x, self.y))
        w.projs.append(pr)
        burst(w, sx, sy - 30, VENOM, 5, 90, 2, 0.25)
        sfx("shoot")

    def digest(self, w):
        """Si se termina la forma con la presa adentro, la digiere: muere (cuenta como baja) y cura un 15%."""
        e = self.belly
        self.belly = None
        e.held = False
        e.x, e.y = self.x, self.y
        hit_enemy(w, e, e.hp + 1, False, 0, 0, depth=1, color=(150, 255, 90))
        self.heal(G.max_hp() * 0.15)
        w.fx.append(DmgText(self.x, self.y - 56, "¡Digerido! +%d" % (G.max_hp() * 0.15), False, (140, 255, 140)))

    # ---------- ASESINO: shurikens (stock de 5, recupera 1 por segundo)
    def sk_shuriken(self, w):
        if self.shuriken <= 0:
            if self.warn_t <= 0:
                self.warn_t = 0.5
                w.fx.append(DmgText(self.x, self.y - 50, "Sin shurikens", False, (200, 180, 255)))
            return
        self.shuriken -= 1
        dx, dy = self.aim_dir(w)
        self.aim = math.atan2(dy, dx)
        self.face = (dx, dy)
        pr = Proj(self.x + dx * 12, self.y + dy * 12, dx, dy, 560, G.damage() * 0.9, True, "shuriken", 6, 1.1,
                  random.random() < G.crit_chance(), 0, 1.0, h=AIM_H, origin=(self.x, self.y))
        w.projs.append(pr)
        self.squash_t = 0.1
        sfx("swing")

    # ---------- ASESINO / TIRADOR (sin cambios)
    def sk_classic(self, w):
        if G.cls == "tirador" and self.rain_cd > 0:                # recarga estricta: no se puede spamear
            if self.warn_t <= 0:
                self.warn_t = 0.6
                w.fx.append(DmgText(self.x, self.y - 50, "Lluvia en %ds" % math.ceil(self.rain_cd), False, (255, 220, 150)))
            return
        if not self.pay(w, 1):
            return
        if G.cls == "tirador":
            self.rain_cd = D.RAIN_CD
        c = G.cls
        col = self.COL[c]
        self.fanfare(w, D.CLASSES[c]["skill"])
        g = w.game
        if c == "asesino":                                     # INVISIBILIDAD: bomba de humo; el 1er golpe es critico x1.5
            self.invis = 3.0
            for _ in range(int(18 * S.quality_k()) + 4):
                pf = Puff(self.x + random.uniform(-16, 16), self.y - random.uniform(0, 34), (70, 50, 90))
                pf.vx, pf.vy = random.uniform(-60, 60), random.uniform(-50, 10)
                pf.life = 0.6
                w.fx.append(pf)
            w.fx.append(Ring(self.x, self.y - 20, 50, col, 0.3, 3))
        elif c == "tirador":                                   # LLUVIA DE FLECHAS: caen del cielo sobre el cursor
            mx, my = g.inp.mouse[0] + w.cam[0], g.inp.mouse[1] + w.cam[1]     # cursor de ESTE frame
            my += AIM_H
            d = dist(self.x, self.y, mx, my)
            if d > 300:
                mx, my = self.x + (mx - self.x) * 300 / d, self.y + (my - self.y) * 300 / d
            w.fx.append(Warn(mx, my, 75, 0.75, (255, 200, 90)))         # zona marcada en dorado
            n = 20
            for i in range(n):
                a = random.uniform(0, TAU); r = math.sqrt(random.random()) * 70
                w.projs.append(FallingArrow(mx + math.cos(a) * r, my + math.sin(a) * r, i * 0.035, G.damage() * 1.0, random.random() < G.crit_chance()))

    def skills_tick(self, dt, w, inp):
        """Timers de las habilidades. Devuelve True si una habilidad controla el movimiento este frame."""
        self.guard_t = max(0.0, self.guard_t - dt)
        self.buda_cd = max(0.0, self.buda_cd - dt)
        self.lunge_t = max(0.0, self.lunge_t - dt)
        if self.buda > 0:                                       # MAGO: mana x6.5 (1 normal + 5.5 extra)
            self.buda -= dt
            self.mana = min(G.mana_max(), self.mana + G.mana_regen() * 5.5 * dt)
            if random.random() < dt * 10:
                w.fx.append(Spark(self.x + random.uniform(-20, 20), self.y - random.uniform(0, 10), (150, 210, 255), 30, 0.8, 2))
            if self.buda <= 0:                                  # se cumplieron los 5 s
                self.buda = 0.0
                self.buda_cd = 10.0
        self.rain_cd = max(0.0, self.rain_cd - dt)
        if self.shuriken < D.SHURIKEN_MAX:                      # ASESINO: 1 shuriken por segundo hasta tener 5
            self.shur_t += dt
            if self.shur_t >= 1.0:
                self.shur_t -= 1.0
                self.shuriken += 1
        else:
            self.shur_t = 0.0
        if self.form is not None and self.form != "rino" or self.rino == "end":
            self.form_t -= dt
            if self.form_t <= 0:
                if self.belly is not None:
                    self.digest(w)
                self.rino = None
                self.set_form(w, None)
        if self.rino:
            return self.rhino_update(dt, w, inp)
        return False

    # --- bucle
    def update(self, dt, w, inp):
        self._world = w                                          # las chispas del Brillo (skin) van al mundo
        x_before, y_before = self.x, self.y
        if getattr(self, "blind_t", 0) > 0:                      # arena en los ojos (Gigante Gnomo)
            self.blind_t -= dt
        self.inv -= dt; self.dash_cd -= dt; self.hurt_t -= dt; self.hit_flash -= dt; self.squash_t -= dt
        if getattr(self, "morph", None) is not None:             # transicion de la serpiente: avanza con el juego
            self.morph[2] += dt
        if not self.locked and self.skills_tick(dt, w, inp):        # rinoceronte embistiendo: controla el movimiento
            self.moving = True
            self.animate(dt)
            return
        self.shield = max(0, self.shield - dt); self.invis = max(0, self.invis - dt)
        self.rage = max(0, min(100, self.rage - dt * 1.0))
        self.hit_t = max(0.0, self.hit_t - dt); self.stop_t = max(0.0, self.stop_t - dt)
        self.warn_t -= dt
        mm = G.mana_max()
        if mm:
            self.mana = min(mm, self.mana + G.mana_regen() * dt)
        if self.reload_t > 0:                                    # TIRADOR: recarga del carcaj
            self.reload_t -= dt
            if self.reload_t <= 0:
                self.ammo = G.ammo_max()
                sfx("ui")
        rg = G.hp_regen()
        if rg > 0 and self.alive and self.hp < G.max_hp():       # regeneracion de vida (Vitalidad; el Druida mucho mas)
            self.heal(rg * dt)
        k_ = math.exp(-dt * 10.0)
        self.kvx *= k_; self.kvy *= k_
        if self.locked:
            at = getattr(self, "auto_to", None)
            if at is not None:                                     # caminata guiada (cinematicas): camina de verdad
                d = dist(self.x, self.y, at[0], at[1])
                if d > 3:
                    nx, ny = norm(at[0] - self.x, at[1] - self.y)
                    sp = at[2] if len(at) > 2 else 120
                    self.mvx, self.mvy = nx * sp, ny * sp
                    self.x += nx * min(d, sp * dt)
                    self.y += ny * min(d, sp * dt)
                    self.face = (nx, ny)
                    self.moving = True
                    self.animate(dt)
                    return
                self.auto_to = None
            self.moving = False
            self.mvx = self.mvy = 0.0
            self.animate(dt)
            return
        mx = (1 if inp.a_down("right") else 0) - (1 if inp.a_down("left") else 0)
        my = (1 if inp.a_down("down") else 0) - (1 if inp.a_down("up") else 0)
        if self.buda > 0:                                        # Pose Buda: quieto, meditando
            mx = my = 0
        if getattr(self, "stun_t", 0) > 0:                       # aturdido (grito del Cíclope): no se mueve
            self.stun_t -= dt
            mx = my = 0
        if getattr(self, "wet_t", 0) > 0:                        # empapado (chorro del Cíclope): mas lento
            self.wet_t -= dt
        dx, dy = norm(mx, my)
        self.moving = (dx, dy) != (0, 0)
        if self.moving:
            self.face = (dx, dy)
            self.walk += dt * 14
        if self.was_moving and not self.moving and self.dash_t <= 0:
            self.stop_t = 0.14                            # pequeno "aterrizaje" al frenar
        self.was_moving = self.moving
        if self.buda > 0 or self.rino:
            pass
        elif inp.a_hit("dash") and self.dash_cd <= 0 and self.moving and self.mana < G.dash_cost():
            if self.warn_t <= 0:                                   # sin mana/aguante no hay dash
                self.warn_t = 0.7
                w.fx.append(DmgText(self.x, self.y - 50, "Sin " + G.res_name().lower(), False, (150, 220, 140)))
        elif inp.a_hit("dash") and self.dash_cd <= 0 and self.moving:
            self.mana -= G.dash_cost()                             # el dash gasta mana/aguante (Espiritu lo mejora)
            self.dash_t, self.dash_cd, self.inv = 0.16, 0.9, max(self.inv, 0.25)
            self.squash_t = 0.2
            for _ in range(8):
                w.fx.append(Puff(self.x, self.y))
            sfx("swing")
        self.trail_t -= dt
        if (self.dash_t > 0 or self.charge > 0) and self.trail_t <= 0 and S.trail_on():        # estela del dash
            self.trail_t = 0.03
            col_ = (120, 230, 110) if self.charge > 0 else (150, 190, 255)
            w.fx.append(AfterImage(self.x, self.y, "sprites/heroes/%s.png" % G.cls, HERO_H, self.flip_now, G.tint, col_, surf=self.frame))
        spd = G.speed() * (0.6 if self.state == "windup" else 1.0) * (1.35 if self.invis > 0 else 1.0) \
            * (0.6 if getattr(self, "wet_t", 0) > 0 else 1.0)
        if self.rino == "charge":
            spd *= 0.25                                          # cargando la embestida: casi quieto
        elif self.form == "anaconda":
            spd *= 0.85
        if self.charge > 0:
            self.charge -= dt
            w.move(self, self.dash_dir[0] * 520 * dt, self.dash_dir[1] * 520 * dt)
            for e in w.enemies:
                if e.alive and dist(e.x, e.y, self.x, self.y) < e.r + 22:
                    hit_enemy(w, e, G.damage() * 3, False, *self.dash_dir)
        elif self.dash_t > 0:
            self.dash_t -= dt
            self.mvx, self.mvy = self.face[0] * G.speed(), self.face[1] * G.speed()
            w.move(self, self.face[0] * G.speed() * 3.2 * dt, self.face[1] * G.speed() * 3.2 * dt)
        else:
            k = min(1.0, dt * (18.0 if self.moving else 26.0))        # interpolacion: arranca y frena suave, sin tirones
            self.mvx += (dx * spd - self.mvx) * k
            self.mvy += (dy * spd - self.mvy) * k
            w.move(self, (self.mvx + self.kvx) * dt, (self.mvy + self.kvy) * dt)
        self.machine(dt, w, inp)
        self.stepped = False
        self.animate(dt)
        moved = math.hypot(self.x - x_before, self.y - y_before) / max(1e-4, dt)
        if self.stepped and moved > 30 and not w.game.dlg.active:   # PASO: solo si de verdad se esta desplazando
            footstep(w.surface_at(self.x, self.y))
            if S.quality_k() > 0.5:
                w.fx.append(Puff(self.x + random.uniform(-3, 3), self.y - 1))  # polvo en cada pisada

    # --- maquina de estados de ataque: idle -> windup -> strike -> recover
    def machine(self, dt, w, inp):
        wants = inp.mouse_down() or inp.a_down("attack")        # (J ya NO ataca: es Misiones)
        if getattr(self, "carry", False):                       # con un barril en brazos no se ataca (se lanza)
            return
        if getattr(self, "goo", None) is not None:              # PEGADO en el moco (cueva.goo_tick): ESPACIO salta
            self.state = "idle"
            return
        if G.rod() and self.form != "anaconda":                  # CAÑA en el hueco de armas: no se pelea con ella
            self.state = "idle"
            if wants and not w.game.ui_open() and self.warn_t <= 0:
                self.warn_t = 1.2
                w.fx.append(DmgText(self.x, self.y - 50, "Tenés la caña equipada", False, (255, 230, 150)))
            return
        if self.form == "anaconda" and not self.rino:              # #11 SERPIENTE: click = escupe VENENO
            self.state = "idle"
            self.venom_cd = max(0.0, getattr(self, "venom_cd", 0.0) - dt)
            self.venom_anim = max(0.0, getattr(self, "venom_anim", 0.0) - dt)
            if wants and self.venom_cd <= 0 and not w.game.ui_open():
                self.spit_venom(w)
            return
        if self.buda > 0 or self.rino:                           # meditando / embistiendo: no ataca
            self.state = "idle"
            return
        if self.state == "idle":
            if wants and not w.game.ui_open():
                self.begin(w, inp)
            return
        self.st += dt
        i = ("windup", "strike", "recover").index(self.state)
        if self.st >= self.dur[i]:
            self.st = 0.0
            if i == 0:
                self.state = "strike"
                self.strike(w)
            elif i == 1:
                self.state = "recover"
            else:
                self.state = "idle"

    def begin(self, w, inp):
        if G.unarmed():                                          # A PUÑOS: sin mana ni flechas
            pass
        elif G.cls == "mago":                                    # MAGO: cada disparo cuesta mana
            if self.mana < G.mana_cost():
                if self.warn_t <= 0:
                    self.warn_t = 0.7
                    w.fx.append(DmgText(self.x, self.y - 50, "Sin maná", False, (120, 170, 255)))
                    burst(w, self.x + math.cos(self.aim) * 10, self.y - 26, (120, 150, 255), 4, 40, 2, 0.3)
                return
            self.mana -= G.mana_cost()
        elif G.cls == "tirador":                                 # TIRADOR: carcaj
            if self.reload_t > 0:
                return
            self.ammo -= 1
            if self.ammo <= 0:
                self.reload_t = G.reload_time()
                w.fx.append(DmgText(self.x, self.y - 50, "Recargando...", False, (255, 220, 150)))
        total = G.cooldown()
        self.dur = (total * 0.28, total * 0.22, total * 0.5)
        mx, my = w.mouse_world
        my += AIM_H                       # el cursor marca donde se VE el disparo (a la altura del pecho): bajarlo al suelo
        if inp.a_down("attack") and not inp.mouse_down():       # con teclado: apunta al enemigo mas cercano
            e = w.nearest_enemy(self.x, self.y, 260)
            mx, my = (e.x, e.y) if e else (self.x + self.face[0] * 100, self.y + self.face[1] * 100)
            near = [pr for pr in w.projs if getattr(pr, "parryable", False) and dist(pr.x, pr.y, self.x, self.y) < self.reach() + 30]
            if near:                                             # una perla cerca: el golpe va hacia ella (parry)
                pr = min(near, key=lambda q: dist(q.x, q.y, self.x, self.y))
                mx, my = pr.x, pr.y
        dx_, dy_ = mx - self.x, my - self.y
        if dx_ * dx_ + dy_ * dy_ < 4:                            # cursor encima del heroe: usa la mirada
            dx_, dy_ = self.face
        self.aim = math.atan2(dy_, dx_)                          # 360 grados, medido desde los PIES
        self.fx_dir = -1 if math.cos(self.aim) < 0 else 1
        self.amount, self.crit = roll(G.kind() not in ("melee", "fist"))
        if self.invis > 0 and G.cls == "asesino":                # golpe desde las sombras: critico garantizado x1.5
            self.amount = G.damage() * G.crit_mult() * 1.5
            self.crit = True
            self.invis = 0.0
            w.fx.append(Banner(self.x, self.y - 70, "¡Desde las sombras!", (220, 140, 255)))
            for _ in range(8):
                w.fx.append(Puff(self.x + random.uniform(-12, 12), self.y - random.uniform(0, 30), (70, 50, 90)))
        self.state, self.st = "windup", 0.0
        sfx("swing")

    def reach(self):
        rng = D.FIST["rng"] if G.unarmed() else D.CLASSES[G.cls]["rng"]
        return rng * G.reach() * (1.25 if self.crit else 1.0)

    def strike(self, w):
        kind = G.kind()
        ca, sa = math.cos(self.aim), math.sin(self.aim)
        if kind in ("melee", "fist"):
            fist = kind == "fist"
            arc = D.FIST["arc"] if fist else D.CLASSES[G.cls]["arc"]
            rch = self.reach()
            self.swish = []                                              # la estela la dibuja la hoja real (draw_swish)
            lunge = 4 if fist else (10 if G.cls == "asesino" else 6)     # pequeno avance: el golpe "entra"
            w.move(self, ca * lunge, sa * lunge)
            hits = 0
            for e in list(w.enemies):
                if not e.alive:
                    continue
                d = dist(e.x, e.y, self.x, self.y)
                if d > rch + e.r:
                    continue
                # tolerancia angular: medio arco + 15 grados + el "tamano angular" del enemigo (los grandes se pegan mas facil)
                tol = arc / 2 + 0.26 + math.atan2(e.r, max(d, 1))
                pegado = d <= e.r + self.r + 12                           # cuerpo a cuerpo real: siempre conecta
                if pegado or abs(ang_diff(self.aim, math.atan2(e.y - self.y, e.x - self.x))) <= tol:
                    nx, ny = norm(e.x - self.x, e.y - self.y)
                    hit_enemy(w, e, self.amount, self.crit, nx, ny, at=(e.x - nx * e.r * 0.7, body_y(e)))
                    hits += 1
            for pr in list(w.projs):                                     # PARRY: las perlas rosas se devuelven de un golpe
                if getattr(pr, "parryable", False) and pr.alive:
                    d = dist(pr.x, pr.y, self.x, self.y)
                    if d <= rch + pr.r + 10 and (d < 46 + pr.r or abs(ang_diff(self.aim, math.atan2(pr.y - self.y, pr.x - self.x))) <= arc / 2 + 0.4):
                        pr.parry(w)
            if hits:
                w.game.shake(2.5 if not self.crit else 6, 0.1)
        else:
            n = G.proj_count()
            for i in range(n):
                a = self.aim + (i - (n - 1) / 2) * 0.2
                amt = self.amount / (1.0 if n == 1 else max(1.0, n * 0.55))
                c_, s_ = math.cos(a), math.sin(a)
                # nace a 12 px del heroe pero el barrido empieza EN el heroe: a quemarropa tambien pega
                w.projs.append(Proj(self.x + c_ * 12, self.y + s_ * 12, c_, s_, G.proj_speed(), amt, True,
                                    "arrow" if kind == "bow" else "arcane", 6, 1.1 * G.proj_range(), self.crit, G.perk("bounce"), G.reach(),
                                    h=AIM_H, origin=(self.x, self.y)))
            # fogonazo en la punta del arma
            if self.tip_world:
                col = (255, 220, 120) if self.crit else ((190, 140, 255) if kind != "bow" else (255, 240, 200))
                w.fx.append(Impact(self.tip_world[0], self.tip_world[1], col, 10, self.aim))
            sfx("shoot")

    # --- animacion
    def animate(self, dt):
        """Pose del frame: piernas (ciclo de caminata), cuerpo (respiracion / squash), y ARMA (reposo, balanceo,
        estocada o tensado del arco). Todo se interpola: no hay saltos entre estados."""
        t = pygame.time.get_ticks() / 1000.0
        if self.state != "idle":
            self.flip_now = math.cos(self.aim) < 0
        elif abs(self.face[0]) > 0.2:
            self.flip_now = self.face[0] < 0
        face = -1 if self.flip_now else 1
        P = self.pose
        art = HERO_H / 20.0                                         # 1 pixel del arte original en pantalla (~3 px)
        spd = math.hypot(self.mvx, self.mvy)
        self.amp += ((1.0 if spd > 25 and (not self.locked or getattr(self, "auto_to", None)) else 0.0) - self.amp) * min(1.0, dt * 10)
        self.gait += spd * dt * 0.095                               # cadencia ligada a la distancia: los pies no patinan
        walk_legs(P, self.gait, self.amp, art, face)
        if int(self.gait / math.pi) != self.step_i:                 # cada pisada (2 por ciclo): polvo en update()
            self.step_i = int(self.gait / math.pi)
            self.stepped = self.amp > 0.5 and self.dash_t <= 0
        if self.amp < 0.3:
            P.bdy = 1.0 if math.sin(t * 2.4) > 0.55 else 0.0        # respiracion en reposo (2 poses, estilo RPG clasico)
        # squash & stretch sutil
        sx = sy = 1.0; ox = oy = 0.0
        if self.stop_t > 0:
            k = self.stop_t / 0.14
            sx *= 1 + 0.06 * k; sy *= 1 - 0.06 * k
        if self.dash_t > 0 or self.charge > 0 or self.squash_t > 0:
            sx *= 1.14; sy *= 0.88
        if self.hit_t > 0:
            k = self.hit_t / 0.3
            osc = math.cos((1 - k) * 8.0) * k
            sx *= 1 + 0.16 * osc; sy *= 1 - 0.16 * osc
        # --- arma
        kind = G.kind()
        sway = math.sin(self.gait) * self.amp
        if kind == "bow":
            rest = 0.0 if face > 0 else 180.0
        elif kind == "staff":
            rest = -90 + face * 6 + sway * 3
        else:
            rest = -90 + face * 14 + sway * 5
        wdx, wdy = -sway * 2.6 * face, abs(sway) * 0.8           # el brazo acompana a la pierna contraria
        if kind == "fist":                                          # A PUÑOS: el puño se recoge, sale (piña) y vuelve
            if self.state == "idle":
                self.jab = 0.0
            else:
                ph_ = ("windup", "strike", "recover").index(self.state)
                k_ = clamp(self.st / max(0.001, self.dur[ph_]), 0, 1)
                self.jab = (-0.35 * ease_out(k_, 2), ease_out(k_, 3), 1.0 - smooth(k_))[ph_]
                ca_, sa_ = math.cos(self.aim), math.sin(self.aim)
                if ph_ == 1:
                    sx *= 0.96; sy *= 1.04; ox += ca_ * 3 * k_; oy += sa_ * 2 * k_
        if self.state == "idle":
            self.wa = ang_lerp(self.wa, rest, 1 - math.exp(-dt * 14))
        elif kind == "fist":
            pass
        else:
            ph = ("windup", "strike", "recover").index(self.state)
            k = clamp(self.st / max(0.001, self.dur[ph]), 0, 1)
            a = math.degrees(self.aim)
            ca, sa = math.cos(self.aim), math.sin(self.aim)
            if kind == "melee":                                     # BALANCEO: de atras-arriba a adelante-abajo
                arc = math.degrees(D.CLASSES[G.cls]["arc"])
                start = a - face * (arc / 2 + 55)
                delta = face * (arc + 70)
                if ph == 0:
                    self.wa = ang_lerp(self.wa, start, ease_out(k, 2))
                    wdx -= ca * 3 * k; wdy -= sa * 2 * k
                    sx *= 1 + 0.06 * k; sy *= 1 - 0.06 * k; ox -= ca * 2 * k
                elif ph == 1:
                    e = ease_out(k, 3)
                    self.wa = start + delta * e
                    wdx += ca * 6 * e; wdy += sa * 4 * e
                    sx *= 0.94 + 0.06 * (1 - e); sy *= 1.06 - 0.06 * (1 - e); ox += ca * 5 * e; oy += sa * 3 * e
                else:
                    self.wa = ang_lerp(start + delta, rest, smooth(k))
                    wdx += ca * 6 * (1 - k); wdy += sa * 4 * (1 - k); ox += ca * 5 * (1 - k); oy += sa * 3 * (1 - k)
            elif kind == "staff":                                   # ESTOCADA de baston: se carga atras y apunta
                back = a - face * 55
                if ph == 0:
                    self.wa = ang_lerp(self.wa, back, ease_out(k, 2)); wdx -= ca * 3 * k
                elif ph == 1:
                    e = ease_out(k, 3)
                    self.wa = ang_lerp(back, a, e); wdx += ca * 7 * e; wdy += sa * 4 * e; ox += ca * 3 * e
                else:
                    self.wa = ang_lerp(a, rest, smooth(k)); wdx += ca * 7 * (1 - k); wdy += sa * 4 * (1 - k)
            else:                                                   # ARCO: apunta, tensa (la mano retrocede) y suelta
                if ph == 0:
                    self.wa = ang_lerp(self.wa, a, ease_out(k, 2)); wdx -= ca * 3 * k; wdy -= sa * 3 * k
                    sx *= 1 + 0.04 * k
                elif ph == 1:
                    self.wa = a; wdx += ca * 2; wdy += sa * 2; ox -= ca * 2
                else:
                    self.wa = ang_lerp(a, rest, smooth(max(0.0, k - 0.4) / 0.6))
        if self.buda > 0:                                        # POSE BUDA: levita, piernas cruzadas, baston vertical
            oy -= 8 + math.sin(self.t_buda() * 2.4) * 2
            sy *= 0.94
            self.wa = -90.0
            wdx, wdy = 0, 0
            P.lx, P.ly, P.rx, P.ry = 4, -5, -4, -5
        P.wdx, P.wdy = wdx, wdy
        P.wa = self.wa
        f = 1 - math.exp(-dt * 22.0)
        self.psx += (sx - self.psx) * f; self.psy += (sy - self.psy) * f
        self.pox += (ox - self.pox) * f; self.poy += (oy - self.poy) * f
        P.sx, P.sy, P.ox, P.oy = self.psx, self.psy, self.pox, self.poy
        # estela de la hoja: envejece y se descarta
        self.swish = [(b_, t_, age + dt) for b_, t_, age in self.swish if age + dt < 0.13]

    # --- dibujo
    def draw(self, s, ox, oy):
        """Heroe por capas (rig): piernas que caminan, cuerpo, y UNA espada/baston/arco que rota en la mano.
        Flash blanco -> rojo al ser golpeado, parpadeo de invulnerabilidad, estela real de la hoja al atacar."""
        x, y = self.x - ox, self.y - oy - getattr(self, "lift", 0)  # lift: saltitos del moco / trepar la cuerda
        t = pygame.time.get_ticks() / 1000.0
        if getattr(self, "alpha_hide", False):                    # cinematica: el heroe va dentro del barco
            return
        if getattr(self, "morph", None) is not None and self.draw_morph(s, x, y, t):     # transicion de la serpiente
            return
        if self.form is not None:                                 # DRUIDA transformado: sprite de la forma
            self.draw_form(s, x, y, t)
            return
        if self.buda > 0:                                         # MAGO en Pose Buda: aura y loto bajo sus pies
            k = 0.5 + 0.5 * math.sin(t * 3)
            pygame.draw.ellipse(s, (60, 110, 200), (x - 30, y - 8, 60, 16), 2)
            pygame.draw.ellipse(s, (150, 210, 255), (x - 22 - k * 4, y - 6, 44 + k * 8, 12), 1)
            for i in range(6):                                    # petalos del loto
                a = i * TAU / 6 + t * 0.6
                pygame.draw.ellipse(s, (170, 220, 255), (x + math.cos(a) * 18 - 5, y + math.sin(a) * 5 - 3, 10, 5))
        R = hero_rig(HERO_H, self.flip_now)                       # rig CON el equipo puesto (arma, armadura, anillo, skins)
        if self.hit_flash > 0:
            R = R.tinted_fx("white")
        elif self.hurt_t > 0:
            R = R.tinted_fx("red")
        P = self.pose
        P.alpha = 255
        if pygame.time.get_ticks() < getattr(self, "kick_until", 0):  # PATADA de cinematica: pierna adelante
            f_ = 1 if self.face[0] >= 0 else -1
            P.rx, P.ry, P.ox = P.rx + f_ * 8, P.ry - 6, P.ox + f_ * 4
        if self.invis > 0:
            P.alpha = 90
        elif self.inv > 0 and self.hurt_t <= 0 and self.dash_t <= 0 and self.charge <= 0 and int(t * 16) % 2 == 0:
            P.alpha = 130
        sw = 26 + 2 * self.amp
        shadow(s, x - sw / 2, y - 4, sw, 9)
        fr_ = getattr(self, "fishing_rod", None) or G.rod()        # PESCANDO o caña equipada: en la mano, la caña
        self.frame, (piv, tip) = draw_rig(s, R, x, y, P, weapon=fr_ is None, owner=self)
        if fr_ is None and G.unarmed():                            # A PUÑOS: el puño en la mano (y la piña al atacar)
            tip = draw_fist(s, piv, self.aim if self.state != "idle" else (math.pi if self.flip_now else 0.0),
                            getattr(self, "jab", 0.0), P.alpha)
        if fr_ is not None:
            from .icons import rod_held
            spr, hand, tp = rod_held(fr_, bool(self.flip_now))
            hx, hy = round(piv[0]) // 2 * 2, round(piv[1]) // 2 * 2
            s.blit(spr, (hx - hand[0], hy - hand[1]))
            self.rod_tip = (hx - hand[0] + tp[0], hy - hand[1] + tp[1])   # pantalla: de aca sale la tanza
            tip = self.rod_tip
        self.tip_world = (tip[0] + ox, tip[1] + oy)
        rc = ring_color()                                          # ANILLO: destello en la mano cada ~1.6 s
        if rc and (t * 0.62) % 1.0 < 0.1:
            gx_, gy_ = round(piv[0]) // 2 * 2, round(piv[1]) // 2 * 2
            for dx_, dy_ in ((0, -4), (0, 4), (-4, 0), (4, 0)):
                pygame.draw.line(s, (255, 255, 240), (gx_, gy_), (gx_ + dx_, gy_ + dy_), 1)
            pygame.draw.rect(s, rc, (gx_ - 1, gy_ - 1, 2, 2))
        gc = glow_color()                                          # BRILLO (skin): chispas del color en la punta del arma
        if gc and P.alpha == 255 and random.random() < (0.5 if self.state in ("windup", "strike") else 0.08):
            if getattr(self, "_world", None) is not None:
                self._world.fx.append(Spark(tip[0] + ox, tip[1] + oy, gc, 40, 0.4, 2))
        # --- estela REAL de la hoja (solo cuerpo a cuerpo): cinta entre el medio de la hoja y una punta extendida al alcance
        if G.kind() == "melee":
            ph = self.state
            k = self.st / max(0.001, self.dur[2]) if ph == "recover" else 0
            if ph == "strike" or (ph == "recover" and k < 0.3):
                dx, dy = tip[0] - piv[0], tip[1] - piv[1]
                L = math.hypot(dx, dy) or 1
                ext = max(L, self.reach() * 0.8) / L
                base = (piv[0] + dx * 0.45 + ox, piv[1] + dy * 0.45 + oy)
                far = (piv[0] + dx * ext + ox, piv[1] + dy * ext + oy)
                self.swish.append((base, far, 0.0))
            self.draw_swish(s, ox, oy)
        elif G.kind() == "staff" and self.state in ("windup", "strike"):          # brillo en la punta del baston
            r_ = 4 + 3 * math.sin(t * 30)
            col = (255, 220, 120) if self.crit else ((170, 120, 255) if G.cls == "mago" else (140, 255, 140))
            pygame.draw.circle(s, col, (round(tip[0]), round(tip[1])), max(2, int(r_)))
            pygame.draw.circle(s, (255, 255, 255), (round(tip[0]), round(tip[1])), 2)
        if self.guard_t > 0 and G.cls == "guerrero":               # GUARDIA (gris acero) o ESPEJITO (espejos que giran)
            cx_, cy_ = int(x), int(y - 26)
            if self.shield > 0:
                for i in range(6):
                    a = t * 4 + i * TAU / 6
                    mx_, my_ = cx_ + math.cos(a) * 40, cy_ + math.sin(a) * 26
                    pygame.draw.polygon(s, (230, 245, 255), ((mx_, my_ - 7), (mx_ + 4, my_), (mx_, my_ + 7), (mx_ - 4, my_)))
                    pygame.draw.polygon(s, (120, 150, 190), ((mx_, my_ - 7), (mx_ + 4, my_), (mx_, my_ + 7), (mx_ - 4, my_)), 1)
            else:
                for i in range(2):
                    rr = 26 + i * 6 + math.sin(t * 6 + i) * 2
                    pygame.draw.circle(s, (176, 184, 200) if i else (220, 226, 236), (cx_, cy_), int(rr), 2)
        if self.shield > 0:                                                     # burbuja dorada con arcos que giran
            r_ = 32 + math.sin(t * 8) * 1.5
            cx_, cy_ = int(x), int(y - 26)
            fl = self.shield < 1.0 and int(t * 12) % 2
            if not fl:
                pygame.draw.circle(s, (255, 214, 110), (cx_, cy_), int(r_), 1)
                for i in range(3):
                    a0 = t * 3 + i * TAU / 3
                    pygame.draw.arc(s, (255, 245, 200), (cx_ - r_, cy_ - r_, r_ * 2, r_ * 2), a0, a0 + 0.9, 3)

    def t_buda(self):
        return pygame.time.get_ticks() / 1000.0

    def draw_form(self, s, x, y, t):
        """Druida transformado. Rino: pies que trotan, cabeza baja al embestir, temblor y anillo de carga.
        Anaconda: ondula, lengua, y se le ve el BULTO de la presa."""
        if self.rino == "charge" and getattr(self, "raim", None):
            flip = self.raim[0] < 0                                # mira hacia el cursor mientras carga
        else:
            flip = self.face[0] < 0 if self.rino != "dash" else self.rdir[0] < 0
        f = self.form
        moving = abs(self.mvx) + abs(self.mvy) > 20 or self.rino == "dash"
        rate = 8
        fr = int(t * rate) % 2 if moving else 0
        kw = {}
        if f == "rino":
            kw = {"charge": self.rino in ("charge", "dash")}
        elif f == "anaconda":
            # ONDULACION continua de 8 cuadros: reptando, 12 cuadros/s (y la onda AVANZA); quieta, respira lento
            va = getattr(self, "venom_anim", 0.0)
            spit = 0 if va <= 0 else (2 if va > self.VENOM_ANIM * 0.5 else 3)         # latigazo -> recupera
            if self.lunge_t > 0.17:
                spit = max(spit, 1)                                    # al tragar: amague con la boca entreabierta
            elif self.lunge_t > 0:
                spit = max(spit, 2)                                    # ...y mordisco con la boca abierta
            kw = {"belly": self.belly is not None, "tongue": (int(t * 3) % 3 == 0) and not spit, "spit": spit,
                  "idle": not moving}
            fr = int(t * (12 if moving else 3)) % SNAKE_FRAMES
        sp = form_sprite(f, fr, flip, **kw)
        dx = 0
        if f == "rino" and self.rino == "charge":
            dx = (PX if int(t * 30) % 2 else -PX) if self.rcharge > 0.5 else 0
        if f == "anaconda" and self.lunge_t > 0:                       # embestida suave (seno), en la grilla de pixel
            dx = int((1 if not flip else -1) * 10 * math.sin(self.lunge_t / 0.25 * math.pi)) // PX * PX
        if f == "anaconda" and getattr(self, "venom_anim", 0.0) > 0:  # retroceso del latigazo (1 pixel de arte)
            dx -= (1 if not flip else -1) * PX
        bob = PX if (moving and fr % 2 and f != "anaconda") else 0      # la serpiente no "salta": se desliza
        sw = sp.get_width() * 0.8
        shadow(s, x - sw / 2, y - 6, sw, 10)
        if self.inv > 0 and self.rino != "dash" and int(t * 16) % 2 == 0:
            pass
        else:
            s.blit(sp, (x - sp.get_width() // 2 + dx, y - sp.get_height() + 4 - bob))
        if f == "rino" and self.rino == "charge" and getattr(self, "raim", None):
            self.draw_rhino_aim(s, x, y, t)
        if f == "rino" and self.rino == "charge":                  # anillo de carga (se llena en 1.5 s)
            k = self.rcharge / 1.5
            col = (255, 230, 120) if k >= 1 else (220, 220, 230)
            pygame.draw.arc(s, col, (x - 30, y - 12, 60, 20), -math.pi / 2, -math.pi / 2 + TAU * k, 3)
            if k >= 1 and int(t * 8) % 2:
                ptext(s, "¡SOLTÁ!", x, y - 70, (255, 230, 120), center=True)
        if f == "anaconda" and self.belly is not None:
            ptext(s, "[%s] Escupir" % S.label("skill2"), x, y - 52, (170, 255, 140), center=True)

    def draw_rhino_aim(self, s, x, y, t):
        """Guia de la embestida (pixel art): huellas punteadas desde el rino hacia el cursor, tan largas como el recorrido
        real con la carga actual, y una punta de flecha que late al final. Con carga completa se pone dorada."""
        k = self.rcharge / 1.5
        dx, dy = self.raim
        reach = self.rhino_reach(k)
        ox, oy = x, y - self.RHINO_AIM_H
        col = (255, 220, 110) if k >= 1 else (230, 226, 236)
        dark = (40, 30, 30)
        step = 14
        off = (t * 60) % step                                     # las huellas avanzan hacia el cursor
        d = 26 + off
        while d < reach - 10:
            px_, py_ = int(ox + dx * d) // 2 * 2, int(oy + dy * d) // 2 * 2
            pygame.draw.rect(s, dark, (px_ - 3, py_ - 3, 6, 6))
            pygame.draw.rect(s, col, (px_ - 2, py_ - 2, 4, 4))
            d += step
        ex, ey = ox + dx * reach, oy + dy * reach
        pulse = 2 if int(t * 6) % 2 else 0
        ln = 16 + pulse
        nx, ny = -dy, dx
        tip = (ex + dx * 6, ey + dy * 6)
        a1 = (ex - dx * ln + nx * 9, ey - dy * ln + ny * 9)
        a2 = (ex - dx * ln - nx * 9, ey - dy * ln - ny * 9)
        pygame.draw.polygon(s, dark, [(tip[0] + dx * 2, tip[1] + dy * 2), (a1[0] + nx * 2, a1[1] + ny * 2), (a2[0] - nx * 2, a2[1] - ny * 2)])
        pygame.draw.polygon(s, col, [tip, a1, a2])

    def draw_swish(self, s, ox, oy):
        pts = self.swish
        if len(pts) < 2:
            return
        xs = [p[0] for b_, t_, _ in pts for p in (b_, t_)]
        ys = [p[1] for b_, t_, _ in pts for p in (b_, t_)]
        x0, y0 = int(min(xs) - ox) - 2, int(min(ys) - oy) - 2
        surf = pygame.Surface((int(max(xs) - min(xs)) + 6, int(max(ys) - min(ys)) + 6), pygame.SRCALPHA)
        col = (255, 214, 80) if self.crit else (225, 240, 255)
        for i in range(1, len(pts)):
            (b0, t0, a0), (b1, t1, a1) = pts[i - 1], pts[i]
            al = int(150 * (1 - max(a0, a1) / 0.13))
            if al <= 0:
                continue
            quad = [(p[0] - ox - x0, p[1] - oy - y0) for p in (b0, t0, t1, b1)]
            pygame.draw.polygon(surf, (*col, al), quad)
        s.blit(surf, (x0, y0))


# =====================================================================  MOBS
# ---- ESCALA (un solo lugar): alturas VISIBLES en pixeles. Proporcion RPG top-down: heroe 56, mobs 46-84, arboles 68-80, gnomos 42.
BOSS_H = 196                     # el MALDITO JEFE: casi 3 veces el heroe
AIM_H = 24                       # altura (px) a la que vuelan los disparos del heroe: la del pecho
HERO_H = 62                      # alto del PNG con su sombra; el cuerpo visible queda en ~56 px
TREE_H = 68
MOB_TYPES = {
    "orco": dict(hp=40, dmg=9, spd=82, r=12, sprite="sprites/enemigos/orco.png", h=64, xp=8, gold=(1, 4)),
    "arquero": dict(hp=28, dmg=10, spd=72, r=11, sprite="sprites/enemigos/arquero.png", h=64, xp=11, gold=(2, 5)),
    "brujo": dict(hp=45, dmg=14, spd=62, r=11, sprite="sprites/enemigos/brujo.png", h=62, xp=16, gold=(3, 7)),
    "toro": dict(hp=90, dmg=16, spd=78, r=16, sprite="sprites/enemigos/orco_toro.png", h=60, xp=22, gold=(4, 9)),
    "elefante": dict(hp=150, dmg=20, spd=70, r=20, sprite="sprites/enemigos/orco_elefante.png", h=76, xp=34, gold=(6, 12)),
    # GNOMOS de la fortaleza (v1.0.18): bajitos (h=52, 2 px por pixel de arte), mucha XP y oro
    "gnomo_guardia": dict(hp=130, dmg=18, spd=72, r=13, sprite="sprites/enemigos/gnomo_guardia.png", h=52, xp=42, gold=(9, 18)),
    "gnomo": dict(hp=60, dmg=12, spd=98, r=11, sprite="sprites/enemigos/gnomo.png", h=52, xp=24, gold=(5, 10)),
    "gnomo_honda": dict(hp=44, dmg=12, spd=84, r=11, sprite="sprites/enemigos/gnomo_honda.png", h=52, xp=28, gold=(6, 11)),
}


def mob_bar(s, cx, y, w, frac, ghost=None):
    """Barra de vida PIXEL-ART sobre los enemigos (grilla de 2 px del juego): borde oscuro nitido, fondo hundido,
    relleno en 3 tonos (luz arriba, sombra abajo) cortado en segmentos, y estela clara del daño recien recibido."""
    w = max(16, int(w) // 4 * 4)
    x = int(cx - w / 2) // 2 * 2
    y = int(y) // 2 * 2
    pygame.draw.rect(s, (14, 6, 8), (x - 2, y - 2, w + 4, 10))                 # borde
    pygame.draw.rect(s, (54, 18, 22), (x, y, w, 6))                           # fondo hundido
    pygame.draw.rect(s, (34, 10, 14), (x, y, w, 2))
    if ghost is not None and ghost > frac:                                    # estela del golpe
        pygame.draw.rect(s, (255, 214, 190), (x + int(w * frac) // 2 * 2, y, int(w * (ghost - frac)) // 2 * 2, 6))
    fw = int(w * max(0.0, min(1.0, frac)) + 1) // 2 * 2
    if fw > 0:
        low = frac <= 0.3
        mid = (236, 120, 40) if low else (214, 44, 40)
        pygame.draw.rect(s, mid, (x, y, fw, 6))
        pygame.draw.rect(s, (255, 170, 90) if low else (255, 104, 88), (x, y, fw, 2))        # luz
        pygame.draw.rect(s, (150, 60, 20) if low else (140, 22, 26), (x, y + 4, fw, 2))      # sombra
    for sx in range(x + 8, x + w, 8):                                         # segmentos
        pygame.draw.rect(s, (14, 6, 8), (sx, y, 2, 6))
    if fw > 2:
        pygame.draw.rect(s, (255, 255, 255), (x, y, 2, 2))                   # brillo de esquina


class Mob:
    def __init__(self, kind, x, y, wave=1, minion=False):
        t = MOB_TYPES[kind]
        sc = 1 + 0.17 * (wave - 1)
        self.kind, self.x, self.y = kind, x, y
        self.hp = self.maxhp = t["hp"] * sc
        self.dmg = t["dmg"] * (1 + 0.1 * (wave - 1))
        self.spd = t["spd"] * min(1.35, 1 + 0.02 * (wave - 1))
        self.r, self.t, self.alive = t["r"], t, True
        self.stun = 0.0; self.cd = random.uniform(0.3, 1.2); self.burn = 0.0; self.burn_dps = 0.0
        self.slow_t = 0.0; self.root_t = 0.0
        self.vx = self.vy = 0.0
        self.flash = 0.0
        self.stuck = 0.0; self.side = 0.0; self.side_t = 0.0
        self.state = "walk"; self.st = 0.0; self.cdir = (0, 0)
        self.minion = minion
        self.facing = 1
        self.walk = random.uniform(0, 6)
        self.summons = 9.0
        self.born = 0.0
        # --- animacion (ver animate): fase de paso ligada a la distancia, resortes de golpe/ataque, pose suavizada
        self.gait = 0.0; self.hit_t = 0.0; self.atk_t = 0.0; self.pend_hit = 0.0; self.step_i = 0
        self.prev = (x, y)
        self.psx = self.psy = 1.0; self.prot = 0.0; self.pox = self.poy = 0.0
        self.amp = 0.0; self.wa = -90.0; self.aim_a = 0.0; self.cast_t = 0.0
        self.pose = Pose(); self.frame = None; self.vis_h = t["h"]

    def ignite(self, dps, secs):
        self.burn_dps, self.burn = dps, secs

    def hurt(self, w, amount, crit, dx, dy):
        self.hp -= amount
        self.stun = 0.22
        self.vx, self.vy = dx * 260, dy * 260             # knockback
        self.flash = 0.16
        self.hit_t = 0.3                                   # squash en resorte
        self.atk_t = self.pend_hit = 0.0                   # un golpe recibido cancela su ataque
        if self.hp <= 0:
            self.die(w)

    def die(self, w):
        if not self.alive:
            return
        self.alive = False
        sfx("kill_big" if self.r >= 16 else "kill")          # muerte visceral (toros y elefantes: mas pesada)
        w.on_kill(self)

    def update(self, dt, w):
        if getattr(self, "held", False):                 # adentro de la anaconda (o volando escupido)
            return
        self._think(dt, w)
        self.animate(dt, w)

    def _think(self, dt, w):
        p = w.player
        self.flash -= dt
        self.born += dt
        self.hit_t = max(0.0, self.hit_t - dt)
        if self.atk_t > 0:
            self.atk_t -= dt
        if self.pend_hit > 0:                              # el mordisco/golpe cae a mitad de la animacion de estocada
            self.pend_hit -= dt
            if self.pend_hit <= 0 and p.alive and dist(self.x, self.y, p.x, p.y) < self.r + p.r + 16:
                p.hurt(w, self.dmg, *norm(p.x - self.x, p.y - self.y), src=self)
        if self.burn > 0:
            self.burn -= dt
            self.hp -= self.burn_dps * dt
            if random.random() < dt * 12:
                w.fx.append(Spark(self.x, self.y - 10, (255, 140, 40), 30, 0.4))
            if self.hp <= 0:
                self.die(w)
                return
        self.cd -= dt; self.slow_t -= dt; self.root_t -= dt
        if self.stun > 0:
            self.stun -= dt
            w.move(self, self.vx * dt, self.vy * dt)
            k_ = math.exp(-dt * 10.0)
            self.vx *= k_; self.vy *= k_
            return
        if not p.alive:
            return
        d = dist(self.x, self.y, p.x, p.y)
        sees = p.invis <= 0 or d < 55
        spd = self.spd * (0.5 if self.slow_t > 0 else 1.0)
        if self.root_t > 0:
            spd = 0
        tx, ty = (p.x, p.y) if sees else (self.x + math.cos(self.walk) * 40, self.y + math.sin(self.walk) * 40)
        self.walk += dt * 0.7
        nx, ny = norm(tx - self.x, ty - self.y)
        if sees and d > self.r + p.r + 4 and hasattr(w, "nav_dir"):
            # "GPS" anti-atasco: si hay un arbol/pared en el medio (o hace 1 s que casi no avanza), sigue la ruta mas
            # corta del campo de flujo de SU tamaño (World.nav_dir), ya suavizada. Se recalcula cada ~0.15 s.
            self.los_t = getattr(self, "los_t", 0.0) - dt
            self.watch_t = getattr(self, "watch_t", 0.0) + dt
            if self.watch_t >= 1.0:                               # vigilancia: ¿se acerco al jugador en el ultimo segundo?
                prev = getattr(self, "watch_d", d)
                if prev - d < 12:
                    self.force_nav = 2.0
                self.watch_t, self.watch_d = 0.0, d
            self.force_nav = max(0.0, getattr(self, "force_nav", 0.0) - dt)
            if self.los_t <= 0:
                self.los_t = random.uniform(0.12, 0.2)
                self.los_ok = w.los(self.x, self.y, p.x, p.y, self.r + 2)
                self.nav_cache = w.nav_dir(self.x, self.y, self.r) if (not self.los_ok or self.force_nav > 0) else None
            fd = getattr(self, "nav_cache", None)
            if fd is not None:
                nx, ny = fd
                if self.force_nav <= 1.0:                          # la ruta manda; el esquive al azar queda de ultimo recurso
                    self.side_t = 0.0
        # separacion: se empujan suave entre ellos para no amontonarse en una fila detras del mismo arbol
        sx_ = sy_ = 0.0
        for o in w.enemies:
            if o is not self and o.alive and not getattr(o, "held", False):
                dd = dist(self.x, self.y, o.x, o.y)
                lim = self.r + o.r + 4
                if 0.01 < dd < lim:
                    k_ = (lim - dd) / lim
                    sx_ += (self.x - o.x) / dd * k_
                    sy_ += (self.y - o.y) / dd * k_
        if sx_ or sy_:
            nx, ny = norm(nx + sx_ * 0.6, ny + sy_ * 0.6)
        if nx:
            self.facing = 1 if nx > 0 else -1
        getattr(self, "ai_" + self.kind, self.ai_orco)(dt, w, p, d, nx, ny, spd, sees)

    def step(self, w, nx, ny, spd, dt):
        """Avanza rodeando obstaculos (arboles): si no progresa, rodea por un lado un rato."""
        if self.side_t > 0:
            self.side_t -= dt
            nx, ny = (nx * 0.3 - ny * self.side, ny * 0.3 + nx * self.side)
            nx, ny = norm(nx, ny)
        ox, oy = self.x, self.y
        w.move(self, nx * spd * dt, ny * spd * dt)
        moved = dist(ox, oy, self.x, self.y)
        if spd > 0 and moved < spd * dt * 0.35:
            self.stuck += dt
            if self.stuck > 0.25 and self.side_t <= 0:
                self.side = random.choice((-1, 1))
                self.side_t = 0.7
                self.stuck = 0
        else:
            self.stuck = 0

    def melee(self, w, p, d):
        if d < self.r + p.r + 6 and self.cd <= 0 and self.pend_hit <= 0:
            self.cd = 0.85
            self.atk_t, self.pend_hit = 0.32, 0.14          # anticipacion + estocada; el dano llega en pend_hit

    def ai_orco(self, dt, w, p, d, nx, ny, spd, sees):
        self.step(w, nx, ny, spd, dt)
        if sees:
            self.melee(w, p, d)

    def ai_arquero(self, dt, w, p, d, nx, ny, spd, sees):
        los = getattr(self, "los_ok", True)
        ax, ay = norm(p.x - self.x, p.y - self.y)                    # apunta directo al jugador (no por la ruta)
        if not los:                                                  # sin linea de tiro: rodea por la ruta hasta verlo
            self.step(w, nx, ny, spd, dt)
        elif d < 190:
            self.step(w, -ax, -ay, spd, dt)
        elif d > 320:
            self.step(w, nx, ny, spd, dt)
        if sees and los and d < 420 and self.cd <= 0:
            self.cd = 1.9
            self.cast_t = 0.35
            pr_ = Proj(self.x, self.y, ax, ay, 300, self.dmg, False, "arrow", 5, 1.8, h=20)
            pr_.owner = self
            w.projs.append(pr_)
            sfx("shoot")

    def ai_brujo(self, dt, w, p, d, nx, ny, spd, sees):
        los = getattr(self, "los_ok", True)
        ax, ay = norm(p.x - self.x, p.y - self.y)
        if not los:                                                  # sin linea de tiro: rodea por la ruta hasta verlo
            self.step(w, nx, ny, spd, dt)
        elif d < 230:
            self.step(w, -ax, -ay, spd, dt)
        elif d > 340:
            self.step(w, nx, ny, spd, dt)
        self.summons -= dt
        if sees and los and self.cd <= 0 and d < 420:
            self.cd = 2.4
            self.cast_t = 0.45
            pr_ = Proj(self.x, self.y, ax, ay, 200, self.dmg, False, "orb", 8, 2.5, h=24)
            pr_.owner = self
            w.projs.append(pr_)
        if self.summons <= 0 and sum(1 for e in w.enemies if e.minion and e.alive) < 5:
            self.summons = 10.0
            w.fx.append(Ring(self.x, self.y, 50, (170, 100, 255)))
            for i in range(2):
                w.enemies.append(Mob("orco", self.x + random.uniform(-30, 30), self.y + random.uniform(-30, 30), max(1, w.game.wave - 1), True))

    def ai_gnomo_honda(self, dt, w, p, d, nx, ny, spd, sees):
        """HONDERO gnomo: mantiene distancia y revolea piedras en arco (se ve la sombra en el suelo)."""
        los = getattr(self, "los_ok", True)
        ax, ay = norm(p.x - self.x, p.y - self.y)
        if not los:
            self.step(w, nx, ny, spd, dt)
        elif d < 170:
            self.step(w, -ax, -ay, spd, dt)
        elif d > 300:
            self.step(w, nx, ny, spd, dt)
        if sees and los and d < 400 and self.cd <= 0:
            self.cd = 1.6
            self.cast_t = 0.4
            pr_ = Proj(self.x, self.y, ax, ay, 270, self.dmg, False, "rock", 6, 1.8, h=26)
            pr_.owner = self
            w.projs.append(pr_)
            sfx("swing")

    def ai_toro(self, dt, w, p, d, nx, ny, spd, sees):
        if self.state == "walk":
            self.step(w, nx, ny, spd, dt)
            if sees and 120 < d < 300 and self.cd <= 0:
                self.state, self.st = "wind", 0.55
                self.cdir = (nx, ny)
                w.fx.append(Warn(self.x, self.y, 30, 0.55))
            self.melee(w, p, d)
        elif self.state == "wind":
            self.st -= dt
            if self.st <= 0:
                self.state, self.st = "dash", 0.7
        else:
            self.st -= dt
            w.move(self, self.cdir[0] * 400 * dt, self.cdir[1] * 400 * dt)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 4:
                p.hurt(w, self.dmg * 1.5, *self.cdir, src=self)
            if self.st <= 0:
                self.state, self.cd = "walk", 2.5

    ai_elefante = ai_toro

    def animate(self, dt, w):
        """Piernas con ciclo de caminata, aparicion con rebote, resorte al ser golpeado y ARMA animada:
        garrote que se levanta y descarga, arquero que apunta y tensa, brujo que alza el baston al lanzar."""
        moved = dist(self.x, self.y, self.prev[0], self.prev[1])
        self.prev = (self.x, self.y)
        speed = moved / max(dt, 1e-3)
        f_ = self.facing
        P = self.pose
        art = self.t["h"] / 22.0
        walking = speed > 8 and self.stun <= 0
        self.amp += ((1.0 if walking else 0.0) - self.amp) * min(1.0, dt * 10)
        self.gait += moved * 0.13
        walk_legs(P, self.gait, self.amp, art, f_)
        if int(self.gait / math.pi) != self.step_i:
            self.step_i = int(self.gait / math.pi)
            if self.kind in ("toro", "elefante") and S.quality_k() > 0.5 and len(w.fx) < 150:
                w.fx.append(Puff(self.x + random.uniform(-4, 4), self.y - 1))
        if self.amp < 0.3:
            P.bdy = 1.0 if math.sin(pygame.time.get_ticks() / 400.0 + self.walk) > 0.6 else 0.0
        sx = sy = 1.0; ox = oy = 0.0
        if self.born < 0.4:                                # aparicion: pop con rebote (easeOutBack)
            k = self.born / 0.4
            e = 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2
            sy *= 0.45 + 0.55 * e; sx *= 1.35 - 0.35 * e
        if self.hit_t > 0:                                 # golpe recibido: resorte amortiguado
            k = self.hit_t / 0.3
            osc = math.cos((1 - k) * 9.0) * k
            sx *= 1 + 0.2 * osc; sy *= 1 - 0.2 * osc
        # --- arma
        p = w.player
        self.cast_t -= dt
        self.aim_a = math.degrees(math.atan2(p.y - 14 - (self.y - 20), p.x - self.x))
        rest = -90 + f_ * 16 + math.sin(self.gait) * 5 * self.amp
        tgt, k_ = rest, 12.0
        if self.kind == "arquero":
            rest = 0.0 if f_ > 0 else 180.0
            near = p.alive and dist(self.x, self.y, p.x, p.y) < 440
            tgt = self.aim_a if near else rest                 # sigue al jugador con el arco
            if self.cast_t > 0.2:
                ox -= math.cos(math.radians(self.aim_a)) * 2   # retroceso al soltar la flecha
        elif self.kind in ("brujo", "gnomo_honda"):
            if self.cast_t > 0:
                tgt = ang_lerp(-90, self.aim_a, 0.55); k_ = 18.0
        elif self.atk_t > 0:                                   # garrote: se levanta atras y descarga adelante
            p_ = 1 - self.atk_t / 0.32
            start = -90 - f_ * 45
            if p_ < 0.4:
                tgt = ang_lerp(rest, start, ease_out(p_ / 0.4, 2)); k_ = 30.0
                sx *= 1 + 0.08 * (p_ / 0.4); sy *= 1 - 0.08 * (p_ / 0.4); ox -= f_ * 2 * (p_ / 0.4)
            else:
                e = ease_out((p_ - 0.4) / 0.6, 3)
                self.wa = start + f_ * 170 * e; k_ = 0
                b_ = math.sin(math.pi * (p_ - 0.4) / 0.6)
                ox += f_ * 7 * b_; sx *= 1 - 0.06 * b_; sy *= 1 + 0.08 * b_
        if self.state == "wind":                               # toro / elefante cargando: garrote atras y temblor
            tgt = -90 - f_ * 50; sx *= 1.06; sy *= 0.92; ox += random.uniform(-1.5, 1.5)
        elif self.state == "dash":
            tgt = -90 + f_ * 70; sx *= 1.14; sy *= 0.9
            if S.quality_k() > 0.5 and random.random() < dt * 20 and len(w.fx) < 150:
                w.fx.append(Puff(self.x, self.y - 1))
        if k_:
            self.wa = ang_lerp(self.wa, tgt, 1 - math.exp(-dt * k_))
        P.wa = self.wa
        P.wdx = -math.sin(self.gait) * 1.4 * self.amp * f_
        f = 1 - math.exp(-dt * 22.0)
        self.psx += (sx - self.psx) * f; self.psy += (sy - self.psy) * f
        self.pox += (ox - self.pox) * f; self.poy += (oy - self.poy) * f
        P.sx, P.sy, P.ox, P.oy = self.psx, self.psy, self.pox, self.poy

    def draw(self, s, ox, oy):
        if getattr(self, "held", False):
            return
        t = self.t
        x, y = self.x - ox, self.y - oy
        R = rig(t["sprite"], t["h"], None, self.facing < 0)
        if self.flash > 0.12:                    # 0.04 s de blanco (destello) y 0.12 s de rojo: se lee sin tapar al enemigo
            R = R.tinted_fx("white")             # impacto: destello blanco...
        elif self.flash > 0:
            R = R.tinted_fx("red")               # ...y despues rojo
        elif self.burn > 0:
            R = R.tinted_fx("burn")
        elif self.slow_t > 0:
            R = R.tinted_fx("ice")                # congelado por la Nova
        P = self.pose
        P.alpha = int(255 * self.born / 0.4) if self.born < 0.4 else 255
        sw = self.r * 2 + 4
        shadow(s, x - sw / 2, y - 5, sw, 10)
        self.frame, (piv, tip) = draw_rig(s, R, x, y, P, owner=self)
        self.vis_h = R.h
        if self.slow_t > 0 and random.random() < 0.15:          # copitos de escarcha
            pygame.draw.rect(s, (220, 245, 255), (round(x + random.uniform(-12, 12)), round(y - random.uniform(10, R.h)), 2, 2))
        if self.kind == "brujo" and self.cast_t > 0:          # orbe cargandose en la punta del baston
            pygame.draw.circle(s, (190, 120, 255), (round(tip[0]), round(tip[1])), 5)
            pygame.draw.circle(s, (240, 220, 255), (round(tip[0]), round(tip[1])), 2)
        top = y - R.h
        g_ = getattr(self, "hp_ghost", self.hp)                   # estela del daño reciente (baja despacio)
        self.hp_ghost = max(self.hp, g_ - self.maxhp * 0.9 * (1 / 60.0))
        if self.hp < self.maxhp:
            mob_bar(s, x, top - 12, max(30, self.r * 2 + 10), max(0, self.hp) / self.maxhp, self.hp_ghost / self.maxhp)
        if self.state == "wind":
            ptext(s, "!", x, top - 30, (255, 80, 60), scale=4, center=True)
        sh_ = getattr(self, "shout_t", 0.0)
        if sh_ > 0 and getattr(self, "shout", ""):              # gritos (gnomos del campamento): no frenan el juego
            self.shout_t = sh_ - 1 / 60.0
            ptext(s, self.shout, x, top - 30, (255, 236, 200), center=True)


# =====================================================================  JEFE
class Boss:
    r = 38
    kind = "jefe"
    minion = False
    MAX_HP = 3200.0                   # vida de EL MALDITO; Tentass (leviatan.SeaMonster) usa EXACTAMENTE este valor

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.maxhp = self.hp = self.MAX_HP
        self.alive = True
        self.state = "idle"; self.st = 1.2
        self.phase = 1
        self.facing = -1
        self.stun = 0
        self.flash = 0
        self.dir = (0, 0)
        self.burn = 0
        self.slow_t = 0
        self.walk = 0
        self.dying = False
        self.invulnerable = False
        self.vx = self.vy = 0
        self.alt = 0
        self.tree_cd = 0.0          # pausa entre arbol y arbol arrancado
        self.held_tree = None       # arbol arrancado que lleva sobre la cabeza (estado "uproot")
        # animacion por capas (rig): piernas que pisan fuerte, maza que se levanta y descarga
        self.pose = Pose(); self.frame = None
        self.gait = 0.0; self.amp = 0.0; self.step_i = 0; self.prev = (x, y)
        self.wa = -78.0; self.psx = self.psy = 1.0; self.pox = self.poy = 0.0
        self.vis_h = BOSS_H

    def ignite(self, dps, secs):
        pass          # el jefe es inmune al fuego

    def hurt(self, w, amount, crit, dx, dy):
        if self.invulnerable or self.dying:
            return
        self.hp -= amount
        self.flash = 0.1
        ph = 1 if self.hp > self.maxhp * 0.66 else 2 if self.hp > self.maxhp * 0.33 else 3
        if ph != self.phase and self.hp > 0:
            self.phase = ph
            self.state, self.st = "roar", 1.0
            w.fx.append(Ring(self.x, self.y, 260, (255, 60, 40), 0.8, 8))
            w.game.shake(8, 0.5)
            sfx("boss")
        if self.hp <= 0:
            self.hp = 1
            self.dying = True
            self.alive = False
            w.on_boss_dead(self)

    def update(self, dt, w):
        self._think(dt, w)
        self.animate(dt, w)

    def _think(self, dt, w):
        p = w.player
        self.flash -= dt
        self.walk += dt * 5
        if self.dying or not p.alive:
            return
        if self.invulnerable:
            return
        d = dist(self.x, self.y, p.x, p.y)
        nx, ny = norm(p.x - self.x, p.y - self.y)
        if nx:
            self.facing = 1 if nx > 0 else -1
        self.st -= dt
        self.tree_cd -= dt
        sp = 64 + 14 * self.phase
        if self.state == "idle":
            x0, y0 = self.x, self.y
            w.move(self, nx * sp * dt, ny * sp * dt)
            if dist(x0, y0, self.x, self.y) < sp * dt * 0.45:   # TRABADO: si es un arbol, lo arranca y te lo tira
                t = self.tree_ahead(w, nx, ny)
                if t is not None:
                    self.uproot(w, t)
                    return
            if self.st <= 0:
                self.choose(w, p, d, nx, ny)
        elif self.state == "uproot":                     # lo tiene sobre la cabeza... y lo lanza al heroe
            if self.st <= 0:
                a = math.atan2(p.y - self.y, p.x - self.x)
                w.projs.append(Proj(self.x, self.y - 40, math.cos(a), math.sin(a), 330, 80, False, "tree", 22, 3.0))
                self.held_tree = None
                sfx("shoot")
                w.game.shake(4, 0.15)
                self.state, self.st = "idle", 0.7
        elif self.state == "roar":
            if self.st <= 0:
                self.state, self.st = "idle", 0.6
        elif self.state == "slam":                       # ataque basico: 50
            if self.st <= 0:
                ix, iy = self.x + self.dir[0] * 60, self.y + self.dir[1] * 60
                w.fx.append(Ring(ix, iy, 100, (255, 120, 60), 0.3))
                w.game.shake(7, 0.25)
                sfx("quake")
                if hasattr(w, "add_crack"):
                    w.add_crack(ix, iy, 0.45, life=3.0)               # grieta chica donde pega la maza
                for _ in range(int(14 * S.quality_k()) + 4):
                    w.fx.append(Debris(ix, iy, 200))
                if dist(self.x + self.dir[0] * 50, self.y + self.dir[1] * 50, p.x, p.y) < 100 + p.r:
                    p.hurt(w, 50, src=self)
                self.state, self.st = "idle", 0.9
        elif self.state == "throw":                      # arbol arrojado: 100
            if self.st <= 0:
                n = 1 if self.phase < 3 else 3
                for i in range(n):
                    a = math.atan2(p.y - self.y, p.x - self.x) + (i - (n - 1) / 2) * 0.35
                    w.projs.append(Proj(self.x, self.y - 40, math.cos(a), math.sin(a), 280, 100, False, "tree", 20, 3.0))
                sfx("shoot")
                self.state, self.st = "idle", 1.1
        elif self.state == "quake":                      # terremoto: 45 (hay que alejarse o hacer dash)
            if self.st <= 0:
                w.fx.append(Ring(self.x, self.y, 240, (255, 200, 80), 0.6, 8))
                w.game.shake(10, 0.5)
                sfx("quake")
                if hasattr(w, "add_crack"):
                    w.add_crack(self.x + self.facing * 40, self.y + 4, 0.8, life=4.0)
                for _ in range(int(22 * S.quality_k()) + 6):
                    w.fx.append(Debris(self.x + self.facing * 40, self.y, 300))
                if dist(self.x, self.y, p.x, p.y) < 240 + p.r:
                    p.hurt(w, 45, src=self)
                self.state, self.st = "idle", 1.0
        elif self.state == "wind":                       # embestida (fase 3)
            if self.st <= 0:
                self.state, self.st = "charge", 0.8
        elif self.state == "charge":
            x0, y0 = self.x, self.y
            w.move(self, self.dir[0] * 360 * dt, self.dir[1] * 360 * dt)
            if dist(x0, y0, self.x, self.y) < 360 * dt * 0.45:  # embestida contra un arbol: lo PATEA hacia el heroe
                t = self.tree_ahead(w, self.dir[0], self.dir[1])
                if t is not None and self.tree_cd <= 0:
                    self.kick_tree(w, t)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r:
                p.hurt(w, 50, src=self)
            if self.st <= 0:
                self.state, self.st = "idle", 1.0

    # ---- arboles: el jefe nunca se queda trabado
    def tree_ahead(self, w, dx, dy):
        """Arbol que le tapa el paso (cerca y hacia donde quiere ir), o None."""
        best, bd = None, 1e9
        cx, cy = int(self.x // 128), int(self.y // 128)
        for gx in (cx - 1, cx, cx + 1):
            for gy in (cy - 1, cy, cy + 1):
                for t in list(w.trees_in(gx, gy)):
                    tx, ty, tr = t[0], t[1], t[2]
                    d = dist(tx, ty, self.x, self.y)
                    ahead = (tx - self.x) * dx + (ty - self.y) * dy
                    if d < self.r + tr + 34 and ahead > -12 and d < bd:
                        best, bd = t, d
        return best

    def _tree_burst(self, w, t):
        tx, ty = t[0], t[1]
        for _ in range(int(18 * S.quality_k()) + 6):                 # tierra y raices
            w.fx.append(Debris(tx + random.uniform(-14, 14), ty, 260, random.choice(((96, 70, 44), (70, 50, 30), (120, 92, 60)))))
        for _ in range(int(14 * S.quality_k()) + 4):                 # hojas
            w.fx.append(Debris(tx + random.uniform(-20, 20), ty - 50, 200, random.choice(((70, 140, 60), (90, 170, 70), (50, 110, 50)))))
        w.fx.append(Ring(tx, ty, 60, (150, 120, 80), 0.35, 5))
        if hasattr(w, "add_crack"):
            w.add_crack(tx, ty, 0.4, life=3.0)                         # pozo donde estaba el arbol
        sfx("quake")

    def uproot(self, w, t):
        """Lo ARRANCA de raiz, lo levanta sobre la cabeza (0.55 s) y despues lo lanza (estado 'uproot')."""
        if not w.remove_tree(t):
            return
        self._tree_burst(w, t)
        w.game.shake(6, 0.25)
        self.held_tree = t
        self.tree_cd = 1.2
        self.state, self.st = "uproot", 0.55
        w.fx.append(DmgText(self.x, self.y - BOSS_H - 10, "¡GRRAAH!", False, (255, 200, 120)))

    def kick_tree(self, w, t):
        """En plena embestida lo PATEA: sale volando girando hacia el heroe sin que el jefe frene."""
        if not w.remove_tree(t):
            return
        self._tree_burst(w, t)
        w.game.shake(8, 0.3)
        self.tree_cd = 0.6
        p = w.player
        a = math.atan2(p.y - t[1], p.x - t[0])
        w.projs.append(Proj(t[0], t[1] - 30, math.cos(a), math.sin(a), 420, 90, False, "tree", 22, 3.0))
        sfx("crit")

    def choose(self, w, p, d, nx, ny):
        self.dir = (nx, ny)
        opts = ["throw", "quake"]
        if d < 110:
            opts = ["slam", "slam", "quake"]
        if self.phase == 3:
            opts.append("wind")
        st = random.choice(opts)
        self.state = st
        if st == "slam":
            self.st = 0.5
            w.fx.append(Warn(self.x + nx * 50, self.y + ny * 50, 100, 0.5))
        elif st == "throw":
            self.st = 0.7
        elif st == "quake":
            self.st = 0.9
            w.fx.append(Warn(self.x, self.y, 240, 0.9))
        elif st == "wind":
            self.st = 0.6
            w.fx.append(Warn(self.x, self.y, 40, 0.6))

    def animate(self, dt, w):
        """Pose del jefe por estado: pisadas pesadas (temblor y polvo), rugido, maza que se levanta y golpea,
        agachado al cargar la embestida e inclinado al embestir."""
        moved = dist(self.x, self.y, self.prev[0], self.prev[1])
        self.prev = (self.x, self.y)
        f = self.facing
        P = self.pose
        walking = moved / max(dt, 1e-3) > 10
        self.amp += ((1.0 if walking else 0.0) - self.amp) * min(1.0, dt * 6)
        self.gait += moved * 0.055
        walk_legs(P, self.gait, self.amp, BOSS_H / 26.0, f)
        P.bdy = 2.0 * P.bdy
        if int(self.gait / math.pi) != self.step_i:                        # PISADA: temblor + polvo
            self.step_i = int(self.gait / math.pi)
            if self.amp > 0.5 and not self.dying:
                w.game.shake(2.0, 0.08)
                for _ in range(3):
                    w.fx.append(Puff(self.x + f * 20 + random.uniform(-16, 16), self.y - 2, (120, 110, 100)))
        sx = sy = 1.0; ox = oy = 0.0
        rest = -90 + f * 12 + math.sin(self.gait) * 4 * self.amp
        tgt, k_ = rest, 8.0
        st = self.state
        if st == "slam":
            if self.st > 0.16:
                tgt, k_ = -90 - f * 70, 14.0                                # maza arriba-atras
                sx, sy = 1.04, 0.97
            else:
                tgt, k_ = (40 if f > 0 else 140), 40.0                     # golpe hacia adelante-abajo
                sx, sy = 0.96, 1.04; ox = f * 6
        elif st == "quake":
            if self.st > 0.2:
                tgt, k_ = -90 - f * 15, 10.0; sy = 1.06                    # la levanta sobre la cabeza
            else:
                tgt, k_ = 90 - f * 25, 40.0; sx, sy = 1.08, 0.92          # y la clava en el suelo
        elif st == "uproot":                                              # arbol arrancado sobre la cabeza
            tgt, k_ = -90 - f * 40, 12.0; sy = 1.05; ox = -f * 4
        elif st == "throw":
            tgt = -90 - f * 50 if self.st > 0.25 else -90 + f * 50
            ox = -f * 6 if self.st > 0.25 else f * 8
        elif st == "roar":
            tgt, k_ = -90 - f * 25, 10.0
            sy = 1.08 + 0.03 * math.sin(pygame.time.get_ticks() / 40.0)
            ox = random.uniform(-2, 2)
        elif st == "wind":
            tgt = -90 - f * 60; sx, sy = 1.08, 0.9; ox = random.uniform(-2, 2)
        elif st == "charge":
            tgt, k_ = -90 + f * 75, 16.0; sx, sy = 1.12, 0.92; ox = f * 6
        self.wa = ang_lerp(self.wa, tgt, 1 - math.exp(-dt * k_))
        P.wa = self.wa
        fk = 1 - math.exp(-dt * 16.0)
        self.psx += (sx - self.psx) * fk; self.psy += (sy - self.psy) * fk
        self.pox += (ox - self.pox) * fk; self.poy += (oy - self.poy) * fk
        P.sx, P.sy, P.ox, P.oy = self.psx, self.psy, self.pox, self.poy

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        rel = "sprites/enemigos/jefe_fase%d.png" % self.phase
        R = rig(rel, BOSS_H, None, self.facing < 0)
        if self.flash > 0:
            R = R.tinted_fx("white")
        sink = getattr(self, "sink", 0.0)
        pit = getattr(self, "pit", 0.0)
        if pit > 0:
            self.draw_pit(s, x, y, pit, back=True)
        if sink <= 0:
            shadow(s, x - 62, y - 10, 124, 22, 130)
            self.frame, _ = draw_rig(s, R, x, y, self.pose, owner=self)
        else:
            # MUERTE: se hunde en la grieta. Se dibuja en una capa aparte y se RECORTA en la linea del suelo:
            # la parte de abajo desaparece de verdad dentro del pozo (no baja "flotando" sobre el pasto).
            tw, th = BOSS_H * 2, BOSS_H + 60
            fy = BOSS_H + 40
            lay = getattr(self, "_sink_lay", None)
            if lay is None or lay.get_size() != (tw, th):
                lay = self._sink_lay = pygame.Surface((tw, th), pygame.SRCALPHA)
            lay.fill((0, 0, 0, 0))
            self.frame, _ = draw_rig(lay, R, tw // 2, fy, self.pose, owner=self)
            vis = int(fy - sink)
            if vis > 0:
                dx = getattr(self, "sink_shake", 0)
                s.blit(lay, (x - tw // 2 + dx, y - fy + int(sink)), (0, 0, tw, vis))
        if pit > 0:
            self.draw_pit(s, x, y, pit, back=False)
        if self.held_tree is not None and sink <= 0:                      # el arbol que va a tirar, sobre la cabeza
            from .world import make_tree
            im = pygame.transform.rotate(make_tree(2, 96, "verde"), 90 if self.facing > 0 else -90)
            s.blit(im, (x - im.get_width() // 2, y - BOSS_H - im.get_height() // 2 + 30))
        self.vis_h = R.h
        if self.state in ("roar", "wind", "charge") and sink <= 0:
            if self.state == "roar":
                ptext(s, "¡EL MALDITO JEFE!", x, y - BOSS_H - 30, (255, 70, 50), scale=4, center=True)

    def draw_pit(self, s, x, y, k, back):
        """Pozo al inframundo bajo el jefe: fondo negro con brillo de lava (atras) y labio delantero encendido (adelante)."""
        rw, rh = int(150 * k), int(40 * k)
        if rw < 8 or rh < 4:
            return
        t = pygame.time.get_ticks() / 1000.0
        if back:
            pygame.draw.ellipse(s, (60, 14, 6), (x - rw - 6, y - rh // 2 - 6, rw * 2 + 12, rh + 12))
            pygame.draw.ellipse(s, (8, 2, 2), (x - rw, y - rh // 2, rw * 2, rh))
            g = 120 + int(80 * (0.5 + 0.5 * math.sin(t * 9)))
            if rw > 14 and rh > 14:
                pygame.draw.ellipse(s, (g, 40, 10), (x - rw + 10, y - rh // 2 + 6, rw * 2 - 20, rh - 10), 2)
        else:
            g = 190 + int(60 * (0.5 + 0.5 * math.sin(t * 7)))
            r_ = pygame.Rect(x - rw, y - rh // 2, rw * 2, rh)
            pygame.draw.arc(s, (255, g, 80), r_, math.pi * 1.05, math.pi * 1.95, 4)
            pygame.draw.arc(s, (120, 30, 10), (x - rw - 5, y - rh // 2 - 3, rw * 2 + 10, rh + 6), math.pi * 1.05, math.pi * 1.95, 3)


# =====================================================================  BARCO DEL PESQUERO (rediseño total)
"""El barco se dibuja en la grilla de ARTE (84x62 pixeles de arte) y se amplia x PX, igual que los arboles:
casco de tablas (tracas) con franja roja y regala clara, cubierta vista en 3/4, mastil, botavara, vela mayor y foque
de lona con costuras, jarcia fina, banderin, barril y cabo. Contorno oscuro de 1 pixel de arte.
La parte sumergida no se dibuja: el agua "corta" el casco en la linea de flotacion y debajo va un reflejo ondulado."""
BOAT_ART_W, BOAT_ART_H, BOAT_WL = 86, 62, 50      # ancho, alto y linea de flotacion (en pixeles de arte)
_boat_cache = {}

_WOOD = ((128, 84, 48), (116, 76, 44))
_SEAM = (82, 52, 30)
_CANVAS = (238, 230, 206)
_ROPE = (62, 46, 34)


def _hull_top(x):
    return 40 - round(3 * (x / 82.0) ** 2.5)                    # arrufo: la proa sube apenas


def _hull_bot(x):
    yb = 57
    if x < 4:
        yb = 52 + x                                             # espejo de popa
    if x > 52:
        yb = 57 - round(((x - 52) / 30.0) ** 2 * 22)            # la proa se afina hasta la punta
    return yb


def boat_art(pennant=0):
    """Barco lateral (arte sin ampliar). pennant: cuadro del banderin (0/1)."""
    key = ("art", pennant)
    if key in _boat_cache:
        return _boat_cache[key]
    rnd = random.Random(55)
    a = pygame.Surface((BOAT_ART_W, BOAT_ART_H), pygame.SRCALPHA)
    # --- cubierta vista desde arriba (3/4): franja de tablas por encima de la regala
    for x in range(5, 74):
        top = _hull_top(x)
        a.set_at((x, top - 5), (140, 96, 56))                   # regala del lado lejano
        for y in range(top - 4, top):
            c = (178, 134, 86) if (x + (y % 2) * 5) % 11 else (150, 108, 66)
            a.set_at((x, y), c)
    # --- casco: tracas horizontales con costuras, franja pintada, sombreado hacia abajo
    for x in range(0, 83):
        yt, yb = _hull_top(x), min(_hull_bot(x), BOAT_WL - 1)
        for y in range(yt, yb + 1):
            r = y - yt
            if r == 0:
                c = (204, 158, 102)
            elif r == 1:
                c = (172, 126, 76)
            elif r in (5, 6):
                c = (176, 54, 42) if r == 5 else (142, 42, 34)  # franja roja
            elif (r - 2) % 3 == 2:
                c = _SEAM
            else:
                c = _WOOD[((r - 2) // 3) % 2]
                if rnd.random() < 0.07:
                    c = shade(c, -14)                           # veta
            k = (y - yt) / max(1, (_hull_bot(x) - yt))
            c = shade(c, -int(30 * k))                          # mas oscuro hacia el agua
            if x < 2:
                c = shade(c, -26)                               # espejo de popa en sombra
            a.set_at((x, y), c)
        if x % 9 == 4:                                          # remaches de las cuadernas
            a.set_at((x, yt + 3), (70, 46, 28))
    for y in range(BOAT_WL - 3, BOAT_WL):                       # banda humeda/algas en la flotacion
        for x in range(1, 80):
            if _hull_top(x) < y <= _hull_bot(x):
                a.set_at((x, y), (62, 72, 44) if (x + y) % 3 else (48, 58, 36))
    # --- barril y rollo de cabo sobre cubierta
    for y in range(30, 37):
        for x in range(60, 66):
            c = (150, 100, 58) if x not in (60, 65) else (112, 74, 42)
            if y in (31, 35):
                c = (120, 124, 130)                              # zunchos de metal
            a.set_at((x, y), c)
    pygame.draw.ellipse(a, (176, 150, 100), (9, 33, 8, 4))
    pygame.draw.ellipse(a, (130, 106, 70), (11, 34, 4, 2))
    # --- mastil y botavara
    for y in range(3, 37):
        a.set_at((34, y), (190, 140, 86)); a.set_at((35, y), (138, 96, 56))
    for x in range(13, 36):
        a.set_at((x, 30), (150, 106, 62)); a.set_at((x, 31), (112, 76, 44))
    # --- vela mayor (triangulo con barriga) y foque
    for y in range(5, 30):
        k = (y - 5) / 25.0
        left = 33 - int(19 * k + 2 * math.sin(k * math.pi))
        for x in range(left, 34):
            c = _CANVAS
            if (x - left) < 2:
                c = (250, 244, 226)                               # borde iluminado
            elif x % 5 == 0:
                c = (218, 208, 182)                               # costuras
            elif y > 24:
                c = (222, 212, 188)                               # sombra del pie
            a.set_at((x, y), c)
    for y in range(7, 33):
        k = (y - 7) / 26.0
        right = 37 + int(28 * k)
        for x in range(36, right):
            c = (226, 216, 190) if x % 5 else (206, 194, 168)
            if x == right - 1:
                c = (244, 236, 214)
            a.set_at((x, y), c)
    outline_art(a)
    # --- jarcia (lineas finas, sin contorno) y banderin
    pygame.draw.line(a, _ROPE, (35, 3), (82, _hull_top(82)))
    pygame.draw.line(a, _ROPE, (34, 3), (1, _hull_top(1) - 1))
    fl = ((36, 1), (40, 2), (36, 4)) if pennant == 0 else ((36, 1), (41, 3), (36, 4))
    pygame.draw.polygon(a, (210, 50, 44), fl)
    a.set_at((36, 1), (250, 120, 100))
    _boat_cache[key] = a
    return a


def boat_sprite(pennant=0):
    key = ("spr", pennant)
    if key not in _boat_cache:
        _boat_cache[key] = px_up(boat_art(pennant))
    return _boat_cache[key]


def boat_reflection(frame=0):
    """Reflejo del barco en el agua (invertido, oscuro, ondulado por filas) + espuma en la linea de flotacion."""
    key = ("refl", frame % 2)
    if key in _boat_cache:
        return _boat_cache[key]
    art = boat_art(0)
    w = BOAT_ART_W
    rows = BOAT_WL
    r = pygame.Surface((w + 4, rows), pygame.SRCALPHA)
    for i in range(rows):                                     # fila i del reflejo = fila (WL-1-i) del barco
        src_y = BOAT_WL - 1 - i
        off = (1 if (i // 3 + frame) % 2 else -1) if i > 3 else 0
        for x in range(w):
            c = art.get_at((x, src_y))
            if c[3] > 40:
                r.set_at((x + 2 + off, i), (c[0] // 4, c[1] // 4 + 14, c[2] // 4 + 40, 110 - i * 2))
    for x in range(2, 82):                                    # espuma pegada al casco
        if (x + frame * 3) % 7 < 4:
            r.set_at((x + 2, 0), (226, 242, 248, 230))
        if (x + frame * 2) % 11 < 3:
            r.set_at((x + 1, 1), (160, 214, 232, 180))
    spr = px_up(r)
    _boat_cache[key] = spr
    return spr


class Boat:
    """Barco amarrado del Viejo Pescador. Lo dibuja la Aldea (draw_fn) en su linea de flotacion; se mece 1 pixel de arte."""

    def __init__(self, x, y):
        self.x, self.y = x, y              # (x, y) = punta de popa en la linea de flotacion (mundo)

    def bob(self, t):
        return PX if math.sin(t * 1.7) > 0.35 else 0

    def draw_reflection(self, s, ox, oy, t):
        rf = boat_reflection(int(t * 3))
        s.blit(rf, (self.x - ox - 2 * PX, self.y - oy + self.bob(t) // 2))

    def draw(self, s, sx, sy, t, plate=False):
        """sx, sy: posicion en pantalla de (x, y). plate=True: placa "PRIVADO" clavada en el casco (barco bloqueado)."""
        spr = boat_sprite(int(t * 4) % 2)
        top = sy - BOAT_WL * PX + self.bob(t)
        s.blit(spr, (sx, top))
        if plate:                                               # se mece CON el barco: misma grilla de pixel
            pl = private_plate()
            s.blit(pl, (sx + PRIV_AT[0] * PX, top + PRIV_AT[1] * PX))


# placa chica "PRIVADO" en el costado del casco, cerca de la popa (pixeles de arte del barco)
PRIV_AT = (5, 36)
_MINI = {"P": ("###", "#.#", "###", "#..", "#.."), "R": ("##.", "#.#", "##.", "#.#", "#.#"),
         "I": ("###", ".#.", ".#.", ".#.", "###"), "V": ("#.#", "#.#", "#.#", "#.#", ".#."),
         "A": (".#.", "#.#", "###", "#.#", "#.#"), "D": ("##.", "#.#", "#.#", "#.#", "##."),
         "O": ("###", "#.#", "#.#", "#.#", "###")}


def private_plate(txt="PRIVADO"):
    """Placa de chapa a la densidad de pixel del barco: letra de 3x5, borde fino oscuro, fondo claro y letras
    oscuras (alto contraste). 31x9 celdas de arte -> ~1/3 del largo del casco. Cacheada."""
    key = ("plate", txt)
    if key in _boat_cache:
        return _boat_cache[key]
    tw = len(txt) * 4 - 1
    aw, ah = tw + 4, 9
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    pygame.draw.rect(a, (26, 14, 8), (0, 0, aw, ah))                     # borde fino oscuro
    pygame.draw.rect(a, (236, 226, 196), (1, 1, aw - 2, ah - 2))         # chapa clara
    pygame.draw.rect(a, (196, 184, 150), (1, ah - 2, aw - 2, 1))         # canto inferior sombreado
    for i, ch in enumerate(txt):
        for yy, row in enumerate(_MINI.get(ch, ("...",) * 5)):
            for xx, c in enumerate(row):
                if c == "#":
                    a.set_at((2 + i * 4 + xx, 2 + yy), (120, 16, 14))     # letras rojo oscuro
    spr = _boat_cache[key] = px_up(a)
    return spr


# ---------------------------------------------------------------------  CUBIERTA (zona "mar", vista desde arriba)
_deck_cache = {}


def deck_span(y, L, Hh):
    """Borde izquierdo y derecho (pixeles de arte) de la cubierta vista desde arriba en la fila y."""
    cy = Hh / 2.0
    ny = abs(y - cy) / cy
    return 6 + round(6 * ny ** 2), L - 2 - round(52 * ny ** 1.6)


def ship_deck_art(L=220, Hh=105):
    """Barco visto desde arriba para la zona del mar: casco con regala y candeleros, tablas a lo largo con
    juntas escalonadas, escotilla, base del mastil, barriles, timon y rollo de cabo. Arte sin ampliar."""
    key = (L, Hh)
    if key in _deck_cache:
        return _deck_cache[key]
    rnd = random.Random(9)
    a = pygame.Surface((L, Hh + 6), pygame.SRCALPHA)
    cy = Hh / 2.0

    def span(y):
        return deck_span(y, L, Hh)

    for y in range(Hh):                                       # sombra del casco sobre el agua
        l, r = span(y)
        for x in range(l + 2, r + 2):
            a.set_at((x, y + 5), (10, 30, 60, 90))
    planks = ((166, 120, 74), (158, 112, 68), (172, 126, 80), (150, 106, 64))
    for y in range(Hh):
        l, r = span(y)
        for x in range(l, r):
            edge = min(x - l, r - 1 - x, y, Hh - 1 - y)
            if edge < 2:
                c = (120, 80, 46)                              # casco exterior
            elif edge < 5:
                c = (196, 150, 98) if edge == 4 else (160, 114, 68)     # regala
            else:
                row = (y - 5) // 4
                if (y - 5) % 4 == 3:
                    c = (92, 62, 38)                           # junta entre tablas
                elif (x + row * 9) % 26 == 0:
                    c = (104, 70, 42)                          # junta escalonada
                else:
                    c = planks[row % 4]
                    if rnd.random() < 0.05:
                        c = shade(c, -14)
            a.set_at((x, y), c)
        if 0 < y < Hh - 1 and y % 12 == 6:                     # candeleros de la regala
            a.set_at((l + 3, y), (226, 186, 130)); a.set_at((r - 4, y), (226, 186, 130))
    for x in range(14, L - 60, 12):
        a.set_at((x, 3), (226, 186, 130)); a.set_at((x, Hh - 4), (226, 186, 130))

    def box(x, y, w, h, c, ring=None):
        pygame.draw.rect(a, shade(c, -40), (x, y + 1, w, h))
        pygame.draw.rect(a, c, (x, y, w, h - 1))
        pygame.draw.rect(a, shade(c, 24), (x, y, w, 1))
        if ring:
            pygame.draw.rect(a, ring, (x, y + h // 2, w, 1))

    # escotilla con rejilla
    box(int(L * 0.25), int(cy) - 8, 18, 16, (124, 84, 50))
    for k in range(int(L * 0.25) + 2, int(L * 0.25) + 16, 3):
        pygame.draw.line(a, (78, 52, 30), (k, int(cy) - 6), (k, int(cy) + 5))
    # base del mastil (sombra + tronco)
    mx_ = int(L * 0.51)
    pygame.draw.circle(a, (60, 40, 26), (mx_ + 1, int(cy) + 3), 6)
    pygame.draw.circle(a, (150, 104, 60), (mx_, int(cy) + 1), 5)
    pygame.draw.circle(a, (192, 142, 88), (mx_ - 1, int(cy)), 2)
    # barriles
    for bx, by in ((26, 14), (36, 14), (26, Hh - 21)):
        pygame.draw.circle(a, (70, 46, 28), (bx + 1, by + 1), 5)
        pygame.draw.circle(a, (156, 104, 60), (bx, by), 5)
        pygame.draw.circle(a, (120, 124, 130), (bx, by), 3, 1)
        a.set_at((bx - 1, by - 2), (206, 160, 104))
    # timon en la popa
    pygame.draw.circle(a, (96, 64, 38), (14, int(cy)), 6, 2)
    for ang in range(0, 360, 45):
        dx, dy = math.cos(math.radians(ang)) * 7, math.sin(math.radians(ang)) * 7
        a.set_at((round(14 + dx), round(cy + dy)), (170, 122, 74))
    a.set_at((14, int(cy)), (200, 150, 96))
    # rollo de cabo en la proa
    for rr, c in ((5, (176, 150, 100)), (3, (140, 116, 76)), (1, (110, 90, 60))):
        pygame.draw.circle(a, c, (L - 44, int(cy)), rr, 1 if rr > 1 else 0)
    outline_art(a, skip=((10, 30, 60),))
    _deck_cache[key] = a
    return a


def ship_deck_sprite(L=220, Hh=105):
    key = ("spr", L, Hh)
    if key not in _deck_cache:
        _deck_cache[key] = px_up(ship_deck_art(L, Hh))
    return _deck_cache[key]


# =====================================================================  FORMAS DEL DRUIDA (pixel art por codigo)
"""Rinoceronte y Anaconda dibujados en la grilla de ARTE (1 px = 1 pixel de arte) y ampliados x PX,
con contorno oscuro de 1 pixel de arte y sombreado en 3 tonos, igual que el resto de los sprites. 2 cuadros de
caminata cada uno (+ cuadros especiales: rino embistiendo, anaconda con la panza llena / lengua)."""
_form_cache = {}


def _fsurf(w, h):
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _rhino_art(frame, charge=False):
    a = _fsurf(34, 22)
    G1, G2, G3, G4 = (150, 150, 162), (126, 126, 140), (98, 98, 112), (178, 178, 190)
    leg = (88, 88, 100)
    # patas (2 cuadros: pares alternados)
    for i, lx in enumerate((7, 11, 19, 23)):
        up = 1 if (frame == 1 and i in (0, 3)) or (frame == 0 and i in (1, 2)) and not charge else 0
        dx_ = (1 if frame == 1 and i % 2 == 0 else 0)
        pygame.draw.rect(a, leg, (lx + dx_, 15 - up, 3, 6))
        pygame.draw.rect(a, (60, 60, 72), (lx + dx_, 20 - up, 3, 1))
    # cuerpo
    pygame.draw.ellipse(a, G2, (3, 5, 24, 13))
    pygame.draw.rect(a, G2, (6, 6, 18, 11))
    pygame.draw.rect(a, G1, (7, 5, 15, 3))
    pygame.draw.rect(a, G4, (9, 5, 9, 1))
    pygame.draw.rect(a, G3, (5, 14, 20, 3))
    for px_ in (11, 17):                                           # placas de la armadura
        pygame.draw.line(a, G3, (px_, 7), (px_ - 1, 15))
    # cabeza (baja al embestir)
    hy = 9 if not charge else 11
    pygame.draw.rect(a, G1, (24, hy - 1, 7, 7))
    pygame.draw.rect(a, G2, (26, hy + 4, 6, 2))
    pygame.draw.rect(a, G4, (24, hy - 1, 5, 1))
    a.set_at((26, hy + 1), (20, 14, 18))                            # ojo
    pygame.draw.rect(a, G2, (23, hy - 3, 2, 3))                     # oreja
    # cuernos
    HORN, HORN_D = (238, 232, 214), (196, 188, 166)
    for k in range(5):
        pygame.draw.rect(a, HORN if k < 3 else HORN_D, (30 - k // 2, hy - 2 - k, 2 if k < 2 else 1, 1))
    pygame.draw.rect(a, HORN, (29, hy - 1, 3, 2))
    a.set_at((27, hy - 2), HORN_D); a.set_at((27, hy - 3), HORN)
    # cola
    pygame.draw.line(a, G3, (3, 9), (1, 12))
    outline_art(a)
    return a


# ANACONDA (#11, rework): 52x30 de arte. Cuerpo = tubo que se afina hacia la cola y ondula en S sobre el piso; el
# cuello se levanta en curva y la cabeza (cuña con ceja, ojo de pupila rasgada, fosas y labio) mira al frente.
# Sombreado por pixel segun la posicion dentro del tubo: brillo arriba, base, sombra abajo y PANZA de escamas
# claras con juntas; lomo con rombos oscuros de centro dorado. Contorno oscuro de 1 pixel de arte.
SNK_OUT = (16, 28, 18)
SNK_HI, SNK_B, SNK_M, SNK_SH = (156, 200, 96), (98, 152, 64), (70, 116, 50), (42, 78, 38)
SNK_BELLY, SNK_BELLY_D = (218, 208, 134), (172, 160, 94)
SNK_SPOT, SNK_GOLD = (30, 54, 30), (204, 174, 72)
SNK_TONGUE, SNK_MOUTH = (222, 46, 58), (120, 24, 34)
VENOM_HI, VENOM, VENOM_D = (214, 255, 150), (132, 232, 70), (58, 140, 40)


SNAKE_FRAMES = 8                       # ciclo de ondulacion: 8 cuadros (antes 2: se veia a los saltos)
# ESCUPIR en etapas: 0 = boca cerrada · 1 = AMAGUE (cabeza atras, boca entreabierta) · 2 = LATIGAZO (cabeza adelante,
# mandibula abierta del todo, gota de veneno) · 3 = RECUPERA (vuelve, boca a medio cerrar)
SNAKE_HEAD_OFF = {0: (0.0, 0.0), 1: (-2.0, -1.0), 2: (2.0, 1.0), 3: (1.0, 0.5)}
SNAKE_JAW = {0: 0, 1: 1, 2: 3, 3: 1}


def _snake_path(frame, idle=False, spit=0):
    """Linea central (x, y, radio) de cola a cuello, muestreada cada 0.5 pixel de arte. frame 0..7 = fase de la onda
    (una vuelta completa de 2 pi en 8 cuadros: el movimiento es continuo). Quieta (idle) la onda es la mitad de alta
    (respira) y al escupir el cuello se ESTIRA hacia adelante / se recoge hacia atras."""
    out = []
    n = 64
    ph = frame * TAU / SNAKE_FRAMES
    amp = 1.1 if idle else 2.2
    for i in range(n + 1):
        u = i / float(n)
        x = 2.5 + u * 31.0
        y = 22.5 + math.sin(u * 7.2 + ph) * amp * (0.35 + 0.65 * u)
        r = 0.8 + 3.4 * min(1.0, u / 0.45)                              # cola fina -> cuerpo grueso
        if u > 0.85:
            r -= (u - 0.85) * 4.0                                       # se afina un poco hacia el cuello
        out.append((x, y, r))
    # cuello: curva (bezier) desde el final del cuerpo hasta la nuca, levantado; la nuca sube y baja con la onda
    x0, y0, r0 = out[-1]
    hdx, hdy = SNAKE_HEAD_OFF.get(spit, (0.0, 0.0))
    cx, cy = 41.0 + hdx * 0.5, y0 - 1.0
    x1, y1 = 37.5 + hdx, 12.0 + math.sin(ph) * (0.4 if idle else 0.7) + hdy
    for i in range(1, 25):
        u = i / 24.0
        x = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * cx + u * u * x1
        y = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy + u * u * y1
        out.append((x, y, r0 - 0.5 * u))
    return out


def _snake_art(frame, belly=False, tongue=False, spit=0, idle=False):
    W_, H_ = 52, 30
    a = _fsurf(W_, H_)
    spit = int(spit)
    path = _snake_path(frame, idle, spit)
    nb = 65                                                             # muestras del cuerpo (el resto es cuello)
    if belly:                                                           # BULTO de la presa tragada
        path = [(x, y - (1.6 * math.sin((i - 22) / 18.0 * math.pi) if 22 <= i <= 40 else 0),
                 r + (2.4 * math.sin((i - 22) / 18.0 * math.pi) if 22 <= i <= 40 else 0)) for i, (x, y, r) in enumerate(path)]
    # rasterizado: cada muestra "estampa" su circulo y cada pixel se queda con la muestra MAS cercana (mismo resultado
    # que recorrer todo el camino por pixel, ~25 veces mas rapido: los 8 cuadros nuevos no traban al aparecer)
    near = {}
    for i, (x, y, r) in enumerate(path):
        rr = r * r
        for py in range(max(0, int(y - r) - 1), min(H_, int(y + r) + 2)):
            for px_ in range(max(0, int(x - r) - 1), min(W_, int(x + r) + 2)):
                d = (px_ + 0.5 - x) ** 2 + (py + 0.5 - y) ** 2
                if d <= rr:
                    cur = near.get((px_, py))
                    if cur is None or d < cur[0]:
                        near[(px_, py)] = (d, i)
    for (px_, py), (bd, bi) in near.items():
            x, y, r = path[bi]
            neck = bi >= nb
            v = (py + 0.5 - y) / max(0.6, r)                            # -1 arriba ... +1 abajo del tubo
            if neck:                                                    # en el cuello la panza mira al frente
                v = (px_ + 0.5 - x) / max(0.6, r) * 0.9 - 0.2
            if v > 0.45 and r > 1.6:
                col = SNK_BELLY_D if (px_ + (0 if neck else py)) % 3 == 0 else SNK_BELLY      # escamas de la panza
            elif v > 0.2:
                col = SNK_SH
            elif v < -0.55 and r > 1.4:
                col = SNK_HI
            elif v < -0.15:
                col = SNK_B
            else:
                col = SNK_M
            if not neck and r > 2.2 and abs(v) < 0.5 and bi % 9 in (3, 4, 5):          # rombos del lomo
                mid = bi % 9 == 4 and abs(v) < 0.2
                col = SNK_GOLD if mid else SNK_SPOT
            a.set_at((px_, py), col)
    # ---- CABEZA (cuña vista de costado), mira a la derecha. Va PEGADA a la nuca: sube/baja con la onda y se
    # adelanta / se recoge en cada etapa del escupitajo (antes saltaba 1 pixel entre 2 cuadros)
    ph = frame * TAU / SNAKE_FRAMES
    hdx, hdy = SNAKE_HEAD_OFF.get(spit, (0.0, 0.0))
    hx = 36 + int(round(hdx))
    hy = 9 + int(round(math.sin(ph) * (0.4 if idle else 0.7) + hdy + 0.5))
    jaw = SNAKE_JAW.get(spit, 0)
    head = ("..oooooo....",
            ".oHHHHHHoo..",
            "oHBBBBBBBBo.",
            "oBBBBBBBBBBo",
            "oMMMMMMMMMMo",
            ".oSSSSSSSoo.")
    pal = {"o": SNK_OUT, "H": SNK_HI, "B": SNK_B, "M": SNK_M, "S": SNK_SH}
    for j, row in enumerate(head):
        for i, ch in enumerate(row):
            if ch != ".":
                a.set_at((hx + i, hy - 3 + j), pal[ch])
    for i in range(10):                                                 # mandibula (baja por etapas al escupir)
        a.set_at((hx + 1 + i, hy + 3 + jaw), SNK_BELLY if i < 9 else SNK_OUT)
    if jaw:                                                             # boca abierta: interior y colmillos
        for i in range(8):
            for k in range(jaw + 1):
                a.set_at((hx + 2 + i, hy + 2 + k), SNK_MOUTH)
        a.set_at((hx + 9, hy + 2), (240, 236, 220)); a.set_at((hx + 6, hy + 2), (240, 236, 220))
        if jaw >= 2:                                                    # colmillos de abajo con la boca bien abierta
            a.set_at((hx + 8, hy + 2 + jaw), (240, 236, 220))
    if spit == 2:                                                       # LATIGAZO: sale la gota de veneno
        a.set_at((hx + 10, hy + 3), VENOM); a.set_at((hx + 11, hy + 3), VENOM_HI); a.set_at((hx + 12, hy + 4), VENOM)
        a.set_at((hx + 13, hy + 3), VENOM_HI); a.set_at((hx + 12, hy + 2), VENOM)
    elif spit == 3:                                                     # RECUPERA: gotita que queda colgando
        a.set_at((hx + 10, hy + 3 + jaw), VENOM)
    for i in range(4):                                                  # ceja huesuda
        a.set_at((hx + 5 + i, hy - 2), SNK_SH)
    a.set_at((hx + 6, hy - 1), (250, 222, 64)); a.set_at((hx + 7, hy - 1), (250, 222, 64))      # ojo amarillo
    a.set_at((hx + 7, hy - 1), (18, 12, 16)); a.set_at((hx + 6, hy), (200, 170, 40))           # pupila + sombra
    if spit in (1, 2):                                                  # entrecierra el ojo al atacar
        a.set_at((hx + 6, hy - 1), SNK_SH)
    a.set_at((hx + 10, hy), SNK_OUT)                                    # fosa nasal
    if tongue and not jaw:                                              # lengua bifida
        for i in range(3):
            a.set_at((hx + 12 + i, hy + 2), SNK_TONGUE)
        a.set_at((hx + 15, hy + 1), SNK_TONGUE); a.set_at((hx + 15, hy + 3), SNK_TONGUE)
    outline_art(a, SNK_OUT, skip=(SNK_TONGUE, VENOM, VENOM_HI))
    return a


SHURIKEN = ((
    "...o...",
    "..oSo..",
    "ooSHSoo",
    "oSHoHSo",
    "ooSHSoo",
    "..oSo..",
    "...o..."), (
    "o.....o",
    ".oS.So.",
    ".SHoHS.",
    "..oHo..",
    ".SHoHS.",
    ".oS.So.",
    "o.....o"))


def shuriken_sprite(frame=0, k=PX):
    """Shuriken en pixel art (7x7 de arte); 2 cuadros = gira. Tambien lo usa el HUD del Asesino."""
    key = ("shur", frame, k)
    sp = _form_cache.get(key)
    if sp is None:
        a = _fsurf(7, 7)
        for y, r in enumerate(SHURIKEN[frame % 2]):
            for x, ch in enumerate(r):
                if ch != ".":
                    a.set_at((x, y), {"o": (24, 22, 30), "S": (176, 184, 200), "H": (236, 240, 248)}[ch])
        sp = pygame.transform.scale(a, (7 * k, 7 * k))
        _form_cache[key] = sp
    return sp


def form_sprite(kind, frame, flip=False, **kw):
    key = (kind, frame, flip, tuple(sorted(kw.items())))
    sp = _form_cache.get(key)
    if sp is None:
        art = {"rino": _rhino_art, "anaconda": _snake_art}[kind](frame, **kw)
        sp = px_up(art)
        if flip:
            sp = pygame.transform.flip(sp, True, False)
        _form_cache[key] = sp
    return sp


# =====================================================================  EFECTOS DE LAS HABILIDADES NUEVAS
class FlyingCorpse:
    """Enemigo que murio atropellado por el rinoceronte: sale volando en arco girando y cae con polvo."""
    # atributos comunes de TODO lo que vive en world.projs (el juego los consulta en bucles genericos: luces,
    # parry, perlas de Tentass). Faltaba alguno y crasheaba (error.log: FallingArrow sin "r").
    friendly = False
    parryable = False
    r = 14
    kind, crit, h = "fx", False, 0

    def __init__(self, e, dx, dy, speed):
        self.surf = e.frame.copy() if getattr(e, "frame", None) is not None else img(e.t["sprite"], e.t["h"])
        self.x, self.y = e.x, e.y
        self.vx, self.vy = dx * speed * 0.8, dy * speed * 0.8
        self.z, self.vz = 0.0, -random.uniform(420, 560)
        self.rot, self.vr = 0.0, random.choice((-1, 1)) * random.uniform(540, 900)
        self.life = 2.2
        self.landed = False
        self.alive = True

    def update(self, dt, w):
        self.life -= dt
        if not self.landed:
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.vz += 1500 * dt
            self.z += self.vz * dt
            self.rot += self.vr * dt
            if self.z >= 0:
                self.z = 0
                self.landed = True
                self.life = min(self.life, 0.6)
                for _ in range(8):
                    w.fx.append(Puff(self.x + random.uniform(-14, 14), self.y))
                w.game.shake(3, 0.12)
        if self.life <= 0:
            self.alive = False

    def draw(self, s, ox, oy):
        if self.landed and int(self.life * 20) % 2:
            return
        r = pygame.transform.rotate(self.surf, self.rot)
        x, y = self.x - ox, self.y - oy + self.z
        shadow(s, self.x - ox - 14, self.y - oy - 4, 28, 8, 90)
        s.blit(r, (x - r.get_width() // 2, y - r.get_height() // 2 - 26))


class AcidPool:
    """Charco de moco acido: corroe (daño por segundo) y frena a los enemigos que lo pisan durante 3.5 s."""
    friendly = False          # atributos comunes de todo lo que vive en world.projs (bucles genericos)
    parryable = False
    kind, crit, h = "fx", False, 0

    def __init__(self, x, y, r=56):
        self.x, self.y, self.r = x, y, r
        self.life = 3.5
        self.tick = 0.0
        self.alive = True

    def update(self, dt, w):
        self.life -= dt
        self.tick -= dt
        if self.tick <= 0:
            self.tick = 0.25
            for e in w.enemies:
                if e.alive and not getattr(e, "held", False) and dist(e.x, e.y, self.x, self.y) < self.r + e.r:
                    hit_enemy(w, e, G.damage(True) * 0.35 + 3, False, 0, 0, depth=1, color=(150, 255, 90))
                    e.slow_t = max(getattr(e, "slow_t", 0), 0.6)
        if random.random() < dt * 10:
            a = random.uniform(0, TAU); rr = random.uniform(0, self.r * 0.8)
            w.fx.append(Spark(self.x + math.cos(a) * rr, self.y + math.sin(a) * rr * 0.5, (150, 255, 90), 40, 0.5, 2))
        if self.life <= 0:
            self.alive = False

    def draw(self, s, ox, oy):
        k = min(1.0, self.life / 0.6)
        rw, rh = int(self.r * k), int(self.r * 0.45 * k)
        if rw < 4:
            return
        x, y = self.x - ox, self.y - oy
        pygame.draw.ellipse(s, (60, 110, 30), (x - rw, y - rh, rw * 2, rh * 2))
        pygame.draw.ellipse(s, (130, 220, 70), (x - rw + 4, y - rh + 2, rw * 2 - 8, rh * 2 - 4))
        t = pygame.time.get_ticks() / 1000.0
        for i in range(4):                                             # burbujas que revientan
            bx = x + math.cos(i * 1.7 + t) * rw * 0.5
            by = y + math.sin(i * 2.3 + t) * rh * 0.5
            pygame.draw.circle(s, (210, 255, 150), (int(bx), int(by)), 2 + int(t * 3 + i) % 2)


class SpitBody:
    """La criatura tragada, ESCUPIDA por la anaconda: vuela cubierta de moco acido; al chocar con otro enemigo (o una
    pared, o al caer) revienta: daño fuerte al golpeado + salpicadura acida en area + charco corrosivo. La criatura
    escupida muere en el impacto (cuenta como baja normal: XP y botin)."""
    kind, crit, h = "fx", False, 0
    parryable = False
    r = 16

    def __init__(self, e, dx, dy):
        self.e = e
        self.x, self.y = e.x, e.y
        self.dx, self.dy = dx, dy
        self.speed = 560
        self.life = 0.75
        self.rot = 0.0
        self.alive = True
        self.friendly = True
        self.r = 14
        self.h = 18
        self.kind = "spit"
        self.surf = e.frame.copy() if getattr(e, "frame", None) is not None else img(e.t["sprite"], e.t["h"])
        slime = self.surf.copy()
        slime.fill((120, 255, 80, 255), special_flags=pygame.BLEND_RGBA_MULT)
        self.surf = slime

    def splat(self, w, target=None):
        if not self.alive:
            return
        self.alive = False
        e = self.e
        e.held = False
        e.x, e.y = self.x, self.y
        dmg = G.damage(True) * 3.0 + 40
        if target is not None:
            hit_enemy(w, target, dmg, True, self.dx, self.dy, color=(150, 255, 90))
            target.ignite(G.damage(True) * 0.5 + 4, 4.0)
        for o in w.enemies:
            if o.alive and o is not target and o is not e and not getattr(o, "held", False) and dist(o.x, o.y, self.x, self.y) < 80 + o.r:
                hit_enemy(w, o, dmg * 0.5, False, *norm(o.x - self.x, o.y - self.y), depth=1, color=(150, 255, 90))
        if e.alive:                                                     # el escupido no sobrevive al acido
            hit_enemy(w, e, e.hp + 1, False, self.dx, self.dy, depth=1, color=(150, 255, 90))
        w.projs.append(AcidPool(self.x, self.y))
        w.fx.append(Ring(self.x, self.y - 10, 90, (150, 255, 90), 0.35, 5))
        burst(w, self.x, self.y - 14, (150, 255, 90), 22, 220, 3, 0.6)
        w.fx.append(DmgText(self.x, self.y - 50, "¡Moco ácido!", False, (170, 255, 110)))
        w.game.shake(6, 0.2)
        sfx("hit")

    def update(self, dt, w):
        if not self.alive:
            return
        e = self.e
        x0, y0 = self.x, self.y
        self.x += self.dx * self.speed * dt
        self.y += self.dy * self.speed * dt
        self.rot += 900 * dt
        self.life -= dt
        e.x, e.y = -99999, -99999                                       # sigue "guardado" mientras vuela
        if random.random() < dt * 30:
            w.fx.append(Spark(self.x, self.y - self.h, (150, 255, 90), 60, 0.4, 3))
        for o in w.enemies:
            if o.alive and o is not e and not getattr(o, "held", False):
                d, cx, cy = seg_point_dist(x0, y0, self.x, self.y, o.x, o.y)
                if d < o.r + self.r:
                    self.x, self.y = cx, cy
                    self.splat(w, o)
                    return
        if self.life <= 0 or w.blocked(self.x, self.y, 6):
            self.splat(w)

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        shadow(s, x - 12, y - 4, 24, 8, 90)
        r = pygame.transform.rotate(self.surf, self.rot)
        s.blit(r, (x - r.get_width() // 2, y - self.h - r.get_height() // 2))
        for i in range(3):                                             # gotas de moco que se desprenden
            pygame.draw.circle(s, (150, 255, 90), (int(x - self.dx * (10 + i * 8)), int(y - self.h - self.dy * (10 + i * 8) + i * 3)), 3 - i // 2)
