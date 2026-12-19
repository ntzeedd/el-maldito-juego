"""Tragaperras DIRECTA (sin popup): te paras al lado, pulsas E y gira al instante.

Los 3 rodillos se dibujan DENTRO de la ventanita del sprite, se frenan uno por uno (con "tic"),
y el resultado sale como texto flotante + particulas. Todo el comportamiento vive aqui:
  - SlotMachine.pull(game)   -> cobra, tira y arranca la animacion   (la llama E)
  - SlotMachine.resolve(game)-> aplica premio (mejora / oro) al terminar de girar
Para cambiar costo o premios toca COST / MAX_PERK / roll() / resolve().
"""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G
from .entities import Fx, Ring, Spark, burst
from .world import Obj

SRC_W, SRC_H = 192, 170                      # tamano del PNG recortado de la maquina
REELS_X = (69, 95, 123)                      # centros de los 3 rodillos en pixeles del PNG
REEL_Y, REEL_W, REEL_H = 34, 22, 34          # centro vertical y tamano de cada ventanita


_mq_cache = {}


def _marquee(phase):
    """Chapa luminosa con el rotulo SLOT para el techo de la maquina. Arte de 34x15 celdas, escalado por PX.
    phase: bit 0 = alterna las lamparitas, bit 1 = maquina girando (lamparitas naranjas). Cacheada (4 variantes)."""
    m = _mq_cache.get(phase)
    if m is not None:
        return m
    aw, ah = 34, 15
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    pygame.draw.rect(a, (20, 6, 8), (0, 0, aw, ah))                          # borde fino oscuro
    pygame.draw.rect(a, (96, 22, 26), (1, 1, aw - 2, ah - 2))                # chapa del color del gabinete
    pygame.draw.rect(a, (40, 10, 14), (3, 2, aw - 6, ah - 4))                # vidrio del rotulo
    on = (255, 150, 60) if phase & 2 else (255, 226, 120)
    off = (120, 70, 34)
    for i, bx in enumerate(range(2, aw - 1, 3)):                             # lamparitas arriba y abajo
        c1 = on if (i + phase) % 2 == 0 else off
        c2 = off if (i + phase) % 2 == 0 else on
        a.set_at((bx, 1), c1)
        a.set_at((bx, ah - 2), c2)
    t = pfont_surf("SLOT", (255, 236, 150), 1, None, False)
    br = t.get_bounding_rect()
    a.blit(t, (aw // 2 - br.w // 2 - br.x, 2 + (ah - 4) // 2 - br.h // 2 - br.y))
    m = _mq_cache[phase] = pygame.transform.scale(a, (aw * PX, ah * PX))
    return m


class FloatText(Fx):
    """Texto que sube y se desvanece (resultado de la tirada)."""
    ui = True

    def __init__(self, x, y, txt, color, size=22, life=1.8):
        super().__init__(x, y)
        self.txt, self.color, self.size, self.life = txt, color, size, life

    def draw(self, s, ox, oy):
        k = self.t / self.life
        y = self.y - oy - 40 * (1 - (1 - min(1, k * 1.6)) ** 2)
        text(s, self.txt, self.x - ox, y, self.size, self.color, center=True, outline=True, bold=True)


class SlotMachine(Obj):
    COST = 10
    MAX_PERK = 5
    STOPS = (0.7, 1.15, 1.6)                 # segundo en que se frena cada rodillo

    def __init__(self, x, y):
        super().__init__(x, y, "sprites/mundo/tragaperra.png", 92, self._prompt, self.pull, 62)
        self.t = 0.0
        self.spinning = False
        self.final = None
        self.stopped = [True, True, True]
        self.shown = [None, None, None]        # ultimo simbolo visible de cada rodillo
        self.glow = 0.0                        # destello de premio
        self.glow_col = (255, 220, 90)
        self.keys = list(D.PERKS)

    # ---- texto del cartel de interaccion
    def _prompt(self):
        return "E: Girar (%d de oro)" % self.COST if not self.spinning else "Girando..."

    # ---- logica
    # Antes del jefe (oleadas 1-4) la maquina es GENEROSA: el jugador tiene que sentir la subida de poder antes de
    # que el jefe la aplaste y le robe las mejoras. Despues vuelve a la probabilidad baja de siempre.
    TRIO_EARLY, PAIR_EARLY = 0.45, 0.30          # oleadas 1-4: 45% mejora, 30% oro, 25% nada
    TRIO_LATE, PAIR_LATE = 0.10, 0.28            # resto: 10% mejora, 28% oro

    def early(self):
        return G.wave < 5 and not G.flags.get("boss_dead")

    def roll(self):
        """Tirada: trio = mejora, pareja = oro, resto nada (ver TRIO_/PAIR_). Antes del jefe la mejora sale casi
        siempre de una que todavia NO esta al maximo (no se desperdicia el premio)."""
        trio, pair = (self.TRIO_EARLY, self.PAIR_EARLY) if self.early() else (self.TRIO_LATE, self.PAIR_LATE)
        open_ = [k for k in self.keys if G.perks.get(k, 0) < self.MAX_PERK]
        a = random.choice(open_ if (self.early() and open_) else self.keys)
        r = random.random()
        if r < trio:
            return [a, a, a]
        if r < trio + pair:
            b = random.choice([k for k in self.keys if k != a])
            res = [a, a, b]
            random.shuffle(res)
            return res
        return random.sample(self.keys, 3)

    def pull(self, game):
        """E: giro inmediato. Sin menus."""
        w = game.world
        if self.spinning:
            return
        if G.gold < self.COST:
            sfx("hurt")
            w.fx.append(FloatText(self.x, self.y - 100, "Necesitás %d de oro" % self.COST, (255, 120, 110), 20, 1.4))
            return
        G.gold -= self.COST
        self.final = self.roll()
        self.spinning, self.t = True, 0.0
        self.stopped = [False, False, False]
        sfx("ui")
        game.shake(2, 0.1)
        for _ in range(8):
            w.fx.append(Spark(self.x + 28, self.y - 60, (255, 200, 80), 90, 0.35, 3))   # chispas de la palanca

    def resolve(self, game):
        w, f = game.world, self.final
        cx, cy = self.x, self.y - 108
        if f[0] == f[1] == f[2]:
            k = f[0]
            col = D.PERKS[k][1]
            name_, desc_ = D.PERK_BANNER.get(k, (D.PERKS[k][0].upper(), D.PERKS[k][2]))
            # UN SOLO aviso por premio (el compacto de la izquierda, ver ui.award_banner): sin notificacion lateral
            # ni texto flotante repetidos
            if G.perks[k] >= self.MAX_PERK:
                G.gold += self.COST * 4
                game.award("Mejora al máximo", name_, "+%d de oro de consuelo" % (self.COST * 4), col, k)
            else:
                G.perks[k] += 1
                game.award("Mejora obtenida", name_, D.PERKS[k][2], col, k, "Nv %d/%d" % (G.perks[k], self.MAX_PERK))
            game.flash(col)
            game.shake(5, 0.3)
            sfx("win")
            w.fx.append(Ring(self.x, self.y - 50, 90, col, 0.7, 6))
            burst(w, self.x, self.y - 60, col, 26, 170, 3, 0.9)
            self.glow, self.glow_col = 1.0, col
        elif len(set(f)) == 2:
            G.gold += self.COST * 2
            sfx("coin")
            burst(w, self.x, self.y - 60, (255, 215, 70), 12, 110, 3, 0.6)
            game.award("Premio", "+%d de oro" % (self.COST * 2), "sacaste pareja", (255, 215, 70), life=2.4)
            self.glow, self.glow_col = 0.6, (255, 215, 70)
        else:
            w.fx.append(FloatText(cx, cy, "Nada...", (170, 175, 190), 20, 1.3))

    def update(self, dt, w):
        self.glow = max(0.0, self.glow - dt * 1.4)
        if not self.spinning:
            return
        self.t += dt
        for i in range(3):
            if not self.stopped[i] and self.t >= self.STOPS[i]:
                self.stopped[i] = True
                self.shown[i] = self.final[i]
                sfx("ui")
        if all(self.stopped):
            self.spinning = False
            self.resolve(w.game)

    def lamps(self):
        """Luz calida de la marquesina SLOT (se lee de noche). La usa Game.draw_lighting."""
        return [(self.x, self.y - self.h - 10, 58, (190, 150, 90))]

    # ---- dibujo
    def draw(self, s, ox, oy):
        from .ui import perk_icon                                # import tardio: ui no depende de world
        x, y = self.x - ox, self.y - oy
        sp = img(self.sprite, self.h)
        sc = sp.get_width() / SRC_W
        left, top = x - sp.get_width() / 2, y - sp.get_height()
        if self.glow > 0:                                        # halo de premio detras de la maquina
            r = int(60 + 30 * self.glow)
            halo = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*self.glow_col, int(90 * self.glow)), (r, r), r)
            s.blit(halo, (x - r, y - 50 - r))
        shadow(s, x - 34, y - 6, 68, 12)
        s.blit(sp, (left, top))
        tick = int(pygame.time.get_ticks() / 70)
        for i in range(3):
            cx, cy = left + REELS_X[i] * sc, top + REEL_Y * sc
            rw, rh = REEL_W * sc, REEL_H * sc
            pygame.draw.rect(s, (12, 14, 22), (cx - rw / 2, cy - rh / 2, rw, rh))
            moving = self.spinning and not self.stopped[i]
            k = self.keys[(tick + i * 3) % len(self.keys)] if moving else (self.shown[i] or self.keys[(i * 3) % len(self.keys)])
            if moving:                                           # rodillo girando: simbolo con "blur" vertical
                yy = cy + math.sin(pygame.time.get_ticks() / 35 + i) * rh * 0.25
                perk_icon(s, k, int(cx), int(yy), max(4, int(rw * 0.32)))
            else:
                perk_icon(s, k, int(cx), int(cy), max(4, int(rw * 0.32)))
            pygame.draw.rect(s, (255, 215, 90) if not moving else (255, 120, 60), (cx - rw / 2, cy - rh / 2, rw, rh), 1)
        # marquesina "SLOT" integrada arriba del gabinete (misma grilla de pixel; se mueve y desaparece con la maquina)
        ph_ = (2 if self.spinning else 0) + (int(pygame.time.get_ticks() / 260) & 1)
        mq = _marquee(ph_)
        s.blit(mq, (int(x) - mq.get_width() // 2, int(top) - mq.get_height() + 2 * PX))
