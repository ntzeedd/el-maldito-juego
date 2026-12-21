"""Datos del juego: clases, objetos (assets/items.json), perks, comidas, pesca y noticias."""
import json, random
from .core import res

CLASSES = {
    "guerrero": dict(n="Guerrero", hp=150, dmg=15, spd=150, cd=0.42, rng=66, arc=2.2, arm=0.72, kind="melee",
                     skill="Escudo", desc="Armadura pesada y derribo.", tint=(255, 255, 255)),
    "mago": dict(n="Mago", hp=88, dmg=10, spd=160, cd=0.60, rng=0, arc=0, arm=1.0, kind="staff",
                 skill="Bola de fuego", desc="Maná y esferas que explotan.", tint=(255, 255, 255)),
    "druida": dict(n="Druida", hp=110, dmg=12, spd=165, cd=0.40, rng=56, arc=1.8, arm=0.9, kind="melee",
                   skill="Rinoceronte", desc="Se regenera, roba vida y se transforma.", tint=(255, 255, 255)),
    "asesino": dict(n="Asesino", hp=85, dmg=7.5, spd=215, cd=0.17, rng=64, arc=2.0, arm=1.0, kind="melee",
                    skill="Invisibilidad", desc="Críticos, esquiva y espalda.", tint=(255, 255, 255)),
    "tirador": dict(n="Tirador", hp=90, dmg=12, spd=165, cd=0.34, rng=0, arc=0, arm=1.0, kind="bow",
                    skill="Lluvia de flechas", desc="Carcaj de flechas. Zeed.", tint=(255, 255, 255)),
}
CLASS_ORDER = ["guerrero", "mago", "druida", "asesino", "tirador"]       # clases JUGABLES

# ---- CLASES BLOQUEADAS ("Próximamente"): definidas y visibles en el menu, pero NO seleccionables ni jugables.
CLASSES["nigromante"] = dict(n="Nigromante", hp=92, dmg=9, spd=158, cd=0.55, rng=0, arc=0, arm=1.0, kind="staff",
                             skill="Alzar no-muertos", desc="Brujo oscuro: invoca muertos y drena almas con maná.",
                             tint=(255, 255, 255), locked=True)
LOCKED_CLASSES = ["nigromante"]
# EQUIPO INICIAL por clase (State.start_kit): arma basica de la clase + ropa con stats base (Tunica de cuero).
# Todo personaje nuevo arranca con las dos cosas YA EQUIPADAS (no en la mochila).
START_KIT = {"guerrero": ("e1", "ar1"), "mago": ("m1", "ar1"), "druida": ("d1", "ar1"), "asesino": ("a1", "ar1"),
             "tirador": ("t1", "ar1"), "nigromante": (None, "ar1")}
BAG_CELLS = 9 * 4                 # casillas de la mochila (ui.InventoryUI: grilla 9x4)
# A PUÑOS: con el hueco de arma VACIO, cualquier clase pega trompadas (ataque fisico cuerpo a cuerpo corto).
# mult = fraccion del daño base de la clase; rng = alcance (px); arc = arco del golpe (rad); cd = segundos por golpe.
FIST = dict(mult=0.6, rng=46, arc=1.5, cd=0.36)
FISTS = "__punos__"                # marca de "sin arma" en la clave del rig (gear.gear_key)

# ---- HABILIDADES por clase: (accion de tecla, nombre, nombre corto para el HUD, coste, descripcion)
# El coste se paga con el recurso PROPIO de cada clase (SKILL_RES): solo el Guerrero usa Furia; el Mago, Mana;
# Druida, Asesino y Tirador, su Aguante. Las leen el menu de seleccion, el HUD y entities.Player.skill_press.
SKILL_RES = {"nigromante": "maná", "guerrero": "furia", "mago": "maná", "druida": "aguante", "asesino": "aguante", "tirador": "aguante"}
RAIN_CD = 15.0          # Lluvia de flechas: recarga estricta (antes se podia spamear)
SHURIKEN_MAX = 5        # Asesino: stock de shurikens (recupera 1 por segundo)
SKILLS = {
    "guerrero": [
        ("skill", "Escudo", "Escudo", 40, "Levantás el escudo 4 s: bloquea el 70% del daño y empuja a los de alrededor. Apretá de nuevo para bajarlo."),
        ("skill2", "Guardia de hierro", "Guardia", 30, "3 s. Sin escudo: resistís el 60% del daño y te curás el 30% de lo absorbido. "
                                                       "Con el escudo arriba: «espejito rebotador», devuelve proyectiles y golpes a quien los lanzó."),
    ],
    "mago": [
        ("skill", "Bola de fuego", "Fuego", 35, "Lanza una bola de fuego hacia el cursor que estalla en área y deja ardiendo a los enemigos."),
        ("skill2", "Pose Buda", "Buda", 0, "Meditás levitando: el maná se regenera x6.5 durante 5 s. Si te pegan, se corta. Recarga 10 s."),
    ],
    "druida": [
        ("skill", "Rinoceronte", "Rino", 30, "Mantené la tecla para cargar y soltá: embestida de 100 a 200 de daño. Los que mueren salen volando."),
        ("skill2", "Anaconda", "Anaconda", 30, "1ª vez: se traga entero a un enemigo del tamaño de un orco o menor. 2ª vez: lo escupe cubierto de moco ácido."),
    ],
    "asesino": [
        ("skill", "Invisibilidad", "Invisible", 35, "Bomba de humo: 3 s invisible y más rápido; el primer golpe es crítico."),
        ("skill2", "Shurikens", "Shuriken", 0, "Lanzás un shuriken hacia el cursor. Tenés 5; recuperás 1 por segundo."),
    ],
    "nigromante": [   # bloqueada: proximamente
        ("skill", "Alzar no-muertos", "No-muertos", 45, "Invocás 2 esqueletos de los cadáveres cercanos que pelean a tu lado durante 12 s."),
        ("skill2", "Drenaje de almas", "Drenaje", 30, "Un rayo oscuro hacia el cursor: daña durante 3 s y te devuelve la mitad como vida."),
    ],
    "tirador": [
        ("skill", "Lluvia de flechas", "Lluvia", 40, "Veinte flechas caen del cielo sobre la zona del cursor. Recarga 15 s."),
    ],
}

# ---- IDENTIDAD DE CLASE: un 4o atributo propio + estadisticas base que cambian como se juega cada una.
# crit = prob. critica base, critx = multiplicador critico, dodge = esquiva, regen = vida/s (solo Druida),
# knock = fuerza de derribo, ls = robo de vida, mana / mregen / aoe (Mago), ammo / reload (Tirador), back = dano por la espalda.
CLASS_STATS = {
    "guerrero": dict(attr="Temple", attr_desc="Armadura pesada (-3% de daño recibido), +8% derribo y +6 de vida por punto.",
                     crit=0.05, critx=1.8, dodge=0.0, regen=0.0, knock=1.6, ls=0.0, mana=70, mregen=14,
                     trait="Armadura pesada y derribo: empuja y aturde a los enemigos más que nadie."),
    "mago": dict(attr="Intelecto", attr_desc="+10 de maná, +1.2 maná/s, +6% daño mágico y +4 de radio de explosión por punto.",
                 crit=0.05, critx=2.0, dodge=0.02, regen=0.0, knock=0.8, ls=0.0, mana=100, mregen=16, mcost=12, aoe=34,
                 trait="Gasta maná por disparo. Sus esferas explotan en área y dañan a los de alrededor."),
    "druida": dict(attr="Naturaleza", attr_desc="+0.35 vida/s de regeneración, +0.6% robo de vida y +4% curación por punto.",
                   crit=0.05, critx=1.8, dodge=0.04, regen=1.2, knock=1.1, ls=0.03, mana=60, mregen=15,
                   trait="Única clase que se regenera sola y roba vida al golpear."),
    "asesino": dict(attr="Precisión", attr_desc="+1.2% crítico, +0.08 daño crítico y +0.8% esquiva por punto.",
                    crit=0.18, critx=2.5, dodge=0.10, regen=0.0, knock=0.7, ls=0.0, back=1.6, mana=80, mregen=20,
                    trait="Críticos altísimos, esquiva golpes y hace +60% de daño por la espalda."),
    "tirador": dict(attr="Puntería", attr_desc="+3 flechas, +5% velocidad y alcance de flecha, -0.05 s de recarga y +1% crítico por punto.",
                    crit=0.08, critx=2.2, dodge=0.05, regen=0.0, knock=0.9, ls=0.0, ammo=25, reload=1.2, mana=70, mregen=16,
                    trait="Carcaj de flechas que se recarga solo. Dispara lejos y rápido."),
    "nigromante": dict(attr="Oscuridad", attr_desc="+8 de maná, +1 no-muerto cada 5 puntos y +5% de drenaje por punto.",
                       crit=0.05, critx=1.8, dodge=0.02, regen=0.0, knock=0.8, ls=0.0, mana=110, mregen=14,
                       trait="Gasta maná para levantar muertos y robar almas. (Próximamente)"),
}
# Colores de ropa (se aplican como RECOLOR por paleta, ver core.recolor: conservan piel, metal, sombras y luces)
TINTS = [("Original", (255, 255, 255)), ("Carmesí", (210, 50, 60)), ("Rosa", (255, 110, 185)), ("Naranja", (235, 125, 40)),
         ("Dorado", (235, 185, 45)), ("Esmeralda", (50, 175, 90)), ("Turquesa", (40, 190, 195)), ("Zafiro", (60, 110, 230)),
         ("Violeta", (160, 70, 210)), ("Ceniza", (150, 150, 165)), ("Noche", (55, 60, 95))]

# ---- PERSONALIZACION DEL HEROE (pantalla de creacion). Se guarda en G.looks; el color del traje sigue en G.tint.
# 3 cabezas por clase: (nombre, tipo). "orig" = el arte original de la clase (su sombrero/casco/capucha).
LOOK_HEADS = {
    "guerrero": [("Yelmo de acero", "orig"), ("Melena", "hair"), ("Casco astado", "horned")],
    "mago": [("Sombrero de mago", "orig"), ("Capucha arcana", "hood"), ("Melena y diadema", "circlet")],
    "druida": [("Capucha del bosque", "orig"), ("Corona de hojas", "leaves"), ("Cornamenta", "antlers")],
    "asesino": [("Capucha de sombra", "orig"), ("Pañuelo", "bandana"), ("Antifaz", "mask")],
    "tirador": [("Sombrero de ala", "orig"), ("Gorra con pluma", "cap"), ("Vincha", "headband")],
}
# 3 trajes por clase: (nombre, patron, color de acento). "plain" = el traje original.
LOOK_SUITS = {
    "guerrero": [("Cota", "plain", None), ("Tabardo", "stripe", (230, 190, 70)), ("Cinto de guerra", "belt", (230, 190, 70))],
    "mago": [("Túnica", "plain", None), ("Túnica estrellada", "dots", (255, 236, 150)), ("Toga ribeteada", "trim", (232, 188, 70))],
    "druida": [("Manto", "plain", None), ("Manto de hojas", "dots", (120, 220, 90)), ("Hábito ceñido", "belt", (196, 160, 100))],
    "asesino": [("Ropaje de sombra", "plain", None), ("Correajes", "straps", (120, 84, 52)), ("Faja carmesí", "sash", (200, 40, 56))],
    "tirador": [("Gabardina", "plain", None), ("Bandolera", "sash", (120, 76, 40)), ("Chaleco", "stripe", (226, 214, 186))],
}
# colores de PELO (incluye rosa)
HAIR_COLS = [("Castaño", (116, 74, 42)), ("Negro", (44, 38, 46)), ("Rubio", (232, 192, 96)), ("Pelirrojo", (204, 84, 42)),
             ("Canoso", (204, 204, 214)), ("Rosa", (255, 120, 190)), ("Azul", (84, 124, 232)), ("Verde", (92, 182, 92))]
# color por defecto del accesorio de cabeza cuando el sombrero queda en "Original"
HEADWEAR_COL = {"horned": (150, 156, 170), "hood": (100, 60, 170), "circlet": (230, 186, 60), "leaves": (80, 170, 70),
                "antlers": (150, 108, 64), "bandana": (190, 44, 52), "mask": (40, 38, 52), "cap": (60, 110, 60),
                "headband": (200, 50, 50)}

CRIT_MULT = 2.0      # (se mantiene por compatibilidad; el real es G.crit_mult() por clase)
SLOT_NAMES = {"w": "Arma", "a": "Armadura", "r": "Anillo"}   # la CAÑA de pescar se equipa en el hueco de Arma
ROD_IDS = ("zr3", "zr2", "zr1")                               # de la mejor a la peor
PERKS = {  # id: (nombre, color, descripcion)
    "fire": ("Fuego", (255, 130, 50), "Quema a los enemigos"),
    "elec": ("Rayo", (150, 230, 255), "Cadena de rayos"),
    "big": ("Grande", (230, 200, 100), "Ataques y proyectiles más grandes"),
    "bounce": ("Rebote", (140, 255, 140), "Los proyectiles rebotan"),
    "multi": ("Multi", (255, 150, 255), "Más proyectiles"),
    "quick": ("Rápido", (255, 255, 130), "Ataque más veloz"),
    "life": ("Vida", (255, 100, 130), "Robo de vida"),
    "area": ("Área", (255, 180, 80), "Explosión en área"),
}
# ---- CARTAS DE NIVEL (reemplazan a los puntos de atributo). id: (nombre, que sube, valor NORMAL, formato, color TEMA).
# El color tema identifica la carta de un vistazo: rojo = vida, naranja/dorado = daño, celeste = velocidad,
# verde = aguante/regeneracion, acero = armadura. Valores pensados para NOTARSE en combate desde la primera carta.
# Cada nivel = 3 cartas normales; cada 5 niveles = 4 cartas: 2 normales + 2 EPICAS (del pool elemental de abajo).
LEVEL_CARDS = {
    "dmg": ("Daño de ataque", "de daño en TODOS tus golpes", 9, "+%g", (255, 150, 40)),
    "phys": ("Daño físico", "de daño físico (armas, flechas, embestidas)", 18, "+%g%%", (214, 96, 52)),
    "mag": ("Daño mágico", "de daño mágico (hechizos, fuego, veneno)", 18, "+%g%%", (178, 104, 255)),
    "crit": ("Precisión", "de probabilidad crítica", 7, "+%g%%", (255, 214, 70)),
    "critx": ("Daño crítico", "de daño en los golpes críticos", 35, "+%g%%", (255, 84, 150)),
    "spd": ("Celeridad", "de velocidad de movimiento", 28, "+%g", (70, 210, 255)),
    "aspd": ("Frenesí", "de velocidad de ataque", 15, "+%g%%", (120, 240, 225)),
    "hp": ("Vida máxima", "de vida máxima", 50, "+%g", (240, 64, 76)),
    "regen": ("Regeneración", "de vida por segundo", 1.5, "+%g/s", (96, 214, 104)),
    "mana": ("Maná máximo", "de maná / aguante máximo", 30, "+%g", (64, 112, 240)),
    "mregen": ("Recarga de maná", "de maná / aguante por segundo", 5, "+%g/s", (120, 186, 255)),
    "arm": ("Coraza", "de armadura (menos daño)", 9, "+%g%%", (176, 190, 214)),
}
# Cartas que solo salen a las clases donde tienen efecto real (el Guerrero no hace daño magico; el Mago no hace fisico)
CARD_CLASSES = {"phys": ("guerrero", "druida", "asesino", "tirador"), "mag": ("mago", "druida", "nigromante")}
MAGIC_CLASSES = ("mago", "nigromante")      # sus ataques basicos son MAGICOS (el resto, fisicos)
CARD_EVERY_EPIC = 5            # cada cuantos niveles aparece el hito con cartas epicas
EPIC_COL = (200, 120, 255)
# ---- CARTAS EPICAS ELEMENTALES (solo en el hito). id: (nombre, que hace, color tema, perk que potencian)
# Cada carta sube un NIVEL del elemento (max EPIC_MAX); cada nivel cuenta como EPIC_PERK niveles del efecto.
EPIC_CARDS = {
    "ignite": ("Ignición", "Tus golpes incendian: el enemigo arde y pierde vida cada segundo", (255, 96, 30), "fire"),
    "frost": ("Escarcha", "Tus golpes congelan: el enemigo queda lento y cubierto de escarcha", (130, 215, 255), None),
    "storm": ("Tormenta", "Tus golpes sueltan rayos que saltan entre enemigos", (190, 150, 255), "elec"),
    "vamp": ("Vampirismo", "Cada golpe te devuelve vida", (220, 40, 70), "life"),
}
EPIC_MAX = 3
EPIC_PERK = 2

# cartel central de la tragaperras: nombre largo y que hace cada mejora, dicho claro
PERK_BANNER = {
    "fire": ("GOLPES DE FUEGO", "Tus golpes queman a los enemigos"),
    "elec": ("GOLPES ELÉCTRICOS", "Tus golpes sueltan una cadena de rayos"),
    "big": ("ATAQUES GIGANTES", "Ataques y proyectiles más grandes"),
    "bounce": ("PROYECTILES REBOTADORES", "Tus proyectiles rebotan entre enemigos"),
    "multi": ("PROYECTILES MÚLTIPLES", "Lanzás más proyectiles por ataque"),
    "quick": ("ATAQUE VELOZ", "Atacás más rápido"),
    "life": ("ROBO DE VIDA", "Cada golpe te devuelve un poco de vida"),
    "area": ("EXPLOSIÓN EN ÁREA", "Tus golpes explotan alrededor del blanco"),
}
RARITY_COL = {"": (230, 230, 230), "raro": (110, 170, 255), "epico": (200, 120, 255), "legendario": (255, 170, 40)}

# alimentos: id de item -> tipo para los gustos de las mascotas
FOOD_KIND = {"ch": "churu", "f1": "pollo", "f2": "carne", "f3": "jamon", "zf1": "pescado", "zf2": "pescado",
             "zf3": "pescado", "zf4": "pescado", "zf5": "pescado", "zf6": "pescado"}
FOOD_IDS = ["ch", "zf1", "f1", "f2", "f3"]
PREF = {  # gustos FIJOS (se descubren probando)
    "paco": {"churu": "love", "pescado": "ok", "pollo": "ok", "carne": "hate", "jamon": "hate"},
    "zeed": {"churu": "love", "pescado": "love", "pollo": "ok", "carne": "ok", "jamon": "hate"},
    "lucky": {"jamon": "love", "pollo": "love", "carne": "ok", "pescado": "ok", "churu": "hate"},
}
FISH = [("zf1", 40), ("zf2", 25), ("zf3", 14), ("zf4", 6), ("zf5", 7), ("zf6", 2)]
TREASURE = [("zt1", 4), ("zt2", 10), ("zt3", 6), ("zt4", 10), ("zt5", 2), ("zt6", 1), ("ch", 6)]

ITEMS = {}


def load_items():
    with open(res("assets/items.json"), encoding="utf-8") as f:
        ITEMS.update(json.load(f))
    import os
    for v in ITEMS.values():                      # si el icono PNG no existe, el objeto se dibuja sin icono
        if v.get("icon") and not os.path.exists(res("assets/sprites/objetos/" + v["icon"])):
            v["icon"] = ""


def item(i):
    return ITEMS.get(i) or dict(n=i, t="x", pr=0, d="", c="", bn={}, up={}, r="", icon="")


def item_name(i):
    return item(i)["n"]


def is_rod(i):
    """True si el objeto es una caña de pescar (zr1 / zr2 / zr3)."""
    return bool(i) and i.split("_")[0] in ROD_IDS


def slot_of(i):
    t = item(i)["t"]
    if is_rod(i):                                           # las CAÑAS van al hueco de ARMAS (cualquier clase)
        return "w"
    return t if t in SLOT_NAMES else ""


def describe(i):
    it = item(i)
    s = it["d"]
    if it.get("c"):
        s += "  [Clase: %s]" % CLASSES[it["c"]]["n"] if it["c"] in CLASSES else ""
    return s


def sell_price(i):
    return max(1, int(item(i).get("pr", 0) * 0.5))


def weighted(table):
    tot = sum(w for _, w in table)
    r = random.uniform(0, tot)
    for k, w in table:
        r -= w
        if r <= 0:
            return k
    return table[0][0]


def plaza_stock(day):
    """Mercader de la plaza: 3 items al azar por dia (comun, raro, epico)."""
    rnd = random.Random(day * 7919 + 13)
    sellable = [k for k, v in ITEMS.items() if v["t"] in "warp" and v["pr"] > 0]
    res_ = []
    for rar in ("", "raro", "epico"):
        pool = [k for k in sellable if ITEMS[k]["r"] == rar]
        if pool:
            res_.append(rnd.choice(pool))
    return res_


def fair_stock():
    return [k for k in ("ch", "f1", "f2", "f3", "p1", "p2", "p3", "p4", "r1", "r2", "r3", "r4", "ar1", "ar2", "e1", "d1", "m1", "t1", "a1", "h1", "h2", "s1", "s2", "s3", "s4", "s5") if k in ITEMS]


NEWS_REAL = ["Se inaugura la nueva feria gnoma: entrada libre.", "El precio del pescado baja un 5 % esta semana.",
             "Récord de ventas de gorros puntiagudos en la plaza.", "El alcalde Bartolo anuncia obras en el muelle."]
NEWS_FAKE = ["ÚLTIMO MOMENTO: 'elgomez' fue visto en el cuartel con una moto.", "Un gato naranja redondo se comió la plaza entera. Hay que esperar.",
             "Felipe y Anna reservan mesa; el pedido de la moto sigue en camino.", "¿Te acordás cuando te la metí? - editorial del Noticiero Gnomo (sin pruebas)."]
