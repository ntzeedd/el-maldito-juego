"""Pruebas HEADLESS de la mision OJO DE REPUESTO (Viejo Pescador + pesca epica + Cíclope + logro OJO AJENO).

Uso (desde la carpeta del juego):
    .play-venv\\Scripts\\python.exe herramientas\\prueba_ojo_de_repuesto.py

No toca tus partidas: APPDATA se redirige a una carpeta temporal ANTES de importar el juego (partida.json,
logros.json y error.log van ahi). Ventana y audio en modo "dummy" (sin pantalla ni sonido).
Sale con codigo 0 si todo pasa; imprime cada chequeo.
"""
import os, sys, json, random, tempfile, shutil

TMP = tempfile.mkdtemp(prefix="maldito_prueba_")
os.environ["APPDATA"] = TMP
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import pygame                                                    # noqa: E402
from maldito.game import Game                                    # noqa: E402
from maldito.state import G                                      # noqa: E402
from maldito import data as D, ui as U, consola as CON, pescador as PZ, ciclope as CY, logros   # noqa: E402
from maldito.story import Script                                 # noqa: E402
from maldito.entities import Boss, BOSS_H, HERO_H                # noqa: E402

OK = []
FAIL = []


def check(name, cond, extra=""):
    (OK if cond else FAIL).append(name)
    print(("  OK   " if cond else "  FAIL ") + name + (("  -> " + str(extra)) if (extra and not cond) else ""))


# ------------------------------------------------------------------ dialogo falso: registra y responde solo
class FakeDlg:
    def __init__(self):
        self.lines, self.answers = [], []
        self.active = False
        self.done, self.result = True, None

    def say(self, who, txt, at=None):
        self.lines.append((who, txt, None))
        self.done, self.result = True, None

    def ask(self, who, txt, opts, at=None):
        self.lines.append((who, txt, list(opts)))
        self.done, self.result = True, (self.answers.pop(0) if self.answers else 0)

    def input(self, who, txt, default="", at=None):
        self.done, self.result = True, default or "Prueba"

    def update_draw(self, *a, **k):
        pass

    def anchor(self, game, who):                                # globo sobre el NPC (entrega 4/5: frase en burbuja)
        return (480, 270)

    def draw_bubble(self, s, anc, txt, kind, layout=None, lab=None, typed=False):
        self.bubbles = getattr(self, "bubbles", [])
        self.bubbles.append((lab, layout))


# ------------------------------------------------------------------ minijuego falso (resultado elegido)
class FakeFishing:
    outcome = dict(bit=True, caught=True)
    log = []

    def __init__(self, rod, epic=False):
        self.rod, self.epic = rod, epic
        self.bit = FakeFishing.outcome["bit"]
        self.caught = FakeFishing.outcome["caught"]
        self.fail_msg = "" if self.caught else "Se soltó (prueba)."
        self.target = None
        FakeFishing.log.append(epic)


def run(g, gen, frames=1500, world=True):
    """Corre un guion paso a paso (y el mundo, si world=True) hasta que termina."""
    sc = Script(gen)
    dt = 1 / 60.0
    for _ in range(frames):
        if isinstance(g.ui, FakeFishing):
            g.ui = None
        sc.step(g, dt)
        if world and g.ui is None:
            g.world.update(dt, g.inp)
            PZ.tick(g, dt)
        if sc.done:
            return True
    return False


def texts(dlg, start=0):
    return [t for _, t, _ in dlg.lines[start:]]


def main():
    random.seed(7)
    g = Game()
    g.new_game("guerrero", (255, 255, 255))
    g.dlg = FakeDlg()
    CON.jump(g, "muelle")                                        # aldea, mision sin empezar, sin permiso
    g.dlg = FakeDlg()
    w = g.world
    G.name = "Rodolfo"
    for k in D.ROD_IDS:                                          # arranca sin cañas
        while G.count(k):
            G.take(k)
    G.equipped.pop("w", None) if D.is_rod(G.equipped.get("w")) else None
    if G.equipped.get("w") != "e1":                              # el guerrero ya arranca con la espada equipada
        G.give("e1")
        G.equip("e1")
    print("\n[1] Diálogo nuevo del Viejo Pescador")
    fi = w.fisher
    check("el pescador usa sprite HUMANO (no gnomo)", fi.sprite == PZ.FISHER_SPRITE)
    check("sprite humano mas alto que un gnomo", PZ.fisher_sprite().get_height() > 23 * 2)
    check("no queda D.QUIZ (cuestionario viejo)", not hasattr(D, "QUIZ"))
    dl = g.dlg
    dl.answers = [0]
    run(g, g.story.fisher_talk(), world=False)
    check("línea 1 exacta con el nombre", dl.lines[0][:2] == ("Viejo Pescador", "Que tal Rodolfo"), dl.lines[:1])
    check("línea 2 exacta + 2 opciones exactas",
          dl.lines[1] == ("Viejo Pescador", "Que quieres de un viejo como yo", ["no, nada", "porque eres el unico humano aqui?"]),
          dl.lines[1:2])
    check("'no, nada' termina sin mas lineas", len(dl.lines) == 2, texts(dl))
    check("'no, nada' NO activa la mision", not PZ.active())
    check("'no, nada' NO regala caña", not G.has_rod())

    print("\n[2] Activación de OJO DE REPUESTO + caña")
    n0 = len(dl.lines)
    dl.answers = [1]
    run(g, g.story.fisher_talk(), world=False)
    tx = texts(dl, n0)
    check("respuesta exacta 1", "nada es gratis en esta vida extranjero" in tx, tx)
    check("respuesta exacta 2", "si quieres una respuesta deberas traerme un ojo de ciclope" in tx, tx)
    check("instruccion de pesca exacta", PZ.HOWTO in tx and PZ.HOWTO ==
          "para pescar debes equiparte la caña (en el hueco de armas y acercarte al agua para lanzar el señuelo)", tx)
    check("mision OJO DE REPUESTO activa", G.quests.get("ojo_repuesto") == "activa")
    check("recibe 1 caña de madera", G.count("zr1") == 1)
    n0 = len(dl.lines)
    run(g, g.story.fisher_talk(), world=False)
    check("volver a hablar: recordatorio corto", len(dl.lines) - n0 in (1, 2), texts(dl, n0))
    check("volver a hablar: sin caña duplicada", G.count("zr1") == 1)

    print("\n[3] Caña en el hueco de armas")
    check("la caña va al slot de Arma", D.slot_of("zr1") == "w")
    n0 = len(dl.lines)
    run(g, g.story.fish(), world=False)
    check("sin equiparla no se pesca (aviso)", "Equipate la caña en el hueco de armas (inventario) para pescar." in texts(dl, n0),
          texts(dl, n0))
    check("equip_rod la pone en 'w'", G.equip_rod() == "zr1" and G.rod() == "zr1" and G.equipped.get("w") == "zr1")
    check("el arma anterior vuelve a la mochila", G.count("e1") == 1)

    print("\n[4] Picadas: 1a y 2a normales, 3a épica -> Cíclope")
    U_real = U.FishingGame
    U.FishingGame = FakeFishing
    try:
        FakeFishing.log[:] = []
        FakeFishing.outcome = dict(bit=True, caught=True)
        run(g, g.story.fish(), world=False)
        run(g, g.story.fish(), world=False)
        check("1a y 2a picada no son épicas", FakeFishing.log == [False, False], FakeFishing.log)
        check("contador de picadas = 2", PZ.picadas() == 2, PZ.picadas())
        check("la proxima es la épica", PZ.epic_next(g))
        FakeFishing.outcome = dict(bit=True, caught=False)
        n0 = len(dl.lines)
        run(g, g.story.fish(), world=False)
        check("3a picada épica perdida: no sale el Cíclope", not PZ.cyclops_alive(w) and FakeFishing.log[-1] is True)
        check("...y la siguiente vuelve a ser la épica", PZ.epic_next(g))
        FakeFishing.outcome = dict(bit=True, caught=True)
        n0 = len(dl.lines)
        ok = run(g, g.story.fish(), frames=2000)
        check("épica ganada: aparece el CÍCLOPE", PZ.cyclops_alive(w) and ok, (PZ.cyclops_alive(w), ok))
    finally:
        U.FishingGame = U_real
    cyc = [e for e in w.enemies if getattr(e, "kind", "") == "ciclope"][0]
    check("entrada dramática terminada (ya no es 'intro')", cyc.state != "intro" and not cyc.immune, cyc.state)
    check("al aparecer guarda la caña y vuelve el arma", G.rod() is None and G.equipped.get("w") == "e1", G.equipped)
    check("aterriza en la orilla (no en el agua)", not w.water_at(cyc.x, cyc.y))

    print("\n[5] Cíclope: tamaño y vida")
    check("vida = la mitad de El Maldito Jefe", cyc.maxhp == Boss.MAX_HP * 0.5, (cyc.maxhp, Boss.MAX_HP))
    old = Boss.MAX_HP
    Boss.MAX_HP = 5000.0
    check("hook: si cambia Boss.MAX_HP, el Cíclope sigue en la mitad", CY.Cyclops.max_hp_value() == 2500.0)
    Boss.MAX_HP = old
    h = CY.cyclops_art("idle").get_height()
    check("más alto que el héroe y menor que el Jefe", HERO_H < h < BOSS_H, (HERO_H, h, BOSS_H))

    print("\n[6] Patrones de ataque (embestida, peces, chorro, grito)")
    p = w.player
    seen = set()
    hurt_by = {}
    G_hp = G.max_hp()
    for kind, d in (("charge", 250), ("throw", 380), ("spit", 200), ("roar", 90), ("slam", 90)):
        p.x, p.y = cyc.x + d, cyc.y
        p.inv = 0
        p.hp = G_hp
        cyc.state, cyc.st = "idle", 0.0
        for _ in range(40):                                      # fuerza el ataque pedido
            cyc.choose(w, p, d, 1.0, 0.0)
            want = {"charge": "wind", "slam": "slam_w"}.get(kind, kind)
            if cyc.state == want:
                break
        seen.add(cyc.state)
        for _ in range(240):
            if kind in ("throw", "spit", "roar"):                # el heroe se queda quieto en la mira
                p.x, p.y = cyc.x + d, cyc.y
            w.update(1 / 60.0, g.inp)
            p.inv = 0
            if not p.alive:
                break
        hurt_by[kind] = G_hp - p.hp
        p.alive, p.hp = True, G_hp
        p.stun_t = p.wet_t = 0
    check("los 5 ataques se pueden elegir (con el golpe al piso)", seen >= {"wind", "throw", "spit", "roar", "slam_w"}, seen)
    check("cada ataque le hace daño al héroe", all(v > 0 for v in hurt_by.values()), hurt_by)
    print("       daño en 4 s por ataque (sin i-frames, guerrero nv 1):", {k: round(v) for k, v in hurt_by.items()})
    for _ in range(4):                                           # proyectiles de los 2 tipos y su dibujo
        w.projs.append(CY.FishShot(cyc.x, cyc.y, 1, 0, 300, 20, 0.9))
        w.projs.append(CY.WaterShot(cyc.x, cyc.y, 1, 0, 300, 9))
    surf = pygame.Surface((960, 576))
    for pr in w.projs:
        pr.draw(surf, *w.cam)
    for st in ("idle", "wind", "spit", "roar", "dazed", "charge"):
        cyc.state, cyc.n_shots = st, 0
        cyc.draw(surf, *w.cam)
    check("dibujo del Cíclope y proyectiles sin errores", True)

    print("\n[7] Muerte, botín sin legendarios y cadáver")
    nd = len(w.drops)
    cyc.immune = False
    cyc.hurt(w, 1e9, False, 1, 0)
    new = w.drops[nd:]
    items = [d.what for d in new if d.what not in ("xp", "gold")]
    xp = sum(d.n for d in new if d.what == "xp")
    check("suelta exactamente 1 equipable", len(items) == 1 and D.slot_of(items[0]) in ("w", "a", "r"), items)
    check("el equipable NO es legendario", items and D.item(items[0])["r"] != "legendario", items)
    check("XP alta (más que cualquier mob común)", xp >= 300, xp)
    corpse = PZ.corpse_in(w)
    check("cadáver interactuable en el mundo", corpse is not None and "Ojo" in corpse.text())
    check("cadáver guardado en flags (persistente)", bool(G.flags.get("ojo_cadaver")))
    bad = 0
    for cls in D.CLASS_ORDER:
        for _ in range(1500):
            k = CY.roll_loot(random, cls)
            if D.item(k)["r"] == "legendario" or D.is_rod(k) or D.slot_of(k) not in ("w", "a", "r"):
                bad += 1
    check("roll_loot x7500: 0 legendarios / 0 cañas", bad == 0, bad)
    check("pool de loot sin legendarios", all(D.ITEMS[k]["r"] != "legendario" for k in CY.loot_pool("mago")))
    corpse.draw(surf, *w.cam)

    print("\n[8] Persistencia del cadáver (cargar partida / volver a la zona)")
    w.objs.remove(corpse)
    PZ.tick(g)
    corpse = PZ.corpse_in(w)
    check("tick vuelve a poner el cadáver", corpse is not None)
    check("sin cadáver pendiente aquí no hay 3a picada nueva", not PZ.epic_next(g))

    print("\n[9] Extracción con E -> Ojo + logro OJO AJENO + flecha")
    g.arrow_to = None
    n0 = len(dl.lines)
    run(g, corpse.interact(g), world=False)
    check("recibe el Ojo de Cíclope", G.count("zey") == 1)
    check("logro OJO AJENO en la partida", "ojo_ajeno" in G.flags.get("logros", []))
    lp = os.path.join(TMP, "ElMalditoJuego", "logros.json")
    check("logro OJO AJENO persistente (logros.json)", os.path.exists(lp) and "ojo_ajeno" in json.load(open(lp, encoding="utf-8"))["unlocked"])
    check("placa de logro en pantalla", bool(getattr(g, "awards", None)) and g.awards[0]["title"] == "OJO AJENO")
    logros.reset_cache()
    check("logro sobrevive a recargar", logros.unlocked("ojo_ajeno"))
    check("el cadáver ya no ofrece E", corpse.fn is None and not corpse.eye)
    check("flag del cadáver limpia", not G.flags.get("ojo_cadaver"))
    PZ.tick(g)
    check("flecha apunta al Viejo Pescador", g.arrow_to == (fi.x, fi.y - 10) and g.arrow_icon == "zey", g.arrow_to)
    check("segundo unlock no repite", logros.unlock(g, "ojo_ajeno") is False)

    print("\n[10] Entrega final")
    n0 = len(dl.lines)
    gold0 = G.gold
    run(g, g.story.fisher_talk(), world=False)
    tx = texts(dl, n0)
    check("respuesta narrativa (único humano)", any("único humano" in t for t in tx), tx)
    check("mision cumplida", G.quests.get("ojo_repuesto") == "hecha")
    check("el ojo se entrega", G.count("zey") == 0)
    check("recompensa: permiso del barco + oro", G.sea.get("permit") and G.gold > gold0)
    PZ.tick(g)
    check("flecha apagada tras la entrega", g.arrow_to is None and not getattr(g, "_ojo_arrow", False))
    n0 = len(dl.lines)
    run(g, g.story.fisher_talk(), world=False)
    check("charla post-mision corta", len(dl.lines) - n0 == 1)

    print("\n[11] Guardado / partidas viejas")
    G.save()
    G.quests = {}
    G.load()
    check("mision guardada como 'hecha'", G.quests.get("ojo_repuesto") == "hecha")
    pth = G.path()
    d = json.load(open(pth, encoding="utf-8"))
    d["quests"] = {"pesquero": "hecha", "ojo": "activa", "barco": "activa"}
    d["sea"] = dict(met=True, permit=True, eye=False, boat=False, mp=False, cont=False)
    json.dump(d, open(pth, "w", encoding="utf-8"))
    G.load()
    check("migración: se borran 'pesquero' y 'ojo' viejos", "pesquero" not in G.quests and "ojo" not in G.quests, G.quests)
    check("migración: conserva el permiso del barco", G.sea.get("permit") is True)

    print("\n[12] Minijuego REAL: normal y épico (bot)")
    real_fish = U.FishingGame
    for epic in (False, True):
        G.give("zr1")
        G.equip_rod()
        fg = real_fish("zr1", epic=epic)
        fg.wait = 0.3
        g.ui = fg
        keys = set(g.inp.binds("interact"))
        phases = []
        res = None
        for i in range(60 * 40):
            g.inp.pressed = set()
            g.inp.down = set()
            if fg.phase == "bite" and fg.t > 0.2:
                g.inp.pressed = set(keys)
            # jugador "humano": suelta cuando faltan ~0.25 s para el tiron avisado, durante el tiron o con mucha tension
            if fg.phase == "fight" and not (0 < fg.tell < 0.25) and fg.surge < 0.6 and fg.tension < 75:
                g.inp.down = set(keys)
            if not phases or phases[-1] != fg.phase:
                phases.append(fg.phase)
            g.dt_real = 1 / 60.0
            res = fg.update_draw(surf, g.inp, g)
            if res == "close":
                break
        lab = "épico" if epic else "normal"
        check("%s: termina y se pesca (bot)" % lab, res == "close" and fg.caught, (phases, fg.fail_msg))
        print("       (%s: %.1f s de partida)" % (lab, i / 60.0))
        check("%s: contó la picada" % lab, fg.bit)
        if epic:
            check("épico: pasa por la frase del viejo", "epic" in phases, phases)
            check("frase exacta", PZ.BIG_LINE == "ese parece ser grande. . . ")
            check("épico: la frase sale en BURBUJA sobre el pescador (no cartel abajo)",
                  (PZ.WHO, PZ.BIG_LINE) in getattr(g.dlg, "bubbles", []))
        G.rearm()
    g.ui = None

    print("\n[13] Dibujo de frames completos (HUD, flecha, Cíclope y cadáver)")
    G.quests["ojo_repuesto"] = "activa"
    G.give("zey")
    w.enemies.append(CY.Cyclops((w.player.x + 60, 1100), (w.player.x + 80, 1000)))
    w.objs.append(CY.Corpse(w.player.x - 60, w.player.y, 1))
    log = os.path.join(TMP, "ElMalditoJuego", "error.log")
    before = os.path.getsize(log) if os.path.exists(log) else 0
    g._run_start()
    for _ in range(90):
        g._tick()
    after = os.path.getsize(log) if os.path.exists(log) else 0
    check("90 frames reales sin errores (error.log vacío)", after == before,
          open(log, encoding="utf-8", errors="replace").read()[-1500:] if after != before else "")
    pygame.quit()


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("\n%d OK, %d FAIL" % (len(OK), len(FAIL)))
    sys.exit(1 if FAIL else 0)
