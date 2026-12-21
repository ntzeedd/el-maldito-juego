"""Historia y guiones (corrutinas): jefe, muerte del jefe, llave y Paco, portal, aldea, feria, Viejo Pescador (OJO DE REPUESTO), barco, Tentass (calamar gigante)."""
import math, random
import pygame
from .core import *
from . import data as D
from .settings import S
from .state import G
from .entities import *
from .pets import Paco, Zeed, Lucky, PET_CLASSES
from .world import Village, Cabin, Sea, Continent, Obj, Npc, Field, Fortress, GateGuard, lucky_following, wet_gnome_obj, \
    boat_boarders
from . import fortaleza as FZ
from .ui import QUEST_INFO
from . import ui as U


# ---------------- esperas para los guiones ----------------
class Say:
    """Linea de dialogo. at = entidad que habla (la burbuja sale encima); si no se pasa, se busca por nombre."""
    def __init__(self, who, txt, at=None):
        self.who, self.txt, self.at, self.started = who, txt, at, False

    def poll(self, g, dt):
        if not self.started:
            g.dlg.say(self.who, self.txt, self.at)
            self.started = True
        return (g.dlg.done, None)


class Ask(Say):
    def __init__(self, who, txt, opts, at=None):
        super().__init__(who, txt, at)
        self.opts = opts

    def poll(self, g, dt):
        if not self.started:
            g.dlg.ask(self.who, self.txt, self.opts, self.at)
            self.started = True
        return (g.dlg.done, g.dlg.result)


class AskText(Say):
    def poll(self, g, dt):
        if not self.started:
            g.dlg.input(self.who, self.txt, at=self.at)
            self.started = True
        return (g.dlg.done, g.dlg.result)


class Wait:
    def __init__(self, t):
        self.t = t

    def poll(self, g, dt):
        self.t -= dt
        return (self.t <= 0, None)


class Until:
    """Espera hasta que fn() sea verdadero (o hasta 'timeout' segundos, si se da: nunca deja un guion colgado)."""
    def __init__(self, fn, timeout=None):
        self.fn = fn
        self.left = timeout

    def poll(self, g, dt):
        if self.left is not None:
            self.left -= dt
            if self.left <= 0:
                return (True, None)
        return (bool(self.fn()), None)


class Tween:
    """Anima de 0 a 1 en 'dur' segundos de JUEGO (respeta pausa): llama fn(k) en cada cuadro."""
    def __init__(self, dur, fn):
        self.dur, self.fn, self.t = max(0.01, dur), fn, 0.0

    def poll(self, g, dt):
        self.t += dt
        k = min(1.0, self.t / self.dur)
        self.fn(k)
        return (k >= 1.0, None)


class Fade:
    def __init__(self, to):
        self.to = to

    def poll(self, g, dt):
        g.fade_target = self.to
        return (abs(g.fade - self.to) < 0.02, None)


class Script:
    def __init__(self, gen):
        self.gen, self.wait, self.val, self.done = gen, None, None, False

    def step(self, g, dt):
        for _ in range(50):
            if self.wait is None:
                try:
                    self.wait = self.gen.send(self.val)
                    self.val = None
                except StopIteration:
                    self.done = True
                    return
            ok, v = self.wait.poll(g, dt)
            if not ok:
                return
            self.val, self.wait = v, None
            dt = 0


class Story:
    def __init__(self, game):
        self.g = game
        self.timers = []
        self.qte = None

    # ---------- utilidades
    def later(self, t, fn):
        self.timers.append([t, fn])

    def update(self, dt):
        for tm in self.timers:
            tm[0] -= dt
            if tm[0] <= 0:
                tm[1]()
        self.timers = [t for t in self.timers if t[0] > 0]

    def quest(self, qid, st="activa"):
        if G.quests.get(qid) != "hecha":
            G.quests[qid] = st
            if st == "activa":
                self.g.notify("Misión: " + QUEST_INFO[qid][0])
            else:
                self.g.notify("Misión cumplida", None)
                sfx("win")

    # =====================================================================  JEFE (oleada 5)
    def boss_event(self, field):
        g = self.g
        p = field.player
        field.boss_wave = True
        music(None)
        # los orcos huyen
        for e in field.enemies:
            e.alive = False
        field.enemies = []
        g.cinematic = True
        p.locked = True
        yield Wait(0.8)
        g.notify("Algo cae del cielo...")
        # PUNTO DE CAIDA: JUSTO ENCIMA DE LA TRAGAPERRAS (siempre). La camara mira el lugar durante toda la caida.
        sl = field.slot
        bx, by = sl.x, sl.y + 4
        g.cam_focus = (bx, by - 60)
        if dist(p.x, p.y, bx, by) < 110:                       # si el heroe estaba jugando, retrocede de un salto
            nx, ny = norm(p.x - bx, p.y - by) if dist(p.x, p.y, bx, by) > 1 else (-1.0, 0.0)
            p.auto_to = (bx + nx * 130, by + ny * 130, 260)
        boss = Boss(bx, by - 900)
        boss.invulnerable = True
        field.enemies.append(boss)
        # la sombra crece EXACTAMENTE donde va a caer
        for i in range(55):
            boss.y += 900 / 55
            field.fx.append(Warn(bx, by, 20 + i * 1.8, 0.05))
            if i % 3 == 0:
                field.fx.append(AfterImage(boss.x, boss.y, "", BOSS_H, boss.facing < 0, None, (255, 120, 80), surf=boss.frame)) \
                    if boss.frame is not None else None
            yield Wait(0.016)
        boss.y = by
        # IMPACTO: grieta en el punto exacto + escombros + polvo + temblor fuerte
        sfx("boss"); sfx("quake")
        g.hitstop(0.12)
        g.shake(16, 0.9)
        g.pulse((255, 220, 180))
        field.crack = (bx, by)
        field.add_crack(bx, by, 1.15)
        field.fx.append(Ring(bx, by, 300, (255, 90, 40), 0.9, 10))
        field.fx.append(Ring(bx, by, 160, (255, 230, 200), 0.4, 6))
        for _ in range(int(48 * S.quality_k()) + 10):
            field.fx.append(Debris(bx + random.uniform(-20, 20), by + random.uniform(-10, 10), 420))
        for i in range(18):
            a = i * TAU / 18
            pf = Puff(bx + math.cos(a) * 30, by + math.sin(a) * 16, (150, 136, 120))
            pf.vx, pf.vy, pf.life = math.cos(a) * 160, math.sin(a) * 90, 0.9
            field.fx.append(pf)
        if dist(p.x, p.y, bx, by) < 140:                       # la onda empuja al heroe
            nx, ny = norm(p.x - bx, p.y - by)
            field.move(p, nx * 60, ny * 60)
        # la tragaperras queda APLASTADA bajo el jefe: estalla en chispas, monedas, vidrios y chatarra
        field.dead_slot = True
        if sl in field.objs:
            field.objs.remove(sl)
        field.rects = [r for r in field.rects if tuple(r[:4]) != (field.W / 2 + 150, field.H / 2 - 80, 40, 14)]
        field._navc.clear()
        for _ in range(int(30 * S.quality_k()) + 8):
            field.fx.append(Spark(bx + random.uniform(-16, 16), by - 30, (255, 200, 80), 220, 0.9, 4))
        for col in ((255, 214, 70), (200, 206, 220), (190, 40, 40), (120, 200, 255)):   # monedas, chapa, carcasa, vidrio
            for _ in range(8):
                field.fx.append(Debris(bx + random.uniform(-14, 14), by - 20, 360, col))
        field.fx.append(Ring(bx, by - 30, 90, (255, 214, 70), 0.4, 5))
        sfx("coin"); sfx("crit")
        g.notify("¡El jefe aplastó la tragaperras!")
        yield Wait(1.0)
        g.cam_focus = None
        yield Say("???", "EL MALDITO JEFE SOY YO.")
        boss.invulnerable = False
        p.locked = False
        g.cinematic = False
        music("tension")
        self.boss = boss

    # =====================================================================  MUERTE DEL JEFE
    def boss_death(self, field, boss):
        g = self.g
        p = field.player
        g.cinematic = True
        p.locked = True
        field.projs = []
        music(None)
        g.hitstop(0.25)
        g.cam_focus = (boss.x, boss.y - 70)                      # la camara se centra en el JEFE toda la secuencia
        yield Wait(1.0)
        # grieta bajo el jefe: se hunde diciendo el dialogo del robo de poderes
        field.crack = (boss.x, boss.y)
        field.add_crack(boss.x, boss.y, 1.3)
        field.dead_slot = True
        G.flags["boss_dead"] = True
        for i in range(30):
            field.fx.append(Spark(boss.x + random.uniform(-40, 40), boss.y, (255, 120, 40), 90, 0.9, 4))
        g.shake(10, 1.0)
        sfx("quake")
        # el suelo se abre bajo el jefe: pozo con brillo de lava que crece
        for i in range(45):
            boss.pit = (i + 1) / 45.0
            boss.flash = 0.05 if i % 6 < 2 else 0
            if i % 3 == 0:
                field.fx.append(Debris(boss.x + random.uniform(-90, 90), boss.y + random.uniform(-10, 10), 260))
            yield Wait(0.016)
        yield Say("EL MALDITO JEFE", "Ganaste esta vez, maldito... ¡pero me llevaré tus poderes!")
        # ROBO DE PODERES: el jefe abre la boca y aspira el poder del heroe. Chispas del color de la clase y los nombres
        # de sus habilidades salen del heroe y viajan en curva hasta el jefe; el heroe se apaga y el jefe se ilumina.
        mx, my = boss.x + boss.facing * 20, boss.y - BOSS_H * 0.62
        col = {"guerrero": (255, 210, 90), "mago": (150, 190, 255), "druida": (130, 230, 120),
               "asesino": (200, 130, 255), "tirador": (255, 200, 140)}.get(G.cls, (255, 220, 120))
        names = G.stolen_labels()[:14]                           # EXP, estadisticas y tragaperras: NUNCA las habilidades
        sfx("boss")
        for i in range(70):
            field.fx.append(PowerOrb(p.x + random.uniform(-14, 14), p.y - random.uniform(10, 50), mx, my,
                                     random.choice((col, (255, 255, 255), (255, 120, 60))), delay=i * 0.03, dur=random.uniform(0.8, 1.3)))
        for j, nm in enumerate(names):
            field.fx.append(PowerOrb(p.x, p.y - 40, mx, my, col, delay=0.2 + j * 0.35, label=nm, dur=1.4))
        for i in range(150):                                     # 2.4 s: el heroe se apaga, el jefe brilla
            p.hit_flash = 0.05 if (i // 6) % 2 == 0 else 0
            boss.flash = 0.03 if i % 24 == 0 else 0              # el jefe late al absorber (destello corto)
            if i % 20 == 0:
                field.fx.append(Ring(mx, my, 40 + i // 3, col, 0.3, 3))
                g.shake(3, 0.1)
            if i % 30 == 0:
                sfx("hit")
            yield Wait(0.016)
        G.steal_powers()
        p.hp = min(p.hp, G.max_hp())
        p.rage = 0
        g.flash((255, 255, 255))
        field.fx.append(Ring(mx, my, 160, (255, 255, 255), 0.4, 6))
        field.fx.append(DmgText(p.x, p.y - 70, "¡Absorbió tu poder!", False, (255, 120, 100)))
        g.notify("El Maldito absorbió tu EXP (nivel 0), tus estadísticas y todas tus mejoras de la tragaperras")
        # HUNDIMIENTO al inframundo: se recorta en la linea del suelo, tiembla, humo, fuego y escombros
        boss.dying = True
        sfx("quake")
        n = 150
        for i in range(n):
            k = (i + 1) / float(n)
            boss.sink = (BOSS_H + 40) * (k ** 1.7)
            boss.sink_shake = random.choice((-4, -2, 2, 4)) if k < 0.95 else 0
            boss.flash = 0.05 if (i // 4) % 5 == 0 else 0
            boss.hp = 1
            g.shake(4 + 8 * k, 0.1)
            if i % 2 == 0:
                field.fx.append(Spark(boss.x + random.uniform(-120, 120), boss.y - random.uniform(0, 20), (255, random.randint(80, 170), 30), 260, 0.9, 4))
            if i % 4 == 0:
                pf = Puff(boss.x + random.uniform(-110, 110), boss.y - 10, (70, 60, 60))
                pf.vy, pf.life = -random.uniform(40, 90), 1.4
                field.fx.append(pf)
            if i % 10 == 0:
                field.fx.append(Debris(boss.x + random.uniform(-60, 60), boss.y, 360))
            if i % 40 == 0:
                sfx("quake")
            yield Wait(0.016)
        # columna de fuego final y el pozo se cierra en una grieta
        g.flash((255, 160, 80))
        g.shake(18, 0.7)
        field.fx.append(Ring(boss.x, boss.y, 320, (255, 90, 30), 0.9, 10))
        for _ in range(60):
            field.fx.append(Spark(boss.x + random.uniform(-40, 40), boss.y - 10, (255, random.randint(120, 230), 60), 520, 1.1, 5))
        for i in range(30):
            boss.pit = max(0.0, 1.0 - (i + 1) / 30.0)
            yield Wait(0.016)
        boss.pit = 0.0
        boss.visible = False
        sfx("boss")
        yield Wait(1.0)
        g.cam_focus = None                                       # recien ahora la camara vuelve (suave) al jugador
        yield Wait(0.8)
        # llave que vuela lejos con flecha parpadeante
        # la llave cae en el INTERIOR del mapa (nunca pegada a un borde): ahi es donde aparece Paco
        mx_, my_ = field.W * 0.26, field.H * 0.26
        best_k = None
        for _ in range(24):
            ang = random.uniform(0, TAU)
            cx_ = clamp(p.x + math.cos(ang) * 460, mx_, field.W - mx_)
            cy_ = clamp(p.y + math.sin(ang) * 360, my_, field.H - my_)
            far = dist(p.x, p.y, cx_, cy_)
            if best_k is None or far > best_k[2]:
                best_k = (cx_, cy_, far)
            if far > 300:
                break
        kx, ky = field.free_spot(best_k[0], best_k[1], 14)
        key = {"x": boss.x, "y": boss.y, "t": 0.0}
        for i in range(50):
            f = (i + 1) / 50
            key["x"] = boss.x + (kx - boss.x) * f
            key["y"] = boss.y + (ky - boss.y) * f - math.sin(f * math.pi) * 160
            field.fx.append(Spark(key["x"], key["y"], (255, 220, 90), 20, 0.4))
            yield Wait(0.02)
        field.keypos = (kx, ky)
        field.key_drawn = True
        field.objs.append(Obj(kx, ky, None, 0, "", None, 0, draw_fn=lambda s, x, y: (pygame.draw.rect(s, (255, 220, 80), (x - 4, y - 14, 8, 4)), pygame.draw.rect(s, (255, 220, 80), (x - 1, y - 14, 3, 14)))))
        p.locked = False
        g.cinematic = False
        g.notify("¡Una llave! Seguí la flecha.", "kq")
        self.quest("llave")
        g.arrow_to = (kx, ky)
        yield Until(lambda: dist(p.x, p.y, kx, ky) < 150)
        g.arrow_to = None
        # Paco sale del arbol mas cercano, agarra la llave y corre
        best = None                                              # el arbol mas cercano a la llave PERO del interior
        edge_ = Paco.EDGE * 0.8
        for gxy, lst in field.trees.items():
            for tx, ty, tr, v in lst:
                if min(tx, ty, field.W - tx, field.H - ty) < edge_:
                    continue
                if best is None or dist(tx, ty, kx, ky) < dist(best[0], best[1], kx, ky):
                    best = (tx, ty)
        if best is None or dist(best[0], best[1], kx, ky) > 260:   # sin arbol cerca: sale de un costado de la llave
            best = field.free_spot(kx + 90, ky - 30, 10)
        paco = Paco(best[0], best[1])
        paco.mode = "sleep"
        field.pets = [pt for pt in field.pets if getattr(pt, "official", False)] + [paco]   # el Zeed del Tirador se queda
        paco.sprite_pos = best
        g.cinematic = True
        p.locked = True
        music("calma")
        for i in range(30):                                      # sale del arbol hacia la llave
            nx, ny = norm(kx - paco.x, ky - paco.y)
            paco.x += nx * 5; paco.y += ny * 5
            paco.flip = nx < 0
            paco.moving = True; paco.walk += 0.4
            yield Wait(0.016)
        field.objs = [o for o in field.objs if o.sprite or o.fn]
        yield Say("Paco", "¡Miau! (agarra la llave y sale corriendo)")
        sfx("meow")
        g.notify("¡Paco se llevó la llave! ¡Atrapalo!")
        p.locked = False
        g.cinematic = False
        t = 0.0
        paco.noclip = True                                       # no se traba con arboles mientras huye
        paco.flee_init(field)
        while True:
            dt = yield Wait(0.016)
            t += 0.016
            # IA de huida (pets.Paco.flee): evita los bordes, prefiere el interior transitable, quiebra de costado
            # si lo acorralas, pica cuando lo tenes encima y despues se cansa
            d = paco.flee(0.016, field, p, t)
            g.arrow_to = (paco.x, paco.y)                        # #20: la flecha guia sigue a Paco (lleva la llave)
            if d < 28 or t > 55:
                break
        g.arrow_to = None
        paco.noclip = False
        paco.moving = False
        # #20: Paco termina ACURRUCADO a los pies del heroe (aunque se haya cansado de huir lejos)
        side = 1 if paco.x >= p.x else -1
        paco.x, paco.y = p.x + 22 * side, p.y + 6
        paco.flip = side > 0
        paco.curl = 3.5
        paco.emote = ("<3", 1.6)
        G.give("kq")
        self.quest("llave", "hecha")
        g.notify("Atrapaste a Paco: recuperaste la llave", "kq")
        G.pets["paco"] = True
        yield Say("Paco", "Miau. (se acurruca a tus pies)")
        paco.mode = "follow"
        paco.visible = True
        # aviso de evento + temblor + portal
        yield Wait(1.0)
        g.notify("¡Un evento está sucediendo en la grieta donde cayó el jefe!")
        cx, cy = field.crack
        g.shake(8, 1.5)
        sfx("quake")
        yield Wait(1.5)
        # CAMARA: paneo suave hasta la grieta, sin importar donde este el jugador; ahi se abre el portal
        g.cinematic = True
        p.locked = True
        g.cam_focus = (cx, cy - 40)
        yield Wait(1.3)
        self.make_portal(field, cx, cy)
        field.portal_born = field.t
        field.boss_done = True
        g.flash((190, 120, 255))
        g.shake(8, 0.6)
        field.fx.append(Ring(cx, cy, 260, (190, 120, 255), 0.9, 8))
        sfx("win")
        g.notify("Un portal se abrió donde cayó el jefe")
        yield Wait(2.0)
        g.cam_focus = None                                       # vuelve suave al jugador
        yield Wait(0.8)
        p.locked = False
        g.cinematic = False
        G.save()

    def make_portal(self, field, cx, cy):
        field.crack = (cx, cy)
        if not any(c.life is None and abs(c.x - cx) < 5 and abs(c.y - cy) < 5 for c in field.cracks):
            field.add_crack(cx, cy, 1.3)                    # al cargar partida la grieta sigue donde cayo el jefe
        field.dead_slot = True
        field.portal = Obj(cx, cy + 20, None, 0, "E: Cruzar el portal", lambda g: g.story.cross_portal(), 70, draw_fn=self.draw_portal)
        field.objs.append(field.portal)

    def draw_portal(self, s, x, y):
        t = pygame.time.get_ticks() / 1000.0
        w = self.g.world
        born = getattr(w, "portal_born", -99.0)
        k = max(0.05, min(1.0, (w.t - born) / 1.0)) if born > -50 else 1.0     # se abre creciendo
        cl = getattr(w, "portal_close", None)
        if cl is not None and w.t >= cl:                                      # se cierra encogiendose
            k = min(k, max(0.0, 1.0 - (w.t - cl) / 0.6))
            if k <= 0.02:
                return
        if not hasattr(self, "_pglow"):
            self._pglow = pygame.Surface((140, 190), pygame.SRCALPHA)
            pygame.draw.ellipse(self._pglow, (150, 90, 255, 70), (0, 0, 140, 190))
        g2 = self._pglow if k >= 1 else pygame.transform.scale(self._pglow, (max(2, int(140 * k)), max(2, int(190 * k))))
        s.blit(g2, (x - g2.get_width() // 2, y - 20 - g2.get_height() // 2))
        pygame.draw.ellipse(s, (20, 6, 40), (x - int(36 * k), y - 20 - int(54 * k), int(72 * k), int(108 * k)))
        for i in range(5):
            r = (46 - i * 8 + math.sin(t * 3 + i) * 3) * k
            col = (120 + i * 25, 60 + i * 10, 220)
            pygame.draw.ellipse(s, col, (x - r, y - r * 1.5 - 20, r * 2, r * 3), 3)
        for i in range(8):
            a = t * 2 + i
            pygame.draw.circle(s, (230, 200, 255), (int(x + math.cos(a) * 40 * k), int(y - 40 + math.sin(a) * 60 * k)), 3)

    def cross_portal(self):
        yield Fade(1)
        g = self.g
        G.flags["portal"] = True
        G.hour = 22.5                                            # se llega de NOCHE CERRADA (ya oscuro al abrir el fundido)
        g.set_zone("aldea", spawn=(Village.PORTAL[0] + 46, Village.PORTAL[1] - 14))   # sale del portal (al costado del camino)
        g.world.player.locked = True
        yield Fade(0)
        g.world.portal_close = g.world.t + 0.9                   # el heroe ya salio: el portal se cierra detras suyo
        sfx("ui")
        yield Wait(1.6)
        G.flags["portal_closed"] = True
        yield from self.arrival()

    # =====================================================================  LLEGADA A LA ALDEA
    def arrival(self):
        """Llegada a la aldea (flujo de rol original):
        1) los gnomos entran en panico: "¡ES EL MALDITO! ¡ES EL MALDITO!"
        2) el heroe responde en su burbuja: "No, yo soy ____" (escribe su nombre ahi mismo)
        3) les dice que no es el maligno y que no les hara daño -> aparece el Alcalde Bartolo caminando
        4) Bartolo habla y lo GUIA caminando por las calles hasta la puerta de la cabaña
        5) en la puerta: "Mañana a las 9 es la feria de bienvenida y todo el pueblo estará ahí"."""
        g = self.g
        w = g.world
        p = w.player
        music("calma")
        G.hour = 22.5                                            # al cruzar el portal: NOCHE CERRADA en la aldea
        p.locked = True
        gn = []
        for dx, dy in ((-110, -30), (110, -30), (-70, 60), (80, 60)):
            n = w.add(Npc(p.x + dx, p.y + dy, "sprites/npc/gnomo.png", 40, "", None, 0,
                          tint=random.choice([(255, 255, 255), (255, 220, 220), (220, 255, 220), (220, 230, 255)])))
            n.panic = 999.0
            gn.append(n)
        yield Wait(0.7)
        # 1) los gnomos lo reconocen a los gritos
        yield Say("Gnomo", "¡ES EL MALDITO, ES REAL!", at=gn[0])
        yield Say("Gnomo", "¡ES EL MALDITO, ES REAL!", at=gn[3])
        # 2) un fan corre a abrazarlo... y se gana una patada
        fan = gn[1]
        fan.panic = 0.0
        fan.auto_to = (p.x + 22, p.y + 2, 260)                  # corre a abrazarlo
        yield Until(lambda: getattr(fan, "auto_to", None) is None, 2.5)
        fan.flip = True
        p.face = (1, 0)
        yield Say("Gnomo", "¡TOMENME UNA FOTO CON EL MALDITO ES REAL!", at=fan)
        for _ in range(4):                                       # corazoncitos del abrazo
            w.fx.append(DmgText(fan.x, fan.y - 40, "♥", False, (255, 110, 140)))
        yield Wait(0.5)
        p.kick_until = pygame.time.get_ticks() + 320             # PATADA (pose de cinematica)
        sfx("hit"); sfx("crit")
        g.shake(6, 0.2)
        g.hitstop(0.08)
        w.fx.append(Ring(fan.x, fan.y - 10, 34, (255, 240, 200), 0.25, 3))
        fan.fallen = 1.0
        x0, y0 = fan.x, fan.y
        for i in range(18):                                      # sale volando en arco y cae al suelo
            k = (i + 1) / 18.0
            fan.x = x0 + 70 * k
            fan.y = y0 - math.sin(k * math.pi) * 26
            yield Wait(0.016)
        fan.y = y0
        for _ in range(6):
            w.fx.append(Puff(fan.x + random.uniform(-10, 10), fan.y))
        sfx("quake")
        yield Wait(0.7)
        for n in gn:                                             # los demas se calman de a poco
            n.panic = 0.0
        # 3) aparece el Alcalde Bartolo y le pregunta el nombre
        m = w.mayor
        m.auto_to = (p.x - 64, p.y - 6, 130)
        yield Until(lambda: getattr(m, "auto_to", None) is None)
        m.flip = False
        yield Say("Alcalde Bartolo", "¿Cómo es tu nombre, forastero?", at=m)
        name = yield AskText("__yo__", "Soy", at=p)
        G.name = (name or "Aventurero").strip()[:14] or "Aventurero"
        yield Say(G.name, "Soy %s." % G.name, at=p)
        # lo que antes era un bloque gigante, ahora en mensajes cortos
        yield Say("Alcalde Bartolo", "Mmm, qué raro... un extranjero por estas tierras.", at=m)
        yield Say("Alcalde Bartolo", "¡MAÑANA HAREMOS UNA FIESTA DE BIENVENIDA!", at=m)
        yield Say("Alcalde Bartolo", "Pero ya es tarde. Te daré una cabaña para que descanses.", at=m)
        yield Say("Alcalde Bartolo", "Parece que luchaste duro, %s. Sígueme." % G.name, at=m)
        fan.fallen = 0.0                                         # el fan se levanta (todavia mareado)
        # guiado: el alcalde camina por las calles y el heroe lo sigue de verdad (a unos pasos detras)
        route = [(1000, 600), (1000, 532), (700, 532), (382, 532), (382, 430), (432, 404)]
        for wx, wy in route:
            m.auto_to = (wx, wy, 115)
            while getattr(m, "auto_to", None) is not None:
                nx, ny = norm(m.auto_to[0] - m.x, m.auto_to[1] - m.y) if m.auto_to else (0, 0)
                tx, ty = m.x - nx * 46, m.y - ny * 46
                if dist(p.x, p.y, tx, ty) > 6:
                    p.auto_to = (tx, ty, 125)
                yield Wait(0.016)
        p.auto_to = (382, 412, 110)
        yield Until(lambda: getattr(p, "auto_to", None) is None)
        p.face = (0, -1)
        m.flip = True
        for n in gn:                                             # los gnomos de la bienvenida vuelven a sus casas
            if n in w.objs:
                w.objs.remove(n)
        yield Say("Alcalde Bartolo", "Mañana a las 9 es la feria de bienvenida y todo el pueblo estará ahí.", at=m)
        m.auto_to = (m.home[0], m.home[1], 110)                  # vuelve a la plaza
        G.flags["arrived"] = True
        G.hour = max(G.hour, 22.5)                               # sigue siendo de noche
        self.quest("aldea")
        G.quests["aldea"] = "activa"
        p.locked = False
        G.save()

    # =====================================================================  ALCALDE / FERIA / GATITOS
    def mayor_talk(self):
        g = self.g
        if not G.flags.get("arrived"):
            yield Say("Alcalde Bartolo", "Bienvenido, forastero.")
            return
        opts = ["La feria", "El mercader", "Los gatitos", "Nada"]
        while True:
            i = yield Ask("Alcalde Bartolo", "¿De qué querés hablar, %s?" % G.name, opts)
            if i == 0:
                if G.flags.get("feria"):
                    yield Say("Alcalde Bartolo", "La feria está en la plaza: comida, anillos, armas, armaduras, pociones y skins. ¡Aprovechala!")
                else:
                    yield Say("Alcalde Bartolo", "La feria abre mañana a las 9:00. Dormí en la cabaña para que llegue el día.")
            elif i == 1:
                yield Say("Alcalde Bartolo", "El mercader de la plaza trae 3 objetos distintos cada día: uno común, uno raro y uno épico.")
            elif i == 2:
                yield Say("Alcalde Bartolo", "Al final de la feria un señor vende gatitos en cajas de cartón por 100 monedas. Dicen que queda uno naranja...")
            else:
                break

    def fair_welcome(self):
        """Al LLEGAR a la plaza el primer dia de feria: la bienvenida arranca sola (sin apretar nada)."""
        g = self.g
        w = g.world
        p = w.player
        m = getattr(w, "mayor", None)
        p.locked = True
        for _ in range(30):                                      # papelitos de colores
            w.fx.append(Spark(p.x + random.uniform(-160, 160), p.y - random.uniform(60, 140),
                              random.choice(((255, 90, 90), (255, 220, 90), (110, 200, 255), (140, 230, 120))), 60, 1.2, 4))
        sfx("win")
        yield Say("Gnomo", "¡LLEGÓ EL INVITADO!")
        if m is not None:
            yield Say("Alcalde Bartolo", "¡Bienvenido a la feria, %s!" % G.name, at=m)
            yield Say("Alcalde Bartolo", "Hay comida, anillos, la herrería y el puesto del día.", at=m)
            yield Say("Alcalde Bartolo", "Y al costado, un señor con una caja de gatitos...", at=m)
        p.locked = False

    def merchant_hello(self):
        """El mercader del dia te llama cuando te acercas y te ofrece lo que trae hoy."""
        g = self.g
        m = getattr(g.world, "merchant", None)
        yield Say("Puesto del día", "¡Pasá, forastero! Hoy traigo tres cosas que no vas a ver mañana.", at=m)
        i = yield Ask("Puesto del día", "¿Querés ver lo de hoy?", ["Ver", "Ahora no"], at=m)
        if i == 0:
            g.open_shop(D.plaza_stock(G.day), "Puesto del día")

    def kitten_seller(self):
        g = self.g
        k = getattr(g.world, "kitten", None)
        yield Say("Señor de los gatitos", "Psst... ¿ves la caja? Solo me queda UN gatito.", at=k)
        yield Say("Señor de los gatitos", "Este minino naranja, chiquito y redondo. Se llama Lucky.", at=k)
        yield Say("Señor de los gatitos", "Cuidado: come demasiado. Son 100 monedas.", at=k)
        i = yield Ask("Señor de los gatitos", "¿Te lo llevás?", ["Comprar (100)", "Ahora no"], at=k)
        if i == 0:
            if G.gold >= 100:
                G.gold -= 100
                G.pets["lucky"] = True
                G.lucky_baby = True
                G.lucky_growth = 0.0
                lk = Lucky(g.world.player.x - 30, g.world.player.y + 10)
                g.world.pets.append(lk)
                yield Say("Señor de los gatitos", "¡Es tuyo! Alimentalo con pollo, carne o jamón y crecerá manteniendo su forma redonda.")
                g.notify("Lucky se unió a tu equipo", "pt4")
            else:
                yield Say("Señor de los gatitos", "Te faltan monedas, forastero.")

    # =====================================================================  CABANA / DORMIR
    def sleep(self):
        g = self.g
        if G.hour < 18 and G.hour >= 9 and G.flags.get("feria"):
            yield Say(G.name, "Todavía no tengo sueño.")
            return
        w0 = g.world
        p0 = w0.player
        in_bed = isinstance(w0, Cabin) and getattr(p0, "frame", None) is not None
        spot = None
        if in_bed:
            # ACOSTARSE sin teletransporte: camina hasta el costado de la cama mas cercano, se da vuelta hacia ella,
            # se queda quieto un instante y SUBE con un saltito mientras la frazada se desliza hasta el pecho
            # (Cabin.bed_anim / draw_bed). Todo en tiempo de juego.
            p0.locked = True
            spot = w0.bedside(p0.x, p0.y)
            p0.auto_to = (spot[0], spot[1], 110)
            yield Until(lambda: getattr(p0, "auto_to", None) is None, timeout=3.0)
            p0.auto_to = None
            p0.x, p0.y = spot
            fx_, fy_ = norm(w0.bed.x - p0.x, (w0.bed.y - 60) - p0.y)
            p0.face = (fx_, fy_)
            yield Wait(0.3)                                      # pose de reposo mirando la cama
            fr = p0.frame.copy()
            w0.bed_anim = dict(k=0.0, mode="in", frame=fr, **{"from": spot})
            p0.alpha_hide = True
            sfx("ui")
            yield Tween(0.9, lambda k: w0.bed_anim.__setitem__("k", k))
            w0.bed_anim = None
            w0.sleeper = fr
            yield Wait(0.9)
        # SUEÑO estilo Project Zomboid: la pantalla se oscurece de a poco, aparece un reloj de pared y sus agujas giran
        # rapido hasta las 9:00 (ui.sleep_clock_layer, dibujado sobre el negro del fundido).
        h0 = G.hour
        day0 = G.day
        fx = g.sleep_fx = dict(h=h0, a=0.0, day=day0)

        def _dark(k):
            g.fade = g.fade_target = k ** 1.7                     # oscurecimiento PROGRESIVO (lento al principio)
            fx["a"] = max(0.0, (k - 0.55) / 0.45)

        yield Tween(1.8, _dark)
        g.fade = g.fade_target = 1.0
        if G.hour >= 6.0:                                        # despues de medianoche el dia ya cambio en el reloj
            G.day += 1
        span = (9.0 - h0) % 24.0 or 24.0

        def _spin(k):
            k_ = k * k * (3 - 2 * k)
            fx["h"] = (h0 + span * k_) % 24.0
            fx["day"] = G.day if (h0 + span * k_) >= 24.0 or h0 < 6.0 else day0

        yield Tween(2.6, _spin)
        fx["h"], fx["day"] = 9.0, G.day
        G.hour = 9.0
        G.buffs = dict(str=0.0, res=0.0, reg=0.0)
        g.world.player.hp = G.max_hp()                          # dormir cura
        if not isinstance(g.world, Cabin):
            # dormido FUERA de casa (el cansancio de medianoche): se despierta en la cabaña, al pie de la cama, lejos
            # de la puerta de entrada (nunca tapado por la hoja ni dentro del vano)
            g.set_zone("cabana", spawn=Cabin.BEDSIDE[1])
            g.world.player.hp = G.max_hp()
        first = not G.flags.get("feria")
        z = None
        if first:
            # 9:00 EN PUNTO, para TODAS las clases (el Tirador incluido): con la pantalla TODAVIA en negro Zeed ya
            # esta en la PUERTA (nunca se lo ve en la cama al despertar) y llora: un maullido, 2.5 s, otro mas
            # molesto... (Game.zeed_cry) hasta que el heroe sale. Espera AL LADO de la puerta (Cabin.ZEED_DOOR).
            G.flags["feria"] = True
            w = g.world
            zx, zy = getattr(w, "ZEED_DOOR", (338, 402))
            if G.cls == "tirador":                               # su compañero (dormia en la cama): ESE va a la puerta
                z = next((pt for pt in w.pets if getattr(pt, "pid", "") == "zeed"), None)
                if z is not None:
                    z.scripted = True                            # lo mueve el guion (sin IA de seguir) hasta salir
                    z.visible = True
                    z.bed_nap = False
                    z.x, z.y = zx, zy
                    z.flip = True
            if z is None:
                z = w.add(Npc(zx, zy, "sprites/mascotas/zeed.png", 34, "", None, 0))
                z.panic = 0.0
                z.draw_fn = lambda s_, x, y, w_=w: (w_.zeed_bubble(s_, x, y))
            w.zeed_cry = z
            w.zeed_t = 0.0                                       # el primer maullido sale ya
            w.zeed_n = 0
        yield Wait(0.3)

        def _clk_out(k):
            fx["a"] = 1.0 - k

        yield Tween(0.35, _clk_out)
        g.sleep_fx = None
        yield Fade(0)
        if in_bed:                                               # se DESPIERTA en la cama y se levanta al costado
            yield Wait(0.35)
            fr = w0.sleeper
            w0.sleeper = None
            w0.bed_anim = dict(k=0.0, mode="out", frame=fr, **{"from": spot})
            yield Tween(0.9, lambda k: w0.bed_anim.__setitem__("k", k))
            w0.bed_anim = None
            p0.x, p0.y = spot
            p0.alpha_hide = False
            p0.locked = False
        if first:
            G.hour = 9.0
            g.time_card = ["Son las 9:00 de la mañana.", 3.0]    # cartel arriba al centro (ui.time_card)
            w = g.world
            p = w.player
            p.locked = True
            # SIN burbuja de chat de Zeed (no frena ni pide E): solo sus maullidos (Game.zeed_cry + Cabin.zeed_bubble)
            yield Wait(1.6)
            yield Say(G.name, "¿Qué es ese ruido tan temprano?", at=p)
            nx, ny = norm(z.x - p.x, z.y - p.y)
            p.face = (nx, ny)                                    # mira hacia la puerta
            p.auto_to = (p.x + nx * 30, p.y + ny * 30, 80)
            yield Until(lambda: getattr(p, "auto_to", None) is None, timeout=1.5)
            p.auto_to = None
            p.face = (nx, ny)
            yield Wait(0.4)
            if G.cls == "tirador":
                yield Say(G.name, "Ya va, Zeed. Hoy abre la feria: vamos juntos.", at=p)
            else:
                yield Say(G.name, "¡Ah, es Zeed, quiere salir!", at=p)
            p.locked = False
            G.pets["zeed"] = True
            G.pets["paco"] = True
            self.quest("aldea", "hecha")
        else:
            yield Say("", "Son las 9:00 de la mañana. Un nuevo día.")
        G.save()

    def fridge(self):
        g = self.g
        if G.fridge_day == G.day:
            yield Say("", "La heladera ya no tiene nada por hoy.")
            return
        G.fridge_day = G.day
        f = random.choice(["f1", "f2", "f3", "ch"])
        G.give(f)
        g.notify("Heladera: " + D.item_name(f), f)
        yield Say("", "Encontraste: %s. (1 comida por día, equipala en las teclas 1/2/3 desde el inventario)" % D.item_name(f))

    def shower(self):
        yield Say("", "Te das una ducha tranquila. ¡Qué bien se siente!")
        self.g.world.player.heal(30)

    def tv(self):
        """El Noticiero Gnomo a PANTALLA COMPLETA (ui.NewsTV): estudio, conductor, zocalo y cinta de ultimo momento."""
        from .ui import NewsTV
        head, fake, tick = self.next_news()
        sfx("ui")
        self.g.ui = NewsTV(head, fake, tick, next_fn=self.next_news)   # pasa solo a la siguiente (NewsTV.EVERY)
        yield Wait(0.05)

    @staticmethod
    def next_news():
        """Siguiente noticia del ciclo (alterna real / trucha). Devuelve (titular, es_trucha, cinta)."""
        i = G.flags.get("news", 0)
        G.flags["news"] = i + 1
        fake = i % 2 == 1
        lst = D.NEWS_FAKE if fake else D.NEWS_REAL
        head = lst[(i // 2) % len(lst)]
        return head, fake, [n for n in D.NEWS_REAL + D.NEWS_FAKE if n != head][:5]

    # =====================================================================  VIEJO PESCADOR / OJO DE REPUESTO / BARCO
    # El Viejo Pescador es el UNICO humano del pueblo gnomo. Toda la mision OJO DE REPUESTO (estado, picadas,
    # Cíclope, cadaver, logro y flecha) esta documentada en pescador.py; el Cíclope en ciclope.py.
    FISHER_LEVEL = 6                                             # nivel que el pescador considera "con fuerzas"

    def fisher_warning(self, WHO):
        """El viejo advierte que el heroe NO tiene las fuerzas ni los poderes suficientes, el heroe lo desafia y el
        viejo responde con su historia (perdio un ojo y empezo a tener visiones). SOLO al querer ZARPAR (boat_use)."""
        i = yield Ask(WHO, "Pará, mijo. No tenés las fuerzas ni los poderes suficientes para lo que espera allá afuera.",
                      ["¿Y tú qué sabes, maldito viejo?", "y como piensas que mejore en un pueblo lleno de gnomos sin poderes?"])
        if i == 1:                                               # la ruta a la CUEVA DEL BOSQUE (primera mazmorra)
            yield Say(WHO, "Je. ¿Sin poderes, decís? Escuchá bien, mijo.")
            yield Say(WHO, "Detrás de la casa de la alcaldía, siguiendo hacia el bosque, hay un camino que lleva a una cueva.")
            yield Say(WHO, "Arañas, murciélagos, serpientes, esqueletos... y algo peor allá al fondo. Ahí vas a levelear.")
            if G.quests.get("cueva") is None:
                self.quest("cueva")
            if self.g.zone_name == "aldea":
                from .world import Village
                self.g.arrow_to = Village.CAVE
                self.g.arrow_icon = "x3"
            G.save()
            return
        if G.sea.get("eye"):
            yield Say(WHO, "Desde que perdí mi ojo tengo visiones... y con este ojo de cíclope las veo más claras. Ten cuidado.")
        else:
            yield Say(WHO, "Al perder mi ojo comencé a tener visiones... cosas que nadie puede ver. Ten cuidado, mijo.")

    def fisher_talk(self):
        """Charla con el Viejo Pescador (reescrita de cero para OJO DE REPUESTO; ya no hay cuestionario):
          - sin mision: saludo con el NOMBRE del personaje + 2 opciones ("no, nada" / "porque eres el unico humano aqui?");
          - mision en curso sin el ojo: recordatorio breve (o la caña de repuesto si la perdiste);
          - con el Ojo de Cíclope: entrega de OJO DE REPUESTO, su respuesta (lore del pueblo gnomo) y la recompensa;
          - mision cumplida: charla corta."""
        from . import pescador as PZ
        g = self.g
        WHO = PZ.WHO
        if G.count("zbb") > 0:                                   # la BABA VENENOSA de BaBouss
            yield from self.fisher_baba(WHO)
            return
        if PZ.done():
            if G.sea.get("permit") or G.sea.get("boat"):
                yield Say(WHO, "Con este ojo veo el mar entero, extranjero. El barco es tuyo cuando quieras.")
            else:
                yield Say(WHO, "Gracias otra vez por el ojo, extranjero.")
            return
        if PZ.active():
            if PZ.has_eye():
                yield from self.fisher_deliver(WHO)
                return
            if not G.has_rod():                                  # la vendiste o la perdiste: otra (sin duplicar)
                G.give("zr1")
                g.notify("+ " + D.item_name("zr1"), "zr1")
                yield Say(WHO, "¿Y la caña? Tomá otra, extranjero. Y no la pierdas.")
                yield Say(WHO, PZ.HOWTO)
                return
            if G.flags.get("ojo_cadaver"):
                yield Say(WHO, "¿Lo venciste? Entonces sacale el ojo, extranjero: acercate al cuerpo y apretá E.")
            elif PZ.cyclops_alive(g.world):
                yield Say(WHO, "¡¿Qué hacés acá?! ¡El cíclope te está buscando!")
            elif not G.rod():
                yield Say(WHO, "Te estoy esperando con ese ojo de cíclope, extranjero.")
                yield Say(WHO, PZ.HOWTO)
            else:
                yield Say(WHO, "Tráeme un ojo de cíclope. Tirá el señuelo al agua y tené paciencia: lo grande pica al final.")
            return
        # ---- primera charla (o volviste despues de decirle "no, nada")
        yield Say(WHO, "Que tal %s" % G.name)
        i = yield Ask(WHO, "Que quieres de un viejo como yo", ["no, nada", "porque eres el unico humano aqui?"])
        if i != 1:
            return                                              # "no, nada": fin de la charla, sin mision
        yield Say(WHO, "nada es gratis en esta vida extranjero")
        yield Say(WHO, "si quieres una respuesta deberas traerme un ojo de ciclope")
        G.sea["met"] = True
        G.flags["ojo_picadas"] = 0
        self.quest(PZ.QID)
        if G.has_rod():                                         # duplicados: si ya tenes una caña, no te da otra
            yield Say(WHO, "Ya tenés una caña, así que usá esa.")
        else:
            G.give("zr1")                                       # el inventario no tiene tope: siempre entra
            g.notify("+ " + D.item_name("zr1"), "zr1")
            sfx("coin")
        yield Say(WHO, PZ.HOWTO)
        G.save()

    def fisher_baba(self, WHO):
        """Entrega de la botella con BABA VENENOSA (BaBouss): el viejo explica que con eso pueden ESCAPAR de este
        mundo y volver los dos a su hogar. Cierra la mision "baba"."""
        g = self.g
        G.take("zbb")
        yield Say(WHO, "¿Eso es... baba de BaBouss? ¿Bajaste a la cueva y saliste vivo, mijo?")
        yield Say(WHO, "Hace cuarenta años que junto valor para buscar esto. Con esta baba venenosa se puede abrir el pasaje.")
        yield Say(WHO, "Es la única forma de escapar de este mundo de gnomos. Ni tú ni yo somos de aquí, extranjero.")
        yield Say(WHO, "Dame tiempo para prepararla... y los dos vamos a volver a nuestro hogar.")
        self.quest("baba", "hecha")
        G.flags["baba_entregada"] = True
        g.arrow_to = None
        G.save()

    def fisher_deliver(self, WHO):
        """Entrega del Ojo de Cíclope: cierra OJO DE REPUESTO, el viejo se pone el ojo y cuenta por que es el unico
        humano del pueblo gnomo. Recompensa: permiso del barco (si no lo tenias), la Caña del Abismo (u oro si ya
        la tenias) y 200 de oro."""
        from . import pescador as PZ
        g = self.g
        G.take("zey")
        G.sea["eye"] = True
        fi = getattr(g.world, "fisher", None)
        if fi is not None:
            fi.patch_on = True                                   # el parche sigue puesto hasta que lo revolea
        yield Say(WHO, "¡Un ojo de cíclope! Y todavía mira... justo de mi medida.")
        if fi is not None:
            yield from PZ.throw_patch(g, fi)                     # se arranca el parche y lo tira al agua
        sfx("hit")
        yield Say("", "El viejo tira el parche al agua y se encaja el ojo en la cuenca vacía. Parpadea dos veces.")
        yield Say(WHO, "Ahhh... ahora sí. Escuchá bien, extranjero, que no lo voy a repetir.")
        yield Say(WHO, "Hace cuarenta inviernos un cíclope hundió mi barco frente a esta costa. Me arrancó el ojo y se tragó a mi tripulación.")
        yield Say(WHO, "Los gnomos me sacaron del agua medio muerto. Me curaron, me dieron de comer y me dejaron quedarme.")
        yield Say(WHO, "Por eso soy el único humano aquí: el resto de los míos nunca salió del mar.")
        yield Say(WHO, "Y ahora un forastero me trae el ojo de uno de esos bichos. Nada es gratis... pero esto, esto lo pago.")
        self.quest(PZ.QID, "hecha")
        G.flags.pop("ojo_picadas", None)
        gift = "zr3" if not G.has("zr3") else None
        if gift:
            G.give(gift)
            g.notify("+ " + D.item_name(gift), gift)
        G.gold += 200 if gift else 400
        g.notify("+%d oro" % (200 if gift else 400))
        if not (G.sea.get("permit") or G.sea.get("boat")):
            G.sea["permit"] = True
            g.notify("Permiso de navegación", "h2")
            yield Say(WHO, "Llevate mi caña buena, unas monedas... y mi barco. Te espera en la punta del muelle.")
            self.quest("barco")
        else:
            yield Say(WHO, "Llevate mi caña buena y unas monedas. Trato es trato.")
        sfx("win")
        g.arrow_to = None
        G.save()
        if self._lucky_dock_ready():                             # #8: con Lucky siguiendote, el viejo te acompaña
            yield from self.lucky_dock(escort=True)

    def fish(self):
        """PESCA: hay que tener la CAÑA EQUIPADA en el hueco de armas (G.rod) y estar al lado del agua. El heroe lanza
        el señuelo y juega el minijuego de tension (ui.FishingGame). Durante OJO DE REPUESTO se cuentan las
        picadas: la 1a y 2a son normales; en la 3a el viejo grita "ese parece ser grande. . . ", el minijuego pasa a
        modo EPICO y, si lo sacas, emerge el CÍCLOPE (pescador.spawn_scene) en vez de un pez."""
        from .ui import FishingGame
        from . import pescador as PZ
        g = self.g
        rod = G.rod()
        if rod is None:
            if G.has_rod():
                yield Say("", "Equipate la caña en el hueco de armas (inventario) para pescar.")
            else:
                yield Say("", "Necesitás una caña de pescar.")
            return
        if PZ.cyclops_alive(g.world):
            yield Say("", "¡No es momento de pescar! ¡El cíclope!")
            return
        epic = PZ.epic_next(g)
        p = g.world.player
        p.fishing_rod = rod
        game = FishingGame(rod, epic=epic)
        g.ui = game
        yield Wait(0.05)
        yield Until(lambda: g.ui is None)
        p.fishing_rod = None
        if epic:
            if not game.caught:
                yield Say("", game.fail_msg or "Se soltó...")
                yield Say(PZ.WHO, "¡Eso era enorme! Volvé a tirar, extranjero: todavía anda ahí abajo.")
                return
            yield from PZ.spawn_scene(g, game.target)
            return
        if game.bit:
            PZ.add_picada()                                     # 1a y 2a picada de la mision (si esta activa)
        if not game.caught:
            yield Say("", game.fail_msg or "Se escapó...")
            return
        it = D.weighted(D.FISH if random.random() < 0.8 else D.TREASURE)
        G.give(it)
        sfx("coin")
        g.notify("Pescaste: " + D.item_name(it), it)
        yield Say("", "Pescaste: %s." % D.item_name(it))

    def boat_use(self):
        from . import pescador as PZ
        g = self.g
        WHO = PZ.WHO
        if not (G.sea.get("permit") or G.sea.get("boat")):
            yield Say("", "El barco está amarrado con un nudo de marinero y un cartel: \"PRIVADO - Viejo Pescador\".")
            if PZ.active():
                yield Say("", "El Viejo Pescador no lo va a prestar hasta que le lleves ese ojo de cíclope.")
            else:
                yield Say("", "Es del Viejo Pescador, el humano del puesto de pescado. Capaz que si le hacés un favor...")
            return
        if self._lucky_dock_ready():                             # #8: el gnomo del muelle todavia esta seco
            yield from self.lucky_dock(escort=False)
            return
        if G.level < self.FISHER_LEVEL:
            yield from self.fisher_warning(WHO)
            i = yield Ask(WHO, "Te recomiendo nivel %d como mínimo (tenés %d). ¿Zarpás igual?" % (self.FISHER_LEVEL, G.level),
                          ["Zarpar igual", "Mejor me quedo"])
            if i != 0:
                yield Say(WHO, "Sabia decisión. Volvé cuando tengas fuerzas de verdad.")
                return
        yield Say(WHO, "¡Subí! Cuidado con lo desconocido.")
        yield from self.set_sail()

    # ---------------------------------------------------------------  #8 EASTER EGG: Lucky y el gnomo del muelle
    def _lucky_dock_ready(self):
        w = self.g.world
        return (isinstance(w, Village) and lucky_following() and not G.flags.get("dock_gnome_wet")
                and getattr(w, "dock_gnome", None) is not None and self._lucky_pet() is not None)

    def _lucky_pet(self):
        for pt in self.g.world.pets:
            if getattr(pt, "pid", "") == "lucky":
                return pt
        return None

    def dock_gnome_talk(self):
        yield Say("Gnomo del muelle", "Cuido el barco del Viejo Pescador. Nadie sube sin su permiso, ¿eh?")
        if G.sea.get("permit"):
            yield Say("Gnomo del muelle", "...Ah, vos tenés permiso. Igual te estoy mirando.")

    def lucky_dock(self, escort):
        """Con Lucky comprado y SIGUIENDOTE: el viejo te acompaña hasta el barco, el gnomo que lo cuida grita
        "¡CUIDADO!" / "¡BOLA DE PELOS GIGANTE!", el heroe y el viejo miran hacia atras, Lucky llega RODANDO en modo
        bola, tira al gnomo al agua, salta al barco y se duerme. El viejo: "¿En serio compraste a esa bola de pelos?"
        y zarpan. Sin Lucky siguiendote este guion no se usa (flujo normal intacto)."""
        g = self.g
        w = g.world
        WHO = "Viejo Pescador"
        p = w.player
        fi = w.fisher
        gn = w.dock_gnome
        lk = self._lucky_pet()
        g.cinematic = True
        p.locked = True
        lk.scripted = True                                       # Lucky se queda atras olfateando la arena
        lk.c, lk.moving, lk.lift = "idle", False, 0
        if dist(lk.x, lk.y, 1000, 1000) > 420:                   # muy lejos: queda a la vista, en la arena
            lk.x, lk.y = 940, 1000
        # 1) el viejo te acompaña hasta el barco
        if escort:
            yield Say(WHO, "Vení, extranjero. Te acompaño hasta el barco.", at=fi)
            route = [(1000, 1012), (1000, 1100), (1000, 1150)]
        else:
            yield Say(WHO, "¡Mijo! Esperá, que te acompaño hasta el barco.", at=fi)
            route = [(1000, 1012), (1000, 1100), (1000, 1150)]
        for wx, wy in route:
            fi.auto_to = (wx, wy, 105)
            while getattr(fi, "auto_to", None) is not None:
                nx, ny = norm(fi.auto_to[0] - fi.x, fi.auto_to[1] - fi.y) if fi.auto_to else (0, 0)
                tx, ty = fi.x - nx * 40, fi.y - ny * 40
                if dist(p.x, p.y, tx, ty) > 6 and dist(p.x, p.y, fi.x, fi.y) > 30:
                    p.auto_to = (tx, ty, 115)
                yield Wait(0.016)
        fi.auto_to = (979, 1152, 80)                             # se acomodan a los costados del muelle (Lucky
        p.auto_to = (1021, 1120, 90)                             # despues pasa rodando por el medio)
        yield Until(lambda: getattr(fi, "auto_to", None) is None and getattr(p, "auto_to", None) is None, 3.0)
        fi.flip, p.face = False, (0.0, 1.0)
        yield Say(WHO, "Ahí lo tenés. Es viejo, pero flota mejor que yo.", at=fi)
        # 2) el gnomo ve venir algo...
        gn.flip = True
        yield Say("Gnomo del muelle", "¡¡CUIDADO!!", at=gn)
        yield Say("Gnomo del muelle", "¡¡BOLA DE PELOS GIGANTE!!", at=gn)
        # 3) el heroe y el viejo miran hacia atras
        p.face = (0.0, -1.0)
        fi.flip = lk.x < fi.x
        g.cam_focus = (1000, 1060)
        yield Wait(0.5)
        # 4) Lucky se ENROSCA en bola (estilo Cannonball) y llega RODANDO por el muelle. Animacion REAL de pixel art
        #    (pets.lucky_*_art): asoma la cara hecho bola, se cierra y rueda; las rayas, la panza, las orejas y la cola
        #    giran alrededor de la bola segun lo que avanza (sin patinar). Nada de rotar el PNG.
        lk.flip, lk.lift, lk.floor = False, 0, 0
        lk.c = "squash"                                          # se agazapa...
        yield Wait(0.14)
        lk.c = "tuck"                                            # ...se enrosca con la cara afuera...
        yield Wait(0.22)
        sfx("swing")
        lk.c, lk.anim_f = "ball", 0.0                            # ...y se cierra en BOLA
        step_px = lk.art_r() * PX * TAU / 8.0                    # avance que corresponde a un cuadro de giro
        path = [(1000, 1010), (1000, gn.y - 12)]
        for wx, wy in path:
            while dist(lk.x, lk.y, wx, wy) > 6:
                dt = 0.016
                nx, ny = norm(wx - lk.x, wy - lk.y)
                st = min(dist(lk.x, lk.y, wx, wy), 330 * dt)
                lk.x += nx * st
                lk.y += ny * st
                lk.anim_f = (lk.anim_f + st / step_px) % 8
                lk.flip = nx < 0
                lk.moving = True
                if random.random() < 0.3:
                    w.fx.append(Puff(lk.x - nx * 12, lk.y))
                g.cam_focus = (lk.x, max(1060, lk.y - 20))
                yield Wait(dt)
        # 5) IMPACTO: la bola se aplasta contra el gnomo, lo despide al agua y REBOTA hacia atras
        lk.c = "squash"
        g.shake(6, 0.25)
        g.hitstop(0.06)
        sfx("hit")
        w.fx.append(Ring(gn.x, gn.y - 14, 30, (255, 240, 200), 0.25, 3))
        for _ in range(8):
            w.fx.append(Spark(gn.x + random.uniform(-8, 8), gn.y - 16, (255, 236, 180), 120, 0.35, 3))
        yield Wait(0.12)
        lk.c = "ball"
        x0, y0 = gn.x, gn.y
        x1, y1 = 1072, 1262
        ly0 = lk.y
        gn.fallen = 1.0
        for i in range(40):                                      # vuela en arco dando vueltas hasta el agua
            k = (i + 1) / 40.0
            gn.x = x0 + (x1 - x0) * k
            gn.y = y0 + (y1 - y0) * k - math.sin(k * math.pi) * 50
            gn.flip = (i // 4) % 2 == 0
            if i < 22:                                           # rebote de la bola: salta hacia atras girando al reves
                kb = (i + 1) / 22.0
                lk.y = ly0 - 16 * kb
                lk.lift = math.sin(kb * math.pi) * 20
                lk.anim_f = (lk.anim_f - 0.3) % 8
            elif i == 22:
                lk.lift = 0
                lk.c = "squash"                                  # cae: se aplasta un instante
            elif i == 27:
                lk.c = "ball"
            yield Wait(0.016)
        G.flags["dock_gnome_wet"] = True                         # el gnomo del muelle ya no vuelve a aparecer
        gn.x, gn.y = gn.home
        gn.fallen = 0.0
        for _ in range(18):                                      # ¡SPLASH!
            w.fx.append(Spark(x1 + random.uniform(-16, 16), y1 - 4, random.choice(((220, 240, 255), (160, 210, 240))), 160, 0.6, 4))
        w.fx.append(Ring(x1, y1, 46, (220, 240, 255), 0.45, 4))
        sfx("quake")
        w.add(wet_gnome_obj(w, x1, y1, gn.var))
        yield Say("Gnomo del muelle", "¡¡GLUB!! ¡Mi gorro nuevo!", at=Obj(x1 - 14, y1 + 6))
        # 6) Lucky SALTA al barco hecho bola (gira en el aire), aterriza aplastandose, se desenrosca, se echa como un
        #    pancito y se DUERME (respira; pose de pixel art lucky_sleep_art) ANTES de la linea del Viejo Pescador.
        sx, sy = lk.x, lk.y
        bx, by = 1150, 1203                                      # base por delante del casco: se dibuja ENCIMA
        deck_lift = 30                                           # ... y se ve parado sobre la cubierta
        lk.c = "squash"                                          # toma impulso
        yield Wait(0.1)
        lk.c = "ball"
        sfx("swing")
        for i in range(36):
            k = (i + 1) / 36.0
            lk.x = sx + (bx - sx) * k
            lk.y = sy + (by - sy) * k
            lk.floor = deck_lift * k                             # la sombra pasa del muelle a la cubierta
            lk.lift = deck_lift * k + math.sin(k * math.pi) * 46
            lk.anim_f = (lk.anim_f + 0.4) % 8                    # gira en el aire
            lk.flip = False
            g.cam_focus = (lk.x, lk.y - 60)
            yield Wait(0.016)
        lk.lift = lk.floor = deck_lift
        lk.moving = False
        lk.c = "squash"                                          # aterriza
        sfx("hit")
        for _ in range(5):
            w.fx.append(Puff(lk.x + random.uniform(-10, 10), lk.y - deck_lift))
        yield Wait(0.14)
        lk.c = "tuck"                                            # se desenrosca: asoma la cara
        yield Wait(0.4)
        lk.c = "loaf"                                            # se echa como pancito
        yield Wait(0.7)
        lk.c = "sleep"                                           # enroscado, la cola tapando las patas, respira
        lk.emote = ("zZz", 999.0)
        yield Wait(1.2)
        yield Say("", "Lucky se acurruca en el barco y se queda dormido como si nada.")
        # 7) el viejo
        g.cam_focus = None
        fi.flip = False
        p.face = (0.4, 0.9)
        yield Say(WHO, "¿En serio compraste a esa bola de pelos?", at=fi)
        G.flags["lucky_boat_scene"] = True
        if G.level < self.FISHER_LEVEL:                          # la advertencia de siempre antes de zarpar
            yield from self.fisher_warning(WHO)
            i = yield Ask(WHO, "Te recomiendo nivel %d como mínimo (tenés %d). ¿Zarpás igual?" % (self.FISHER_LEVEL, G.level),
                          ["Zarpar igual", "Mejor me quedo"])
            if i != 0:
                yield Say(WHO, "Sabia decisión. Volvé cuando tengas fuerzas de verdad. Y despertá a esa bola.")
                lk.emote = ("!?", 1.2)                           # Lucky se despierta y vuelve con vos
                lk.c, lk.lift, lk.floor, lk.scripted = "idle", 0, 0, False
                lk.x, lk.y = 1010, 1170
                fi.auto_to = (fi.home[0], fi.home[1], 100)
                p.locked = False
                g.cinematic = False
                G.save()
                return
        yield Say(WHO, "¡Subí! Cuidado con lo desconocido.", at=fi)
        yield from self.set_sail(lucky_scene=True)

    def set_sail(self, lucky_scene=False):
        """ZARPE (comun a boat_use y al easter egg de Lucky): pasa a la zona del mar con la tormenta."""
        g = self.g
        yield Fade(1)
        if isinstance(g.world, Village) and getattr(g.world, "fisher", None) is not None:
            fi = g.world.fisher                                  # el viejo vuelve a su puesto
            fi.auto_to = None
            fi.x, fi.y = fi.home
        boarders = boat_boarders()                               # QUIEN sube al barco (y por eso llega al continente)
        G.flags["boat_pets"] = list(boarders)
        if "lucky" in boarders:
            lk0 = self._lucky_pet() if isinstance(g.world, Village) else None
            if lk0 is not None:
                lk0.scripted, lk0.lift, lk0.floor, lk0.c = False, 0, 0, "idle"
                lk0.emote = ("", 0.0)
        g.set_zone("mar", keep_pets=False)
        g.world.pets = []
        if "lucky" in boarders:
            lk = Lucky(DECK_LUCKY[0], DECK_LUCKY[1])
            lk.mode = "sleep"
            g.world.pets.append(lk)
            lk.c = "sleep"                                       # duerme en cubierta con la MISMA pose de pixel art
            G.flags["lucky_boat"] = True
        if "zeed" in boarders:                                   # Zeed sube detras del heroe y lo sigue en cubierta
            p0 = g.world.player
            z = Zeed(*g.world.free_spot(p0.x - 30, p0.y + 14, 8))
            z.mode = "follow"
            g.world.pets.append(z)
        # ZARPE: el barco avanza mar adentro; el cielo se cierra y estalla la TORMENTA (oleaje, lluvia y rayos)
        sea = g.world
        p = sea.player
        p.locked = True
        g.cinematic = True
        sea.storm, sea.sail = 0.0, 150.0
        yield Fade(0)
        if G.flags.get("lucky_boat"):
            if lucky_scene:
                yield Say("", "Lucky sigue roncando en el primer asiento del barco.")
            else:
                yield Say("", "Lucky salta al barco y se duerme en el primer asiento.")
        if "zeed" in boarders:
            yield Say("", "Zeed salta a la cubierta detrás tuyo: no piensa quedarse en tierra.")
        yield Say("", "Zarpás hacia lo desconocido. El muelle se pierde atrás...")
        for i in range(90):                                    # el cielo se cierra: la tormenta crece
            sea.storm = min(1.0, i / 70.0)
            if i in (40, 75):
                sea.lightning(big=i == 75)
            yield Wait(0.033)
        yield Say("", "El cielo se parte en una tormenta. Olas como montañas golpean el casco.")
        sea.lightning(big=True)
        g.shake(10, 0.6)
        yield Wait(0.6)
        sea.sail = 90.0
        p.locked = False
        g.cinematic = False
        yield Say("", "Entre los rayos, una sombra colosal emerge del abismo... ¡es TENTASS!")
        g.world.enemies.append(SeaMonsterRef(g))
        music("tension")

    # ---- QTE: ahora vive en leviatan.LeviathanQTE (entrada aislada en Game.frame)
    def start_qte(self, monster):
        monster.qte_pending.append(monster.phase)

    def sea_won(self, monster):
        g = self.g
        g.start_script(self.sea_victory(monster))

    def sea_victory(self, monster):
        g = self.g
        g.cinematic = True
        g.world.player.locked = True
        g.world.projs = []
        music(None)
        g.hitstop(0.3)
        yield Wait(1.0)
        for i in range(40):                                  # se hunde entre estallidos de tinta y espuma
            g.world.fx.append(Spark(monster.x + random.uniform(-120, 120), monster.y + random.uniform(-120, 20), random.choice(((150, 255, 236), (255, 110, 190), (230, 245, 255))), 140, 0.8, 5))
            if i % 8 == 0:
                g.shake(8, 0.3)
                g.world.fx.append(Ring(monster.x, monster.y - 40, 140, (180, 230, 255), 0.5, 6))
            yield Wait(0.07)
        # #7: al sacarlo de la lista de enemigos deja de actualizarse; antes quedaba congelado a mitad de hundirse
        # (se veia la punta de la cabeza). Se fija hundido del todo antes de soltarlo.
        monster.die_t = max(monster.die_t, 99.0)
        monster.sink = 1.0
        g.world.enemies = []
        sfx("win")
        self.quest("kraken", "hecha")
        self.quest("barco", "hecha")
        yield Say("", "¡Derrotaste a Tentass! El abismo se lo traga para siempre.")
        sea = g.world
        for i in range(60):                                   # la tormenta amaina
            sea.storm = max(0.0, 1.0 - i / 50.0)
            yield Wait(0.033)
        # A LA DERIVA: entran las franjas de cine (sin HUD), el barco pierde el impulso y queda flotando a la deriva
        v0 = sea.sail

        def drift(k):
            sea.cine = k
            sea.sail = v0 + (22.0 - v0) * k
        yield Tween(1.6, drift)
        if G.flags.get("lucky_boat"):
            yield Say("Lucky", "(bosteza) ...¿ya terminó?")
        yield Say("", "Sin timón y con la vela hecha jirones, el barco queda a la deriva toda la noche...")
        # LA NUEVA ISLA: entra en cuadro por donde va la corriente, con su cartel de presentacion
        sfx("ui")
        yield Tween(4.2, lambda k: setattr(sea, "isle_k", k))
        sea.card = ("LA NUEVA ISLA", "Tierra que no figura en ningún mapa", sea.t)
        sfx("win")
        yield Wait(3.2)
        yield Say("", "Al amanecer, la corriente arrastra el barco hacia una isla desconocida.")
        # FIN DE LA BETA PUBLICA: es lo ULTIMO de esta version. La pantalla cierra la partida (ver BetaEndScreen y
        # State.save: con beta_closed la partida se borra y no hay "Continuar"); con Enter o E va al menu principal.
        # Este guion termina aca: no hay desembarco despues (el desembarco solo se prueba con la consola F1).
        G.flags["beta_end"] = True
        g.ui = U.BetaEndScreen(g)
        yield Until(lambda: g.ui is None)

    # =====================================================================  SAN DIEGO: encallamiento + Elgomez
    def beach_landing(self):
        """El barco llega desde el mar y ENCALLA contra la arena de San Diego: choque, arena volando, temblor, el casco
        se tuerce y queda varado. El heroe salta a la playa y conoce a Elgomez (dialogo obligatorio + mision)."""
        g = self.g
        g.set_zone("continente", spawn=(Continent.WRECK[0], Continent.WRECK[1] - 160))
        w = g.world
        p = w.player
        p.locked = True
        g.cinematic = True
        p.alpha_hide = True
        aboard = list(w.pets)                                    # SOLO las mascotas que viajaron (Continent.spawn_pets)
        for pt in aboard:                                        # van ARRIBA del barco: no esperan en la playa
            pt.visible = False
            pt.scripted = True
        wx, wy = Continent.WRECK
        w.ship = dict(x=wx, y=wy + 520, tilt=0, phase="sail", v=210.0)
        g.cam_focus = (wx, wy)
        el = w.spawn_elgomez("tent")
        music("calma")
        yield Fade(0)
        yield Until(lambda: w.ship["y"] <= wy + 6)
        # CHOQUE contra la arena
        w.ship.update(phase="crash", y=wy, tilt=7)
        sfx("quake"); sfx("kill_big")
        g.shake(18, 0.8)
        g.hitstop(0.15)
        for _ in range(int(46 * S.quality_k()) + 12):
            w.fx.append(Debris(wx + random.uniform(-40, 40), wy - 120 + random.uniform(-10, 10), 380,
                               random.choice(((222, 196, 140), (200, 172, 120), (236, 214, 166)))))
        for _ in range(12):
            w.fx.append(Debris(wx + random.uniform(-30, 30), wy - 90, 300, random.choice(((150, 104, 60), (120, 82, 46)))))
        w.fx.append(Ring(wx, wy - 120, 140, (236, 214, 166), 0.6, 6))
        w.fx.append(Banner(wx, wy - 200, "¡CRASH!", (255, 230, 170)))
        yield Wait(0.9)
        w.ship = None
        w.add_wreck(7)
        G.flags["san_diego"] = True
        # el heroe salta a la playa
        p.alpha_hide = False
        p.x, p.y = w.free_spot(wx + 30, wy - 190, 10)
        for _ in range(8):
            w.fx.append(Puff(p.x + random.uniform(-10, 10), p.y))
        for i, pt in enumerate(aboard):                          # las mascotas del barco saltan detras del heroe
            pt.x, pt.y = w.free_spot(p.x - 30 - 26 * i, p.y + 14, 8)
            pt.visible, pt.scripted, pt.mode = True, False, "follow"
            if pt.pid == "lucky":
                pt.c, pt.lift = "idle", 0
                pt.emote = ("!?", 1.2)                           # Lucky se despierta con el choque
            for _ in range(5):
                w.fx.append(Puff(pt.x + random.uniform(-8, 8), pt.y))
        if aboard:
            sfx("meow")
        g.cam_focus = None
        g.notify("SAN DIEGO")
        yield Wait(0.8)
        # Elgomez, tirado en la carpa: el heroe se acerca
        p.auto_to = (el.x - 60, el.y + 10, 120)
        yield Until(lambda: getattr(p, "auto_to", None) is None)
        p.face = (1, 0)
        yield from self.elgomez_talk(el)
        p.locked = False
        g.cinematic = False
        G.save()

    def elgomez_talk(self, el):
        """Dialogo OBLIGATORIO con Elgomez (texto del pedido, en orden) -> mision 'Rescata a la princesa de esos
        traviesos' y Elgomez pasa a ser tu guia."""
        g = self.g
        p = g.world.player
        yield Say(G.name, "¿Dónde estamos?", at=p)
        yield Say("Elgomez", "San Diego", at=el)
        yield Say(G.name, "¿San qué?", at=p)
        yield Say("Elgomez", "No importa. ¿Sabes una cosa? Hace demasiado que no veo a una persona. La última persona fue "
                             "una princesa de un castillo un poco extraño, pero ellos se la llevaron", at=el)
        yield Say(G.name, "¿Quiénes se la llevaron y cómo se llamaba esa princesa?", at=p)
        yield Say("Elgomez", "No recuerdo muy bien, pero se la llevaron unos gnomos. Dijeron que ella les pertenecía ya que "
                             "necesitaban una reina o algo así", at=el)
        yield Say(G.name, "¿A dónde fueron? ¡Deberíamos rescatarla!", at=p)
        yield Say("Elgomez", "Bro... eso fue hace demasiado tiempo, dudo que siga con vida", at=el)
        yield Say(G.name, "¿A qué dirección se fueron?", at=p)
        yield Say("Elgomez", "Está bien, te guiaré, pero no voy a pelear y si me canso vamos a tener que parar", at=el)
        G.flags["elgomez"] = True
        el.mode = "follow"
        el.stamina = 1.0
        self.quest("princesa")
        g.notify("Elgomez se une como guía", None)

    # =====================================================================  LA FORTALEZA GNOMA (v1.0.18)
    def _el(self):
        w = self.g.world
        el = getattr(w, "elgomez", None)
        if el is None and G.flags.get("elgomez"):
            el = w.spawn_elgomez("follow") if isinstance(w, Continent) else w.spawn_elgomez()
        return el

    def fort_arrive(self):
        """Elgomez lleva al heroe hasta la fortaleza de los gnomos (custodiada por gnomos acorazados con martillo)."""
        g = self.g
        G.flags["fort"] = "llegada"
        el = self._el()
        g.cam_focus = (FZ.FORT_X, FZ.FORT_Y - 120)
        yield Wait(1.2)
        yield Say("Elgomez", "Ahí está, bro: la fortaleza de los gnomos. Si la princesa sigue viva, está ahí adentro.", at=el)
        yield Say("Elgomez", "Y mirá los dos de la puerta... acorazados y con martillos. Hablales vos, yo no peleo.", at=el)
        g.cam_focus = None
        G.save()

    def fort_guards_talk(self):
        """Los guardias NO dejan pasar: hay que explorar los alrededores."""
        g = self.g
        w = g.world
        p = w.player
        ga, gb = w.guards
        el = self._el()
        if G.flags.get("fort") not in (None, "llegada"):
            yield Say("Guardia gnomo", "Ya te dijimos: nadie pasa. ¡Fuera de acá!", at=ga)
            return
        p.locked = True
        p.auto_to = (FZ.GATE[0], FZ.GATE[1] + 100, 120)
        yield Until(lambda: getattr(p, "auto_to", None) is None, 3.0)
        p.face = (0, -1)
        yield Say("Guardia gnomo", "¡Alto ahí, grandote! Nadie entra a la fortaleza.", at=ga)
        yield Say("Guardia gnomo", "Órdenes del General: ni un paso más. ¡Fuera de acá o te aplastamos!", at=gb)
        yield Say(G.name, "Venimos por la princesa.", at=p)
        yield Say("Guardia gnomo", "¿La reina? ¡JA! Ni la vas a ver de lejos. ¡Circulando!", at=ga)
        if el is not None:
            yield Say("Elgomez", "Bro, con estos dos no se pasa. Demos una vuelta por los alrededores de la muralla.", at=el)
        G.flags["fort"] = "explorar"
        self.quest("explorar")
        p.locked = False
        G.save()

    def fort_explored(self, i, last):
        """Exploracion de los alrededores (muralla oeste y este). Al terminar: el campamento gnomo."""
        g = self.g
        el = self._el()
        side = "oeste" if i == 0 else "este"
        if not last:
            yield Say("Elgomez", "Por el lado %s la muralla es lisa, bro... ni una grieta, ni una ventana baja." % side, at=el)
            return
        yield Say("Elgomez", "Nada por el lado %s tampoco. Esta fortaleza está cerrada por todos lados." % side, at=el)
        g.cam_focus = FZ.CAMP
        yield Wait(1.4)
        yield Say("Elgomez", "¡Pará, mirá allá! Ese humo... hay un campamento de gnomos a unos metros de la fortaleza.", at=el)
        yield Say("Elgomez", "Capaz ahí encontramos la forma de infiltrarnos.", at=el)
        g.cam_focus = None
        self.quest("explorar", "hecha")
        G.flags["fort"] = "campamento"
        self.quest("campamento")
        G.save()

    def camp_ambush(self):
        """Los gnomos del campamento detectan al heroe, le gritan amenazas de muerte por la princesa y atacan."""
        g = self.g
        w = g.world
        p = w.player
        p.locked = True
        cx, cy = FZ.CAMP
        g.cam_focus = (cx, cy)
        sfx("horn")
        dec = list(w.camp_decor)
        yield Wait(0.6)
        yield Say("Gnomo", "¡EH! ¡Es el grandote que viene a robarnos a la princesa!", at=dec[0] if dec else None)
        yield Say("Gnomo", "¡La princesa es NUESTRA reina! ¡Te vamos a matar!", at=dec[1] if len(dec) > 1 else None)
        yield Say("Gnomo hondero", "¡Muerte al ladrón de reinas! ¡A picarlo como cebolla!", at=dec[3] if len(dec) > 3 else None)
        G.flags["fort"] = "pelea_campamento"
        w.camp_fight()
        for m in w.camp_mobs[:3]:
            m.shout, m.shout_t = random.choice(("¡Te vamos a matar!", "¡A él!", "¡Por la reina!")), 2.0
        g.cam_focus = None
        p.locked = False
        music("combate")

    def camp_cleared(self):
        """Campamento vencido: el dialogo EXACTO y se habilita desnudar a los gnomos."""
        g = self.g
        w = g.world
        p = w.player
        el = self._el()
        p.locked = True
        music("calma")
        if el is not None:
            el.mode = "script"
            el.auto_to = (p.x + 56, p.y + 6, 140)
            yield Until(lambda: getattr(el, "auto_to", None) is None, 4.0)
        yield Wait(0.4)
        yield Say("Elgomez", "¿Y si los desnudamos?", at=el)
        yield Say(G.name, "¿Te parece que es el momento para esto?", at=p)
        yield Say("Elgomez", "No imbécil, nos hacemos pasar por ellos.", at=el)
        if el is not None:
            el.mode = "follow"
        self.quest("campamento", "hecha")
        G.flags["fort"] = "desnudar"
        self.quest("disfraz")
        g.notify("Acercate a un gnomo vencido y apretá E para desnudarlo")
        p.locked = False
        G.save()

    def disguise_go(self):
        """Con la ropa de gnomo puesta: 'Bueno, llegó el momento', fundido a negro, caminan hasta el porton y el
        interrogatorio de los guardias (texto exacto del pedido)."""
        g = self.g
        w = g.world
        p = w.player
        el = self._el()
        G.flags["fort"] = "disfraz_ok"
        self.quest("disfraz", "hecha")
        p.locked = True
        g.cinematic = True
        yield Say("Elgomez", "Bueno, llegó el momento", at=el)
        yield Fade(1)
        p.x, p.y = FZ.GATE[0] - 24, FZ.GATE[1] + 300
        if el is not None:
            el.mode = "script"
            el.x, el.y = FZ.GATE[0] + 30, FZ.GATE[1] + 304
            el.auto_to = (FZ.GATE[0] + 26, FZ.GATE[1] + 76, 80)
        p.auto_to = (FZ.GATE[0] - 24, FZ.GATE[1] + 72, 80)
        g.cam_focus = (FZ.GATE[0], FZ.GATE[1] + 60)
        yield Wait(0.2)
        yield Fade(0)
        yield Until(lambda: getattr(p, "auto_to", None) is None, 5.0)
        p.face = (0, -1)
        ga, gb = w.guards
        yield Wait(0.4)
        yield Say("Guardia gnomo", "¿Cuáles son sus nombres, camaradas?", at=ga)
        yield Say("Elgomez", "Alberte y Einstein", at=el)
        ga.look = gb.look = 1                                      # se miran entre ellos
        yield Wait(0.8)
        yield Say("Guardias gnomos", "Mm, no los había visto antes", at=ga)
        ga.look = gb.look = 0
        yield Say("Guardia gnomo", "¿Y por qué son tan altos?", at=gb)
        yield Say("Elgomez", "Mi mamá era gnomo y mi papá era gigante.", at=el)
        ga.look = gb.look = 1                                      # se vuelven a mirar
        yield Wait(1.0)
        yield Say("Guardias gnomos", "Está bien, pasen.", at=gb)
        ga.look = gb.look = 0
        G.flags["fort"] = "dentro"                                 # se abre el porton y los guardias se corren
        gbk = getattr(w, "gate_block", None)
        if gbk in w.rects:
            w.rects.remove(gbk)
            w._navc.clear()
        sfx("quake")
        g.shake(4, 0.6)
        yield Wait(1.2)
        g.cam_focus = None
        g.cinematic = False
        p.locked = False
        if el is not None:
            el.mode = "follow"
        G.save()
        yield from self.enter_fortress()

    def enter_fortress(self):
        """Entrar a la fortaleza (zona 'fortaleza'). Si ya te tiraron a la arena y el Gigante vive: directo a la arena."""
        g = self.g
        yield Fade(1)
        arena = G.flags.get("fort_general") and not G.flags.get("giant_dead")
        if arena:
            ax, ay, aw, ah = FZ.room_px("arena")
            g.set_zone("fortaleza", spawn=(ax + 140, ay + ah // 2))
            self.spawn_giant(g.world)
            music("tension")
        else:
            g.set_zone("fortaleza")
            if G.flags.get("elgomez") and not G.flags.get("fort_general"):
                g.world.spawn_elgomez()
        yield Fade(0)
        if not arena:
            g.notify("LA FORTALEZA GNOMA")

    def arena_back(self):
        g = self.g
        yield Fade(1)
        sx, sy, sw, sh = FZ.room_px("salon")
        p = g.world.player
        p.x, p.y = g.world.free_spot(sx + sw // 2, sy + sh - 60, 10)
        yield Fade(0)

    def leave_fortress(self):
        g = self.g
        yield Fade(1)
        g.set_zone("continente", spawn=(FZ.GATE[0], FZ.GATE[1] + 110))
        yield Fade(0)

    def spawn_giant(self, w):
        ax, ay, aw, ah = FZ.room_px("arena")
        gi = FZ.GnomeGiant(ax + aw - 150, ay + ah // 2)
        w.enemies.append(gi)
        w.giant = gi
        return gi

    def fort_general(self):
        """A mitad de camino: el GENERAL intercepta, dice que no pertenecen ahi, los encadenan y lo lleva a la ARENA
        a pelear contra el temible Gigante Gnomo."""
        g = self.g
        w = g.world
        p = w.player
        el = getattr(w, "elgomez", None)
        G.flags["fort_general"] = True
        p.locked = True
        g.cinematic = True
        w.enemies = [e for e in w.enemies if not e.alive]
        sx, sy, sw, sh = FZ.room_px("salon")
        gen = w.add(GateGuard(sx + sw // 2, sy + 40, 1, "General gnomo"))
        gen.general = True
        guards = [w.add(GateGuard(sx + sw // 2 + dx, sy + 50, 1 if dx > 0 else -1)) for dx in (-120, -60, 60, 120)]
        g.cam_focus = (p.x, p.y - 80)
        sfx("horn")
        yield Wait(0.8)
        yield Say("General gnomo", "¡ALTO! Ustedes dos no pertenecen a esta fortaleza.", at=gen)
        yield Say("General gnomo", "¿Gnomos de dos metros? ¡Por favor! Son espías de los grandotes.", at=gen)
        yield Say("General gnomo", "Por meterse donde no deben, van a pelear contra el temible... ¡GIGANTE GNOMO!", at=gen)
        yield Say("General gnomo", "¡Encadénenlo y llévenlo a la arena!", at=gen)
        for i, gg in enumerate(guards):                            # los gnomos lo rodean y lo encadenan
            a = math.pi * (0.25 + 0.5 * i / 3.0)
            gg.x, gg.y = p.x + math.cos(a + math.pi) * 60, p.y - 30 + math.sin(a + math.pi) * 30
        sfx("crit")
        ch = FZ.Chains(p)
        w.fx.append(ch)
        g.shake(3, 0.3)
        yield Wait(1.4)
        if el is not None:
            yield Say("Elgomez", "¡Bro! ¡Aguantá que yo... eh... los espero acá!", at=el)
        yield Fade(1)
        for o in [gen] + guards + ([el] if el is not None else []):
            if o in w.objs:
                w.objs.remove(o)
        w.elgomez = None
        ax, ay, aw, ah = FZ.room_px("arena")
        p.x, p.y = ax + 140, ay + ah // 2
        p.face = (1, 0)
        gen2 = w.add(GateGuard(ax + aw // 2, ay - 4, 1, "General gnomo"))
        gen2.general = True
        g.cam_focus = (ax + aw // 2, ay + ah // 2)
        yield Wait(0.4)
        yield Fade(0)
        yield Say("General gnomo", "¡Gnomos de la fortaleza! ¡Que empiece el espectáculo!", at=gen2)
        ch.on = False
        gi = self.spawn_giant(w)
        gi.st = 99.0                                               # quieto hasta terminar de entrar
        gi.x = ax + aw + 40                                        # entra por el porton de la arena
        gi.noclip = True
        yield Until(lambda: setattr(gi, "x", gi.x - 4) or gi.x <= ax + aw - 150, 3.0)
        gi.noclip = False
        gi.st = 0.8
        g.shake(10, 0.6)
        sfx("boss")
        w.fx.append(Banner(gi.x, gi.y - 200, "¡GIGANTE GNOMO!", (255, 120, 80)))
        yield Wait(0.6)
        g.cam_focus = None
        g.cinematic = False
        p.locked = False
        self.quest("gigante")
        music("tension")
        G.save()

    def giant_death(self, w, b):
        """El Gigante cae: mucho botin, mucha XP y oro. La princesa sigue mas adentro."""
        g = self.g
        G.flags["giant_dead"] = True
        w.enemies = [e for e in w.enemies if e is b]
        loot = [k for k, v in D.ITEMS.items() if v["r"] in ("epico", "legendario") and v["t"] in "warm" and v["c"] in ("", G.cls)]
        random.shuffle(loot)
        for i, k in enumerate(loot[:3]):
            w.drops.append(Drop(b.x - 40 + i * 40, b.y + 30, k))
        for i in range(10):
            w.drops.append(Drop(b.x + random.uniform(-40, 40), b.y + 10, "gold", 45))
            w.drops.append(Drop(b.x + random.uniform(-40, 40), b.y, "xp", 90))
        w.fx.append(Ring(b.x, b.y, 300, (255, 220, 120), 1.0, 10))
        g.shake(14, 1.0)
        sfx("kill_big")
        sfx("win")
        music("calma")
        yield Wait(1.4)
        b.dying = False                                             # ya no se dibuja como enemigo
        if b in w.enemies:
            w.enemies.remove(b)
        gen = next((o for o in w.objs if getattr(o, "general", False)), None)
        yield Say("General gnomo", "¡¿Qué?! ¡¿Venció al Gigante?! ...¡Cierren la sala del trono!", at=gen)
        self.quest("gigante", "hecha")
        g.notify("¡Derrotaste al Gigante Gnomo!")
        w.add_arena_exit()
        G.save()

    def open_treasure(self, o):
        g = self.g
        if o in g.world.objs:
            g.world.objs.remove(o)
        G.give(o.loot)
        G.gold += o.gold
        sfx("coin")
        g.notify("Tesoro: %s + %d oro" % (D.item_name(o.loot), o.gold), o.loot)
        return None


DECK_LUCKY = (250, 330)


class SeaMonsterRef:
    """Fabrica perezosa del Leviatan Abisal (evita importar arriba por ciclos). Lo registra en la zona del mar."""
    def __new__(cls, g):
        from .leviatan import SeaMonster
        m = SeaMonster()
        g.world.monster = m
        return m
