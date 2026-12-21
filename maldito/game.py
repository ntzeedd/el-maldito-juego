"""Bucle principal: escenas, zonas, modales (UI), guiones, camara, guardado."""
import math, random, types, os, sys, traceback, asyncio
import pygame
from .core import *
from . import data as D
from .state import G
from .settings import S, FPS_CAPS, RESOLUTIONS
from .entities import *
from .pets import PET_CLASSES, Paco, Zeed, Lucky
from .world import Field, Village, Cabin, Sea, Continent, Obj, Npc, Fortress
from . import fortaleza as FZ
from .story import Story, Script, Say, Fade
from . import ui as U
from . import consola as CON
from . import pescador as PZ
from . import cueva as CV
from .leviatan import QTE_ACTS


class Game:
    def __init__(self):
        pygame.init()
        S.load()                       # opciones guardadas (teclas, volumen, calidad, resolucion, FPS)
        S.apply_audio()
        pygame.display.set_caption("EL MALDITO JUEGO")
        # --- RESOLUCION VIRTUAL FIJA: todo se dibuja en `canvas` (W x H) y present() la escala a la ventana
        self.window = None
        self.canvas = None
        self.vs = (1.0, 0, 0)                     # (escala, desplazamiento x, y) de la pantalla virtual dentro de la ventana
        self._scaled = None
        self._big = None
        self._win_size = None
        self._lay = {}
        self.ui_layer = None
        self.ui_used = False
        self.set_video(RESOLUTIONS[S.res], S.fullscreen)
        self.screen = self.canvas                 # el resto del codigo dibuja en self.screen = canvas virtual
        self.clock = pygame.time.Clock()
        D.load_items()
        try:
            pygame.display.set_icon(img("sprites/heroes/guerrero.png", 32))
        except Exception:
            pass
        self.inp = Input()
        self.inp.binds = S.keys        # inp.a_hit('inventory') etc. leen las teclas remapeadas
        self.inp.map = self.to_virtual  # clics y mouse de la ventana -> coordenadas virtuales
        self.running = True
        self.scene = "menu"
        self.menu = U.Menu()
        self.hud = U.Hud()
        self.dlg = U.Dialogue()
        self.ui = None
        self.death = None
        self.world = None
        self.story = Story(self)
        self.scripts = []
        self.notes = []
        self.awards = []          # carteles CENTRALES de premio (tragaperras): ver ui.award_banner
        self.dt_real = 0.016
        self.shake_amt = 0.0
        self.shake_t = 0.0
        self.hitstop_t = 0.0
        self.fade = 1.0                # arranca en negro y aclara (fade-in inicial)
        self.sleep_fx = None           # sueño estilo Project Zomboid: reloj girando sobre el negro (ui.sleep_clock_layer)
        self.time_card = None          # cartel de hora arriba al centro: [texto, segundos] (ui.time_card)
        self.fade_target = 0.0
        self.flash_col = None
        self.flash_t = 0.0
        self.cinematic = False
        self.cam_focus = None           # (x, y): la camara hace paneo suave hasta ahi (cinematicas)
        self.prompt_text = ""
        self.arrow_to = None
        self.qte = None
        self.fish_bite = 0
        self.autosave_t = 30.0
        self.pending = None            # transicion en curso: callable que corre cuando la pantalla esta negra
        self.vig_t = 0.0               # vineta roja al recibir dano
        self.vig_surf = None
        self.light_surf = None
        self.pulse_col, self.pulse_t = None, 0.0
        self.pulse_surf = None
        self.black = None
        self.dt_avg = 1 / 60.0
        self.ui_ref = None
        self.ui_age = 0.0
        self.show_fps = S.show_fps
        self.ambient_t = 0.0
        self.zone_name = ""
        music("calma")

    # ---------- propiedades usadas por otros modulos
    @property
    def wave(self):
        return G.wave

    @property
    def script_running(self):
        return any(not s.done for s in self.scripts)

    def ui_open(self):
        return self.ui is not None or self.dlg.active or self.scene != "play"

    # ---------- video: pantalla virtual fija + escalado
    def set_video(self, size, fullscreen=False):
        """(Re)crea la ventana. La superficie interna `canvas` NO cambia nunca: por eso al cambiar de resolucion
        el contenido se re-escala limpio en vez de quedar trabado en la resolucion anterior."""
        flags = pygame.RESIZABLE
        try:
            if WEB:                                     # navegador: el lienzo HTML lo escala la pagina (pixelado)
                self.window = pygame.display.set_mode((W, H))
            elif fullscreen:
                self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            else:
                self.window = pygame.display.set_mode(tuple(size), flags)
        except Exception:
            self.window = pygame.display.set_mode((W, H))
        if self.canvas is None:
            self.canvas = pygame.Surface((W, H)).convert()
        self._scaled = None
        self._win_size = None
        self._layout()

    def _layout(self):
        """Calcula escala y barras negras (letterbox) para la ventana actual."""
        win = pygame.display.get_surface() or self.window
        ww, wh = win.get_size()
        sc = max(0.01, min(ww / W, wh / H))
        self.vs = (sc, (ww - W * sc) / 2.0, (wh - H * sc) / 2.0)
        self._win_size = (ww, wh)
        win.fill((0, 0, 0))

    def to_virtual(self, pos):
        sc, ox, oy = self.vs
        return (int((pos[0] - ox) / sc), int((pos[1] - oy) / sc))

    def _upscale(self, src, key):
        """Amplia una superficie del lienzo virtual al tamaño de la ventana (mismos modos que siempre):
        - escala entera (1920x1080 = x2): pixel por pixel, nitido perfecto;
        - escala no entera + modo Nitido: x N entero por pixel y luego smoothscale hacia abajo ("sharp bilinear");
        - modo Pixel exacto (o calidad Baja): estirado por pixel directo.
        key separa los buffers del lienzo opaco y de las capas transparentes."""
        sc = self.vs[0]
        alpha = key != "base"
        tw, th = max(1, int(round(W * sc))), max(1, int(round(H * sc)))
        flags = pygame.SRCALPHA if alpha else 0
        out = self._lay.get((key, "out"))
        if out is None or out.get_size() != (tw, th):
            out = pygame.Surface((tw, th), flags)
            if not alpha:
                out = out.convert()
            self._lay[(key, "out")] = out
        n = int(math.ceil(sc - 1e-3))
        if abs(sc - round(sc)) < 1e-3 or S.scale_mode == 1 or S.quality == 0:
            pygame.transform.scale(src, (tw, th), out)
        else:
            big = self._lay.get((key, "big"))
            if big is None or big.get_size() != (W * n, H * n):
                big = pygame.Surface((W * n, H * n), flags)
                if not alpha:
                    big = big.convert()
                self._lay[(key, "big")] = big
            pygame.transform.scale(src, (W * n, H * n), big)
            pygame.transform.smoothscale(big, (tw, th), out)
        return out

    def present(self):
        """Compone la ventana: lienzo del juego ampliado + TEXTO NITIDO en alta resolucion + paneles modales en su
        capa + tooltips encima + fundido a negro. Ver core.HI para el porque."""
        win = pygame.display.get_surface() or self.window
        if win.get_size() != self._win_size:
            self._lay = {}
            self._layout()                                  # la ventana cambio de tamano (arrastre del mouse, F11, Opciones)
        sc, ox, oy = self.vs
        ox, oy = int(ox), int(oy)
        if abs(sc - 1.0) < 1e-3:
            win.blit(self.canvas, (ox, oy))
            return
        win.blit(self._upscale(self.canvas, "base"), (ox, oy))
        if not HIRES["on"]:
            return
        draw_hires(win, 0, ox, oy)
        if self.ui_used:
            lay = self._upscale(self.ui_layer, "ui")
            if HIRES["alpha"][1] < 255:
                lay.set_alpha(HIRES["alpha"][1])
            else:
                lay.set_alpha(255)
            win.blit(lay, (ox, oy))
            draw_hires(win, 1, ox, oy)
        if HIRES["over"]:                                      # tooltips: sobre todo
            ov = self._lay.get("over_src")
            if ov is None:
                ov = self._lay["over_src"] = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 0))
            HIRES["stage"] = 2
            HIRES["targets"].add(id(ov))
            for fn in HIRES["over"]:
                fn(ov)
            win.blit(self._upscale(ov, "over"), (ox, oy))
            draw_hires(win, 2, ox, oy)
        if self.fade > 0.01:                                # fundido a negro sobre texto incluido
            bl = self._lay.get("black")
            if bl is None or bl.get_size() != win.get_size():
                bl = self._lay["black"] = pygame.Surface(win.get_size()).convert()
                bl.fill((0, 0, 0))
            bl.set_alpha(int(255 * min(1, self.fade)))
            win.blit(bl, (0, 0))
        if self.sleep_fx and self.scene != "menu":          # reloj del sueño SOBRE el negro
            from .ui import sleep_clock_layer
            win.blit(self._upscale(sleep_clock_layer(self.sleep_fx), "sleep"), (ox, oy))

    def cursor_vis(self, on):
        """Muestra u oculta el puntero del sistema (en partida lo reemplaza la mira). Solo llama a SDL si cambia."""
        if getattr(self, "_cur_on", None) is not on:
            self._cur_on = on
            try:
                pygame.mouse.set_visible(on)
            except pygame.error:
                pass

    # ---------- transiciones (fade a negro -> accion -> fade de vuelta)
    def transition(self, fn):
        """Oscurece la pantalla, ejecuta fn() con todo en negro y vuelve a aclarar. Bloquea clics mientras tanto."""
        if self.pending is None:
            self.pending = fn
            self.fade_target = 1.0

    def quit(self):
        self.running = False

    def vignette(self):
        self.vig_t = 0.35

    def _vignette_surface(self):
        v = pygame.Surface((W, H), pygame.SRCALPHA)
        for i in range(22):                                       # anillos concentricos: rojo fuerte en el borde, nada en el centro
            pygame.draw.rect(v, (190, 0, 0, int(115 * (1 - i / 22) ** 2)), (i * 3, i * 3, W - i * 6, H - i * 6), 3)
        return v

    # ---------- efectos
    def shake(self, a, t):
        if a >= self.shake_amt:
            self.shake_amt, self.shake_t = a, t

    def hitstop(self, t):
        self.hitstop_t = max(self.hitstop_t, t)

    def pulse(self, col):
        """Pulso de color breve (0.25 s) en toda la pantalla: 'impact frame' de las habilidades."""
        self.pulse_col, self.pulse_t = col, 0.25

    def flash(self, col):
        self.flash_col, self.flash_t = col, 0.8

    def award(self, head, title, desc, col, perk=None, sub=None, life=3.4):
        """Aviso COMPACTO de premio (ui.award_banner): una placa de una linea con que te toco y que hace.
        Uno a la vez: el nuevo reemplaza al anterior (nunca hay avisos duplicados)."""
        self.awards = [dict(head=head, title=title, desc=desc, col=col, perk=perk, sub=sub, t=0.0, life=life)]

    def notify(self, txt, icon=None):
        self.notes.append(dict(txt=txt, icon=icon, t=3.2))
        self.notes = self.notes[-5:]

    def say_one(self, who, txt):
        self.start_script(self._say(who, txt))

    def _say(self, who, txt):
        yield Say(who, txt)

    def start_script(self, gen, lock=True):
        if gen is None:
            return
        self.scripts.append(Script(gen))

    # ---------- partidas
    def new_game(self, cls, tint, look=None):
        if cls in D.LOCKED_CLASSES:                             # clase "Próximamente": no se puede jugar
            return
        G.reset(cls)
        G.tint = tint
        if look:                                                # cabeza / traje / pelo / sombrero de la creacion
            G.looks.update(look)
        G.name = "Aventurero"
        self.tirador_zeed()                                     # el Tirador arranca CON Zeed (va a todos lados con el)
        self.scene = "play"
        self.set_zone("campo")
        self.world.player.hp = G.max_hp()
        self.notify("Oleadas: sobreviví. ¡Cuidado en la quinta!")
        if cls == "tirador":
            self.notify("Zeed, tu compañero, va con vos a todas partes", None)
        G.save()

    def continue_game(self):
        if not G.load():
            return
        if G.flags.get("beta_closed"):                          # partida cerrada en "Fin de la beta publica": no
            G.delete_save()                                     # se reanuda nunca (State.save ya no la escribe;
            G.reset()                                           # esto cubre cualquier archivo viejo que quedara)
            self.scene = "menu"
            return
        self.tirador_zeed()                                     # partidas viejas del Tirador: Zeed tambien
        self.scene = "play"
        z = G.zone if G.zone in ("campo", "aldea", "continente") else "aldea"     # partidas viejas guardadas en el bosque -> aldea
        if z == "campo" and G.flags.get("boss_dead"):
            z = "campo"
        if z == "continente" and G.flags.get("fort") == "dentro":   # guardado en/junto a la fortaleza: frente al porton
            self.set_zone(z, spawn=(FZ.GATE[0], FZ.GATE[1] + 110))
        else:
            self.set_zone(z)
        if G.hp:
            self.world.player.hp = min(G.hp, G.max_hp())

    def save_now(self):
        if self.world and self.scene == "play":
            G.hp = self.world.player.hp
            G.zone = self.zone_name if self.zone_name in ("campo", "aldea", "continente") else \
                ("continente" if self.zone_name == "fortaleza" else "aldea")
        G.save()

    def to_menu(self):
        self.transition(self._to_menu)

    def _to_menu(self):
        self.save_now()
        self.scene = "menu"
        self.ui = None
        self.scripts = []
        self.death = None
        self.dlg.active = False
        music("calma")

    def delete_and_menu(self):
        G.delete_save()
        G.reset()
        self.scene = "menu"
        self.ui = None
        self.death = None
        self.scripts = []
        self.dlg.active = False

    @staticmethod
    def tirador_zeed():
        """El Tirador tiene a Zeed como compañero desde el PRIMER minuto: es suyo y siempre lo sigue."""
        if G.cls == "tirador":
            G.pets["zeed"] = True
            G.pet_state["zeed"] = "follow"

    def ensure_zeed(self, w):
        """Tirador: Zeed aparece al lado del heroe en CUALQUIER zona a la que entre (cabaña, campo, aldea, continente,
        fortaleza...). Nunca queda duplicado ni olvidado en la zona anterior."""
        if G.cls != "tirador" or not G.pets.get("zeed"):
            return
        zs = [pt for pt in w.pets if getattr(pt, "pid", "") == "zeed"]
        if zs:
            for z in zs[1:]:
                w.pets.remove(z)
            z = zs[0]
        else:
            p = w.player
            z = Zeed(p.x - 30, p.y + 14)
            w.pets.append(z)
        if getattr(z, "bed_nap", False):                         # se fue de la cabaña mientras Zeed dormia la siesta
            z.bed_nap, z.scripted = False, False
        z.official, z.mode, z.visible = True, "follow", True
        if dist(z.x, z.y, w.player.x, w.player.y) > 200:         # nace junto al heroe, no en otra punta del mapa
            z.x, z.y = w.free_spot(w.player.x - 30, w.player.y + 14, 8)

    # ---------- zonas
    def set_zone(self, name, spawn=None, keep_pets=True):
        prev = self.world.player if self.world else None
        classes = dict(campo=Field, aldea=Village, cabana=Cabin, mar=Sea, continente=Continent, fortaleza=Fortress,
                       cueva=CV.Cave)
        w = classes[name](self)
        self.zone_name = name
        if name in ("campo", "aldea", "continente"):
            G.zone = name
        px, py = spawn or {"campo": (w.W / 2 - 40, w.H / 2 + 60), "aldea": (1000, 700) if G.flags.get("arrived") or not G.flags.get("portal") else (1000, 700),
                           "cabana": Cabin.SPAWN, "mar": (480, 440), "continente": (0, 0), "fortaleza": Fortress.SPAWN,
                           "cueva": CV.ENTRY}[name]
        if name == "aldea" and not spawn and G.flags.get("arrived"):
            px, py = Village.DOOR[0], Village.DOOR[1] + 40
        w.player = Player(px, py)
        if prev:
            w.player.hp = prev.hp
            w.player.rage = prev.rage
        elif G.hp:
            w.player.hp = G.hp
        w.player.x, w.player.y = w.free_spot(px, py, 10)
        self.world = w
        self.scripts = [s for s in self.scripts if not s.done]
        if name == "aldea":
            self.populate_village()
        elif name in ("campo", "continente") and keep_pets:
            w.spawn_pets()
            if name == "campo" and G.flags.get("boss_dead"):
                w.boss_wave = True
                w.dead_slot = True
                self.story.make_portal(w, w.W / 2, w.H / 2)
                if w.slot in w.objs:
                    w.objs.remove(w.slot)
                paco = Paco(w.player.x - 30, w.player.y + 10)
                w.pets = [pt for pt in w.pets if getattr(pt, "official", False)] + ([paco] if G.pets["paco"] else [])
        if keep_pets and name != "mar":                         # el mar lo arma set_sail (quien SUBE al barco)
            self.ensure_zeed(w)
        self.arrow_to = None
        music("calma" if name != "campo" else None)

    def populate_village(self):
        w = self.world
        door = (Village.DOOR[0], Village.DOOR[1] + 10)
        w.pets = []
        # Paco ya NO aparece ni acompaña en la aldea (por ahora solo sale cuando roba la llave del jefe)
        if G.pets["zeed"]:
            z = Zeed(*door)
            if z.official:                                      # Tirador: Zeed llega CON el heroe, no desde la puerta
                z.x, z.y = w.player.x - 30, w.player.y + 14
            elif z.mode != "follow":
                z.mode = "escort"; z.target = (Village.PLAZA[0] + 140, Village.PLAZA[1] + 40)      # sale corriendo a la plaza
                G.flags["zeed_run"] = True
            w.pets.append(z)
        if G.pets["lucky"]:
            lk = Lucky(w.player.x - 30, w.player.y + 10)
            lk.mode = "follow" if G.pet_state["lucky"] == "follow" else "free"
            lk.home = (Village.PLAZA[0] + 60, Village.PLAZA[1] + 80)
            w.pets.append(lk)
        for pt in w.pets:
            pt.visible = pt.visible if pt.mode != "sleep" else False

    def go_cabin(self):
        return self._travel(lambda: self.set_zone("cabana", spawn=Cabin.SPAWN))

    def go_village(self):
        return self._travel(lambda: self.set_zone("aldea", spawn=(Village.DOOR[0], Village.DOOR[1] + 40)))

    def go_cave(self):
        """Entrada a la CUEVA DEL BOSQUE (primera mazmorra) desde el sendero detras de la alcaldia."""
        return self._travel(lambda: self.set_zone("cueva", spawn=CV.ENTRY))

    def leave_cave(self):
        return self._travel(lambda: self.set_zone("aldea", spawn=Village.CAVE_OUT))

    def _travel(self, fn):
        yield Fade(1)
        fn()
        yield Fade(0)

    # ---------- modales
    def open_shop(self, stock, title):
        self.ui = U.ShopUI(stock, title)

    def open_pawn(self):
        self.ui = U.ShopUI(None, "Casa de Empeños (vendé lo que no usás)", sell=True)

    def open_chest(self):
        self.ui = U.InventoryUI(chest=G.chest)

    FOOD_HEAL = {"f1": 0.25, "f2": 0.35, "f3": 0.30}          # lo mismo que dice la descripcion de cada comida
    HEAL_POTIONS = ("p1", "p5", "p6")                           # pociones de VIDA (vida, vida mayor, elixir de vida)

    def use_item(self, i):
        """Pociones y COMIDA (#35): la comida se come desde el inventario o desde las rapidas 1/2/3 y cura lo que
        dice su descripcion."""
        p = self.world.player
        t = D.item(i)["t"]
        if i in self.HEAL_POTIONS and p.hp >= G.max_hp():          # vida al 100 %: la pocion de vida NO se gasta
            sfx("blip")
            self.notify("Tu vida ya está al máximo", i)
            return
        if t not in ("p", "f") or not G.take(i):
            return
        if t == "f":
            p.heal(G.max_hp() * self.FOOD_HEAL.get(i, 0.2))
            sfx("coin")
            self.notify("Comiste " + D.item_name(i), i)
            return
        if i == "p1": p.heal(G.max_hp() * 0.6)
        elif i == "p5": p.heal(G.max_hp())
        elif i == "p2": G.buffs["reg"] = 12.0
        elif i == "p3": G.buffs["str"] = 30.0
        elif i == "p4": G.buffs["res"] = 30.0
        else: p.heal(G.max_hp() * 0.4)
        sfx("coin")
        self.notify("Usaste " + D.item_name(i))

    def quick_potion(self, kinds):
        """Usa la primera pocion disponible de la lista (R = vida, F = efecto)."""
        for k in kinds:
            if G.count(k) > 0:
                self.use_item(k)
                return
        self.notify("No tenés pociones de ese tipo")

    # ---------- eventos del combate
    def gain_xp(self, xp):
        """XP recogida (orbes): sube de nivel con fiesta visual."""
        w = self.world
        before = G.snapshot()
        if G.add_xp(xp):
            after = G.snapshot()
            self.notify("¡Nivel %d!  +%d vida  +%.1f poder" % (G.level, after["hp"] - before["hp"], after["dmg"] - before["dmg"]))
            # las CARTAS se abren solas en cuanto no haya otro panel/dialogo/cinematica (ver Game.update)
            sfx("win")
            w.fx.append(Ring(w.player.x, w.player.y, 70, (255, 230, 120), 0.6, 5))
            burst(w, w.player.x, w.player.y - 20, (255, 235, 130), 24, 150, 3, 0.8)

    def on_kill(self, w, m):
        """Botin: orbes de XP + monedas + (a veces) pocion o material. Las pociones vuelven:
        9% vida, 4% regeneracion, y si tenes menos de 40% de vida la chance de pocion de vida se duplica."""
        wave = max(1, G.wave)
        xp = m.t["xp"] * (1 + 0.08 * (wave - 1))
        k = max(1, min(6, int(xp // 5)))                      # varias bolitas de XP (mas satisfactorio)
        for _ in range(k):
            w.drops.append(Drop(m.x, m.y, "xp", xp / k))
        lo, hi = m.t["gold"]
        n = max(1, int(random.randint(lo, hi) * max(0.3, 1 - 0.07 * (wave - 1))))
        coins = min(4, n)
        for i in range(coins):                                 # el oro sale en varias monedas
            w.drops.append(Drop(m.x, m.y, "gold", n // coins + (1 if i < n % coins else 0)))
        p = w.player
        low = p.hp < G.max_hp() * 0.4
        r = random.random()
        if r < (0.18 if low else 0.09):
            w.drops.append(Drop(m.x, m.y, "p1"))
        elif r < (0.22 if low else 0.13):
            w.drops.append(Drop(m.x, m.y, "p2"))
        elif r < (0.30 if low else 0.21):
            w.drops.append(Drop(m.x, m.y, random.choice(["x1", "x2", "x3"])))
        if getattr(m, "keep_body", False):
            pass                                                  # gnomo del campamento: queda tirado (se puede desnudar)
        elif getattr(m, "frame", None) is not None:
            w.fx.append(Shatter(m.x, m.y, m.frame, m.facing))     # se parte en trozos de pixel art
        else:
            w.fx.append(Ghost(m.x, m.y, m.t["sprite"], m.t["h"], m.facing < 0))
        for _ in range(4):
            w.fx.append(Puff(m.x + random.uniform(-8, 8), m.y - 2))

    def on_boss_dead(self, w, b):
        loot = [k for k, v in D.ITEMS.items() if v["r"] in ("epico", "legendario") and v["t"] in "warm" and v["c"] in ("", G.cls)]
        random.shuffle(loot)
        for i, k in enumerate(loot[:3]):
            w.drops.append(Drop(b.x - 40 + i * 40, b.y + 30, k))
        self.start_script(self.story.boss_death(w, b))

    def start_boss_event(self, field):
        self.start_script(self.story.boss_event(field))

    # ---------- bucle
    def run(self):
        """Bucle principal BLINDADO: un error en un cuadro ya no cierra el juego en silencio.
        - El error se anota completo en error.log (carpeta de guardado) y el juego se RECUPERA (recover()).
        - Si el error se repite cuadro tras cuadro, se muestra una PANTALLA DE ERROR (crash_screen) con el mensaje
          y la ruta del log, y se puede volver al menu con la partida guardada.
        - Cierres "nativos" (fallas de C dentro de SDL/pygame, sin excepcion de Python) quedan en crash-nativo.log
          gracias a faulthandler.
        La version web (web/main.py) usa run_async(): el mismo cuadro (_tick) pero cediendo al navegador."""
        self._run_start()
        while self.running:
            self._tick()
        self._run_end()

    async def run_async(self):
        """Bucle para el navegador (Pygbag): igual que run(), con `await asyncio.sleep(0)` despues de cada cuadro."""
        self._run_start()
        while self.running:
            self._tick()
            await asyncio.sleep(0)
        self._run_end()

    def _run_start(self):
        self._fault_f = None
        if not WEB:                         # faulthandler escribe a disco con señales nativas: solo en Windows
            try:
                import faulthandler
                self._fault_f = open(os.path.join(save_dir(), "crash-nativo.log"), "w")
                faulthandler.enable(self._fault_f)
            except Exception:
                self._fault_f = None
        self.err_streak = 0
        self.err_note_t = 0.0
        self.crash_msg = None

    def _tick(self):
        """Un cuadro completo: musica, reloj, eventos, logica + dibujo (blindado) y flip."""
        music_tick()                    # sintesis de la musica de a trozos (no traba)
        raw = min(0.05, self.clock.tick(FPS_CAPS[S.fps]) / 1000.0)     # 0 = sin limite
        # dt suavizado: el temporizador de Windows tiene saltos de ~1-2 ms; promediarlos evita micro-tirones
        self.dt_avg = raw if raw > 0.034 else self.dt_avg * 0.75 + raw * 0.25
        self.dt_real = self.dt_avg
        self.inp.begin()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.running = False
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_F11 and not WEB:
                S.fullscreen = not S.fullscreen
                S.apply_display(self)
                S.save()
            else:
                self.inp.feed(e)
        try:
            if self.crash_msg is not None:
                self.draw_crash_screen()
            else:
                self.frame(self.dt_real)
                self.err_streak = 0
            self.present()
        except Exception:
            self.recover(traceback.format_exc())
        pygame.display.flip()

    def _run_end(self):
        if self.scene == "play":
            self.save_now()
        pygame.quit()

    def recover(self, tb):
        """Se rompio algo en este cuadro: se anota y se limpia lo que suele quedar roto, de menos a mas."""
        self.err_streak += 1
        where = "%s / %s" % (getattr(self, "scene", "?"), getattr(self, "zone_name", "?"))
        if self.err_streak <= 3:
            log_error(tb, where)
        try:
            hires_begin(1.0, ())                              # que el texto en alta resolucion no quede a medias
            if self.err_streak >= 2:                          # 2 seguidos: se cortan guiones/cinematica/dialogo
                self.scripts = []
                self.cinematic = False
                self.cam_focus = None
                self.dlg.active = False
                self.ui = None
                self.pending = None
                if self.world is not None:
                    self.world.player.locked = False
            if self.err_streak >= 4 and self.world is not None:   # 4: se vacian proyectiles y efectos
                w = self.world
                w.projs, w.fx = [], []
                m = getattr(w, "monster", None)
                if m is not None:
                    m.hazards = []
                    m.qte = None
        except Exception:
            pass
        if self.err_streak >= 30:                             # no hay caso: pantalla de error (no se cierra)
            self.crash_msg = tb.strip().splitlines()[-1][:160]
        else:
            self.err_note_t = getattr(self, "err_note_t", 0.0)
            try:
                self.notify("Se recuperó un error (detalles en error.log)", None)
            except Exception:
                pass

    def draw_crash_screen(self):
        """Pantalla de error: el juego NO se cierra solo. Enter = menu (partida guardada), Esc = salir."""
        hires_begin(1.0, ())
        s = self.screen
        s.fill((14, 8, 12))
        pygame.draw.rect(s, (120, 30, 30), (60, 90, W - 120, H - 180), 2)
        text(s, "EL MALDITO JUEGO SE TROPEZÓ", W // 2, 120, 30, (255, 120, 100), center=True, outline=True)
        text(s, "Pasó un error que no se pudo recuperar. Quedó anotado en:", W // 2, 180, 16, (230, 220, 210), center=True)
        text(s, os.path.join(save_dir(), "error.log"), W // 2, 206, 14, (255, 220, 150), center=True)
        for i, ln in enumerate(wrap(self.crash_msg or "", 15, W - 200)[:4]):
            text(s, ln, W // 2, 250 + i * 22, 15, (200, 190, 200), center=True)
        text(s, "Enter: volver al menú (tu partida está guardada)     Esc: salir", W // 2, H - 130, 16, GOLD, center=True)
        if self.inp.hit(pygame.K_RETURN):
            self.crash_msg = None
            self.err_streak = 0
            try:
                self._to_menu()
            except Exception:
                self.scene = "menu"
        elif self.inp.hit(pygame.K_ESCAPE):
            self.running = False

    def frame(self, dt_real):
        s = self.screen
        inp = self.inp
        if self.ui_layer is None or self.ui_layer.get_size() != (W, H):
            self.ui_layer = pygame.Surface((W, H), pygame.SRCALPHA)
        hires_begin(self.vs[0], (s, self.ui_layer))
        self.ui_used = False
        # --- fundido comun a todas las pantallas (menu, juego, pausa, game over)
        self.fade += clamp(self.fade_target - self.fade, -dt_real * 2.4, dt_real * 2.4)
        if self.time_card:
            self.time_card[1] -= dt_real
            if self.time_card[1] <= 0:
                self.time_card = None
        if self.pending is not None and self.fade >= 0.98:
            fn, self.pending = self.pending, None
            fn()                                   # cambio de escena con la pantalla en negro
            self.fade_target = 0.0
        if self.scene == "menu":
            self.cursor_vis(True)
            s.fill((0, 0, 0))
            self.menu.update_draw(s, inp, self)
            flush_late()
            if not HIRES["on"]:
                self.draw_fade(s)
            return
        w = self.world
        p = w.player
        # --- tiempo
        dt = dt_real
        if self.hitstop_t > 0:
            self.hitstop_t -= dt_real
            dt = dt_real * 0.05
        self.shake_t -= dt_real
        if self.shake_t <= 0:
            self.shake_amt = 0
        else:
            self.shake_amt *= 0.93
        if self.flash_t > 0:
            self.flash_t -= dt_real
        for n in self.notes:
            n["t"] -= dt_real
        self.notes = [n for n in self.notes if n["t"] > 0]
        for a_ in self.awards:
            a_["t"] += dt_real
        self.awards = [a_ for a_ in self.awards if a_["t"] < a_["life"]]
        # --- CONSOLA DE PRUEBAS (F1): modal; congela mundo, combate, guiones y teclas del juego mientras escribis
        if (inp.hit(CON.KEY) and self.ui is None and self.death is None and not self.dlg.active
                and self.pending is None):
            self.ui = CON.DevConsole(self)
            inp.pressed.discard(CON.KEY)
        modal = self.ui is not None or self.dlg.active or self.death is not None or self.pending is not None
        # --- QTE del jefe marino: recibe las teclas ANTES que nadie y despues se borran (no disparan habilidad/ataque)
        mon = getattr(w, "monster", None)
        if mon is not None and mon.qte is not None and mon.qte.active and not modal:
            mon.qte.feed(w, inp)
            qk = set()
            for a_ in QTE_ACTS:                                 # todas las teclas que puede pedir el QTE
                qk.update(S.keys(a_))
            inp.pressed.difference_update(qk)
            inp.down.difference_update(qk)
            del inp.clicks[:]
        # --- subiste de nivel: el panel de CARTAS congela el mundo (es modal) hasta que elegis
        if (G.card_queue and not modal and not self.cinematic and p.alive
                and not (mon is not None and mon.qte is not None)):
            self.ui = U.LevelUpUI(G.card_queue[0])
            modal = True
        # --- entrada de juego: atajos GLOBALES (teclas remapeables en Opciones; ver settings.ACTIONS)
        # Solo se bloquean con dialogo, game over, transicion o cinematica; ya NO con "cualquier guion corriendo".
        if not modal:
            can_ui = not p.locked and not self.cinematic
            if inp.a_hit("pause"):
                self.ui = U.Pause()
            elif inp.a_hit("inventory") and can_ui:
                self.ui = U.InventoryUI()
            elif inp.a_hit("quests") and can_ui:
                self.ui = U.QuestBook()
            elif inp.a_hit("character") and can_ui:
                self.ui = U.CharacterUI()
            for n_, act_ in ((1, "skill"), (2, "skill2")):                     # Habilidades 1 / 2 (Q / X)
                if inp.a_hit(act_):
                    p.skill_press(w, n_)
            if inp.a_hit("potion_hp"):                       # R: la mejor pocion de vida que tengas
                self.quick_potion(("p5", "p1"))
            if inp.a_hit("potion_buff"):                     # F: pocion de efecto (regeneracion / fuerza / resistencia)
                self.quick_potion(("p2", "p3", "p4"))
            if inp.hit(pygame.K_F3):
                self.show_fps = S.show_fps = not self.show_fps
            for k, key in enumerate((pygame.K_1, pygame.K_2, pygame.K_3)):
                if inp.hit(key) and k < len(G.potion_slots):
                    self.use_item(G.potion_slots[k])
            tgt = w.interact_target()
            self.prompt_text = ""
            if tgt is not None and not p.locked and not self.script_running:
                self.prompt_text = tgt.text() if isinstance(tgt, Obj) else "%s: %s" % (S.label("interact"), tgt.pid.capitalize())
                if inp.a_hit("interact"):
                    if isinstance(tgt, Obj):
                        self.start_script(self._wrap(tgt.interact(self)))
                    elif tgt.visible:
                        self.ui = U.PetMenu(tgt)
        else:
            self.prompt_text = ""
        self.zeed_cry(dt)                                       # Zeed llorando en la puerta (corre aunque haya dialogo)
        # --- actualizacion
        if not modal:
            self.story.update(dt)
            if G.buffs["reg"] > 0:
                p.heal(6 * dt)
            for k in G.buffs:
                G.buffs[k] = max(0.0, G.buffs[k] - dt)
            steps = max(1, int(math.ceil(dt / 0.02)))
            for _ in range(steps):
                w.update(dt / steps, inp)
            self.ambient(dt)
            PZ.tick(self, dt)                                   # OJO DE REPUESTO: cadaver persistente + flecha al pescador
            if self.zone_name == "aldea":
                self.village_tick(dt)
            self.autosave_t -= dt
            if self.autosave_t <= 0 and not self.cinematic:
                self.autosave_t = 40.0
                self.save_now()
        # guiones corren aunque haya modal de dialogo (los dialogos son del guion)
        if self.death is None:
            for sc in self.scripts:
                if not sc.done and (self.ui is None or self.dlg.active):
                    try:
                        sc.step(self, dt_real)
                    except Exception:                         # un guion roto se corta solo (no tira el juego)
                        log_error(traceback.format_exc(), "guion")
                        sc.done = True
                        self.cinematic = False
                        self.cam_focus = None
                        self.dlg.active = False
                        p.locked = False
            self.scripts = [sc for sc in self.scripts if not sc.done]
        if not p.alive and self.death is None and not self.script_running:
            self.death = U.DeathScreen(self)
            music(None)
        # --- dibujo
        DEFER_TEXT[0] = True
        w.draw(s)
        DEFER_TEXT[0] = False
        pixelate(s)                         # LEY de escala unica: todo el mundo en la rejilla de 2 px
        self.draw_lighting(s, w, dt_real)
        flush_text(s)                       # nombres / carteles del mundo, nitidos
        w.draw_ui_fx(s)
        self.draw_overlays(s)
        cine = getattr(w, "cine", 0.0) > 0.0                      # cinematica con franjas (mar tras Tentass): sin HUD
        if not isinstance(self.ui, (U.InventoryUI, U.LevelUpUI)) and not cine:   # inventario y cartas tapan el HUD
            self.hud.draw(s, self)
        if cine:
            w.draw_cine(s)
        self.draw_vignette(s, dt_real, p)
        xh = S.xh_on and self.ui is None and not self.dlg.active and self.death is None and not cine
        if xh:                                                    # MIRA de partida (ui.crosshair_art, Opciones > Mira)
            kick = 2 if p.state in ("windup", "strike") else 0
            U.draw_crosshair(s, inp.mouse, S.xhair(), kick)
        self.cursor_vis(not xh)
        hi = HIRES["on"]
        if hi and (self.dlg.active or self.ui is not None or self.death is not None):
            # texto nitido: los paneles modales van en su propia capa transparente (tapan el texto del HUD)
            self.ui_layer.fill((0, 0, 0, 0))
            self.ui_used = True
            hires_stage(1)
            s = self.ui_layer
        if self.dlg.active:
            self.dlg.hud_ph = getattr(self.hud, "ph", 98)          # los globos esquivan el panel de recursos
            self.dlg.update_draw(s, inp, self)
        elif self.ui is not None:
            if self.ui is not self.ui_ref:                 # modal nuevo: aparece con fundido (0.18 s)
                self.ui_ref, self.ui_age = self.ui, 0.0
            res_ = None
            fresh = self.ui_age == 0.0
            if fresh:
                # BUG RAIZ de los atajos rotos: la tecla que abre el panel (I, J, Esc...) seguia en inp.pressed y el propio
                # panel la leia en el MISMO frame como "cerrar" -> se abria y se cerraba al instante. Se descarta la entrada.
                inp.pressed.clear()
                inp.clicks.clear()
            self.ui_age += dt_real
            tog = {U.InventoryUI: ("inventory", "character"), U.QuestBook: ("quests",), U.Pause: ("pause",)}.get(type(self.ui))
            if tog and not fresh and any(inp.a_hit(t_) for t_ in tog) and getattr(self.ui, "sub", None) is None:
                self.ui = None                                  # la misma tecla abre y cierra el panel
            elif self.ui_age < 0.18 and hi:
                res_ = self.ui.update_draw(s, inp, self)
                hires_stage(1, int(255 * self.ui_age / 0.18))
            elif self.ui_age < 0.18:
                layer = pygame.Surface((W, H), pygame.SRCALPHA)
                res_ = self.ui.update_draw(layer, inp, self)
                layer.set_alpha(int(255 * self.ui_age / 0.18))
                s.blit(layer, (0, 0))
            else:
                res_ = self.ui.update_draw(s, inp, self)
            if res_ == "close":
                self.ui = None
        elif self.death is not None:
            self.death.update_draw(s, inp, self)
        if self.show_fps:
            text(s, "%d FPS · mobs %d · fx %d · proy %d" % (self.clock.get_fps(), len(w.enemies), len(w.fx), len(w.projs)), 12, H - 28, 14, (180, 255, 180), outline=True)      # con margen: no toca el borde ni la barra
        flush_late()                                         # tooltips encima de todo
        if not hi:
            self.draw_fade(self.screen)

    # ---------- ILUMINACION DINAMICA
    ZEED_EVERY = 2.5

    def zeed_cry(self, dt):
        """9:00 del primer dia: Zeed en la puerta de la cabaña maulla, espera EXACTAMENTE 2.5 s y vuelve a llorar, cada
        vez mas molesto, sin parar hasta que el heroe sale de la cabaña (la cabaña nueva ya no lo tiene)."""
        w = self.world
        if self.zone_name != "cabana" or getattr(w, "zeed_cry", None) is None:
            return
        w.zeed_t = getattr(w, "zeed_t", 0.0) - dt
        w.zeed_since = getattr(w, "zeed_since", 9.0) + dt
        if w.zeed_t <= 0:
            w.zeed_t += self.ZEED_EVERY
            w.zeed_n = getattr(w, "zeed_n", 0) + 1
            w.zeed_since = 0.0
            sfx("meow")
            if w.zeed_n >= 3:                                   # a partir del tercero: maullido doble (mas molesto)
                self.zeed_double = 0.18
            z = w.zeed_cry
            z.moving = True
        if getattr(self, "zeed_double", 0) > 0:
            self.zeed_double -= dt
            if self.zeed_double <= 0:
                sfx("meow")

    def ambient_light(self):
        """Color de la luz de ambiente de la zona (None = pleno dia, sin capa de oscuridad)."""
        z = self.zone_name
        w = self.world
        if z == "campo":
            if getattr(w, "boss_wave", False) and not G.flags.get("boss_dead"):
                return (92, 44, 48)                     # oleada del jefe: penumbra roja
            return (58, 60, 88)
        if z == "aldea":
            h = G.hour
            day, night = (255, 255, 255), (46, 52, 98)
            if 7 <= h < 17:
                return None
            if 17 <= h < 20:
                k = (h - 17) / 3.0
            elif 5 <= h < 7:
                k = 1 - (h - 5) / 2.0
            else:
                k = 1.0
            return tuple(int(day[i] + (night[i] - day[i]) * k) for i in range(3))
        if z == "cabana":
            return (150, 132, 120)
        if z == "mar":
            w_ = self.world
            st = getattr(w_, "storm", 0.0)
            if getattr(w_, "flash", 0) > 0:                   # rayo: todo se ilumina un instante
                return (230, 236, 255)
            base, dark = (96, 112, 152), (54, 62, 92)           # tormenta: mas oscuro
            return tuple(int(base[i] + (dark[i] - base[i]) * st) for i in range(3))
        if z == "continente":
            return (50, 64, 90)
        if z == "fortaleza":
            return (92, 80, 104)                            # calabozo: penumbra con antorchas
        if z == "cueva":
            return (66, 60, 84)                             # cueva: oscura, con antorchas y cristales
        return None

    def draw_lighting(self, s, w, dt):
        """Capa de oscuridad (color de ambiente) + manchas de luz sumadas (BLEND_RGB_ADD) y multiplicada sobre la escena
        (BLEND_RGB_MULT). Fuera del radio del heroe el mapa queda en penumbra; los enemigos se ven como siluetas."""
        if not S.lighting:
            return
        amb = self.ambient_light()
        if amb is None:
            return
        if self.light_surf is None:
            self.light_surf = pygame.Surface((W, H)).convert()
        L = self.light_surf
        L.fill(amb)
        ox, oy = w.cam
        add = pygame.BLEND_RGB_ADD
        t = pygame.time.get_ticks() / 1000.0
        p = w.player
        pr = 230 + 6 * math.sin(t * 7.0) + 4 * math.sin(t * 13.0)          # leve parpadeo de antorcha
        tex = light_tex(pr, (255, 232, 200))
        L.blit(tex, (round(p.x - ox - tex.get_width() / 2), round(p.y - oy - 24 - tex.get_height() / 2)), special_flags=add)
        if S.quality > 0:
            lights = list(getattr(w, "lights", ()))
            for pr_ in w.projs:
                k_ = getattr(pr_, "kind", "")
                if k_ in ("arcane", "orb"):
                    lights.append((pr_.x, pr_.y - pr_.h, 70, (170, 110, 255)))
                elif k_ == "arrow" and getattr(pr_, "crit", False):
                    lights.append((pr_.x, pr_.y - pr_.h, 40, (255, 210, 90)))
            for d in w.drops:
                if d.what == "xp":
                    lights.append((d.x, d.y - 12, 16, (60, 110, 50)))
                elif d.what == "gold":
                    lights.append((d.x, d.y - 12, 26, (150, 120, 50)))
                else:
                    lights.append((d.x, d.y - 12, 44, d.glow_col()))
            for e in w.enemies:
                if getattr(e, "burn", 0) > 0:
                    lights.append((e.x, e.y - 20, 54, (255, 130, 50)))
            for o in w.objs:
                if getattr(o, "glow", 0) > 0:
                    lights.append((o.x, o.y - 50, 110, getattr(o, "glow_col", (255, 220, 90))))
                lm_ = getattr(o, "lamps", None)                    # luces propias del objeto (rotulos, faroles)
                if lm_ is not None:
                    lights.extend(lm_())
            if S.quality > 1:
                for f in w.fx:
                    if isinstance(f, Mote) and f.color[1] > 200 and f.color[0] < 230:   # luciernagas
                        lights.append((f.x, f.y, 18, (150, 200, 90)))
            n = 0
            for lx, ly, r, col in lights:
                if -r < lx - ox < W + r and -r < ly - oy < H + r:
                    tx = light_tex(r, col)
                    L.blit(tx, (round(lx - ox - r), round(ly - oy - r)), special_flags=add)
                    n += 1
                    if n > 48:
                        break
        s.blit(L, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    def draw_fade(self, s):
        if self.fade > 0.01:
            if self.black is None:
                self.black = pygame.Surface((W, H)).convert()
                self.black.fill((0, 0, 0))
            self.black.set_alpha(int(255 * min(1, self.fade)))
            s.blit(self.black, (0, 0))
        if self.sleep_fx and self.scene != "menu":          # reloj del sueño SOBRE el negro (sin capa de alta resolucion)
            from .ui import sleep_clock_layer
            s.blit(sleep_clock_layer(self.sleep_fx), (0, 0))

    def draw_vignette(self, s, dt, p):
        """Borde rojo al recibir dano y latido permanente con poca vida."""
        if not S.vignette_on():
            return
        if self.vig_surf is None:
            self.vig_surf = self._vignette_surface()
        self.vig_t = max(0.0, self.vig_t - dt)
        a = self.vig_t / 0.35
        low = p.hp / max(1, G.max_hp())
        if low < 0.3 and p.alive:
            a = max(a, (0.3 - low) / 0.3 * (0.55 + 0.45 * math.sin(pygame.time.get_ticks() / 180.0)))
        if a > 0.02:
            self.vig_surf.set_alpha(int(255 * min(1.0, a)))
            s.blit(self.vig_surf, (0, 0))

    def ambient(self, dt):
        """Particulas de ambiente segun la zona (polvo, polen, luciernagas, brasas del jefe)."""
        w = self.world
        if w is None or len(w.fx) > 160 or not S.ambient_on():
            return
        self.ambient_t -= dt
        if self.ambient_t > 0:
            return
        self.ambient_t = 0.12
        ox, oy = w.cam
        x, y = ox + random.uniform(0, W), oy + random.uniform(0, H)
        z = self.zone_name
        if z == "campo":
            if getattr(w, "boss_wave", False) and not G.flags.get("boss_dead"):
                w.fx.append(Mote(x, y + 80, (255, 90, 40), 2.2, 3, -34))
            else:
                w.fx.append(Mote(x, y, (190, 180, 140), 3.5, 2, -5))
        elif z == "aldea":
            if G.hour >= 19 or G.hour < 6:
                w.fx.append(Mote(x, y, (210, 255, 120), 3.5, 3, -6))
            else:
                w.fx.append(Mote(x, y, (255, 250, 190), 3.5, 2, -8))
        elif z == "continente":
            w.fx.append(Mote(x, y, (170, 255, 220), 4.0, 3, -6))
        elif z == "fortaleza":
            w.fx.append(Mote(x, y, (220, 200, 170), 3.0, 2, -4))     # polvo del calabozo
        elif z == "mar":
            w.fx.append(Mote(x, y, (170, 210, 255), 3.0, 2, -10))

    def script_running_blocking(self):
        return self.script_running

    def _wrap(self, r):
        return r if hasattr(r, "send") else None

    def village_tick(self, dt):
        w = self.world
        if self.script_running or self.cinematic:
            return
        G.hour += dt / 20.0                       # 1 hora de juego = 20 s (solo corre en la aldea)
        if G.hour >= 24.0:                        # reloj ESTRICTO de 24 h: despues de 23:59 viene 00:00 del dia siguiente
            G.hour -= 24.0
            G.day += 1
            if G.flags.get("arrived") and G.flags.get("feria"):
                self.start_script(self.forced_sleep())         # a medianoche el cansancio te vence (como antes)
        if G.flags.get("feria") and not G.pets["zeed"]:
            G.pets["zeed"] = True

    def forced_sleep(self):
        yield Say("", "Se hace muy tarde... el cansancio te vence.")
        yield from self.story.sleep()

    def draw_overlays(self, s):
        p = self.world.player
        ov_ = getattr(self.world, "draw_overlay", None)            # capa propia de la zona (moco de la cueva)
        if ov_ is not None:
            ov_(s)
        # (la noche de la aldea ahora la hace draw_lighting)
        if self.pulse_t > 0 and self.pulse_col:
            self.pulse_t -= self.dt_real
            if self.pulse_surf is None:
                self.pulse_surf = pygame.Surface((W, H)).convert()
            self.pulse_surf.fill(self.pulse_col)
            self.pulse_surf.set_alpha(int(80 * max(0.0, self.pulse_t) / 0.25))
            s.blit(self.pulse_surf, (0, 0))
        if self.flash_t > 0 and self.flash_col:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((*self.flash_col, int(180 * self.flash_t / 0.8)))
            s.blit(ov, (0, 0))
        # FLECHA GUIA (pixel art): fuera de pantalla, flecha dorada en el borde con insignia del objetivo y distancia;
        # en pantalla, un marcador que rebota encima del objetivo
        if self.arrow_to:
            from . import hudicons as HIc
            from .ui import icon_of
            ox, oy = self.world.cam
            tx, ty = self.arrow_to[0] - ox, self.arrow_to[1] - oy
            t_ = pygame.time.get_ticks() / 1000.0
            if 30 < tx < W - 30 and 50 < ty < H - 20:
                ch = HIc.chevron()
                bob = int(abs(math.sin(t_ * 4)) * 8) // 2 * 2
                s.blit(ch, (int(tx) - ch.get_width() // 2, int(ty) - 64 - bob))
            else:
                cx, cy = W / 2, H / 2
                a_ = math.atan2(ty - cy, tx - cx)
                idx = int(round(a_ / (math.pi / 4))) % 8
                push = int(abs(math.sin(t_ * 5)) * 6) // 2 * 2
                ex = clamp(cx + math.cos(a_) * 300, 56, W - 56)
                ey = clamp(cy + math.sin(a_) * 210, 70, H - 56)
                if ex < 340 and ey < 150:                                # no tapar el panel de vida
                    ey = 150
                if ex > W - 240 and ey < 150:                            # ni el panel de oleada
                    ey = 150
                ar = HIc.guide_arrow(idx)
                ux, uy = math.cos(idx * math.pi / 4), math.sin(idx * math.pi / 4)
                s.blit(ar, (int(ex + ux * (26 + push)) - ar.get_width() // 2, int(ey + uy * (26 + push)) - ar.get_height() // 2))
                pygame.draw.circle(s, (20, 14, 10), (int(ex), int(ey)), 19)               # insignia del objetivo
                pygame.draw.circle(s, (240, 190, 60), (int(ex), int(ey)), 19, 2)
                pygame.draw.circle(s, (120, 80, 24), (int(ex), int(ey)), 16, 1)
                ic = icon_of(getattr(self, "arrow_icon", None) or "kq", 22)
                if ic:
                    s.blit(ic, (int(ex) - ic.get_width() // 2, int(ey) - ic.get_height() // 2))
                d_ = dist(self.world.player.x, self.world.player.y, *self.arrow_to)
                text(s, "%d m" % max(1, int(d_ / 32)), ex, ey + 22, 14, (255, 230, 150), center=True, outline=True, bold=True)
        bl_ = getattr(self.world.player, "blind_t", 0)
        if bl_ > 0:                                              # ARENA EN LOS OJOS: la vista se nubla (bordes arenosos)
            k_ = min(1.0, bl_ / 0.6)
            veil = blind_veil()
            veil.set_alpha(int(235 * k_))
            s.blit(veil, (0, 0))
        # jefe: barra arriba
        for e in self.world.enemies:
            if isinstance(e, Boss) and not e.dying and not e.invulnerable:
                draw_bar_big(s, e)
            elif getattr(e, "kind", "") == "kraken" and not e.dying:
                draw_bar_big(s, e, "TENTASS")
            elif getattr(e, "bossbar", None) and not e.dying and e.state != "intro":
                draw_bar_big(s, e, e.bossbar)                      # GIGANTE GNOMO
        # QTE del Leviatan
        mon = getattr(self.world, "monster", None)
        if mon is not None and mon.qte is not None:
            mon.qte.draw_ui(s)
        if self.fish_bite:
            text(s, "¡PICÓ! apretá E", W // 2, 160, 40, (255, 240, 120), center=True)


_veil = []


def blind_veil():
    """Velo de arena (cacheado): tramado de pixel denso en los bordes y un hueco chico al centro."""
    if not _veil:
        v = pygame.Surface((W // 4, H // 4), pygame.SRCALPHA)
        cx, cy = W / 8.0, H / 8.0
        for y in range(H // 4):
            for x in range(W // 4):
                d = math.hypot((x - cx) / cx, (y - cy) / cy)
                k = min(1.0, max(0.0, (d - 0.28) / 0.55)) + ((0.0, 0.5), (0.75, 0.25))[y % 2][x % 2] * 0.18
                if k > 0.15:
                    c = (214, 186, 128) if (x * 7 + y * 3) % 5 else (180, 150, 96)
                    v.set_at((x, y), (*c, int(min(1.0, k) * 255)))
        _veil.append(pygame.transform.scale(v, (W, H)))
    return _veil[0]


def draw_bar_big(s, e, label="EL MALDITO JEFE"):
    """Barra del jefe gotica (hudicons.boss_bar): marco de hierro con pinchos, calavera y colmillos de fase."""
    from . import hudicons as HIc
    t = pygame.time.get_ticks() / 1000.0
    x0, yb = HIc.boss_bar(s, e, label, t)
    sp = " ".join(label.upper())                                   # letras espaciadas: tono solemne
    if getattr(e, "immune", False) and not getattr(e, "dying", False):
        # inmunidad CLARA: el nombre se apaga y se explica por que no recibe daño
        why = "atrapándote" if getattr(e, "qte", None) is not None else ("emergiendo" if getattr(e, "intro", False) else "sumergido")
        text(s, "%s  ·  INMUNE (%s)" % (sp, why), 560, yb + 1, 15, (150, 180, 210), center=True, outline=True, bold=True)
    else:
        text(s, sp, 560, yb + 1, 15, (232, 214, 190), center=True, outline=True, bold=True)
