"""Pruebas HEADLESS de la entrega "cabaña, puertas, equipo inicial, herrero, chatboxes y Cíclope nuevo".

Uso (desde la carpeta del juego):
    .play-venv\\Scripts\\python.exe herramientas\\prueba_cabana_y_equipo.py

No toca tus partidas: APPDATA se redirige a una carpeta temporal ANTES de importar el juego. Ventana y audio en
modo "dummy". Sale con codigo 0 si todo pasa; imprime cada chequeo.
"""
import os, sys, tempfile

TMP = tempfile.mkdtemp(prefix="maldito_prueba2_")
os.environ["APPDATA"] = TMP
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import pygame                                                    # noqa: E402
from maldito.game import Game                                    # noqa: E402
from maldito.state import G                                      # noqa: E402
from maldito import data as D, ui as U, world as WD, pescador as PZ, ciclope as CY, core   # noqa: E402
from maldito.story import Script                                 # noqa: E402
from maldito.entities import BOSS_H, HERO_H                      # noqa: E402

OK, FAIL = [], []


def check(name, cond, extra=""):
    (OK if cond else FAIL).append(name)
    print(("  OK   " if cond else "  FAIL ") + name + (("  -> " + str(extra)) if (extra and not cond) else ""))


def ticks(g, n):
    for _ in range(n):
        g._tick()


def run_script(g, gen, frames=2400):
    """Corre un guion con el mundo andando; los dialogos se pasan solos."""
    g.start_script(gen)
    t = 0
    while g.scripts and t < frames:
        if g.dlg.active:
            g.dlg.shown = len(g.dlg.full)
            g.dlg.active, g.dlg.done = False, True
        g._tick()
        t += 1
    return t


def rect_hits_circle(r, x, y, rad):
    rx, ry, rw, rh = r
    qx, qy = min(max(x, rx), rx + rw), min(max(y, ry), ry + rh)
    return (qx - x) ** 2 + (qy - y) ** 2 < rad * rad


def main():
    g = Game()
    g._run_start()

    print("\n[1] Equipo inicial por clase")
    for cls in ("guerrero", "mago", "druida", "asesino", "tirador"):
        g.new_game(cls, (255, 255, 255))
        wpn, arm = D.START_KIT[cls]
        check("%s arranca con %s y %s EQUIPADOS" % (cls, D.item(wpn)["n"], D.item(arm)["n"]),
              G.equipped.get("w") == wpn and G.equipped.get("a") == arm, G.equipped)
        check("%s: la ropa da stats base (vida y armadura)" % cls, G.gear["hp"] > 0 and G.gear["ar"] > 0, G.gear)

    print("\n[2] Desequipado inmersivo (caña sobre el arco)")
    g.new_game("tirador", (255, 255, 255))
    G.give("zr1")
    ok = G.equip("zr1")
    check("equipar la caña en el hueco de armas ocupado por el arco", ok and G.equipped.get("w") == "zr1")
    check("el arco se SACA primero y vuelve a la mochila", G.count("t1") == 1)
    check("aviso claro de lo que se guardo", "Arco corto" in G.equip_msg and "mochila" in G.equip_msg, G.equip_msg)
    check("se recuerda el arco para volver a empuñarlo", G.flags.get("rod_prev_w") == "t1")
    check("rearm devuelve el arco", G.rearm() == "t1" and G.count("zr1") == 1)
    # mochila llena: 36 objetos distintos y nada que libere lugar
    fill = [k for k in D.ITEMS if D.item(k)["t"] not in ("w", "a", "r") and k != "zr1"][:D.BAG_CELLS]
    for k in fill:
        G.give(k)
    G.give("zr1")
    n_ids = len([k for k, n in G.inv.items() if n > 0])
    G.give("zr1")                                                 # 2 cañas: equipar una NO libera casilla
    ok = G.equip("zr1")
    check("mochila llena (%d casillas): no se cambia el arma" % n_ids, not ok and G.equipped.get("w") == "t1")
    check("aviso de mochila llena", "Mochila llena" in G.equip_msg, G.equip_msg)
    check("desequipar con la mochila llena tambien avisa", G.unequip("w") is False and G.equipped.get("w") == "t1")

    print("\n[3] Cabaña: spawn, puertas y colision")
    g.new_game("guerrero", (255, 255, 255))
    G.flags["arrived"] = True
    G.hour = 22.5
    g.set_zone("cabana")
    ticks(g, 20)
    w = g.world
    p = w.player
    d = w.doors
    check("spawn en Cabin.SPAWN", (p.x, p.y) == WD.Cabin.SPAWN, (p.x, p.y))
    check("spawn libre (no colisiona)", not w.blocked(p.x, p.y, 10))
    ent = d["entrada"]
    leaf_top = ent.y0 + ent.th + 2 - ent.leaf_ah * core.PX - core.PX
    check("spawn fuera del vano y de la hoja de la puerta de entrada (no queda tapado)",
          not rect_hits_circle(ent.closed_rect(), p.x, p.y, 12) and p.y < leaf_top, (p.y, leaf_top))
    vanos = {k: (v.L) for k, v in d.items()}
    check("los 3 vanos miden lo mismo (50 px)", set(vanos.values()) == {50}, vanos)
    check("puerta de entrada cerrada por defecto", not ent.open and ent._rect == ent.closed_rect())
    check("puerta cerrada = vano solido", w.blocked(360, 452, 6))
    bano = d["bano"]
    check("baño cerrado por defecto y bloquea el paso", not bano.open and w.blocked(615, 257, 6))
    p.x, p.y = 615, 290
    check("prompt del baño: 'E: Abrir puerta del baño'", w.interact_target() is bano and bano.text() == "E: Abrir puerta del baño",
          bano.text())
    bano.on_e(g)
    check("mientras gira todavia no se pasa", w.blocked(615, 257, 6))
    ticks(g, 30)
    check("abierta: se pasa por el vano", bano.open and not w.blocked(615, 257, 6))
    check("abierta: la hoja girada es solida (tabla junto a la bisagra)", w.blocked(593, 230, 3))
    p.x, p.y = 615, 257
    check("no cierra con el heroe parado en el vano", bano.set_open(False) is False and bano.open)
    p.x, p.y = 615, 300
    check("cierra al salir del vano", bano.set_open(True) and bano.set_open(False) and w.blocked(615, 257, 6))
    cu = d["cuarto"]
    check("puerta del cuarto: abierta (se pasa)", cu.open and not w.blocked(243, 320, 6))
    cu.set_open(False)
    check("puerta del cuarto: cerrada bloquea el tabique", w.blocked(243, 320, 6))
    # salir por la puerta de entrada: abre la hoja y despues viaja
    p.x, p.y = 360, 420
    check("la puerta de entrada es la salida ('E: Salir')", w.interact_target() is ent and ent.text() == "E: Salir",
          getattr(w.interact_target(), "prompt", None))
    run_script(g, ent.on_e(g), 400)
    check("salir: termina en la aldea", g.zone_name == "aldea", g.zone_name)

    print("\n[4] Despertar a las 9:00 (Tirador = resto de clases)")
    for cls in ("tirador", "guerrero"):
        g.new_game(cls, (255, 255, 255))
        G.flags["arrived"] = True
        G.hour = 22.5
        g.set_zone("cabana")
        ticks(g, 5)
        w = g.world
        w.player.x, w.player.y = 128, 184
        run_script(g, g.story.sleep())
        w = g.world
        z = getattr(w, "zeed_cry", None)
        check("%s: despierta a las 9:00" % cls, abs(G.hour - 9.0) < 0.01 and G.flags.get("feria"), G.hour)
        check("%s: Zeed llora en la puerta a las 9:00" % cls, z is not None and (round(z.x), round(z.y)) == w.ZEED_DOOR,
              (z and (z.x, z.y)))
        check("%s: Zeed no tapa ni bloquea la puerta" % cls,
              z is not None and not rect_hits_circle(w.doors["entrada"].closed_rect(), z.x, z.y, 10)
              and abs(z.x - 360) > 12)
        if cls == "tirador":
            check("tirador: es SU Zeed (sin duplicado)", type(z).__name__ == "Zeed" and
                  len([pt for pt in w.pets if getattr(pt, "pid", "") == "zeed"]) == 1)
        check("%s: el heroe queda libre y sin colisionar" % cls, not w.player.locked and not w.blocked(w.player.x, w.player.y, 8))
    # dormido fuera de casa (medianoche en la aldea): despierta en la cabaña, lejos de la puerta
    g.new_game("mago", (255, 255, 255))
    G.flags.update(arrived=True, feria=True)
    G.hour = 23.9
    g.set_zone("aldea")
    run_script(g, g.forced_sleep())
    check("dormido afuera: despierta en la cabaña al pie de la cama", g.zone_name == "cabana" and
          (g.world.player.x, g.world.player.y) == WD.Cabin.BEDSIDE[1], (g.zone_name, g.world.player.x, g.world.player.y))

    print("\n[5] Herrero: martillo sobre metal (sin pasos)")
    calls = []
    orig = WD.anvil_hit
    WD.anvil_hit = lambda d=0.0: calls.append(d)
    orig_sfx = WD.sfx
    hits = []
    WD.sfx = lambda n: hits.append(n) if n == "hit" else None
    try:
        g.new_game("guerrero", (255, 255, 255))
        G.flags.update(arrived=True, feria=True)
        G.hour = 11
        g.set_zone("aldea")
        w = g.world
        sm = w.smith
        w.player.x, w.player.y = sm.x + 80, sm.y + 40
        ticks(g, 300)
        rates = set()
        for _ in range(6):
            rates.add(round(getattr(sm, "hammer_rate", 0), 3))
            ticks(g, 60)
    finally:
        WD.anvil_hit = orig
        WD.sfx = orig_sfx
    check("suenan martillazos sobre el yunque (%d en 11 s)" % len(calls), len(calls) >= 8)
    check("ya no suena el golpe sordo viejo ('hit') en la herreria", not hits)
    check("cadencia con variacion", len(rates) >= 2, rates)
    check("atenuacion por distancia (se pasa la distancia al heroe)", all(d_ > 0 for d_ in calls))
    check("lejos ya no se oye", core.ANVIL_RANGE <= 500)

    print("\n[6] Chatboxes del Viejo Pescador")
    for txt in ("Que quieres de un viejo como yo", "si quieres una respuesta deberas traerme un ojo de ciclope",
                "nada es gratis en esta vida extranjero"):
        lay = U.balanced_wrap(txt, U.BUBBLE_MAXW)
        last = lay[-1].split()
        check("sin palabra huerfana: %r" % lay, len(lay) == 1 or len(last) >= 2, lay)
    pages = U.Dialogue.paginate(PZ.HOWTO)
    check("la instruccion de pesca entra en UNA pagina (no deja 'señuelo)' suelto)", pages == [PZ.HOWTO], pages)
    long_ = "palabra " * 40
    pg = U.Dialogue.paginate(long_.strip())
    check("textos larguisimos: paginas parejas", len(pg) >= 3 and min(len(x) for x in pg) > 0.5 * max(len(x) for x in pg),
          [len(x) for x in pg])
    k0, k1, k2 = U.keycap_art("1", "idle"), U.keycap_art("1", "hov"), U.keycap_art("1", "press")
    check("tecla 1/2: 3 estados distintos (reposo / hover / presionada)",
          pygame.image.tobytes(k0, "RGBA") != pygame.image.tobytes(k1, "RGBA") != pygame.image.tobytes(k2, "RGBA"))
    # globo real: la etiqueta "Viejo Pescador" entra y no pisa el panel del HUD
    g.new_game("guerrero", (255, 255, 255))
    G.name = "Felipe"
    G.flags.update(arrived=True, feria=True)
    g.set_zone("aldea", spawn=(930, 1060))
    ticks(g, 20)
    w = g.world
    fi = w.fisher
    w.player.x, w.player.y = fi.x + 40, fi.y + 30
    ticks(g, 2)
    g.dlg.say(PZ.WHO, "Que quieres de un viejo como yo", at=fi)
    g.dlg.shown = 999
    g.dlg.hud_ph = g.hud.ph
    surf = pygame.Surface((960, 540))
    anc = g.dlg.anchor(g, fi)
    bx, by, bw, bh = g.dlg.draw_bubble(surf, anc, g.dlg.full, "npc", g.dlg.full)
    lab_w = core.pm_width(PZ.WHO) + 16
    check("el globo es al menos tan ancho como la etiqueta del nombre", bw >= lab_w + 8, (bw, lab_w))
    check("ni el globo ni la etiqueta pisan el panel de recursos", not (bx < 318 and by - 16 < 8 + g.hud.ph + 4), (bx, by))
    for size in ((1280, 720), (1920, 1080)):
        g.set_video(size)
        ticks(g, 3)
        check("frame a %dx%d sin errores" % size, pygame.display.get_surface().get_size() == size)

    print("\n[7] Cíclope rediseñado + animacion de extraccion")
    poses = ("idle", "walk", "wind", "charge", "throw", "spit", "roar", "dazed", "dead")
    hs = {CY.cyclops_art(ps, f).get_height() for ps in poses for f in range(4)}
    check("todas las poses miden lo mismo (%s px)" % hs, len(hs) == 1)
    h = hs.pop()
    check("mas grande que el heroe y mas chico que El Maldito Jefe", HERO_H < h < BOSS_H, (HERO_H, h, BOSS_H))
    sp = CY.cyclops_art("idle")
    cols = {sp.get_at((x, y))[:3] for x in range(0, sp.get_width(), 2) for y in range(0, sp.get_height(), 2)
            if sp.get_at((x, y))[3] > 0}
    check("pixel nitido: paleta chica (%d colores, sin degradados)" % len(cols), len(cols) <= 32)
    alphas = {sp.get_at((x, y))[3] for x in range(sp.get_width()) for y in range(sp.get_height())}
    check("sin bordes semitransparentes (sin blur)", alphas <= {0, 255}, alphas)
    check("cadaver acostado: mas ancho que alto", CY.corpse_art(True).get_width() > CY.corpse_art(True).get_height())
    check("cadaver: 3 estados del ojo (puesto / tirón / cuenca vacia)",
          len({pygame.image.tobytes(CY.corpse_art(e, pl), "RGBA") for e, pl in ((True, 0), (True, 1.0), (False, 0))}) == 3)
    g.new_game("guerrero", (255, 255, 255))
    G.flags.update(arrived=True, feria=True)
    G.quests[PZ.QID] = "activa"
    g.set_zone("aldea", spawn=(930, 1060))
    ticks(g, 10)
    w = g.world
    c = CY.Corpse(w.player.x - 130, w.player.y + 10, 1, fresh=False)
    w.objs.append(c)
    n0 = G.count("zey")
    g.start_script(c.on_e(g))
    seen_pull, t = 0.0, 0
    zey_mid = None
    while g.scripts and t < 600:
        if g.dlg.active:
            g.dlg.active, g.dlg.done = False, True
        g._tick()
        t += 1
        seen_pull = max(seen_pull, c.pull)
        if t == 40:
            zey_mid = G.count("zey")
    check("la extraccion es una animacion (dura %.1f s, no instantanea)" % (t / 60.0), t > 60)
    check("el ojo se estira fuera de la cuenca (tirón)", seen_pull >= 0.95, seen_pull)
    check("el ojo NO se suma antes de terminar la animacion", zey_mid == n0, zey_mid)
    check("al final: Ojo de Cíclope en la mochila y cuenca vacia", G.count("zey") == n0 + 1 and not c.eye)
    check("el heroe queda libre al terminar", not w.player.locked)

    print("\n[8] Sin arma: combate a puños (todas las clases) y reequipado")

    class Inp:
        clicks = []
        mouse = (0, 0)

        def mouse_down(self):
            return True

        def a_down(self, k):
            return k == "attack"

        def hit(self, *a):
            return False

    from maldito.gear import gear_key, hero_rig
    for cls in ("guerrero", "mago", "druida", "asesino", "tirador"):
        g.new_game(cls, (255, 255, 255))
        G.flags.update(arrived=True, feria=True)
        g.set_zone("cabana")
        ticks(g, 5)
        w = g.world
        p = w.player
        wpn = G.equipped.get("w")
        armed_dmg = G.damage()
        check("%s: el arma inicial se puede quitar" % cls, G.unequip("w") is True and "w" not in G.equipped and
              G.count(wpn) == 1)
        check("%s: sin arma -> ataque a puños" % cls, G.kind() == "fist")
        check("%s: el rig ya no lleva el arma en la mano" % cls, hero_rig(HERO_H).wpn is None)
        check("%s: puño = daño fisico mas bajo que con arma" % cls, 0 < G.damage() < armed_dmg, (G.damage(), armed_dmg))
        mana0, ammo0 = getattr(p, "mana", None), getattr(p, "ammo", None)
        # un enemigo pegado delante recibe la trompada
        class Dummy:
            alive, r, hp, kind = True, 12, 9999.0, "orco"
        d_ = Dummy()
        d_.x, d_.y = p.x + 30, p.y
        hits = []
        import maldito.entities as EN
        orig_hit = EN.hit_enemy
        EN.hit_enemy = lambda w_, e, amt, crit, *a, **k: hits.append(amt)
        w.enemies.append(d_)
        w.mouse_world = (p.x + 30, p.y - EN.AIM_H)
        states = set()
        try:
            for _ in range(int(G.cooldown() * 60) + 5):
                p.machine(1 / 60.0, w, Inp())
                p.animate(1 / 60.0)
                states.add(p.state)
        finally:
            EN.hit_enemy = orig_hit
            w.enemies.remove(d_)
        check("%s: la piña pega a corta distancia (windup -> strike -> recover)" % cls, len(hits) >= 1 and
              {"windup", "strike", "recover"} <= states, (hits, states))
        check("%s: a puños no gasta mana ni flechas" % cls, getattr(p, "mana", None) == mana0 and getattr(p, "ammo", None) == ammo0)
        surf = pygame.Surface((960, 540))
        p.draw(surf, *w.cam)
        check("%s: se dibuja el puño (sin errores)" % cls, True)
        check("%s: reequipar vuelve al arma normal" % cls, G.equip(wpn) and G.kind() == D.CLASSES[cls]["kind"] and
              hero_rig(HERO_H).wpn is not None)

    print("\n[9] Puertas: exterior a ras del marco y cuarto con bisagra")
    g.new_game("guerrero", (255, 255, 255))
    g.set_zone("cabana")
    ticks(g, 5)
    w = g.world
    cu = w.doors["cuarto"]
    hinge0, tip0 = cu.leaf_line()
    cu.set_open(False)
    hs, okL, ys = set(), True, []
    for _ in range(20):
        g._tick()
        hng, tip = cu.leaf_line()
        hs.add(hng)
        okL &= abs(tip[0] - hng[0]) < 0.01 and cu.y0 - 0.01 <= tip[1] <= cu.y0 + cu.L + 0.01
        ys.append(tip[1])
    check("cuarto: la bisagra queda FIJA al cerrar (no se desliza)", len(hs) == 1 and hinge0 in hs, hs)
    check("cuarto: como el baño girado a su pared (la hoja nunca sale al cuarto)", okL)
    check("cuarto: cierra hacia el vano (la punta baja hacia el otro marco)", ys[-1] > ys[0] and
          abs(ys[-1] - (cu.y0 + cu.L)) < 0.5, (ys[0], ys[-1]))
    check("cuarto: cerrada bloquea, abierta solo la hoja", w.blocked(243, 320, 6) and (cu.set_open(True) or True))
    ticks(g, 20)
    check("cuarto: al abrir de nuevo se acorta hacia la misma bisagra y libera el paso",
          cu.open and abs(cu.leaf_line()[1][1] - cu.y0) < 0.5 and not w.blocked(243, 320, 6))
    # flujo real: abrir -> cerrar -> abrir, caminando el heroe por el vano (de este a oeste)
    p = w.player
    passes = []
    for want in (True, False, True):
        cu.set_open(want)
        ticks(g, 20)
        p.x, p.y = 275, 322
        for _ in range(40):
            w.move(p, -2.0, 0)
        passes.append(p.x < 215)
    check("cuarto: abrir pasa, cerrar choca, abrir pasa de nuevo (caminando)", passes == [True, False, True], passes)
    ent = w.doors["entrada"]
    check("exterior: la hoja ocupa exactamente el vano entre jambas (335..385)", (ent.x0, ent.x0 + ent.L) == (335, 385))
    surf = pygame.Surface((W_ := 960, 540))
    ox, oy = int(w.cam[0]), int(w.cam[1])
    w.draw_ground(surf, ox, oy)
    left_post = surf.get_at((323 + 6 - ox, 440 - oy))[:3]
    right_post = surf.get_at((385 + 6 - ox, 440 - oy))[:3]
    check("exterior: jambas simetricas a ras del vano (izq. 323..335, der. 385..397)", left_post == right_post, (left_post, right_post))

    log = os.path.join(TMP, "ElMalditoJuego", "error.log")
    txt = open(log, encoding="utf8", errors="replace").read() if os.path.exists(log) else ""
    check("todo el recorrido sin errores atrapados (error.log vacio)", not txt.strip(), txt[-800:])

    print("\n%d OK, %d FAIL" % (len(OK), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        import shutil
        shutil.rmtree(TMP, ignore_errors=True)
