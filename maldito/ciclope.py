"""EL CÍCLOPE: mini-boss acuático de la misión OJO DE REPUESTO (ver pescador.py y story.fish).

Sale del agua cuando el heroe gana la 3a picada (la "épica") del minijuego de pesca.

TAMAÑO: arte de 64x62 px ampliado por PX (=124 px de alto): ~2x el heroe (entities.HERO_H = 62) y claramente
        menor que El Maldito Jefe (entities.BOSS_H = 196).
VIDA:   HOOK EXACTO -> Cyclops.max_hp_value() = entities.Boss.MAX_HP * HP_RATIO (0.5). Se LEE de Boss.MAX_HP en el
        momento del spawn: si se rebalancea al jefe (Boss.MAX_HP), el Cíclope sigue teniendo justo la mitad.
ATAQUES (todos telegrafiados):
  1) EMBESTIDA       "wind" (linea roja en el suelo + "!") -> "charge" (corre en linea recta). Si choca, queda
                     aturdido ("dazed") un instante: ventana para castigarlo.
  2) LANZA PECES     "throw": levanta el brazo con un pez -> abanico de peces en arco (proyectiles con sombra).
  3) CHORRO DE AGUA  "spit": infla los cachetes (cono azul en el suelo) -> chorro de gotas; mojado = mas lento.
  4) GRITO           "roar": circulo rojo que se llena -> onda expansiva: daño, EMPUJE y aturdimiento corto.
FASE 2 (vida < 50 %): mas rapido, mas peces y pausas mas cortas.
MUERTE: on_death() -> XP (mucha mas que un mob), 1 equipable al azar SIN legendarios (roll_loot), oro y un
        CADAVER persistente (Corpse) al que se le extrae el ojo con E (pescador.extract_eye).
"""
import math, random
import pygame
from .core import *
from . import data as D
from .state import G
from .settings import S
from .entities import Boss, Proj, Ring, Warn, Debris, Puff, DmgText, Drop, Spark, Banner, burst, BOSS_H, HERO_H
from .world import Obj

HP_RATIO = 0.5                       # Cíclope = la MITAD de la vida de El Maldito Jefe (Boss.MAX_HP)
ART_W, ART_H = 64, 62                # grilla de arte (x PX en pantalla)
CYC_H = ART_H * PX                   # 124 px: HERO_H (62) < CYC_H < BOSS_H (196)
XP_REWARD = 320                      # los mobs comunes dan 8..42; el Cíclope da ~1 nivel a mitad de juego
GOLD_REWARD = (60, 90)
# Daño de AMENAZA REAL (el Jefe pega 45..100): quedarse quieto al lado del Cíclope ya no es una opcion (pisoton
# con los puños de cerca, grito, embestida, peces y chorro: todos castigan al que no se mueve).
DMG = dict(charge=62, fish=30, spit=15, roar=38, slam=50)
ROAR_R = 175                         # radio del grito
SLAM_R = 92                          # radio del PUÑETAZO AL SUELO (delante de el)
CORPSE_FADE = 45.0                   # segundos que queda el cuerpo DESPUES de sacarle el ojo

# Paleta del Cíclope: verde-mar en 3 tonos + sombra profunda (misma logica que los orcos: base / luz / sombra),
# contorno oscuro de 1 pixel de arte. Nada de degradados: cada zona es un bloque plano con su canto de luz y sombra.
SKIN, SKIN_D, SKIN_L, SKIN_DD = (70, 146, 128), (44, 100, 92), (116, 190, 158), (28, 64, 62)
BELLY, BELLY_D = (184, 206, 150), (144, 172, 118)
WEED, WEED_D = (78, 150, 56), (44, 98, 40)
CLOTH, CLOTH_D, CLOTH_L = (128, 82, 46), (86, 52, 28), (164, 112, 64)
ROPE = (206, 176, 110)
EYE_W, IRIS, IRIS_D, PUPIL = (246, 242, 228), (244, 196, 44), (196, 126, 24), (34, 12, 16)
MOUTH, TOOTH = (58, 16, 22), (238, 230, 204)
HORN, HORN_D = (226, 212, 176), (164, 148, 112)
BARN = (214, 218, 204)
GORE, GORE_D = (164, 30, 40), (92, 14, 22)
OUTLINE = (18, 16, 21)

_art = {}


def _blk(a, x, y, w, h, base, light=None, dark=None, cut=0):
    """Bloque plano de pixel art: base + canto de luz (arriba / izquierda) + canto de sombra (derecha / abajo).
    cut: esquinas recortadas (1 = hombros / nudillos redondeados de un pixel)."""
    if w <= 0 or h <= 0:
        return
    pygame.draw.rect(a, base, (x, y, w, h))
    if light:
        pygame.draw.line(a, light, (x, y), (x + w - 1, y))
        pygame.draw.line(a, light, (x, y), (x, y + h - 1))
    if dark:
        pygame.draw.line(a, dark, (x + w - 1, y + 1), (x + w - 1, y + h - 1))
        pygame.draw.line(a, dark, (x + 1, y + h - 1), (x + w - 1, y + h - 1))
    if cut:
        for cx, cy in ((x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)):
            a.set_at((cx, cy), (0, 0, 0, 0))


def _fist(a, x, y):
    """Puño de 10x8 con nudillos marcados."""
    _blk(a, x, y, 10, 8, SKIN, SKIN_L, SKIN_D, cut=1)
    for k in range(3):
        a.set_at((x + 2 + k * 3, y + 1), SKIN_D)


def _fish_in_hand(a, fx, fy):
    pygame.draw.rect(a, (176, 190, 206), (fx - 5, fy - 2, 10, 5))
    pygame.draw.line(a, (214, 226, 236), (fx - 5, fy - 2), (fx + 4, fy - 2))
    pygame.draw.polygon(a, (130, 146, 168), [(fx + 4, fy), (fx + 8, fy - 3), (fx + 8, fy + 3)])
    a.set_at((fx - 3, fy - 1), PUPIL)


def _eye(a, ex, ey, pose, eye=True):
    """EL OJO: 16x9 de arte (un tercio de la cara), iris dorado y pupila de fiera; ceño segun la pose."""
    if not eye:
        _blk(a, ex - 8, ey - 4, 16, 9, GORE_D)
        pygame.draw.rect(a, GORE, (ex - 5, ey - 2, 10, 5))
        pygame.draw.rect(a, MOUTH, (ex - 3, ey - 1, 6, 3))
        return
    pygame.draw.rect(a, EYE_W, (ex - 8, ey - 4, 16, 9))
    for c in ((ex - 8, ey - 4), (ex + 7, ey - 4), (ex - 8, ey + 4), (ex + 7, ey + 4)):
        a.set_at(c, SKIN_DD)
    pygame.draw.line(a, (206, 200, 186), (ex - 7, ey + 4), (ex + 6, ey + 4))       # parpado inferior en sombra
    if pose == "dazed":
        for d_ in range(-3, 4):                                                    # espiral: mareado
            a.set_at((ex + d_, ey + (d_ // 2)), PUPIL)
        a.set_at((ex - 3, ey - 2), PUPIL); a.set_at((ex + 3, ey + 2), PUPIL)
    elif pose == "dead":
        pygame.draw.rect(a, SKIN, (ex - 8, ey - 4, 16, 4))                         # parpado caido
        pygame.draw.line(a, SKIN_D, (ex - 8, ey), (ex + 7, ey))
        pygame.draw.rect(a, IRIS_D, (ex - 2, ey + 1, 5, 3))
        a.set_at((ex, ey + 2), PUPIL)
    else:
        pygame.draw.rect(a, IRIS, (ex - 3, ey - 3, 7, 7))
        pygame.draw.line(a, IRIS_D, (ex - 3, ey + 3), (ex + 3, ey + 3))
        pygame.draw.rect(a, PUPIL, (ex - 1, ey - 3, 2, 7))                         # pupila de fiera (rajita)
        a.set_at((ex - 3, ey - 3), (255, 255, 255)); a.set_at((ex - 2, ey - 3), (255, 255, 255))
    angry = pose in ("wind", "roar", "charge", "spit")
    for i in range(18):                                                            # arco de la ceja (hueso grueso)
        yy = ey - 7 + ((min(i, 17 - i) // 3) if angry else (1 if i < 3 or i > 14 else 0))   # enojado: en V
        pygame.draw.rect(a, SKIN_DD if angry else SKIN_D, (ex - 9 + i, yy, 1, 2))


def cyclops_art(pose="idle", frame=0, eye=True):
    """Arte 64x62 del Cíclope, ampliado x PX (124 px de alto). PIXEL ART DE BLOQUES con la misma receta que los
    orcos y El Maldito Jefe: cabeza grande y cuadrada, un solo OJO enorme, colmillos, cuerno de hueso, algas,
    torso ancho con panza clara, taparrabos de red con soga y pies anchos. 3 tonos por material (luz arriba-izq.,
    sombra abajo-der.) y contorno oscuro de 1 pixel de arte; sin degradados ni antialias.
    pose: idle | walk | wind | charge | throw | spit | roar | dazed | dead. frame: paso (0..3) o variante.
    eye=False: la cuenca vacia (despues de extraerle el ojo). Cacheado."""
    key = (pose, frame % 4, eye)
    sp = _art.get(key)
    if sp is not None:
        return sp
    a = pygame.Surface((ART_W, ART_H), pygame.SRCALPHA)
    f4 = frame % 4
    bob = 1 if pose == "walk" and f4 in (1, 3) else 0
    crouch = 2 if pose in ("wind", "spit") else (1 if pose in ("roar", "dazed") else 0)
    lean = 3 if pose == "charge" else 0
    oy = bob + crouch
    # ---- PIERNAS y PIES (pisada alternada al caminar)
    lift = {1: (2, 0), 3: (0, 2)}.get(f4, (0, 0)) if pose == "walk" else (0, 0)
    for i, lx in enumerate((19, 35)):
        up = lift[i]
        _blk(a, lx, 47 + oy - up, 10, 10 - oy, SKIN, SKIN_L, SKIN_D)
        pygame.draw.line(a, SKIN_D, (lx + 2, 51 + oy - up), (lx + 6, 51 + oy - up))   # rodilla
        _blk(a, lx - 2, 56 - up, 13, 5, SKIN_D, SKIN, SKIN_DD)                     # pie ancho
        for t_ in range(3):
            a.set_at((lx - 1 + t_ * 4, 60 - up), HORN_D)                           # uñas
    # ---- BRAZOS (poses)
    swing = (1 if f4 == 1 else -1 if f4 == 3 else 0) if pose == "walk" else 0
    throw_up = pose == "throw" and f4 == 0

    def arm_down(side, dy=0):
        x = 5 if side < 0 else 50
        _blk(a, x, 23 + oy + dy, 9, 16, SKIN, SKIN_L, SKIN_D, cut=1)
        pygame.draw.line(a, SKIN_D, (x + 2, 30 + oy + dy), (x + 6, 30 + oy + dy))      # codo
        _fist(a, x - 1 + (0 if side < 0 else 0), 38 + oy + dy)

    def arm_up(side):
        x = 4 if side < 0 else 51
        _blk(a, x, 6 + oy, 9, 20, SKIN, SKIN_L, SKIN_D, cut=1)
        _fist(a, x - 1, 0 + oy)

    def arm_fwd(side, low=True):
        x = 13 + lean if side < 0 else 41 + lean
        _blk(a, (4 if side < 0 else 50), 23 + oy, 9, 10, SKIN, SKIN_L, SKIN_D, cut=1)
        _blk(a, x - (2 if side < 0 else 0), 31 + oy, 10, 9, SKIN, SKIN_L, SKIN_D)
        _fist(a, x - (2 if side < 0 else 0), 38 + oy if low else 30 + oy)

    def arm_out(side):                                                             # brazos abiertos (grito)
        x = 0 if side < 0 else 52
        _blk(a, (6 if side < 0 else 49), 22 + oy, 9, 8, SKIN, SKIN_L, SKIN_D, cut=1)
        _blk(a, x + (2 if side < 0 else 0), 12 + oy, 9, 12, SKIN, SKIN_L, SKIN_D, cut=1)
        _fist(a, x + (1 if side < 0 else 1), 6 + oy)

    if pose == "roar":
        arm_out(-1); arm_out(1)
    elif pose == "charge":                                                         # embestida: brazos pegados, puños al frente
        arm_down(-1, -3); arm_down(1, -3)
    elif pose == "throw":
        arm_down(-1)
        if throw_up:
            arm_up(1)
        else:
            arm_fwd(1, low=False)
    else:
        arm_down(-1, swing)
        arm_down(1, -swing)
    # ---- TORSO (hombros redondeados, pecho, panza clara con ombligo)
    tx = 13 + lean
    _blk(a, tx, 21 + oy, 38, 26, SKIN, SKIN_L, SKIN_D)
    for cx, cy in ((tx, 21 + oy), (tx + 1, 21 + oy), (tx, 22 + oy), (tx + 37, 21 + oy), (tx + 36, 21 + oy), (tx + 37, 22 + oy)):
        a.set_at((cx, cy), (0, 0, 0, 0))
    pygame.draw.line(a, SKIN_D, (tx + 6, 29 + oy), (tx + 16, 29 + oy))                # pectorales
    pygame.draw.line(a, SKIN_D, (tx + 21, 29 + oy), (tx + 31, 29 + oy))
    _blk(a, tx + 8, 31 + oy, 22, 13, BELLY, None, BELLY_D)
    for yy in (35, 39):
        pygame.draw.line(a, BELLY_D, (tx + 11, yy + oy), (tx + 26, yy + oy))           # pliegues de la panza
    a.set_at((tx + 19, 41 + oy), BELLY_D)                                              # ombligo
    for bx, by in ((tx + 3, 24), (tx + 5, 26), (tx + 33, 25), (tx + 31, 27)):        # percebes en los hombros
        a.set_at((bx, by + oy), BARN)
        a.set_at((bx + 1, by + oy), SKIN_DD)
    # ---- TAPARRABOS de red de pesca con soga
    _blk(a, tx + 4, 43 + oy, 30, 7, CLOTH, CLOTH_L, CLOTH_D)
    pygame.draw.line(a, ROPE, (tx + 3, 43 + oy), (tx + 34, 43 + oy))
    for nx_ in range(tx + 6, tx + 33, 4):
        a.set_at((nx_, 46 + oy), CLOTH_D)
        a.set_at((nx_ + 2, 48 + oy), CLOTH_D)
    pygame.draw.rect(a, BARN, (tx + 17, 42 + oy, 3, 3))                                # hebilla: caracol
    a.set_at((tx + 18, 43 + oy), CLOTH_D)
    # ---- CABEZA (grande y cuadrada, metida entre los hombros)
    hx = 17 + lean + (2 if pose == "charge" else 0)
    hy = 3 + oy + (3 if pose == "charge" else 0)
    _blk(a, hx, hy, 30, 22, SKIN, SKIN_L, SKIN_D)
    for c in ((hx, hy), (hx + 29, hy), (hx, hy + 21), (hx + 29, hy + 21)):
        a.set_at(c, (0, 0, 0, 0))
    pygame.draw.rect(a, SKIN_D, (hx + 3, hy + 17, 24, 5))                              # mandibula prominente
    pygame.draw.line(a, SKIN, (hx + 3, hy + 17), (hx + 26, hy + 17))
    for side in (-1, 1):                                                               # aletas de oreja
        ex_ = hx - 2 if side < 0 else hx + 30
        pygame.draw.rect(a, SKIN_D, (ex_, hy + 8, 2, 6))
        a.set_at((ex_ + (0 if side < 0 else 1), hy + 7), SKIN_D)
    pygame.draw.rect(a, HORN, (hx + 13, hy - 3, 4, 4))                                 # cuerno de hueso
    pygame.draw.line(a, HORN_D, (hx + 16, hy - 2), (hx + 16, hy))
    a.set_at((hx + 14, hy - 4), HORN)
    for wx, wl in ((hx + 2, 8), (hx + 5, 11), (hx + 24, 10), (hx + 27, 7)):            # algas colgando
        for k in range(wl):
            a.set_at((wx + ((k // 3) % 2), hy + 1 + k), WEED if k % 3 else WEED_D)
    _eye(a, hx + 15, hy + 9, pose, eye)
    # ---- BOCA con colmillos
    my_ = hy + 18
    if pose == "roar" or (pose == "spit" and f4 == 1):
        pygame.draw.rect(a, MOUTH, (hx + 7, my_ - 2, 16, 6 if pose == "roar" else 4))
        for t_ in range(hx + 8, hx + 23, 3):
            a.set_at((t_, my_ - 2), TOOTH)
        if pose == "spit":
            pygame.draw.rect(a, (120, 190, 240), (hx + 10, my_, 10, 2))
    elif pose == "spit":                                                               # cachetes inflados
        _blk(a, hx + 1, my_ - 5, 6, 5, SKIN_L, None, SKIN)
        _blk(a, hx + 23, my_ - 5, 6, 5, SKIN_L, None, SKIN)
        pygame.draw.rect(a, MOUTH, (hx + 12, my_, 6, 1))
    else:
        pygame.draw.line(a, MOUTH, (hx + 7, my_), (hx + 22, my_))
    if pose != "roar":
        for t_ in (hx + 8, hx + 20):                                                   # colmillos hacia arriba
            pygame.draw.rect(a, TOOTH, (t_, my_ - 2, 2, 2))
    if throw_up:
        _fish_in_hand(a, 56, 2 + oy)
    outline_art(a, OUTLINE)
    sp = _art[key] = px_up(a)
    return sp


CORPSE_W, CORPSE_H = 80, 40


def corpse_art(eye=True, pull=0.0):
    """CADAVER del Cíclope ACOSTADO boca arriba (vista desde arriba, 80x40 de arte x PX): cabeza a la izquierda con
    el ojo mirando al cielo, brazos abiertos, panza arriba y las plantas de los pies a la derecha. Misma paleta y
    contorno que el Cíclope vivo. pull (0..1): el ojo se ESTIRA fuera de la cuenca durante la extraccion (tirón);
    eye=False: cuenca vacia. Cacheado por pasos enteros de pixel."""
    lift = int(round(pull * 6))
    key = ("corpse", eye, lift)
    sp = _art.get(key)
    if sp is not None:
        return sp
    a = pygame.Surface((CORPSE_W, CORPSE_H), pygame.SRCALPHA)
    oy = 6
    # brazos abiertos (uno hacia arriba, otro hacia abajo)
    _blk(a, 30, 0, 9, 9, SKIN, SKIN_L, SKIN_D, cut=1)
    _fist(a, 24, 0)
    _blk(a, 34, 30, 9, 9, SKIN, SKIN_L, SKIN_D, cut=1)
    _fist(a, 40, 31)
    # piernas y plantas de los pies (a la derecha)
    for ly in (oy + 4, oy + 18):
        _blk(a, 58, ly, 14, 9, SKIN, SKIN_L, SKIN_D)
        _blk(a, 71, ly - 1, 6, 11, SKIN_D, SKIN, SKIN_DD)
        for t_ in range(3):
            a.set_at((76, ly + 1 + t_ * 3), HORN_D)
    # torso panza arriba
    _blk(a, 22, oy + 1, 36, 26, SKIN, SKIN_L, SKIN_D)
    _blk(a, 28, oy + 6, 24, 16, BELLY, None, BELLY_D)
    for xx in (34, 40, 46):
        pygame.draw.line(a, BELLY_D, (xx, oy + 8), (xx, oy + 19))
    a.set_at((43, oy + 14), BELLY_D)
    for bx, by in ((24, oy + 3), (26, oy + 24), (55, oy + 3)):
        a.set_at((bx, by), BARN)
    _blk(a, 52, oy + 2, 7, 24, CLOTH, CLOTH_L, CLOTH_D)                                # taparrabos
    pygame.draw.line(a, ROPE, (52, oy + 2), (52, oy + 25))
    for yy in range(oy + 5, oy + 24, 4):
        a.set_at((55, yy), CLOTH_D)
    # cabeza a la izquierda (vista desde arriba: la cara mira al cielo)
    hx, hy = 2, oy + 2
    _blk(a, hx, hy, 23, 24, SKIN, SKIN_L, SKIN_D)
    for c in ((hx, hy), (hx + 22, hy), (hx, hy + 23), (hx + 22, hy + 23)):
        a.set_at(c, (0, 0, 0, 0))
    pygame.draw.rect(a, HORN, (hx - 2, hy + 10, 3, 4))                                 # cuerno (hacia la izquierda)
    for wy, wl in ((hy + 2, 6), (hy + 20, 7)):
        for k in range(wl):
            a.set_at((hx + 2 + k, wy + ((k // 3) % 2)), WEED if k % 3 else WEED_D)
    pygame.draw.rect(a, MOUTH, (hx + 18, hy + 6, 2, 12))                               # boca abierta (de costado)
    for ty in (hy + 7, hy + 15):
        pygame.draw.rect(a, TOOTH, (hx + 16, ty, 2, 2))
    ex, ey = hx + 10, hy + 12
    if eye and lift > 0:                                                               # TIRÓN: el ojo sale de la cuenca
        _eye(a, ex, ey, "idle", False)
        for k in range(lift):
            a.set_at((ex, ey - 1 - k), GORE)                                           # nervio estirado
            a.set_at((ex + 1, ey - 1 - k), GORE_D)
        pygame.draw.rect(a, EYE_W, (ex - 5, ey - 4 - lift, 11, 8))
        pygame.draw.rect(a, IRIS, (ex - 2, ey - 3 - lift, 5, 5))
        pygame.draw.rect(a, PUPIL, (ex - 1, ey - 3 - lift, 2, 5))
        a.set_at((ex - 4, ey - 3 - lift), (255, 255, 255))
    else:
        _eye(a, ex, ey, "dead", eye)
    outline_art(a, OUTLINE)
    sp = _art[key] = px_up(a)
    return sp


_white = {}


def white_of(sp):
    w = _white.get(id(sp))
    if w is None:
        w = _white[id(sp)] = pygame.mask.from_surface(sp).to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
    return w


# =====================================================================  PROYECTILES
def fly_shot(pr, dt, w):
    """Avance de un proyectil ENEMIGO del Cíclope que vuela por encima del agua y de los obstaculos bajos (los peces
    y el chorro salen de la orilla y pueden cruzar el mar hasta el muelle). Choca solo con el heroe (con espejito
    rebotador incluido). Si el heroe lo rebota, pasa a ser amistoso y sigue la logica normal de entities.Proj."""
    if pr.friendly:
        Proj.update(pr, dt, w)
        return
    x0, y0 = pr.x, pr.y
    pr.x += pr.dx * pr.speed * dt
    pr.y += pr.dy * pr.speed * dt
    pr.spin += dt * 10
    pr.life -= dt
    pr.px = pr.py = None
    p = w.player
    if p.alive:
        d, _cx, _cy = seg_point_dist(x0, y0, pr.x, pr.y, p.x, p.y)
        if d < p.r + pr.r:
            if hasattr(p, "mirror_on") and p.mirror_on() and p.inv <= 0:
                p.reflect_proj(w, pr)
                return
            p.hurt(w, pr.dmg, pr.dx, pr.dy, getattr(pr, "owner", None))
            pr.alive = False
            return
    if pr.life <= 0:
        pr.alive = False


class FishShot(Proj):
    """Pez arrojado: vuela en ARCO (la sombra en el suelo marca por donde viene) y gira (volteo de pixel)."""
    FISHES = ("zf1", "zf2", "zf3", "zf5")

    def __init__(self, x, y, dx, dy, speed, dmg, life):
        super().__init__(x, y, dx, dy, speed, dmg, False, "fish", 9, life, h=30)
        self.life0 = life
        self.fid = random.choice(self.FISHES)

    def update(self, dt, w):
        k = 1 - max(0.0, self.life) / self.life0
        self.h = 22 + math.sin(min(1.0, k) * math.pi) * 70                  # parabola
        fly_shot(self, dt, w)
        if not self.alive:
            burst(w, self.x, self.y - 8, (150, 200, 240), 6, 90, 2, 0.35)

    def draw(self, s, ox, oy):
        from .icons import icon as icon_of
        x, y = self.x - ox, self.y - oy
        shadow(s, x - 7, y - 3, 14, 5)
        ic = icon_of(self.fid, 36)
        if ic is None:
            return
        ic = pygame.transform.flip(ic, self.dx < 0, int(self.spin) % 2 == 1)
        s.blit(ic, (round(x - ic.get_width() / 2) // 2 * 2, round(y - self.h - ic.get_height() / 2) // 2 * 2))


class WaterShot(Proj):
    """Gota del CHORRO de agua: si te moja, quedas lento un rato (Player.wet_t)."""

    def __init__(self, x, y, dx, dy, speed, dmg):
        super().__init__(x, y, dx, dy, speed, dmg, False, "water", 7, 0.85, h=34)
        self.sz = random.choice((4, 6, 6, 8))

    def update(self, dt, w):
        p = w.player
        fly_shot(self, dt, w)
        if not self.alive and not self.friendly:
            if p.alive and dist(self.x, self.y, p.x, p.y) < p.r + self.r + 10:
                if getattr(p, "wet_t", 0) <= 0:
                    w.fx.append(DmgText(p.x, p.y - 70, "¡Empapado!", False, (140, 200, 255)))
                p.wet_t = 1.8
            burst(w, self.x, self.y - self.h * 0.5, (150, 205, 250), 4, 80, 2, 0.3)

    def draw(self, s, ox, oy):
        x, y = round(self.x - ox) // 2 * 2, round(self.y - oy - self.h) // 2 * 2
        z = self.sz
        pygame.draw.rect(s, (20, 40, 70), (x - z // 2 - 2, y - z // 2 - 2, z + 4, z + 4))
        pygame.draw.rect(s, (90, 160, 230), (x - z // 2, y - z // 2, z, z))
        pygame.draw.rect(s, (210, 240, 255), (x - z // 2, y - z // 2, 2, 2))


# =====================================================================  EL CÍCLOPE
class Cyclops:
    kind = "ciclope"
    minion = False
    r = 30
    bossbar = "CÍCLOPE"

    @staticmethod
    def max_hp_value():
        """HOOK de balance: la mitad EXACTA de la vida de El Maldito Jefe, leida en vivo de entities.Boss.MAX_HP."""
        return float(Boss.MAX_HP) * HP_RATIO

    def __init__(self, water_xy, land_xy):
        self.wx, self.wy = water_xy                     # donde emerge (agua)
        self.lx, self.ly = land_xy                      # donde aterriza (orilla)
        self.x, self.y = self.wx, self.wy
        self.maxhp = self.hp = self.max_hp_value()
        self.alive = True
        self.dying = False
        self.immune = True                              # durante la entrada no recibe daño
        self.noclip = True
        self.state, self.st = "intro", 0.0
        self.intro_t = 0.0
        self.facing = -1 if land_xy[0] < water_xy[0] else 1
        self.dir = (0.0, 1.0)
        self.flash = 0.0
        self.stun = 0.0
        self.burn = self.burn_dps = 0.0
        self.slow_t = 0.0
        self.root_t = 0.0
        self.vx = self.vy = 0.0
        self.walk = 0.0
        self.prev = (self.x, self.y)
        self.z = 0.0                                    # altura del salto a la orilla
        self.rise = 0.0                                 # 0..1 cuanto asomo del agua
        self.vis_h = CYC_H
        self.hit_done = False
        self.n_shots = 0
        self.shot_t = 0.0
        self.landed = False

    # ---- contrato con el combate del jugador (hit_enemy, perks, mascotas)
    def phase2(self):
        return self.hp < self.maxhp * 0.5

    def ignite(self, dps, secs):
        self.burn_dps, self.burn = dps * 0.5, secs     # el agua lo protege: el fuego le hace la mitad

    def hurt(self, w, amount, crit, dx, dy):
        if self.immune or not self.alive:
            return
        self.hp -= amount
        self.flash = 0.12
        self.stun = 0.0                                 # no se lo puede aturdir con golpes comunes
        if self.state not in ("charge", "dazed"):
            self.vx, self.vy = dx * 40, dy * 40         # apenas lo mueven
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            on_death(w, self)

    # ---- bucle
    def update(self, dt, w):
        self.flash -= dt
        if self.state == "intro":
            self._intro(dt, w)
            return
        if not self.alive:
            return
        p = w.player
        if self.burn > 0:
            self.burn -= dt
            self.hp -= self.burn_dps * dt
            if random.random() < dt * 10:
                w.fx.append(Spark(self.x, self.y - 40, (255, 140, 40), 30, 0.4))
            if self.hp <= 0:
                self.hp = 0
                self.alive = False
                on_death(w, self)
                return
        self.slow_t -= dt
        if self.vx or self.vy:
            w.move(self, self.vx * dt, self.vy * dt)
            k_ = math.exp(-dt * 10)
            self.vx *= k_
            self.vy *= k_
            if abs(self.vx) + abs(self.vy) < 2:
                self.vx = self.vy = 0.0
        if not p.alive:
            return
        d = dist(self.x, self.y, p.x, p.y)
        nx, ny = norm(p.x - self.x, p.y - self.y)
        if self.state not in ("charge", "wind") and abs(nx) > 0.15:
            self.facing = 1 if nx > 0 else -1
        ph2 = self.phase2()
        spd = (92 if ph2 else 72) * (0.6 if self.slow_t > 0 else 1.0)
        self.st -= dt
        st = self.state
        if st == "idle":
            if d > 70:
                ox_, oy_ = self.x, self.y
                w.move(self, nx * spd * dt, ny * spd * dt)
                self.walk += dist(ox_, oy_, self.x, self.y) * 0.09
            if self.st <= 0:
                self.choose(w, p, d, nx, ny)
        elif st == "wind":                               # 1) EMBESTIDA: aviso
            if self.st <= 0:
                self.state, self.st = "charge", 0.85
                self.hit_done = False
                sfx("swing")
                w.game.shake(3, 0.15)
        elif st == "charge":
            x0, y0 = self.x, self.y
            sp_ = 400 if ph2 else 360
            w.move(self, self.dir[0] * sp_ * dt, self.dir[1] * sp_ * dt)
            if random.random() < dt * 30 and S.quality_k() > 0.4:
                w.fx.append(Puff(self.x - self.dir[0] * 24, self.y + random.uniform(-6, 6)))
            if not self.hit_done and dist(self.x, self.y, p.x, p.y) < self.r + p.r + 6:
                self.hit_done = True
                p.hurt(w, DMG["charge"], self.dir[0], self.dir[1], src=self)
                p.kvx, p.kvy = self.dir[0] * 520, self.dir[1] * 520
                w.game.shake(9, 0.3)
            if dist(x0, y0, self.x, self.y) < sp_ * dt * 0.3:                 # se dio contra algo: queda mareado
                self.state, self.st = "dazed", 1.1
                w.game.shake(10, 0.35)
                sfx("quake")
                w.fx.append(Ring(self.x + self.dir[0] * 30, self.y, 70, (255, 255, 255), 0.3, 4))
                for _ in range(int(12 * S.quality_k()) + 4):
                    w.fx.append(Debris(self.x + self.dir[0] * 30, self.y, 220))
                w.fx.append(DmgText(self.x, self.y - CYC_H - 8, "¡Mareado!", False, (255, 236, 150)))
            elif self.st <= 0:
                self.state, self.st = "idle", 0.7 if ph2 else 1.0
        elif st == "dazed":
            if self.st <= 0:
                self.state, self.st = "idle", 0.4
        elif st == "slam_w":                             # 5) PUÑETAZO AL SUELO: levanta los puños (aviso rojo)...
            if self.st <= 0:
                self.state, self.st = "slam", 0.4
                cx_, cy_ = self.x + self.facing * 30, self.y
                sfx("quake")
                w.game.shake(11, 0.3)
                w.fx.append(Ring(cx_, cy_, SLAM_R, (255, 236, 200), 0.35, 5))
                for _ in range(int(10 * S.quality_k()) + 4):
                    w.fx.append(Debris(cx_, cy_, 200))
                if dist(cx_, cy_, p.x, p.y) < SLAM_R + p.r:              # ...y los descarga: al que se quedo quieto
                    pn = norm(p.x - cx_, p.y - cy_)
                    p.hurt(w, DMG["slam"], pn[0], pn[1], src=self)
                    p.kvx, p.kvy = pn[0] * 480, pn[1] * 480
        elif st == "slam":
            if self.st <= 0:
                self.state, self.st = "idle", 0.5 if ph2 else 0.75
        elif st == "throw":                              # 2) LANZA PECES
            if self.st <= 0 and self.n_shots == 0:
                n = 5 if ph2 else 3
                base = math.atan2(p.y - self.y, p.x - self.x)
                for i in range(n):
                    a = base + (i - (n - 1) / 2.0) * 0.28
                    fd = max(120.0, min(420.0, d)) + random.uniform(-30, 30)
                    life = 0.95
                    w.projs.append(FishShot(self.x + self.facing * 30, self.y - 2, math.cos(a), math.sin(a), fd / life, DMG["fish"], life))
                    w.projs[-1].owner = self
                sfx("shoot")
                self.n_shots = n
                self.st = 0.45
            elif self.st <= 0:
                self.n_shots = 0
                self.state, self.st = "idle", 0.6 if ph2 else 0.9
        elif st == "spit":                               # 3) CHORRO DE AGUA
            if self.st <= 0 and self.n_shots == 0:
                self.n_shots, self.shot_t, self.st = 1, 0.0, 0.9
                sfx("splash")
            elif self.n_shots > 0:
                self.shot_t -= dt
                if self.shot_t <= 0:
                    self.shot_t = 0.055
                    a = math.atan2(self.dir[1], self.dir[0]) + random.uniform(-0.16, 0.16)
                    mx_, my_ = self.x + self.facing * 18, self.y
                    w.projs.append(WaterShot(mx_, my_, math.cos(a), math.sin(a), random.uniform(330, 390), DMG["spit"]))
                    w.projs[-1].owner = self
                    self.dir = norm(self.dir[0] * 0.9 + nx * 0.1, self.dir[1] * 0.9 + ny * 0.1)   # sigue un poco
                if self.st <= 0:
                    self.n_shots = 0
                    self.state, self.st = "idle", 0.6 if ph2 else 0.9
        elif st == "roar":                               # 4) GRITO
            if self.st <= 0 and self.n_shots == 0:
                self.n_shots = 1
                self.st = 0.6
                sfx("roar")
                w.game.shake(12, 0.55)
                w.game.pulse((255, 255, 255))
                for rr, life in ((ROAR_R, 0.45), (ROAR_R * 0.7, 0.35), (ROAR_R * 1.15, 0.55)):
                    w.fx.append(Ring(self.x, self.y - 40, rr, (220, 240, 255), life, 5))
                w.fx.append(Banner(self.x, self.y - CYC_H - 10, "¡¡GRRRAAAAHH!!", (255, 120, 90)))
                if dist(self.x, self.y, p.x, p.y) < ROAR_R + p.r:
                    pn = norm(p.x - self.x, p.y - self.y)
                    p.hurt(w, DMG["roar"], pn[0], pn[1], src=self)
                    p.kvx, p.kvy = pn[0] * 620, pn[1] * 620
                    p.stun_t = 0.8
                    w.fx.append(DmgText(p.x, p.y - 74, "¡Aturdido!", False, (255, 236, 150)))
            elif self.st <= 0:
                self.n_shots = 0
                self.state, self.st = "idle", 0.7 if ph2 else 1.0

    def choose(self, w, p, d, nx, ny):
        """Elige un ataque segun la distancia (y con mas furia en fase 2). Todos dejan un aviso claro."""
        self.dir = (nx, ny)
        if d < 140:
            opts = ["slam", "slam", "roar", "charge", "spit"]
        elif d < 340:
            opts = ["charge", "spit", "spit", "throw", "throw"]
        else:
            opts = ["throw", "throw", "charge"]
        st = random.choice(opts)
        self.n_shots = 0
        ph2 = self.phase2()
        if st == "charge":
            self.state, self.st = "wind", 0.65 if ph2 else 0.8
            self.facing = 1 if nx > 0 else -1
            w.fx.append(Warn(self.x, self.y, 46, self.st))
        elif st == "throw":
            self.state, self.st = "throw", 0.6
        elif st == "spit":
            self.state, self.st = "spit", 0.5
        elif st == "slam":
            self.state, self.st = "slam_w", 0.55 if ph2 else 0.7
            self.facing = 1 if nx > 0 else -1
            w.fx.append(Warn(self.x + self.facing * 30, self.y, SLAM_R, self.st))
        else:
            self.state, self.st = "roar", 0.85
            w.fx.append(Warn(self.x, self.y, ROAR_R, 0.85, (255, 70, 50)))
            w.fx.append(DmgText(self.x, self.y - CYC_H - 6, "!!", False, (255, 90, 70)))

    # ---- entrada dramatica: emerge del agua y salta a la orilla
    def _intro(self, dt, w):
        self.intro_t += dt
        t = self.intro_t
        g = w.game
        if t < 1.6:                                     # 1) burbujas y remolino
            if random.random() < dt * 30:
                burst(w, self.wx + random.uniform(-30, 30), self.wy + random.uniform(-6, 6), (190, 225, 255), 3, 80, 2, 0.4)
            g.shake(2 + 2 * t, 0.1)
        elif t < 3.0:                                   # 2) EMERGE (cascada de agua)
            if self.rise == 0.0:
                sfx("splash")
                sfx("boss")
                w.fx.append(Ring(self.wx, self.wy, 90, (210, 236, 255), 0.6, 5))
            self.rise = min(1.0, (t - 1.6) / 1.1)
            g.shake(6, 0.12)
            if random.random() < dt * 40:
                for _ in range(3):
                    sp = Spark(self.wx + random.uniform(-40, 40), self.wy - random.uniform(0, CYC_H * self.rise),
                               random.choice(((170, 215, 255), (230, 245, 255), (110, 170, 230))), 140, 0.6, 2)
                    w.fx.append(sp)
        elif t < 3.7:                                   # 3) SALTA a la orilla
            k = (t - 3.0) / 0.7
            self.rise = 1.0
            self.x = self.wx + (self.lx - self.wx) * k
            self.y = self.wy + (self.ly - self.wy) * k
            self.z = math.sin(k * math.pi) * 90
        elif not self.landed:                           # 4) ATERRIZA: temblor, ola, rugido
            self.landed = True
            self.x, self.y, self.z = self.lx, self.ly, 0.0
            self.noclip = False
            g.shake(14, 0.6)
            sfx("quake")
            sfx("roar")
            w.fx.append(Ring(self.x, self.y, 120, (210, 236, 255), 0.5, 6))
            for _ in range(int(20 * S.quality_k()) + 6):
                w.fx.append(Debris(self.x, self.y, 260, random.choice(((214, 196, 150), (180, 160, 120), (150, 205, 250)))))
            w.fx.append(Banner(self.x, self.y - CYC_H - 14, "¡EL CÍCLOPE!", (120, 200, 255)))
        elif t > 4.6:
            self.immune = False
            self.state, self.st = "idle", 0.8

    # ---- dibujo
    def pose_now(self):
        st = self.state
        if st == "intro":
            return ("roar" if self.landed or self.rise >= 1.0 else "idle"), 0
        if st == "idle":
            moving = dist(self.x, self.y, *self.prev) > 0.5
            return ("walk", int(self.walk) % 4) if moving else ("idle", 0)
        if st == "throw":
            return "throw", 0 if self.n_shots == 0 else 1
        if st == "spit":
            return "spit", 1 if self.n_shots > 0 else 0
        if st == "slam_w":
            return "throw", 0                                      # puños arriba
        if st == "slam":
            return "charge", 0                                     # puños abajo, contra el suelo
        return st, 0

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        pose, fr = self.pose_now()
        self.prev = (self.x, self.y)
        sp = cyclops_art(pose, fr, True)
        if self.facing < 0:
            sp = pygame.transform.flip(sp, True, False)
        if self.flash > 0:
            sp = white_of(sp)
        w_, h_ = sp.get_size()
        t = pygame.time.get_ticks() / 1000.0
        # telegrafos en el suelo (debajo del cuerpo)
        if self.state == "wind":
            k = 1 - max(0.0, self.st) / 0.8
            L = 330
            ex, ey = x + self.dir[0] * L, y + self.dir[1] * L
            lay = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.line(lay, (255, 60, 40, 70), (x, y), (ex, ey), 44)
            pygame.draw.line(lay, (255, 80, 50, 170), (x, y), (x + (ex - x) * k, y + (ey - y) * k), 10)
            s.blit(lay, (0, 0))
        elif self.state == "spit" and self.n_shots == 0:
            a0 = math.atan2(self.dir[1], self.dir[0])
            lay = pygame.Surface((W, H), pygame.SRCALPHA)
            pts = [(x, y)] + [(x + math.cos(a0 + da) * 300, y + math.sin(a0 + da) * 300) for da in (-0.2, 0.0, 0.2)]
            pygame.draw.polygon(lay, (90, 160, 255, 60 + int(40 * (0.5 + 0.5 * math.sin(t * 20)))), pts)
            s.blit(lay, (0, 0))
        if self.state == "intro" and not self.landed and self.intro_t < 3.0:
            # emergiendo: solo se ve lo que ya salio del agua (recorte en la linea de flotacion) + espuma
            vis = int(h_ * 0.78 * self.rise)
            if vis > 0:
                s.blit(sp, (x - w_ // 2, y - vis), (0, 0, w_, vis))
            for i in range(10):
                a_ = t * 3 + i * TAU / 10
                fx_, fy_ = round(x + math.cos(a_) * (34 + 8 * self.rise)) // 2 * 2, round(y + math.sin(a_) * 8) // 2 * 2
                pygame.draw.rect(s, (230, 245, 255), (fx_, fy_, 4, 2))
            return
        shadow(s, x - 48, y - 10, 96, 18, 120 if self.z < 20 else 70)
        sk = int(random.uniform(-2, 2)) if self.state in ("wind", "roar") and self.st > 0 else 0
        s.blit(sp, (round(x - w_ / 2 + sk) // 2 * 2, round(y - h_ + 4 - self.z) // 2 * 2))
        if self.state == "dazed":                                          # estrellitas
            for i in range(3):
                a_ = t * 5 + i * TAU / 3
                sx_, sy_ = int(x + math.cos(a_) * 22) // 2 * 2, int(y - h_ - 4 + math.sin(a_) * 6) // 2 * 2
                pygame.draw.rect(s, (255, 230, 90), (sx_ - 2, sy_, 6, 2))
                pygame.draw.rect(s, (255, 230, 90), (sx_, sy_ - 2, 2, 6))
        if self.state == "wind":
            ptext(s, "!", x, y - h_ - 26, (255, 80, 60), scale=4, center=True)
        elif self.state == "roar" and self.n_shots == 0:
            ptext(s, "!!", x, y - h_ - 26, (255, 80, 60), scale=4, center=True)
        self.vis_h = h_


def on_death(w, c):
    """Muerte del Cíclope: botin (XP, oro, 1 equipable sin legendarios) y cadaver persistente con el ojo."""
    g = w.game
    sfx("kill_big")
    sfx("roar")
    g.shake(12, 0.6)
    g.hitstop(0.12)
    w.fx.append(Ring(c.x, c.y - 30, 110, (255, 230, 150), 0.5, 6))
    for _ in range(int(18 * S.quality_k()) + 6):
        w.fx.append(Debris(c.x, c.y, 260, random.choice(((150, 205, 250), (88, 138, 124), (214, 196, 150)))))
    k = 8
    for _ in range(k):
        w.drops.append(Drop(c.x, c.y, "xp", XP_REWARD / float(k)))
    gold = random.randint(*GOLD_REWARD)
    for i in range(4):
        w.drops.append(Drop(c.x, c.y, "gold", gold // 4 + (1 if i < gold % 4 else 0)))
    item = roll_loot()
    if item:
        w.drops.append(Drop(c.x + c.facing * 30, c.y + 20, item))
    corpse = Corpse(c.x, c.y, c.facing)
    w.add(corpse) if hasattr(w, "add") else w.objs.append(corpse)
    G.flags["ojo_cadaver"] = [getattr(g, "zone_name", ""), round(c.x), round(c.y), c.facing]
    G.flags["ciclope_muerto"] = G.flags.get("ciclope_muerto", 0) + 1
    g.notify("¡Derrotaste al Cíclope! Acercate al cuerpo y apretá E para sacarle el ojo.", "zey")
    music("calma")
    try:
        G.save()
    except Exception:
        pass


def loot_pool(cls=None):
    """Equipables (arma / armadura / anillo) que puede soltar el Cíclope: de tu clase o de cualquiera, SIN
    calidad legendaria y sin cañas. (Filtro estricto: ningun 'legendario' entra nunca a la lista.)"""
    cls = cls or G.cls
    out = []
    for k, v in D.ITEMS.items():
        if D.slot_of(k) in ("w", "a", "r") and not D.is_rod(k) and v.get("r", "") != "legendario" \
                and v.get("c", "") in ("", cls):
            out.append(k)
    return out


LOOT_RARITY = (("", 25), ("raro", 50), ("epico", 25))      # peso por rareza (legendario: 0, excluido)


def roll_loot(rnd=random, cls=None):
    """1 equipable al azar del pool sin legendarios. Elige primero la rareza (LOOT_RARITY) y despues el objeto;
    si en esa rareza no hay nada para tu clase, cae a cualquiera del pool. Devuelve el id o None."""
    pool = loot_pool(cls)
    if not pool:
        return None
    tot = sum(wt for _, wt in LOOT_RARITY)
    r = rnd.uniform(0, tot)
    rar = LOOT_RARITY[-1][0]
    for name, wt in LOOT_RARITY:
        r -= wt
        if r <= 0:
            rar = name
            break
    sub = [k for k in pool if D.ITEMS[k].get("r", "") == rar] or pool
    pick = rnd.choice(sorted(sub))
    assert D.ITEMS[pick].get("r") != "legendario"                    # clamp de seguridad
    return pick


# =====================================================================  CADAVER (interactuable con E)
class Corpse(Obj):
    """Cuerpo del Cíclope tirado en la orilla. Mientras tenga el ojo: 'E: Extraer el Ojo de Cíclope'
    (no bloquea el botin: las monedas/objetos se juntan solos con el iman). Despues de sacarle el ojo queda
    CORPSE_FADE segundos con la cuenca vacia y se desvanece. Persistente: G.flags["ojo_cadaver"] (pescador.tick
    lo vuelve a poner si cargas la partida o volves a la zona antes de extraer el ojo)."""

    def __init__(self, x, y, facing=1, fresh=True):
        super().__init__(x, y, None, 0, self.prompt_txt, self.on_e, 95, name="Cíclope")
        self.facing = facing
        self.eye = True
        self.t = 0.0 if fresh else 1.0
        self.gone_t = None
        self.pull = 0.0                    # 0..1: el ojo estirandose fuera de la cuenca (extraccion)
        self.vis = lambda: self.gone_t is None or self.gone_t < CORPSE_FADE

    def prompt_txt(self):
        return "E: Extraer el Ojo de Cíclope" if self.eye else ""

    def on_e(self, g):
        if not self.eye:
            return None
        from . import pescador as PZ
        return PZ.extract_eye(g, self)

    def interact(self, game):
        return self.on_e(game)

    def update(self, dt, w):
        self.t += dt
        if self.gone_t is not None:
            self.gone_t += dt
        if self.eye and random.random() < dt * 1.5 and S.quality_k() > 0.4:   # gotea agua de mar
            w.fx.append(Spark(self.x + random.uniform(-40, 40), self.y - 8, (150, 200, 240), 20, 0.5, 2))

    def eye_pos(self):
        """Posicion (mundo) del ojo en el cadaver acostado: de aca sale volando durante la extraccion."""
        sp = corpse_art(True, 0.0)
        w_, h_ = sp.get_size()
        ex = 12 * PX - w_ // 2
        if self.facing < 0:
            ex = -ex
        return self.x + ex, self.y + 8 - h_ + 20 * PX

    def draw(self, s, ox, oy):
        x, y = self.x - ox, self.y - oy
        flip = self.facing < 0
        if self.t < 0.45:
            # CAIDA en 3 cuadros de pixel (sin rotar el sprite: nada de bordes borrosos): mareado de pie ->
            # de rodillas (se hunde) -> se desploma boca arriba
            st = cyclops_art("dazed", 0, True)
            if flip:
                st = pygame.transform.flip(st, True, False)
            w_, h_ = st.get_size()
            if self.t < 0.2:
                s.blit(st, (round(x - w_ / 2) // 2 * 2, round(y - h_ + 4) // 2 * 2))
                return
            cut = h_ - 20 * PX                                                  # de rodillas: sin las piernas
            s.blit(st, (round(x - w_ / 2) // 2 * 2, round(y - cut + 4) // 2 * 2), (0, 0, w_, cut))
            return
        sp = corpse_art(self.eye, getattr(self, "pull", 0.0))
        if flip:
            sp = pygame.transform.flip(sp, True, False)
        if self.gone_t is not None and self.gone_t > CORPSE_FADE - 3:
            sp = sp.copy()
            sp.set_alpha(int(255 * max(0.0, (CORPSE_FADE - self.gone_t) / 3.0)))
        w_, h_ = sp.get_size()
        shadow(s, x - w_ // 2 + 6, y - 14, w_ - 12, 22, 110)
        s.blit(sp, (round(x - w_ / 2) // 2 * 2, round(y - h_ + 8) // 2 * 2))
        if self.eye and getattr(self, "pull", 0.0) <= 0 and int(self.t * 2) % 2 == 0:   # destello: "aca hay algo"
            ex, ey = self.eye_pos()
            ex, ey = int(ex - ox) // 2 * 2, int(ey - oy - 18) // 2 * 2
            pygame.draw.rect(s, (255, 240, 170), (ex, ey - 2, 2, 6))
            pygame.draw.rect(s, (255, 240, 170), (ex - 2, ey, 6, 2))
