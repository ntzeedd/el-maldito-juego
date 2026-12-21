"""Pruebas HEADLESS de la entrega "HUD de mejoras, mira, sueño, pescador, CUEVA DEL BOSQUE y BaBOUSS".

Uso (desde la carpeta del juego):
    .play-venv\\Scripts\\python.exe herramientas\\prueba_cueva_y_babouss.py

No toca tus partidas: APPDATA se redirige a una carpeta temporal ANTES de importar el juego. Ventana y audio en
modo "dummy". Sale con codigo 0 si todo pasa; imprime cada chequeo.
"""
import os, sys, tempfile
from collections import deque

TMP = tempfile.mkdtemp(prefix="maldito_prueba3_")
os.environ["APPDATA"] = TMP
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import pygame                                                    # noqa: E402
from maldito.game import Game                                    # noqa: E402
from maldito.state import G                                      # noqa: E402
from maldito import data as D, ui as U, world as WD, pescador as PZ, cueva as CV, core, consola as CON   # noqa: E402
from maldito.settings import S, Settings                         # noqa: E402

OK, FAIL = [], []


def check(name, cond, extra=""):
    (OK if cond else FAIL).append(name)
    print(("  OK   " if cond else "  FAIL ") + name + (("  -> " + str(extra)) if (extra and not cond) else ""))


def ticks(g, n):
    for _ in range(n):
        g._tick()


SAID = []


def run_script(g, gen, frames=2400, answers=()):
    """Corre un guion con el mundo andando; los dialogos se pasan solos (y se anotan). answers: respuestas a los Ask."""
    ans = list(answers)
    g.start_script(gen)
    t = 0
    while g.scripts and t < frames:
        if g.dlg.active:
            SAID.append((g.dlg.who, "".join(g.dlg.pages), getattr(g.dlg, "opts", None) if g.dlg.kind == "ask" else None))
            if g.dlg.kind == "ask":
                g.dlg.result = ans.pop(0) if ans else 0
            g.dlg.active, g.dlg.done = False, True
        g._tick()
        t += 1
    return t


def new(cls="guerrero"):
    g = Game()
    g.new_game(cls, (255, 255, 255))
    g._run_start()
    G.flags.update(arrived=True, feria=True)
    G.hour = 12
    return g


def main():
    print("\n[1] HUD de mejoras de la tragaperras: abajo a la derecha, filas de 5 que crecen hacia ARRIBA")
    g = new()
    surf = pygame.Surface((core.W, core.H))
    for i, k in enumerate(D.PERKS):
        G.perks[k] = 1 if i < 8 else 0
    g.hud.perk_row(surf, g)
    top8 = g.hud.perk_top
    for k in D.PERKS:
        G.perks[k] = 0
    for k in list(D.PERKS)[:5]:
        G.perks[k] = 1
    g.hud.perk_row(surf, g)
    top5 = g.hud.perk_top
    check("5 mejoras = 1 fila; 8 mejoras = 2 filas (la 2da arriba)", top8 < top5, (top5, top8))
    check("anclado abajo (bloque pegado al borde inferior)", core.H - 60 < top5 < core.H, top5)
    check("no tapa el HUD de arriba", top8 > 140, top8)
    for k in D.PERKS:
        G.perks[k] = 0

    print("\n[2] Mira personalizable (persistente en opciones.json)")
    S.xh_col, S.xh_thick, S.xh_len, S.xh_gap, S.xh_outline, S.xh_dot, S.xh_alpha = 3, 3, 9, 2, False, False, 0.6
    S.save()
    S2 = Settings()
    S2.load()
    check("se guarda y se carga igual", S2.xhair() == S.xhair(), (S2.xhair(), S.xhair()))
    sp, off = U.crosshair_art(S.xhair())
    check("arte de la mira con el centro marcado", sp.get_width() > 0 and off > 0, off)
    S.reset_xhair()
    check("restaurar valores por defecto", S.xh_col == 0 and S.xh_thick == 2 and S.xh_on)
    S.save()

    print("\n[3] Viejo Pescador: nivel bajo -> respuesta nueva -> mision de la CUEVA")
    g.set_zone("aldea")
    ticks(g, 3)
    G.level = 1
    SAID.clear()
    run_script(g, g.story.fisher_warning(PZ.WHO), answers=[1])
    asks = [s for s in SAID if s[2]]
    check("aparece la opcion EXACTA", asks and "y como piensas que mejore en un pueblo lleno de gnomos sin poderes?" in asks[0][2],
          asks)
    txt = " ".join(s[1] for s in SAID)
    check("el viejo indica el camino detras de la alcaldia hacia el bosque", "alcaldía" in txt and "bosque" in txt and "cueva" in txt)
    check("mision 'cueva' activa", G.quests.get("cueva") == "activa", G.quests.get("cueva"))
    check("flecha hacia la boca de la cueva", g.arrow_to == WD.Village.CAVE, g.arrow_to)
    check("mision registrada en el panel (QUEST_INFO)", "cueva" in U.QUEST_INFO and "baba" in U.QUEST_INFO)

    print("\n[3b] Respuestas largas: ancho acotado y renglones (nunca cruzan la pantalla)")
    g.dlg.opts = ["corta", "y como piensas que mejore en un pueblo lleno de gnomos sin poderes? " * 2]
    rows, _t = g.dlg._choice_layout(g, None)
    check("ninguna burbuja supera el ancho maximo", all(r[2] <= g.dlg.CH_TXT_W + 58 for r in rows), rows)
    check("la larga se corta en varios renglones y la caja crece en alto", rows[1][3] > rows[0][3] and
          len(g.dlg.opt_lines()[1]) >= 3, (rows, g.dlg.opt_lines()[1]))
    check("todas dentro de la pantalla", all(8 <= r[0] and r[0] + r[2] <= core.W - 8 for r in rows), rows)
    g.dlg.opts = []

    print("\n[4] Sendero escondido entre arboles y boca de la cueva en el pueblo")
    w = g.world
    trees = [t for L in w.trees.values() for t in L
             if any(rx < t[0] < rx + rw and ry < t[1] < ry + rh for rx, ry, rw, rh in WD.Village.CAVE_PATH)]
    check("sin arboles sobre el sendero", not trees, len(trees))
    cx, cy = WD.Village.CAVE
    ok_path = all(not w.blocked(x, y, 10) for rx, ry, rw, rh in WD.Village.CAVE_PATH
                  for x in range(rx + 16, rx + rw - 15, 8) for y in range(ry + 16, ry + rh - 15, 8))
    check("el sendero se camina de la calle hasta la cueva", ok_path)
    alc = (1560, 90, 220, 120)
    check("la boca queda lejos de la alcaldia y mas arriba que antes",
          cx - (alc[0] + alc[2]) >= 120 and cy < 200, (cx, cy))
    near_trees = sum(1 for L in w.trees.values() for t in L if core.dist(t[0], t[1], 1840, 380) < 260)
    check("el sendero va entre arboles (escondido)", near_trees >= 12, near_trees)
    entr = [o for o in w.objs if getattr(o, "prompt", "") == "E: Entrar a la cueva"]
    check("hay 'E: Entrar a la cueva'", len(entr) == 1)
    run_script(g, g.go_cave())
    ticks(g, 200)
    check("entrar lleva a la zona 'cueva'", g.zone_name == "cueva", g.zone_name)

    print("\n[5] La cueva: recorrido, enemigos y cofres")
    w = g.world
    p = w.player
    check("aparecés en la entrada, sin chocar", not w.blocked(p.x, p.y, p.r), (p.x, p.y))
    grid = CV.grid()
    start = (int(CV.ENTRY[0] // CV.CELL), int(CV.ENTRY[1] // CV.CELL))
    seen = {start}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < CV.GW and 0 <= ny < CV.GH and (nx, ny) not in seen and grid[ny * CV.GW + nx]:
                seen.add((nx, ny))
                q.append((nx, ny))
    for rid, rx, ry, _a, _b in CV.ROOMS:
        check("sala %s conectada con la entrada" % rid, (int(rx // CV.CELL), int(ry // CV.CELL)) in seen)
    kinds = {e.kind for e in w.enemies}
    check("arañas, murcielagos, serpientes y esqueletos", {"arana", "murcielago", "serpiente", "esqueleto"} <= kinds, kinds)
    chests = [o for o in w.objs if isinstance(o, CV.LootChest)]
    check("varios cofres de botin", len(chests) >= 5, len(chests))
    G.hp = 99999
    for k in ("arana", "murcielago", "serpiente", "esqueleto"):            # cada bicho ataca y lastima
        m = next(e for e in w.enemies if e.kind == k)
        p.x, p.y = m.x + 50, m.y
        px_, py_ = p.x, p.y
        p.hp, p.inv = 9999, 0
        m.aggro, m.cd = True, 0
        for _ in range(300):
            w.update(1 / 60.0, g.inp)
            p.x, p.y = px_, py_                                         # el heroe se queda quieto
            p.inv = 0
        check("%s lastima al heroe" % k, p.hp < 9999, p.hp)
    for e in [e for e in w.enemies if isinstance(e, CV.CaveMob)][:3]:
        e.hurt(w, 9999, False, 1, 0)
    check("matar bichos suelta xp/oro", sum(1 for d in w.drops if d.what in ("xp", "gold")) >= 3)
    c = chests[0]
    d0 = len(w.drops)
    c.on_e(g)
    check("abrir cofre suelta botin y queda guardado", len(w.drops) > d0 and c.cid in G.flags.get("cave_chests", []))
    check("no se abre dos veces", c.on_e(g) is None and c.prompt_txt() == "")

    print("\n[6] BaBouss: encuentro, frases EXACTAS, babas y moco pegajoso")
    for e in [e for e in w.enemies if isinstance(e, CV.CaveMob)]:
        w.enemies.remove(e)
    b = w.boss
    check("jefe en la arena con barra de jefe", b is not None and b.bossbar == "BABOUSS" and b.maxhp >= 1000)
    for y in (1010, 960, 900, 860):                                     # en el pasillo / umbral: NO se cierra
        p.x, p.y = 2120, y
        ticks(g, 3)
    check("parado en la entrada no arranca ni se cierra (no queda encerrado afuera)",
          not w.boss_started and w.gate_rect is None and not g.scripts)
    SAID.clear()
    p.x, p.y = CV.ARENA_SAFE                                            # recien adentro
    w.update(1 / 60.0, g.inp)
    t = 0
    while g.scripts and t < 1200:
        if g.dlg.active:
            SAID.append((g.dlg.who, "".join(g.dlg.pages), None))
            g.dlg.active, g.dlg.done = False, True
        g._tick()
        t += 1
    lines = [s[1] for s in SAID if s[0] == "BaBouss"]
    check("frases exactas en orden", lines == ["asi que tu eres el forajido que mato al maldito",
                                               "si te crees tan fuerte como para entrar a mi cueva te dire la forma que tienes para salir de aqui",
                                               "es la muerte humano."], lines)
    check("se cierra la entrada de la arena", w.gate_rect is not None and w.blocked(2120, 945, 10))
    check("al cerrarse el heroe quedo ADENTRO", CV.in_arena(p.x, p.y), (p.x, p.y))
    check("la salida esta tapada hasta vencerlo", w.blocked(2380, 450, 10))
    check("gnomos alrededor", len(w.gnomes) >= 4, len(w.gnomes))
    p.hp = p.maxhp = 99999
    hp0, puddles, stuck = p.hp, 0, False
    for t in range(900):                                                 # el heroe se queda QUIETO: lo castiga
        g._tick()
        puddles = max(puddles, len(w.puddles))
        stuck = stuck or getattr(p, "goo", None) is not None
        if getattr(p, "goo", None) is not None and t % 2 == 0:
            p.goo["t"] = 99                                              # (lo suelta para seguir midiendo)
    check("deja charcos de baba que se borran", puddles >= 3 and all(pd.t < pd.life for pd in w.puddles), puddles)
    check("quedarse quieto 15 s duele (mas de media vida de un guerrero nv 1)", hp0 - p.hp >= G.max_hp() * 0.5,
          (round(hp0 - p.hp), G.max_hp()))
    p.goo, p.inv = None, 0
    for _ in range(30):                                                  # un moco que cae justo encima
        g._tick()
    p.inv = 0
    m = CV.MocoShot(p.x + 200, p.y, p.x, p.y, 10, 0.5)
    m.owner = b
    w.projs.append(m)
    for _ in range(40):
        w.update(1 / 60.0, g.inp)
        if getattr(p, "goo", None) is not None:
            break
    check("los mocos pegan al heroe al piso", stuck or p.goo is not None)
    CV.stick(w, p)
    b.laugh_t = 0
    g._tick()
    check("se rie cuando estas pegado", b.laugh_t > 0)
    orig = g.inp.hit
    fr = [0]
    g.inp.hit = lambda *ks: (pygame.K_SPACE in ks and fr[0] % 8 == 0) or orig(*ks)
    x0, y0, zs = p.x, p.y, []
    for t in range(500):
        fr[0] = t
        g._tick()
        zs.append(getattr(p, "lift", 0))
        if p.goo is None:
            break
    g.inp.hit = orig
    check("ESPACIO: saltitos cada vez mas altos hasta despegarse", p.goo is None and max(zs[-30:]) > max(zs[:20]) + 8,
          (t, max(zs[:20]), max(zs[-30:])))
    check("pegado no se mueve", abs(p.x - x0) < 1 and abs(p.y - y0) < 1)
    surf = pygame.Surface((core.W, core.H))
    CV.stick(w, p)
    w.draw_overlay(surf)
    check("capa de moco verde en pantalla", surf.get_at((4, 4))[1] > 100)
    p.goo = None
    p.lift = 0

    print("\n[7] Muerte de BaBouss: recompensas y salida")
    b.hurt(w, 99999, False, 1, 0)
    t = 0
    while g.scripts and t < 900:
        if g.dlg.active:
            g.dlg.active, g.dlg.done = False, True
        g._tick()
        t += 1
    check("botella con baba venenosa", G.count("zbb") == 1)
    epic = [d.what for d in w.drops if D.ITEMS.get(d.what, {}).get("r") == "epico"]
    check("1 equipable EPICO de la clase", len(epic) == 1 and D.ITEMS[epic[0]].get("c") in ("", G.cls), epic)
    check("mision cueva hecha y baba activa", G.quests.get("cueva") == "hecha" and G.quests.get("baba") == "activa")
    check("se abre el pasillo de la cuerda", not w.blocked(2380, 450, 10))
    check("queda guardado (no reaparece)", G.flags.get("babouss_dead"))

    print("\n[8] La cuerda sube al pozo del pueblo")
    p.x, p.y = CV.ROPE[0], CV.ROPE[1] + 30
    ticks(g, 2)
    run_script(g, CV.climb_rope(g), 600)
    w2 = g.world
    p2 = w2.player
    check("sale en el pueblo", g.zone_name == "aldea")
    check("al pie del pozo", core.dist(p2.x, p2.y, 1215, 572) < 60, (p2.x, p2.y))
    check("sin chocar y libre", not w2.blocked(p2.x, p2.y, p2.r) and not p2.locked and getattr(p2, "lift", 0) == 0)

    print("\n[9] Entrega de la botella al Viejo Pescador")
    SAID.clear()
    run_script(g, g.story.fisher_baba(PZ.WHO))
    txt = " ".join(s[1] for s in SAID)
    check("dialogo: escapar de este mundo y volver a casa", "escapar de este mundo" in txt and "hogar" in txt, txt[:200])
    check("se entrega la botella y cierra la mision", G.count("zbb") == 0 and G.quests.get("baba") == "hecha")

    print("\n[10] Reentrar a la cueva tras vencer al jefe")
    run_script(g, g.go_cave())
    ticks(g, 200)
    check("sin jefe, salida abierta y cofres abiertos recordados",
          g.world.boss is None and not g.world.blocked(2380, 450, 10)
          and any(o.opened for o in g.world.objs if isinstance(o, CV.LootChest)))

    print("\n[11] Consola: /ir cueva y /ir babouss")
    out = CON.run(g, "/ir babouss")
    check("/ir babouss ya no es 'Tramo desconocido'", out and out[0][1] == "jump", out)
    w = g.world
    check("deja al heroe en el pasillo antes de la arena, con el jefe vivo",
          g.zone_name == "cueva" and w.boss is not None and not CV.in_arena(w.player.x, w.player.y)
          and not w.blocked(w.player.x, w.player.y, w.player.r))
    out = CON.run(g, "/ir cueva")
    check("/ir cueva lleva a la entrada", out and out[0][1] == "jump" and g.zone_name == "cueva"
          and core.dist(g.world.player.x, g.world.player.y, *CV.ENTRY) < 5, out)
    check("los tramos viejos siguen igual (/ir muelle)", CON.run(g, "/ir muelle")[0][1] == "jump" and g.zone_name == "aldea")

    log = os.path.join(TMP, "ElMalditoJuego", "error.log")
    check("error.log vacio", not os.path.exists(log) or not open(log, encoding="utf8").read().strip())
    print("\n%d OK, %d FAIL" % (len(OK), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    code = main()
    pygame.quit()
    sys.exit(code)
