"""CONSOLA DE PRUEBAS / ADMIN (F1 abre y cierra).

Es un panel MODAL (Game.ui): mientras esta abierta el mundo, el combate, los guiones y TODAS las teclas del juego quedan
congelados, asi que escribir nunca dispara ataques, habilidades ni atajos. Historial de comandos (flechas arriba /
abajo), registro con colores (eco gris, exito verde, error rojo, info dorada) y desplazamiento con RePag / AvPag.

Comandos (ver AYUDA mas abajo):
  /eu zeed aumentame [el|la|los|las|mi|...] <stat> [a] <numero>     fija la estadistica en ese valor EXACTO
  /oleada <n>        /jefe <campo|tentass|gigante>        /ir <tramo>
  /stats   /ayuda   /limpiar   /cerrar
"""
import re
import unicodedata
import pygame
from .core import *
from . import data as D
from .state import G

KEY = pygame.K_F1                                        # tecla dedicada: abre y cierra la consola
OUT = (18, 16, 21)                                       # contorno #121015 (norma visual)
COL = dict(echo=(170, 164, 176), ok=(120, 230, 120), jump=(120, 230, 120), err=(255, 110, 96), info=(255, 214, 120), txt=(232, 228, 214))

_log = []                                                # registro (texto, tipo): sobrevive entre aperturas
_hist = []                                               # comandos escritos (flechas arriba / abajo)


def norm_txt(s):
    """minusculas, sin tildes (daño -> dano, mágico -> magico) y con un solo espacio entre palabras."""
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return " ".join(s.replace(",", ".").split())


# ===================================================================== ESTADISTICAS (/eu zeed aumentame ...)
def _solve(k, fn, target):
    """Fija la carta de nivel G.up[k] para que fn() (la estadistica DERIVADA real del juego) quede en target.
    Todas las estadisticas crecen con su carta, asi que alcanza con biseccion; si hay un tope del juego (critico 75 %,
    armadura 70 % por cartas) se queda en el tope y se avisa."""
    def f(u):
        G.up[k] = u
        return fn()
    lo, hi = -100000.0, 100000.0
    while f(hi) < target and hi < 1e9:
        hi *= 10
    for _ in range(90):
        mid = (lo + hi) / 2.0
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    G.up[k] = round(hi, 4)
    return fn()


def _player(game):
    w = getattr(game, "world", None)
    return w.player if w is not None else None


def _refill(game, hp=False, mana=False):
    p = _player(game)
    if p is None:
        return
    if hp:
        p.hp = G.max_hp()
    if mana and hasattr(p, "mana"):
        p.mana = float(G.mana_max())


def _card(k, fn, label, fmt, after=None):
    def apply(game, v):
        got = _solve(k, fn, v)
        if after:
            after(game)
        tope = abs(got - v) > max(0.5, abs(v) * 0.005)
        return "%s = %s%s" % (label, fmt % got, "  (tope del juego)" if tope else ""), "ok"
    return apply


def _set_strength(game, v):
    G.strength = int(round(v))
    return "Fuerza = %d  (daño de ataque ahora: %.1f)" % (G.strength, G.damage()), "ok"


def _set_gold(game, v):
    G.gold = max(0, int(round(v)))
    return "Oro = %d" % G.gold, "ok"


def _set_level(game, v):
    G.level = max(1, int(round(v)))
    G.xp = 0
    _refill(game, hp=True, mana=True)
    return "Nivel = %d  (vida máxima %d, daño %.1f)" % (G.level, G.max_hp(), G.damage()), "ok"


# (alias normalizados, funcion). Los alias se comparan con la frase de la stat SIN articulos y sin tildes.
STATS = [
    (("dano", "dano de ataque", "ataque", "danio", "poder"),
     _card("dmg", lambda: G.damage(), "Daño de ataque", "%.1f")),
    (("dano fisico", "fisico", "danio fisico"),
     _card("phys", lambda: G.damage(False), "Daño físico (por golpe)", "%.1f")),
    (("dano magico", "magico", "danio magico", "magia"),
     _card("mag", lambda: G.damage(True), "Daño mágico (por golpe)", "%.1f")),
    (("fuerza",), _set_strength),
    (("vida", "vida maxima", "hp", "salud"),
     _card("hp", lambda: G.max_hp(), "Vida máxima", "%.0f", lambda g: _refill(g, hp=True))),
    (("regeneracion", "regeneracion de vida", "regen", "regeneracion vida"),
     _card("regen", lambda: G.hp_regen(), "Regeneración de vida", "%.2f/s")),
    (("mana", "mana maximo", "aguante", "aguante maximo"),
     _card("mana", lambda: G.mana_max(), "Maná / aguante máximo", "%.0f", lambda g: _refill(g, mana=True))),
    (("recarga de mana", "regeneracion de mana", "recarga mana", "mregen", "recarga de aguante"),
     _card("mregen", lambda: G.mana_regen(), "Recarga de maná", "%.1f/s")),
    (("critico", "probabilidad critica", "prob critica", "precision", "crit"),
     _card("crit", lambda: G.crit_chance() * 100, "Probabilidad crítica", "%.1f%%")),
    (("dano critico", "danio critico", "multiplicador critico"),
     _card("critx", lambda: G.crit_mult() * 100, "Daño crítico", "%.0f%%")),
    (("velocidad", "celeridad", "velocidad de movimiento", "movimiento"),
     _card("spd", lambda: G.speed(), "Velocidad de movimiento", "%.0f")),
    (("velocidad de ataque", "frenesi", "ataques por segundo"),
     _card("aspd", lambda: 1.0 / max(0.05, G.cooldown()), "Ataques por segundo", "%.2f")),
    (("armadura", "coraza", "defensa", "resistencia"),
     _card("arm", lambda: (1 - G.armor_mult()) * 100, "Resistencia (armadura)", "%.0f%%")),
    (("oro", "dinero", "monedas", "plata"), _set_gold),
    (("nivel", "lvl", "level"), _set_level),
]
_ALIAS = {a: fn for aliases, fn in STATS for a in aliases}
ARTICLES = ("el", "la", "los", "las", "lo", "mi", "mis", "tu", "tus", "un", "una", "al", "del", "de")
RE_EU = re.compile(r"^/?eu\s+zeed\s+aumenta(?:me|r|lo)?\b\s*(.*)$")
RE_VAL = re.compile(r"^(.*?)\s*(?:\b(?:a|en|hasta|=)\s*)?(-?\d+(?:\.\d+)?)$")


def cmd_eu(game, rest):
    rest = rest.strip()
    if not rest:
        return [("Falta la stat: /eu zeed aumentame el daño a 1000", "err")]
    m = RE_VAL.match(rest)
    if not m:
        return [("Falta el valor numérico: /eu zeed aumentame %s a 1000" % rest, "err")]
    words, val = m.group(1).split(), float(m.group(2))
    while words and words[0] in ARTICLES:                       # el / la / los / las / mi ...
        words = words[1:]
    while words and words[-1] in ("a", "en", "hasta"):
        words = words[:-1]
    stat = " ".join(words)
    fn = _ALIAS.get(stat)
    if fn is None:
        return [("Stat desconocida: \"%s\". Probá: daño, daño físico, daño mágico, fuerza, vida, regeneración, maná, "
                 "recarga de maná, crítico, daño crítico, velocidad, velocidad de ataque, armadura, oro, nivel." % stat, "err")]
    msg, kind = fn(game, val)
    return [("Zeed: ¡listo, jefe! " + msg, kind)]


# ===================================================================== SALTOS (bosses, oleadas, tramos de historia)
# Orden REAL de la historia. Saltar a un tramo deja TODO lo anterior como hecho y TODO desde ese tramo como sin hacer
# (banderas, misiones, permiso del barco, estado de la fortaleza): el disparador original vuelve a correr y nada queda
# a medias. Despues se arma la escena con las MISMAS funciones de la historia (story.*), no con atajos.
ORDER = ("campo", "portal", "aldea", "feria", "muelle", "tentass", "final", "isla", "fortaleza", "campamento",
         "dentro", "gigante")
STAGE_ALIASES = {
    "campo": ("campo", "inicio", "oleadas", "comienzo"),
    "portal": ("portal",),
    "aldea": ("aldea", "llegada", "pueblo"),
    "feria": ("feria", "cabana", "zeed", "manana"),
    "muelle": ("muelle", "barco", "pesquero", "pescador", "puerto"),
    "lucky": ("lucky", "escena lucky", "gnomo del muelle", "bola"),
    "ciclope": ("ciclope", "cíclope", "ojo", "ojo de repuesto", "pesca epica"),
    "tentass": ("tentass", "mar", "kraken", "zarpar", "tormenta"),
    "final": ("final", "beta", "fin", "fin de la beta", "cierre", "cierre de beta", "deriva"),
    "isla": ("isla", "nueva isla", "san diego", "desembarco", "playa", "elgomez"),
    "fortaleza": ("fortaleza", "fortaleza exterior", "porton", "guardias"),
    "campamento": ("campamento", "campamento gnomo", "gnomos"),
    "dentro": ("dentro", "interior", "fortaleza interior", "dungeon", "mazmorra"),
    "gigante": ("gigante", "gigante gnomo", "arena"),
    # CUEVA DEL BOSQUE (primera mazmorra, cueva.py): tramos SOLO de prueba, fuera de ORDER (no cambian el resto)
    "cueva": ("cueva", "cueva del bosque", "primera mazmorra"),
    "babouss": ("babouss", "babosa", "jefe de la cueva", "arena de babouss"),
}
CAVE_STAGES = ("cueva", "babouss")
_STAGE = {a: k for k, al in STAGE_ALIASES.items() for a in al}
BOSS_ALIASES = {"campo": ("campo", "maldito", "el maldito", "jefe del campo", "jefe"),
                "tentass": ("tentass", "kraken", "leviatan", "pulpo"),
                "gigante": ("gigante", "gigante gnomo", "gnomo gigante")}
_BOSS = {a: k for k, al in BOSS_ALIASES.items() for a in al}


def _q(qid, st=None):
    if st is None:
        G.quests.pop(qid, None)
    else:
        G.quests[qid] = st


def _done(stage):
    f = G.flags
    if stage == "campo":
        f["boss_dead"] = True
        G.pets["paco"] = True
        _q("llave", "hecha")
        G.wave = max(G.wave, 5)
    elif stage == "portal":
        f["portal"] = f["portal_closed"] = True
    elif stage == "aldea":
        f["arrived"] = True
        G.name = G.name or "Aventurero"
        _q("aldea", "activa")
    elif stage == "feria":
        f["feria"] = True
        G.pets["zeed"] = G.pets["paco"] = True
        _q("aldea", "hecha")
        G.day = max(G.day, 2)
    elif stage == "muelle":
        G.sea["met"] = G.sea["permit"] = G.sea["eye"] = True
        _q("ojo_repuesto", "hecha"); _q("barco", "activa")
        for k_ in ("ojo_picadas", "ojo_cadaver"):
            f.pop(k_, None)
        if not G.has_rod():
            G.give("zr1")
    elif stage == "tentass":
        _q("kraken", "hecha"); _q("barco", "hecha")
        f["boat_pets"] = [k for k in ("zeed", "lucky") if G.pets.get(k) and (G.pet_state.get(k) == "follow" or
                                                                              (k == "zeed" and G.cls == "tirador"))]
        if "lucky" in f["boat_pets"]:
            f["lucky_boat"] = True
    elif stage == "final":
        f["beta_end"] = True
        G.sea["cont"] = True
    elif stage == "isla":
        f["san_diego"] = f["elgomez"] = True
        _q("princesa", "activa")
    elif stage == "fortaleza":
        _q("explorar", "hecha")
    elif stage == "campamento":
        _q("campamento", "hecha"); _q("disfraz", "hecha")
    elif stage == "dentro":
        f["fort_general"] = True
    elif stage == "gigante":
        f["giant_dead"] = True
        _q("gigante", "hecha")


def _undo(stage):
    f = G.flags
    if stage == "campo":
        f.pop("boss_dead", None); _q("llave")
    elif stage == "portal":
        f.pop("portal", None); f.pop("portal_closed", None)
    elif stage == "aldea":
        f.pop("arrived", None); _q("aldea")
    elif stage == "feria":
        f.pop("feria", None)
    elif stage == "muelle":
        G.sea["met"] = G.sea["permit"] = G.sea["eye"] = False
        _q("ojo_repuesto"); _q("barco")
        for k_ in ("ojo_picadas", "ojo_cadaver"):
            f.pop(k_, None)
    elif stage == "tentass":
        _q("kraken"); f.pop("boat_pets", None); f.pop("lucky_boat", None)
    elif stage == "final":
        f.pop("beta_end", None)
        G.sea["cont"] = False
    elif stage == "isla":
        f.pop("san_diego", None); f.pop("elgomez", None); _q("princesa")
    elif stage == "fortaleza":
        f.pop("fort_seen", None); _q("explorar")
    elif stage == "campamento":
        f.pop("camp_bodies", None); _q("campamento"); _q("disfraz")
    elif stage == "dentro":
        f.pop("fort_general", None)
    elif stage == "gigante":
        f.pop("giant_dead", None); _q("gigante")


def prepare(stage):
    """Deja la partida EXACTAMENTE al comienzo de `stage` (ver ORDER)."""
    i = ORDER.index(stage)
    for j, st in enumerate(ORDER):
        (_done if j < i else _undo)(st)
    # la fortaleza usa UNA sola bandera de etapa
    G.flags["fort"] = {"campamento": "campamento", "dentro": "dentro", "gigante": "dentro"}.get(stage)
    if G.flags["fort"] is None:
        G.flags.pop("fort", None)


def _reset_scene(game):
    """Corta lo que estuviera corriendo (guiones, dialogo, cinematica, camara) antes de armar la escena nueva."""
    game.scripts = []
    game.dlg.active = False
    game.cinematic = False
    game.cam_focus = None
    game.arrow_to = None
    p = _player(game)
    if p is not None:
        p.locked = False
        p.alpha_hide = False
        p.auto_to = None


def _heal(game):
    _refill(game, hp=True, mana=True)


def jump(game, stage, wave=None):
    """Arma la escena del tramo. Devuelve el texto de confirmacion."""
    from . import world as WM
    from . import fortaleza as FZ
    story = game.story
    _reset_scene(game)
    base = "lucky" if stage == "lucky" else stage
    prepare("muelle" if base in ("lucky", "ciclope") or base in CAVE_STAGES else base)
    if stage in CAVE_STAGES:                                     # la cueva se habilita despues del muelle
        from . import cueva as CV
        G.quests["cueva"] = "activa"
        G.quests.pop("baba", None)
        G.flags.pop("babouss_dead", None)
        G.flags.pop("cave_chests", None)
        while G.count("zbb") > 0:
            G.take("zbb")
        G.hour = 12.0
        if stage == "cueva":
            game.set_zone("cueva", spawn=CV.ENTRY)
            _heal(game)
            return "Cueva del bosque: entrada (arañas, murciélagos, serpientes, esqueletos y 6 cofres)."
        game.set_zone("cueva", spawn=CV.BOSS_TEST)
        _heal(game)
        return "Pasillo de la arena de BaBouss: caminá hacia arriba y empieza la pelea."
    if stage == "lucky":                                         # #8: con el permiso y Lucky siguiendote
        _done("muelle")
        G.pets["lucky"] = True
        G.pet_state["lucky"] = "follow"
        G.flags.pop("dock_gnome_wet", None)
    if stage == "campo":
        G.wave = max(1, int(wave or 1))
        game.set_zone("campo")
        game.world.wave_t = 1.5
        _heal(game)
        if G.wave % 5 == 0:
            return "Campo: el JEFE DEL CAMPO cae en 1.5 s (oleada %d)." % G.wave
        return "Campo: la oleada %d empieza en 1.5 s." % G.wave
    if stage == "portal":
        game.set_zone("campo")
        w = game.world
        p = w.player
        p.x, p.y = w.free_spot(w.W / 2, w.H / 2 + 110, 10)
        _heal(game)
        return "Campo vencido: el portal a la aldea está frente a vos (E para cruzar)."
    if stage == "aldea":
        game.set_zone("campo")
        game.start_script(story.cross_portal())
        return "Cruzando el portal: llegada a la aldea (te van a pedir el nombre)."
    if stage == "feria":
        G.hour = 22.5
        from .world import Cabin
        game.set_zone("cabana", spawn=Cabin.SPAWN)
        game.start_script(story.sleep())
        return "Cabaña de noche: dormís y amanece el día de la feria (Zeed llora en la puerta)."
    if stage in ("muelle", "lucky"):
        G.hour = 10.0
        game.set_zone("aldea", spawn=(1000, 1050) if stage == "lucky" else None)
        w = game.world
        fi = getattr(w, "fisher", None)
        if stage == "muelle" and fi is not None:
            p = w.player
            p.x, p.y = w.free_spot(fi.x, fi.y + 60, 10)
        _heal(game)
        if stage == "lucky":
            game.start_script(story.boat_use())
            return "Muelle con Lucky: arranca la escena de la bola de pelos."
        return "Muelle: hablá con el Viejo Pescador (E) para la misión OJO DE REPUESTO (y el permiso del barco)."
    if stage == "ciclope":                                       # OJO DE REPUESTO lista para la 3a picada
        G.hour = 10.0
        G.quests["ojo_repuesto"] = "activa"
        G.flags["ojo_picadas"] = 2
        G.flags.pop("ojo_cadaver", None)
        if not G.has_rod():
            G.give("zr1")
        G.equip_rod()
        game.set_zone("aldea", spawn=(1000, 1222))
        _heal(game)
        return "Punta del muelle con la caña equipada y 2 picadas: la próxima (E: Pescar) es la del CÍCLOPE."
    if stage == "tentass":
        _heal(game)
        game.start_script(story.set_sail())
        return "Zarpando: tormenta y TENTASS en unos segundos."
    if stage == "final":
        from .leviatan import SeaMonster
        from .pets import Lucky
        from .story import DECK_LUCKY
        game.set_zone("mar", keep_pets=False)
        w = game.world
        w.pets = []
        if G.flags.get("lucky_boat"):
            lk = Lucky(*DECK_LUCKY)
            lk.mode, lk.c = "sleep", "sleep"
            w.pets.append(lk)
        m = SeaMonster()
        m.dying, m.alive, m.sink, m.die_t = True, False, 1.0, 99.0
        _heal(game)
        game.start_script(story.sea_victory(m))
        return "Tentass vencido: deriva, la nueva isla y el FIN DE LA BETA."
    if stage == "isla":
        _heal(game)
        game.start_script(story.beach_landing())
        return "Desembarco en San Diego: el barco encalla y aparece Elgomez."
    if stage == "fortaleza":
        game.set_zone("continente", spawn=(FZ.GATE[0], FZ.GATE[1] + 640))
        _heal(game)
        return "Continente, al sur de la fortaleza: caminá hacia el portón con Elgomez."
    if stage == "campamento":
        cx, cy = FZ.CAMP
        game.set_zone("continente", spawn=(cx, cy + 520))
        _heal(game)
        return "Frente al campamento gnomo: acercate y empieza la emboscada."
    if stage == "dentro":
        game.set_zone("continente", spawn=(FZ.GATE[0], FZ.GATE[1] + 110))
        _heal(game)
        game.start_script(story.enter_fortress())
        return "Dentro de la fortaleza gnoma (el General te espera a mitad de camino)."
    if stage == "gigante":
        game.set_zone("continente", spawn=(FZ.GATE[0], FZ.GATE[1] + 110))
        _heal(game)
        game.start_script(story.enter_fortress())
        return "Arena de la fortaleza: ¡GIGANTE GNOMO!"
    return "?"


def cmd_ir(game, arg):
    st = _STAGE.get(arg)
    if st is None:
        return [("Tramo desconocido: \"%s\". Tramos: %s." % (arg, ", ".join(k for k in STAGE_ALIASES)), "err")]
    return [(jump(game, st), "jump")]


def cmd_jefe(game, arg):
    b = _BOSS.get(arg)
    if b is None:
        return [("Jefe desconocido: \"%s\". Jefes: campo (El Maldito), tentass, gigante." % arg, "err")]
    if b == "campo":
        return [(jump(game, "campo", wave=5), "jump")]
    return [(jump(game, b), "jump")]


def cmd_oleada(game, arg):
    if not re.fullmatch(r"\d+", arg or "") or int(arg) < 1:
        return [("Uso: /oleada <número>  (por ejemplo /oleada 4; la 5, 10, 15... traen al jefe del campo)", "err")]
    return [(jump(game, "campo", wave=int(arg)), "jump")]


def cmd_stats(game, arg):
    v = G.snapshot()
    p = _player(game)
    return [("Nivel %d · Vida %d/%d · Regen %.2f/s · Maná %d (+%.1f/s)" % (G.level, p.hp if p else 0, v["hp"], v["regen"],
                                                                         v["mana"], v["mregen"]), "info"),
            ("Daño %.1f (físico %.1f · mágico %.1f) · Crítico %.1f%% x%.2f" % (v["dmg"], G.damage(False), G.damage(True),
                                                                              v["crit"], v["critx"]), "info"),
            ("Velocidad %d · Ataques/s %.2f · Armadura %.0f%% · Oro %d · Oleada %d" % (v["spd"], v["aspd"], v["armor"],
                                                                                      G.gold, G.wave), "info")]


AYUDA = (
    ("F1 abre/cierra · Enter ejecuta · Flechas arriba/abajo: historial · RePag/AvPag: desplazar · Esc: cerrar", "info"),
    ("/eu zeed aumentame [el/la/mi...] <stat> [a] <número>   ej: /eu zeed aumentame el daño a 1000", "txt"),
    ("   stats: daño, daño físico, daño mágico, fuerza, vida, regeneración, maná, recarga de maná,", "txt"),
    ("   crítico, daño crítico, velocidad (celeridad), velocidad de ataque, armadura, oro, nivel", "txt"),
    ("/oleada <n>   ·   /jefe campo | tentass | gigante", "txt"),
    ("/ir campo | portal | aldea | feria | muelle | lucky | tentass | final | isla | fortaleza |", "txt"),
    ("    campamento | dentro | gigante | cueva | babouss", "txt"),
    ("/stats · /ayuda · /limpiar · /cerrar", "txt"),
)


def run(game, line):
    """Ejecuta una linea. Devuelve [(texto, tipo)] o "close"."""
    raw = line.strip()
    if not raw:
        return []
    n = norm_txt(raw)
    if not n.startswith("/"):
        n = "/" + n
    m = RE_EU.match(n)
    if m:
        return cmd_eu(game, m.group(1))
    head, _, arg = n[1:].partition(" ")
    arg = arg.strip()
    if head in ("ayuda", "help", "?", "comandos"):
        return list(AYUDA)
    if head in ("limpiar", "cls", "clear"):
        del _log[:]
        return []
    if head in ("cerrar", "salir", "exit"):
        return "close"
    if head in ("stats", "estadisticas"):
        return cmd_stats(game, arg)
    if head in ("oleada", "ola", "wave"):
        return cmd_oleada(game, arg)
    if head in ("jefe", "boss"):
        return cmd_jefe(game, arg)
    if head in ("ir", "tp", "saltar", "tramo"):
        return cmd_ir(game, arg)
    if head == "eu":
        return [("Formato: /eu zeed aumentame <stat> a <número>   (ej: /eu zeed aumentame la vida a 1000)", "err")]
    return [("Comando desconocido: \"%s\". Escribí /ayuda." % raw, "err")]


# ===================================================================== PANEL
class DevConsole:
    X, Y, WD, HT = 40, 34, 880, 336
    STEP = 24                                             # renglon de la letra de pixel x2

    def __init__(self, game=None):
        self.buf = ""
        self.t = 0.0
        self.hi = len(_hist)                              # posicion en el historial
        self.scroll = 0
        self.bs_t = 0.0
        self._rep = pygame.key.get_repeat()
        pygame.key.set_repeat(360, 40)                    # mantener Borrar / flechas repite
        if not _log:
            _log.append(("Consola de pruebas. Escribí /ayuda para ver los comandos.", "info"))

    def _close(self):
        pygame.key.set_repeat(*self._rep)
        return "close"

    def _lines(self):
        out = []
        for txt, kind in _log:
            for ln in pwrap(txt, self.WD - 48):
                out.append((ln, kind))
        return out

    def update_draw(self, s, inp, game):
        self.t += game.dt_real
        # ---- entrada (todo lo de la consola; el juego no recibe nada: es modal)
        if inp.hit(KEY, pygame.K_ESCAPE):
            return self._close()
        typed = getattr(inp, "text", "")
        if typed:
            self.buf = (self.buf + "".join(c for c in typed if c.isprintable()))[:120]
        if inp.hit(pygame.K_BACKSPACE):
            self.buf = self.buf[:-1]
        if inp.hit(pygame.K_UP) and _hist:
            self.hi = max(0, self.hi - 1)
            self.buf = _hist[self.hi]
        if inp.hit(pygame.K_DOWN) and _hist:
            self.hi = min(len(_hist), self.hi + 1)
            self.buf = _hist[self.hi] if self.hi < len(_hist) else ""
        if inp.hit(pygame.K_PAGEUP):
            self.scroll += 3
        if inp.hit(pygame.K_PAGEDOWN):
            self.scroll = max(0, self.scroll - 3)
        if inp.hit(pygame.K_RETURN, pygame.K_KP_ENTER) and self.buf.strip():
            line = self.buf.strip()
            _hist.append(line)
            del _hist[:-40]
            self.hi = len(_hist)
            self.buf = ""
            self.scroll = 0
            _log.append(("> " + line, "echo"))
            try:
                res = run(game, line)
            except Exception as ex:                       # un comando roto nunca tira el juego
                res = [("Error al ejecutar: %s" % ex, "err")]
            if res == "close":
                return self._close()
            _log.extend(res)
            del _log[:-200]
            if any(k == "jump" for _, k in res):           # un salto armo una escena: se cierra para verla
                game.notify(res[-1][0][:60])
                return self._close()
        inp.clicks.clear()
        # ---- dibujo (pixel art: marco gotico del juego, contorno #121015, letra de pixel en escala entera)
        x, y, w, h = self.X, self.Y, self.WD, self.HT
        s.blit(_frame(w, h), (x, y))
        ptext(s, "CONSOLA DE PRUEBAS", x + 22, y + 14, (255, 214, 120), outline=OUT)
        ptext(s, "F1 / Esc: cerrar  ·  /ayuda", x + w - 22, y + 14, (170, 164, 176), right=True, mixed=True, outline=OUT)
        s.fill(OUT, (x + 16, y + 38, w - 32, PX))
        lines = self._lines()
        rows = (h - 38 - 64) // self.STEP
        self.scroll = min(self.scroll, max(0, len(lines) - rows))
        view = lines[max(0, len(lines) - rows - self.scroll): len(lines) - self.scroll]
        for i, (ln, kind) in enumerate(view):
            ptext(s, ln, x + 24, y + 48 + i * self.STEP, COL[kind], mixed=True, outline=OUT)
        if self.scroll:
            ptext(s, "(+%d)" % self.scroll, x + w - 24, y + 48, (170, 164, 176), right=True, mixed=True, outline=OUT)
        iy = y + h - 50                                   # caja de entrada hundida (sombra arriba-izq., luz abajo-der.)
        s.fill(OUT, (x + 14, iy - PX, w - 28, 36 + 2 * PX))
        s.fill((10, 9, 14), (x + 14 + PX, iy, w - 28 - 2 * PX, 36))
        s.fill((4, 4, 6), (x + 14 + PX, iy, w - 28 - 2 * PX, PX))
        s.fill((48, 44, 58), (x + 14 + PX, iy + 36 - PX, w - 28 - 2 * PX, PX))
        shown = "> " + self.buf
        while ptext_w(shown) > w - 70 and len(shown) > 3:
            shown = "> …" + shown[4:]
        cw = ptext(s, shown, x + 26, iy + 8, (255, 240, 200), mixed=True, outline=OUT)
        if int(self.t * 2.4) % 2 == 0:                    # cursor de bloque que parpadea
            s.fill((255, 240, 200), (x + 26 + cw, iy + 8, 4 * PX, 10 * PX))
        return None


_fr = {}


def _frame(w, h):
    """Marco de la consola (cacheado): fondo casi negro opaco, borde exterior #121015, bisel de 1 pixel de arte
    (claro arriba-izquierda, oscuro abajo-derecha) y esquinas en escuadra dorada. Solo rectangulos en la grilla PX."""
    k = (w, h)
    if k not in _fr:
        f = pygame.Surface((w, h), pygame.SRCALPHA)
        f.fill((*OUT, 255))
        f.fill((24, 22, 32, 238), (PX * 2, PX * 2, w - PX * 4, h - PX * 4))
        f.fill((92, 86, 98), (PX, PX, w - PX * 2, PX))                     # luz arriba
        f.fill((92, 86, 98), (PX, PX, PX, h - PX * 2))                     # luz izquierda
        f.fill((40, 36, 48), (PX, h - PX * 2, w - PX * 2, PX))             # sombra abajo
        f.fill((40, 36, 48), (w - PX * 2, PX, PX, h - PX * 2))             # sombra derecha
        for cx, cy, sx, sy in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
            for i in range(5):                                             # escuadras doradas en las esquinas
                f.fill((224, 166, 38), (cx + sx * (PX * 2 + i * PX) - (PX if sx < 0 else 0), cy + sy * PX * 2 - (PX if sy < 0 else 0), PX, PX))
                f.fill((224, 166, 38), (cx + sx * PX * 2 - (PX if sx < 0 else 0), cy + sy * (PX * 2 + i * PX) - (PX if sy < 0 else 0), PX, PX))
        _fr[k] = f
    return _fr[k]
