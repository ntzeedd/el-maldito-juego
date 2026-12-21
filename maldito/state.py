"""Estado global (G): formulas de stats, equipo, perks, guardado."""
import json, os, random
from . import data
from .core import save_dir, web_persist

D = data


class State:
    def __init__(self):
        self.reset()

    def reset(self, cls="guerrero"):
        self.cls = cls
        self.name = "Aventurero"
        self.tint = (255, 255, 255)
        self.level = 1; self.xp = 0; self.points = 0       # points: solo partidas viejas (se pasan a cartas)
        self.up = {k: 0 for k in list(D.LEVEL_CARDS) + list(D.EPIC_CARDS)}   # mejoras de las CARTAS de nivel
        self.card_queue = []                             # niveles ganados que todavia esperan su eleccion de carta
        self.strength = 0; self.vitality = 0; self.agility = 0
        self.focus = 0                                   # atributo propio de la clase (Temple, Intelecto, ...)
        self.spirit = 0                                  # Espiritu: mana/aguante maximo y su regeneracion
        self.defense = 0                                 # Defensa: armadura (reduccion de dano)
        self.perks = {k: 0 for k in D.PERKS}          # SOLO tragaperras
        self.gear_perks = {}
        self.gear = dict(dm=0.0, ar=0.0, hp=0.0, spd=0.0, cr=0.0)
        self.equipped = {}
        # aspecto: skins de la feria (atuendo / brillo de arma) + lo elegido al CREAR el personaje (cabeza y traje de
        # 3 diseños por clase, color de pelo y de sombrero; el color del traje es self.tint). Se VE en el heroe.
        self.looks = dict(outfit=None, glow=None, head=0, suit=0, hair=None, hat=None)
        self.inv = {}
        self.chest = {}
        self.inv_order = []      # ORDEN de la mochila elegido por el jugador (casillas: id o None = hueco)
        self.chest_order = []    # idem para el cofre de la cabaña
        self.gold = 0
        self.stolen = {}
        self.pets = dict(paco=False, zeed=False, lucky=False)
        self.pet_state = dict(paco="follow", zeed="free", lucky="follow")   # follow | free
        self.known = dict(paco={}, zeed={}, lucky={})
        self.affection = dict(paco=0.0, zeed=0.0)
        self.lucky_growth = 0.0
        self.lucky_baby = False
        self.flags = {}          # banderas de historia
        self.sea = dict(met=False, permit=False, eye=False, boat=False, mp=False, cont=False)
        self.day = 1
        self.hour = 9.0
        self.wave = 1
        self.zone = "campo"
        self.potion_slots = ["p1", "p2", "p3"]
        self.quests = {}         # id -> estado ("activa"/"hecha")
        self.fridge_day = 0
        self.best_wave = 1
        self.hp = None
        self.buffs = dict(str=0.0, res=0.0, reg=0.0)
        self.equip_msg = ""      # ultimo aviso de equipar (mochila llena / que se guardo en la mochila)
        self.start_kit()

    def start_kit(self):
        """EQUIPO INICIAL: el arma basica de la clase (espada, baston, garrote, daga o arco) y la ropa con stats base
        (Tunica de cuero) quedan EQUIPADAS desde el primer segundo (data.START_KIT)."""
        wpn, arm = D.START_KIT.get(self.cls, (None, "ar1"))
        for sl, i in (("w", wpn), ("a", arm)):
            if i and i in D.ITEMS and self.can_use(i) and not self.equipped.get(sl):
                self.equipped[sl] = i
        self.recompute()

    # ---------- formulas ----------
    # Atributos: strength (Fuerza), vitality (Vitalidad), agility (Agilidad) y focus (atributo de CLASE, ver data.CLASS_STATS).
    def cs(self, k, d=0.0):
        return D.CLASS_STATS[self.cls].get(k, d)

    def f(self, cls):
        """Puntos de atributo de clase, solo si la clase actual es `cls`."""
        return self.focus if self.cls == cls else 0

    # Atributos del sistema VIEJO de puntos (strength, vitality...): ya no se reparten (ahora hay CARTAS de nivel,
    # ver roll_cards / take_card), pero se conservan sus valores en partidas viejas para no quitarle poder a nadie.

    def res_name(self):
        """Recurso de la clase: Mana (mago) o Aguante (el resto). Se gasta en disparos (mago) y en el dash (todos)."""
        return "Maná" if self.cls == "mago" else "Aguante"

    def hp_regen(self):
        """Regeneracion de vida (todas las clases; el Druida mucho mas)."""
        return 0.3 + self.vitality * 0.10 + max(0, self.level - 1) * 0.03 + self.regen() + self.u("regen")

    def dash_cost(self):
        return 15 if self.cls == "mago" else 20

    def u(self, k):
        """Mejora acumulada de una carta de nivel (0 si no hay)."""
        return self.up.get(k, 0)

    def max_hp(self):
        c = D.CLASSES[self.cls]
        return (c["hp"] + self.vitality * 18 + (self.level - 1) * 9 + self.gear["hp"] + self.f("guerrero") * 6 + self.defense * 4
                + self.u("hp"))

    def damage(self, magic=None):
        """Daño de un golpe. magic = True (hechizo, fuego, veneno), False (arma, flecha, embestida) o None = el
        tipo del ataque basico de la clase (D.MAGIC_CLASSES). La carta "Daño de ataque" suma a todo; "Daño físico" y
        "Daño mágico" multiplican solo los golpes de su tipo."""
        if magic is None:
            magic = self.cls in D.MAGIC_CLASSES and not self.unarmed()      # las trompadas son fisicas
        base = (D.CLASSES[self.cls]["dmg"] + self.strength * 3.6 + max(0, self.level - 1) * 1.2 + self.gear["dm"]
                + self.u("dmg"))
        if self.unarmed():
            base *= D.FIST["mult"]
        kind = 1 + self.u("mag" if magic else "phys") / 100.0
        return base * (1.3 if self.buffs["str"] > 0 else 1.0) * (1 + 0.06 * self.f("mago")) * kind

    def speed(self):
        return D.CLASSES[self.cls]["spd"] + self.agility * 12 + self.gear["spd"] + self.u("spd")

    def crit_chance(self):
        return min(0.75, self.cs("crit") + self.agility * 0.004 + max(0, self.level - 1) * 0.001 + self.gear["cr"] / 100.0 +
                   self.f("asesino") * 0.012 + self.f("tirador") * 0.01 + self.u("crit") / 100.0)

    def crit_mult(self):
        return self.cs("critx", 2.0) + self.f("asesino") * 0.08 + self.u("critx") / 100.0

    def dodge(self):
        return min(0.4, self.cs("dodge") + self.agility * 0.002 + self.f("asesino") * 0.008)

    def regen(self):
        return self.cs("regen") + self.f("druida") * 0.35

    def lifesteal(self):
        return self.cs("ls") + self.f("druida") * 0.006

    def knock(self):
        return self.cs("knock", 1.0) * (1 + 0.08 * self.f("guerrero"))

    def heal_mult(self):
        return 1 + 0.04 * self.f("druida")

    def mana_max(self):
        """Mana (mago) o Aguante (resto): lo suben Espiritu, el nivel y el Intelecto del mago."""
        return self.cs("mana", 60) + self.spirit * 10 + max(0, self.level - 1) * 3 + self.f("mago") * 10 + self.u("mana")

    def mana_regen(self):
        return self.cs("mregen", 14) + self.spirit * 1.5 + self.f("mago") * 1.2 + self.u("mregen")

    def mana_cost(self):
        return self.cs("mcost")

    def aoe_radius(self):
        return self.cs("aoe") + self.f("mago") * 4

    def ammo_max(self):
        return int(self.cs("ammo") + self.f("tirador") * 3)

    def reload_time(self):
        return max(0.5, self.cs("reload", 1.2) - self.f("tirador") * 0.05)

    def proj_speed(self):
        return 520 * (1 + 0.05 * self.f("tirador"))

    def proj_range(self):
        return 1 + 0.05 * self.f("tirador")

    def back_mult(self):
        return self.cs("back", 1.0)

    def perk(self, k):
        """Nivel de un efecto: tragaperras + equipo + cartas EPICAS elementales (Ignicion = fuego, Tormenta = rayo,
        Vampirismo = robo de vida, Escarcha = hielo)."""
        n = self.perks.get(k, 0) + self.gear_perks.get(k, 0)
        for ek, (_, _, _, pk) in D.EPIC_CARDS.items():
            if pk == k or (k == "ice" and ek == "frost"):
                n += self.up.get(ek, 0) * (D.EPIC_PERK if pk else 1)
        return n

    def unarmed(self):
        """Hueco de arma VACIO: se pelea a puños (cualquier clase)."""
        return not self.equipped.get("w")

    def kind(self):
        """Tipo de ataque basico: el de la clase (melee / staff / bow) o "fist" si no hay arma equipada."""
        return "fist" if self.unarmed() else D.CLASSES[self.cls]["kind"]

    def proj_count(self):
        return (3 if self.cls == "mago" else 1) + self.perk("multi")

    def reach(self):
        return 1.0 + 0.12 * self.perk("big")

    def cooldown(self):
        """Tiempo entre ataques: la Agilidad tambien acelera los golpes (-1.5% por punto)."""
        cd = D.FIST["cd"] if self.unarmed() else D.CLASSES[self.cls]["cd"]
        return cd * (0.9 ** self.perk("quick")) * (0.985 ** self.agility) / (1 + self.u("aspd") / 100.0)

    def armor_mult(self):
        return (D.CLASSES[self.cls]["arm"] * (1 - min(0.8, self.gear["ar"] / 100.0)) * (0.6 if self.buffs["res"] > 0 else 1.0)
                * (0.97 ** self.f("guerrero")) * (0.97 ** self.defense) * max(0.3, 1 - self.u("arm") / 100.0))

    def snapshot(self):
        """Todas las estadisticas derivadas (para la ficha y la vista previa de +1/+2/+3)."""
        return dict(hp=self.max_hp(), dmg=self.damage(), spd=self.speed(), crit=self.crit_chance() * 100, critx=self.crit_mult(),
                    dodge=self.dodge() * 100, regen=self.hp_regen(), ls=self.lifesteal() * 100, knock=self.knock(),
                    armor=(1 - self.armor_mult()) * 100, aspd=1.0 / max(0.05, self.cooldown()), mana=self.mana_max(),
                    mregen=self.mana_regen(), aoe=self.aoe_radius(), ammo=self.ammo_max(), reload=self.reload_time(),
                    heal=self.heal_mult() * 100)

    def core_stats(self):
        """Las 7 estadisticas FUNDAMENTALES (todas las clases): (clave, etiqueta, valor formateado)."""
        v = self.snapshot()
        return [("hp", "Vida máxima", "%d" % v["hp"]), ("regen", "Regeneración de vida", "%.2f /s" % v["regen"]),
                ("mana", "%s máximo" % self.res_name(), "%d" % v["mana"]), ("mregen", "Regeneración de %s" % self.res_name().lower(), "%.1f /s" % v["mregen"]),
                ("dmg", "Daño de ataque", "%.1f" % v["dmg"]),
                ("spd", "Velocidad de movimiento", "%d" % v["spd"]), ("armor", "Resistencia (armadura)", "%.0f%%" % v["armor"])]

    # ---------- perfil de la BUILD (pantalla de muerte: consejo segun lo que subiste) ----------
    BUILD_GROUPS = {
        "ofensa": ("dmg", "phys", "mag", "crit", "critx", "aspd", "ignite", "storm"),
        "aguante": ("hp", "regen", "arm", "vamp", "frost"),
        "movilidad": ("spd",),
        "recurso": ("mana", "mregen"),
    }
    PERK_GROUPS = {"fire": "ofensa", "elec": "ofensa", "big": "ofensa", "bounce": "ofensa", "multi": "ofensa",
                   "quick": "ofensa", "area": "ofensa", "life": "aguante"}

    def build_profile(self):
        """Cuantas ELECCIONES hizo el jugador en cada rubro (no valores sueltos): cartas de nivel (valor / valor de una
        carta comun, una epica elemental = 1), niveles de tragaperras y puntos del sistema viejo de atributos
        (3 puntos = 1 eleccion). Devuelve dict rubro -> cantidad (redondeada a 0.5) y 'cartas' -> {clave: cantidad}."""
        cards = {}
        for k, v in self.up.items():
            if not v:
                continue
            if k in D.EPIC_CARDS:
                cards[k] = float(v)
            elif k in D.LEVEL_CARDS:
                cards[k] = round(float(v) / D.LEVEL_CARDS[k][2] * 2) / 2.0
        prof = {g: 0.0 for g in self.BUILD_GROUPS}
        for g, keys in self.BUILD_GROUPS.items():
            prof[g] += sum(cards.get(k, 0.0) for k in keys)
        for k, n in self.perks.items():
            if n > 0 and k in self.PERK_GROUPS:
                prof[self.PERK_GROUPS[k]] += n
        for v, g in ((self.strength, "ofensa"), (self.vitality, "aguante"), (self.defense, "aguante"),
                     (self.agility, "movilidad"), (self.spirit, "recurso")):
            prof[g] += v / 3.0
        prof = {g: round(n * 2) / 2.0 for g, n in prof.items()}
        prof["cartas"] = cards
        return prof

    def stat_sheet(self):
        """Estadisticas de combate extra (ademas de las 7 fundamentales)."""
        s = self.snapshot()
        out = [("aspd", "Ataques por segundo", "%.2f" % s["aspd"]), ("crit", "Prob. crítica", "%.1f%%" % s["crit"]),
               ("critx", "Daño crítico", "x%.2f" % s["critx"]), ("dodge", "Esquiva", "%.1f%%" % s["dodge"]),
               ("knock", "Derribo", "x%.2f" % s["knock"])]
        for k, lb in (("phys", "Daño físico"), ("mag", "Daño mágico")):          # cartas de tipo de daño
            if self.cls in D.CARD_CLASSES[k]:
                out.append((k, lb, "+%g%%" % self.u(k)))
        if self.cls == "druida":
            out += [("ls", "Robo de vida", "%.1f%%" % s["ls"]), ("heal", "Curación", "%d%%" % s["heal"])]
        if self.cls == "mago":
            out += [("cost", "Maná por disparo", "%d" % self.mana_cost()), ("aoe", "Radio de explosión", "%d" % s["aoe"])]
        if self.cls == "tirador":
            out += [("ammo", "Flechas", "%d" % s["ammo"]), ("reload", "Recarga", "%.2f s" % s["reload"])]
        if self.cls == "asesino":
            out += [("back", "Daño por la espalda", "x%.1f" % self.back_mult())]
        return out

    def xp_needed(self, l):
        return int(round(25 * l ** 1.5))

    def add_xp(self, n):
        """Devuelve True si subio de nivel. Sin curacion automatica al subir."""
        self.xp += n
        up = False
        while self.xp >= self.xp_needed(max(1, self.level)):
            self.xp -= self.xp_needed(max(1, self.level))
            self.level += 1
            self.card_queue.append(self.level)           # cada nivel = una eleccion de cartas (ver ui.LevelUpUI)
            up = True
        return up

    # ---------- CARTAS DE NIVEL ----------
    def roll_cards(self, level, rnd=random):
        """Mano de cartas para un nivel: 3 normales; en el hito (cada CARD_EVERY_EPIC niveles) 4 cartas: 2 normales
        + 2 EPICAS ELEMENTALES (Ignicion, Escarcha, Tormenta, Vampirismo; si un elemento ya esta al maximo, su lugar
        lo ocupa una carta de estadistica EPICA con el doble de valor). Devuelve [(id, epica), ...] sin repetir."""
        keys = [k for k in D.LEVEL_CARDS if self.cls in D.CARD_CLASSES.get(k, (self.cls,))]
        if level > 0 and level % D.CARD_EVERY_EPIC == 0:
            open_ = [k for k in D.EPIC_CARDS if self.up.get(k, 0) < D.EPIC_MAX]
            ep = rnd.sample(open_, min(2, len(open_)))
            norm = rnd.sample(keys, 2 + (2 - len(ep)))
            hand = [(k, False) for k in norm[:2]] + [(k, True) for k in ep] + [(k, True) for k in norm[2:]]
            return [hand[i] for i in (0, 2, 3, 1)] if len(hand) == 4 else hand        # epicas al centro
        return [(k, False) for k in rnd.sample(keys, 3)]

    def card_value(self, k, epic=False):
        if k in D.EPIC_CARDS:                                    # elemental: el NIVEL que quedaria
            return self.up.get(k, 0) + 1
        return D.LEVEL_CARDS[k][2] * (2 if epic else 1)

    def take_card(self, k, epic=False):
        """Aplica la carta elegida (al instante) y consume esa eleccion pendiente."""
        if k in D.EPIC_CARDS:
            self.up[k] = min(D.EPIC_MAX, self.up.get(k, 0) + 1)
        else:
            self.up[k] = self.up.get(k, 0) + self.card_value(k, epic)
        if self.card_queue:
            self.card_queue.pop(0)

    # ---------- equipo (los bonos se recalculan desde lo equipado) ----------
    def recompute(self):
        self._drop_tool_slot()
        self.gear = dict(dm=0.0, ar=0.0, hp=0.0, spd=0.0, cr=0.0)
        self.gear_perks = {}
        for sl, i in self.equipped.items():
            it = D.item(i)
            for k, v in it["bn"].items():
                self.gear[k] = self.gear.get(k, 0) + v
            for k, v in it["up"].items():
                self.gear_perks[k] = self.gear_perks.get(k, 0) + v

    def can_use(self, i):
        c = D.item(i).get("c", "")
        return c == "" or c == self.cls

    def bag_room_after(self, add=None, remove=None):
        """True si la mochila (data.BAG_CELLS casillas) tiene lugar despues de sacar `remove` y guardar `add`."""
        ids = {k for k, n in self.inv.items() if n > 0}
        if remove and self.inv.get(remove, 0) == 1:
            ids.discard(remove)
        if add:
            ids.add(add)
        return len(ids) <= D.BAG_CELLS

    def equip(self, i):
        """Equipa i en su hueco. Si el hueco estaba OCUPADO (p. ej. la caña sobre el arco), primero se SACA lo que
        habia y vuelve a la mochila; si no hay lugar en la mochila, no se cambia nada (self.equip_msg explica por
        que). Al equipar la caña sobre un arma, se recuerda esa arma (flags["rod_prev_w"], ver rearm)."""
        self.equip_msg = ""
        sl = D.slot_of(i)
        if not sl or not self.can_use(i) or self.inv.get(i, 0) < 1:
            return False
        old = self.equipped.get(sl)
        if old and old != i and not self.bag_room_after(add=old, remove=i):
            self.equip_msg = "Mochila llena: no hay lugar para guardar %s" % D.item(old)["n"]
            return False
        self.take(i)
        if old:
            self.give(old)
            self.equip_msg = "Guardaste %s en la mochila" % D.item(old)["n"]
            if D.is_rod(i) and not D.is_rod(old):
                self.flags["rod_prev_w"] = old
        self.equipped[sl] = i
        self.recompute()
        return True

    def wear(self, i):
        """Skins de la feria ("k"): Atuendo (s*) cambia la ropa; Brillo (w*) pone un halo al arma. No se gastan:
        se ponen y se sacan (otra vez = quitar)."""
        if self.inv.get(i, 0) < 1 or D.item(i)["t"] != "k":
            return False
        k = "glow" if i.startswith("w") else "outfit"
        self.looks[k] = None if self.looks.get(k) == i else i
        return True

    def unequip(self, sl):
        self.equip_msg = ""
        cur = self.equipped.get(sl)
        if cur and not self.bag_room_after(add=cur):
            self.equip_msg = "Mochila llena: no hay lugar para %s" % D.item(cur)["n"]
            return False
        i = self.equipped.pop(sl, None)
        if i:
            self.give(i)
        self.recompute()
        return True

    def give(self, i, n=1):
        self.inv[i] = self.inv.get(i, 0) + n

    def take(self, i, n=1):
        if self.inv.get(i, 0) < n:
            return False
        self.inv[i] -= n
        if self.inv[i] <= 0:
            del self.inv[i]
        return True

    def count(self, i):
        return self.inv.get(i, 0)

    def has(self, i):
        """Lo tenes (en la mochila o equipado)."""
        return self.inv.get(i, 0) > 0 or i in self.equipped.values()

    def rod(self):
        """La caña EQUIPADA en el hueco de armas ("w"), o None. Para pescar hay que equiparla (inventario [I])."""
        self._drop_tool_slot()
        w = self.equipped.get("w")
        return w if D.is_rod(w) else None

    def has_rod(self):
        """Tenes alguna caña (en la mochila o equipada). Sirve para no regalar duplicados."""
        return any(self.has(k) for k in D.ROD_IDS)

    def equip_rod(self):
        """Equipa la mejor caña de la mochila en el hueco de armas; el arma que tenias vuelve a la mochila y se
        recuerda en flags["rod_prev_w"] (ver rearm). Devuelve el id de la caña o None."""
        if self.rod():
            return self.rod()
        for k in D.ROD_IDS:
            if self.inv.get(k, 0) > 0:
                prev = self.equipped.get("w")
                if self.equip(k):
                    if prev:
                        self.flags["rod_prev_w"] = prev
                    return k
        return None

    def rearm(self):
        """Saca la caña del hueco de armas y vuelve a equipar el arma de antes (si sigue en la mochila).
        Devuelve el id del arma equipada o None."""
        if not self.rod():
            return self.equipped.get("w")
        self.unequip("w")
        prev = self.flags.pop("rod_prev_w", None)
        if prev and self.inv.get(prev, 0) > 0 and self.can_use(prev) and self.equip(prev):
            return prev
        for k in sorted(self.inv, key=lambda i: -D.item(i).get("bn", {}).get("dm", 0)):   # si no, la mejor que tengas
            if D.slot_of(k) == "w" and not D.is_rod(k) and self.can_use(k) and self.equip(k):
                return k
        return None

    def _drop_tool_slot(self):
        """Partidas viejas: la caña que estaba en la ranura Herramienta vuelve a la mochila."""
        t = self.equipped.pop("t", None)
        if t:
            self.give(t)

    def steal_powers(self):
        """El Maldito ABSORBE (reglas exactas):
          - TODAS las mejoras de la tragaperras (todas las claves de D.PERKS, tengas las que tengas) -> 0;
          - TODA la EXP: nivel 0, XP 0 y las elecciones de cartas pendientes;
          - TODO lo subido como estadistica: cartas de nivel (normales y elementales) y atributos viejos -> 0.
        NO toca las habilidades de la clase (Q / X siguen andando) ni el equipo (los perks propios de un arma son del
        arma, no del heroe)."""
        self.stolen = dict(level=self.level, xp=self.xp, st=self.strength, vi=self.vitality, ag=self.agility,
                           fo=self.focus, sp=self.spirit, de=self.defense, up=dict(self.up), perks=dict(self.perks))
        self.level = 0; self.xp = 0; self.points = 0
        self.up = {k: 0 for k in list(D.LEVEL_CARDS) + list(D.EPIC_CARDS)}   # las cartas tambien se las roba
        self.card_queue = []
        self.strength = self.vitality = self.agility = self.focus = self.spirit = self.defense = 0
        self.perks = {k: 0 for k in D.PERKS}            # antes se recorria el dict viejo: una clave suelta sobrevivia

    def stolen_labels(self):
        """Lo que el Maldito se lleva, para los orbes con nombre de la absorcion (NUNCA las habilidades)."""
        out = ["Nivel %d" % self.level, "EXP"]
        for k, (name, _w, _v, fm, _c) in D.LEVEL_CARDS.items():
            if self.up.get(k, 0):
                out.append("%s %s" % (name, fm % self.up[k]))
        for k, (name, _d, _c, _p) in D.EPIC_CARDS.items():
            if self.up.get(k, 0):
                out.append("%s %s" % (name, ("I", "II", "III")[min(2, self.up[k] - 1)]))
        for k, n in self.perks.items():
            if n > 0:
                out.append("%s Nv %d" % (D.PERK_BANNER[k][0].title(), n))
        for v, name in ((self.strength, "Fuerza"), (self.vitality, "Vitalidad"), (self.agility, "Agilidad"),
                        (self.spirit, "Espíritu"), (self.defense, "Defensa")):
            if v:
                out.append(name)
        return out

    # ---------- guardado ----------
    FIELDS = ["cls", "name", "tint", "level", "xp", "points", "up", "card_queue", "strength", "vitality", "agility", "focus", "spirit", "defense", "perks", "equipped", "inv", "chest",
              "gold", "stolen", "pets", "pet_state", "known", "affection", "lucky_growth", "lucky_baby", "flags", "sea", "day",
              "hour", "wave", "zone", "potion_slots", "quests", "fridge_day", "best_wave", "hp", "looks", "inv_order", "chest_order"]

    def path(self):
        return os.path.join(save_dir(), "partida.json")

    def has_save(self):
        return os.path.exists(self.path())

    def save(self):
        # CIERRE DE LA BETA: desde que aparece "Fin de la beta pública" (bandera beta_closed) la partida TERMINO.
        # Nunca se vuelve a escribir: se borra, asi no hay "Continuar" (ni aunque se cierre la ventana en esa pantalla).
        if self.flags.get("beta_closed"):
            self.delete_save()
            return
        try:
            with open(self.path(), "w", encoding="utf-8") as f:
                json.dump({k: getattr(self, k) for k in self.FIELDS}, f, ensure_ascii=False)
        except OSError:
            pass
        web_persist(self.path())                     # solo en la version web (localStorage); en Windows no hace nada

    def load(self):
        try:
            with open(self.path(), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return False
        for k, v in d.items():
            if k in self.FIELDS:
                setattr(self, k, tuple(v) if k == "tint" else v)
        for k, v in (("outfit", None), ("glow", None), ("head", 0), ("suit", 0), ("hair", None), ("hat", None)):
            self.looks.setdefault(k, v)              # partidas viejas: aspecto base de la clase
        for k in list(D.LEVEL_CARDS) + list(D.EPIC_CARDS):   # partidas viejas: sin cartas -> todas en 0
            self.up.setdefault(k, 0)
        old_res = self.up.pop("res", 0)              # carta vieja "Aliento" (maná + recarga juntos) -> las 2 nuevas
        if old_res:
            self.up["mana"] += old_res
            self.up["mregen"] += round(old_res * 0.1, 1)
        if self.points > 0:                          # puntos de atributo sin gastar (sistema viejo) -> elecciones de cartas
            self.card_queue = list(self.card_queue) + [self.level] * int(self.points)
            self.points = 0
        if "permit" not in self.sea:                 # partidas viejas: si ya tenias el barco, conservas el permiso
            self.sea["permit"] = bool(self.sea.get("met") or self.sea.get("boat"))
        # OJO DE REPUESTO: se ELIMINO el cuestionario del Viejo Pescador y su encargo opcional del ojo. Las misiones viejas
        # "pesquero" y "ojo" desaparecen del libro (el permiso de navegacion ya ganado se conserva en sea["permit"]).
        # Si el ojo viejo ya se habia entregado, OJO DE REPUESTO queda cumplida; si lo tenias en la mochila, se
        # puede entregar con la mision nueva.
        for old_q in ("pesquero", "ojo"):
            self.quests.pop(old_q, None)
        if self.sea.get("eye") and self.quests.get("ojo_repuesto") != "hecha":
            self.quests["ojo_repuesto"] = "hecha"
        try:                                         # partidas viejas con la hora pasada de 24 (p. ej. 29:15)
            h = float(self.hour)
            if h >= 24.0 or h < 0:
                self.day += int(h // 24)
                self.hour = h % 24.0
        except (TypeError, ValueError):
            self.hour = 9.0
        if not isinstance(getattr(self, "looks", None), dict):
            self.looks = dict(outfit=None, glow=None)
        self.recompute()
        return True

    def delete_save(self):
        try:
            os.remove(self.path())
        except OSError:
            pass
        web_persist(self.path())                     # web: tambien se borra de localStorage (sin "Continuar")


G = State()
