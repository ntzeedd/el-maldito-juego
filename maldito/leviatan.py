"""EL LEVIATAN ABISAL - jefe del mar (rework total, visual y mecanico).

ARTE (Ley de Pixeles): la cabeza se dibuja en la grilla de ARTE (136x100) y se amplia x PX, como todo el mundo;
los tentaculos son cadenas de segmentos con contorno, brillo y ventosas, y la zona del mar pasa por pixelate() igual
que el resto (nada queda fuera de la rejilla). Respira (filas de arte), sigue al heroe con las pupilas, parpadea,
abre la mandibula con dientes y la garganta se enciende antes de escupir, emerge y se hunde en el agua con espuma.

COMBATE (estilo Cuphead): nada es aleatorio-injusto. Cada ataque tiene un TELEGRAFO claro y un tiempo de reaccion fijo.
  - Tinta: abanicos apuntados y espirales de balas (bullet hell). Las PERLAS ROSAS se pueden DEVOLVER: pegales
    (cuerpo a cuerpo o con un proyectil) y vuelven a la cabeza con muchisimo daño.
  - Tentazo: carril rojo marcado -> el tentaculo cae a lo largo del carril. Despues queda TIRADO en la cubierta:
    pegarle hace daño al jefe (la via de los guerreros).
  - Barrido: franja marcada (mitad de arriba o de abajo de la cubierta) -> el tentaculo barre de lado a lado.
  - Onda expansiva: se hunde y sale un anillo de agua con un HUECO: hay que pararse en el hueco.
  - Mordisco: si te quedas pegado al frente de la cubierta, se lanza a morder esa franja (castiga el campeo).
  - Barriles explosivos: aparecen en la cubierta; E para levantar, E / ataque para lanzarlo a la cabeza: gran
    daño y lo deja MAREADO (recibe x1.5).
  - Fases 66% y 33%: te atrapa con un tentaculo gigante -> QTE de [Q]/[ESPACIO].

ENTRADA DEL QTE (el bug de Q/Espacio): el QTE ya no lee teclas desde un guion con esperas (a 120+ FPS se perdian
pulsaciones) ni compite con el heroe. Game.frame le entrega las teclas UNA vez por frame ANTES que a nadie
(feed), y despues las borra: ni la habilidad ni el ataque las ven. Ademas el heroe queda bloqueado durante el QTE.
"""
import math
import random
import pygame
from .core import *
from .state import G
from .settings import S
from .entities import Ring, Spark, DmgText, Banner, Impact, burst, deck_span, Boss

TAU = math.pi * 2
WATER_Y = 262                  # linea de agua donde emerge la cabeza (pantalla = mundo: la camara del mar es fija)
HEAD_X = 480
DECK_X, DECK_Y, DECK_L, DECK_H = 170, 288, 310, 118          # cubierta (arte de cubierta en pixeles de arte)
DECK_TOP, DECK_BOT = DECK_Y + 18, DECK_Y + DECK_H * PX - 18   # franja util de la cubierta (pantalla)
DECK_LX, DECK_RX = DECK_X + 30, DECK_X + DECK_L * PX - 70
OUT = (16, 10, 26)

# ---------------------------------------------------------------------  ARTE: TENTASS (rework v1.0.11)
# Concepto: un horror ABISAL colosal. Un manto-craneo altisimo y asimetrico que sale del agua como un arrecife vivo:
# piel negra-azulada con pliegues que suben hasta la punta, coronas de puas de hueso, ARPONES y un ancla rota
# clavados (barcos que ya se trago), grietas que brillan verde-abismo, percebes y cicatrices cosidas.
# La cara es un RACIMO DE OJOS: un ojo gigante con pupila de cabra que te sigue y seis ojos rojos chicos que
# parpadean cada uno a su ritmo. Abajo, en vez de mandibula, una BOCA DE LAMPREA: un anillo de carne con tres
# coronas de dientes ganchudos que se abre en circulo y deja ver la garganta encendida; ocho tentaculos chicos
# alrededor de la boca se retuercen todo el tiempo.
ART_W, ART_H = 136, 118
EYE_C = (68, 60)                                           # ojo gigante
EYES = (EYE_C,)
SMALL_EYES = ((42, 52), (94, 52), (34, 68), (102, 68), (50, 38), (86, 38), (58, 28), (78, 28))
MAW = (68, 96)                                             # centro de la boca de lamprea
_art = {}

BODY_T = ((8, 12, 18), (14, 22, 30), (20, 32, 42), (30, 46, 56), (42, 62, 72), (58, 84, 92))
FLESH = ((40, 10, 16), (72, 18, 26), (110, 30, 38), (150, 48, 54))
VEIN = (70, 255, 190)
BONE = ((150, 140, 120), (206, 196, 172), (240, 232, 210))
BAYER = ((0.0, 0.5), (0.75, 0.25))


def _half(y):
    """Media anchura del manto en la fila y (punta alta, hombros anchos, cara ancha abajo)."""
    if y < 6:
        return 0
    if y < 74:
        k = (y - 6) / 68.0
        return 6 + 60 * (k ** 0.62)
    return 66 - (y - 74) * 0.12


def _inside(x, y):
    lean = (y < 74) * (74 - y) * 0.10                       # la punta se tuerce hacia la izquierda
    return abs(x - 68 + lean) <= _half(y)


def body_art():
    if "body" in _art:
        return _art["body"]
    rnd = random.Random(1313)
    a = pygame.Surface((ART_W, ART_H), pygame.SRCALPHA)
    for y in range(ART_H):
        for x in range(ART_W):
            if not _inside(x, y):
                continue
            lean = (y < 74) * (74 - y) * 0.10
            hw = max(1.0, _half(y))
            nx = (x - 68 + lean) / hw                         # -1..1 a lo ancho
            ny = y / float(ART_H)
            dith = BAYER[y % 2][x % 2] * 0.14
            fold = 0.13 * math.sin(nx * 7.5 + y * 0.05)        # pliegues verticales que suben a la punta
            v = 0.70 - 0.62 * ny - 0.30 * nx + fold + dith
            if abs(nx) > 0.86:                                 # borde en sombra (volumen)
                v -= 0.22
            a.set_at((x, y), BODY_T[max(0, min(5, int(v * 6)))])
    # cara un poco mas clara alrededor de los ojos (frente del craneo)
    for y in range(40, 84):
        for x in range(26, 112):
            if _inside(x, y) and ((x - 68) / 44.0) ** 2 + ((y - 62) / 24.0) ** 2 < 1 and (x + y) % 2:
                c = a.get_at((x, y))
                a.set_at((x, y), shade(c, 8))
    # grietas bioluminiscentes: zigzag desde los ojos hacia arriba y hacia la boca
    for sx, sy, dx, n in ((60, 50, -1, 30), (76, 50, 1, 30), (54, 74, -1, 16), (82, 74, 1, 16), (68, 46, 0, 34)):
        x, y = sx, sy
        for i in range(n):
            y -= 1 if sy < 70 else -1
            x += dx * (1 if i % 3 == 0 else 0) + (rnd.choice((-1, 0, 1)) if dx == 0 else 0)
            if _inside(x, y) and _inside(x + 1, y):
                a.set_at((x, y), VEIN if i % 4 else (180, 255, 230))
                a.set_at((x + 1, y), (20, 90, 76))
    # percebes
    for _ in range(16):
        cx, cy = rnd.randrange(12, 124), rnd.randrange(14, 90)
        if not (_inside(cx - 2, cy) and _inside(cx + 2, cy)) or abs(cx - 68) < 30 and 40 < cy < 82:
            continue
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 1), (2, 1)):
            a.set_at((cx + dx, cy + dy), BONE[0] if (dx + dy) % 2 else BONE[1])
        a.set_at((cx, cy), (40, 36, 34))
    # cicatrices cosidas
    for sx, sy, ln in ((22, 72, 14), (100, 30, 12), (30, 30, 10)):
        for i in range(ln):
            x, y = sx + i, sy + i // 3
            if _inside(x, y):
                a.set_at((x, y), (96, 70, 74))
                if i % 3 == 1:
                    a.set_at((x, y - 1), (176, 160, 150)); a.set_at((x, y + 1), (176, 160, 150))
    # corona de PUAS de hueso (triangulos gruesos que salen del borde del manto, cada vez mas largas abajo)
    for y in range(12, 76, 7):
        for side in (-1, 1):
            lean = (74 - y) * 0.10
            ex = int(68 - lean + side * _half(y))
            ln = 4 + (y // 7) % 3 + (y > 40) * 2
            for i in range(ln):
                wd = max(0, 2 - i * 3 // ln)
                for k in range(-wd, wd + 1):
                    px_, py_ = ex + side * (i + 1), y - i + k
                    if 0 <= px_ < ART_W and 0 <= py_ < ART_H:
                        a.set_at((px_, py_), BONE[0] if k > 0 else (BONE[1] if i < ln - 2 else BONE[2]))
    for i in range(6):                                         # puas de la punta
        a.set_at((62 + i // 2, 6 - i), BONE[1 + (i > 3)])
    # ARPONES clavados (con soga) y un ANCLA rota: los barcos que ya hundio
    for hx, hy, ang, L in ((30, 40, -2.4, 18), (104, 24, -0.7, 16), (112, 58, -0.35, 14)):
        for i in range(L):
            x, y = int(hx + math.cos(ang) * i), int(hy + math.sin(ang) * i)
            if 0 <= x < ART_W and 0 <= y < ART_H:
                a.set_at((x, y), (110, 78, 44) if i % 4 else (70, 48, 28))
        a.set_at((hx, hy), (60, 40, 40))
        rx, ry = int(hx + math.cos(ang) * (L - 1)), int(hy + math.sin(ang) * (L - 1))
        for j in range(5):                                     # soga que cuelga
            if 0 <= rx < ART_W and 0 <= ry + j < ART_H:
                a.set_at((rx + (j % 2), ry + j), (196, 176, 120))
    ax, ay = 18, 54                                            # ancla oxidada clavada en el hombro izquierdo
    for i in range(10):
        a.set_at((ax + i // 3, ay + i), (120, 70, 46) if i % 2 else (160, 96, 60))
    for i in range(-3, 4):
        a.set_at((ax + 3 + i, ay + 10 - abs(i) // 2), (150, 90, 56))
    outline_art(a, OUT)
    _art["body"] = a
    return a


def body_flash():
    if "flash" not in _art:
        b = body_art().copy()
        for y in range(ART_H):
            for x in range(ART_W):
                c = b.get_at((x, y))
                if c[3] > 0:
                    b.set_at((x, y), (min(255, c[0] + 120), min(255, c[1] + 110), min(255, c[2] + 110), c[3]))
        _art["flash"] = b
    return _art["flash"]


def _big_eye(a, eyes, look, t):
    ex, ey = EYE_C
    if eyes == "closed":                                       # parpado pesado con pestañas de hueso
        pygame.draw.ellipse(a, BODY_T[3], (ex - 15, ey - 9, 30, 18))
        pygame.draw.line(a, OUT, (ex - 13, ey), (ex + 13, ey), 2)
        for i in range(-12, 13, 4):
            a.set_at((ex + i, ey + 2), BONE[1])
        return
    rage = eyes == "rage"
    pygame.draw.ellipse(a, BODY_T[0], (ex - 20, ey - 13, 40, 26))                  # cuenca hundida
    pygame.draw.ellipse(a, OUT, (ex - 16, ey - 10, 32, 20))
    pygame.draw.ellipse(a, (190, 170, 96) if not rage else (200, 120, 80), (ex - 15, ey - 9, 30, 18))     # escle amarillenta
    for vx, vy in ((-13, -2), (-12, 3), (12, -3), (13, 2), (-9, 6), (9, -6)):                            # venitas
        a.set_at((ex + vx, ey + vy), (150, 40, 40)); a.set_at((ex + vx + (1 if vx < 0 else -1), ey + vy), (150, 40, 40))
    irc = ((150, 20, 10), (230, 70, 20), (255, 170, 60)) if not rage else ((120, 0, 10), (220, 20, 20), (255, 90, 60))
    ix = ex + int(look * 2)
    pygame.draw.ellipse(a, irc[0], (ix - 9, ey - 8, 18, 16))
    pygame.draw.ellipse(a, irc[1], (ix - 7, ey - 6, 14, 12))
    pygame.draw.ellipse(a, irc[2], (ix - 4, ey - 3, 8, 5))
    if eyes == "dizzy":
        for i in range(-4, 5):
            a.set_at((ix + i, ey + i // 2), (20, 6, 10)); a.set_at((ix + i, ey - i // 2), (20, 6, 10))
    else:
        w_ = 3 if rage else 2                                  # pupila HORIZONTAL de cabra (se dilata con furia)
        pygame.draw.rect(a, (6, 2, 4), (ix - 6, ey - w_ // 2, 12, w_))
        a.set_at((ix - 3, ey - 4), (255, 250, 220)); a.set_at((ix - 2, ey - 4), (255, 250, 220))
    pygame.draw.line(a, BODY_T[1], (ex - 16, ey - 10), (ex + 16, ey - 10), 2)      # parpado de arriba que pesa


def _small_eyes(a, eyes, t, look=0):
    """Ocho ojos rojos alrededor del ojo gigante: cuenca hundida, iris que mira al heroe, cada uno parpadea a su ritmo."""
    for i, (ex, ey) in enumerate(SMALL_EYES):
        blink = (t * (0.7 + i * 0.13) + i * 0.37) % 1.0 < 0.07
        pygame.draw.ellipse(a, BODY_T[0], (ex - 4, ey - 3, 9, 6))              # cuenca
        if eyes == "closed" or blink:
            pygame.draw.line(a, OUT, (ex - 3, ey), (ex + 3, ey), 1)
            continue
        c = (255, 30, 30) if eyes == "rage" else (226, 46, 34)
        pygame.draw.ellipse(a, (40, 4, 8), (ex - 3, ey - 2, 7, 4))
        ix = ex + (1 if look > 0.7 else -1 if look < -0.7 else 0)
        a.set_at((ix, ey - 1), c); a.set_at((ix + 1, ey - 1), c); a.set_at((ix, ey), shade(c, -60)); a.set_at((ix + 1, ey), shade(c, -60))
        a.set_at((ix - 1, ey - 1), (255, 210, 180))


def _maw(a, mouth, charge, t):
    """Boca de lamprea: anillo de carne, tres coronas de dientes ganchudos hacia adentro, garganta encendida y
    ocho tentaculos chicos que se retuercen alrededor."""
    mx, my = MAW
    m = max(0.0, min(12.0, mouth))
    R = 9 + m * 1.1                                         # radio del anillo (se abre en circulo)
    for i in range(10):                                    # tentaculos de la boca (atras del anillo), gruesos
        ang = i * TAU / 10 + 0.2
        L = 16 + 5 * math.sin(t * 3 + i)
        x, y = mx + math.cos(ang) * (R + 1), my + math.sin(ang) * (R + 1) * 0.8
        for j in range(int(L)):
            ang2 = ang + math.sin(t * 4 + i * 1.7 + j * 0.4) * 0.35
            x += math.cos(ang2); y += math.sin(ang2) * 0.8
            c = BODY_T[4] if j < L * 0.6 else (130, 46, 64)
            if 0 <= int(x) < ART_W - 1 and 0 <= int(y) < ART_H - 1:
                a.set_at((int(x), int(y)), c)
                if j < L * 0.75:
                    a.set_at((int(x) + 1, int(y)), BODY_T[2])
                    a.set_at((int(x), int(y) + 1), OUT)
    pygame.draw.ellipse(a, OUT, (mx - R - 3, my - R * 0.8 - 3, R * 2 + 6, R * 1.6 + 6))
    pygame.draw.ellipse(a, FLESH[2], (mx - R - 2, my - R * 0.8 - 2, R * 2 + 4, R * 1.6 + 4))
    pygame.draw.ellipse(a, FLESH[3], (mx - R - 2, my - R * 0.8 - 2, R * 2 + 4, R * 0.8), 1)
    pygame.draw.ellipse(a, (12, 2, 6), (mx - R, my - R * 0.8, R * 2, R * 1.6))
    gc = (255, 60, 110) if charge else FLESH[1]
    gr = R * (0.45 if m > 2 else 0.25)
    pygame.draw.ellipse(a, gc, (mx - gr, my - gr * 0.8, gr * 2, gr * 1.6))
    if charge:
        pygame.draw.ellipse(a, (255, 210, 230), (mx - gr * 0.4, my - gr * 0.3, gr * 0.8, gr * 0.6))
    for ring, (rr, n) in enumerate(((R, 16), (R * 0.72, 12), (R * 0.48, 8))):     # tres coronas de dientes
        if m < 3 and ring > 0:
            break
        for i in range(n):
            ang = i * TAU / n + ring * 0.2
            bx, by = mx + math.cos(ang) * rr, my + math.sin(ang) * rr * 0.8
            tx, ty = mx + math.cos(ang + 0.25) * (rr - 3), my + math.sin(ang + 0.25) * (rr - 3) * 0.8   # gancho
            pygame.draw.line(a, BONE[1], (bx, by), (tx, ty), 1)
            a.set_at((int(tx), int(ty)), BONE[2])


def head_surface(mouth, eyes, look, breath, charge, flash, t=0.0):
    """Cabeza del frame en la grilla de arte, ampliada x PX.
    mouth 0..12 (apertura de la boca de lamprea) · eyes open/closed/rage/dizzy · look -2..2 (el ojo te sigue)
    breath 0..2 filas de inflado · charge garganta encendida · flash destello al recibir daño · t tiempo (animacion)."""
    a = (body_flash() if flash else body_art()).copy()
    _maw(a, mouth, charge, t)
    _small_eyes(a, eyes, t, look)
    _big_eye(a, eyes, look, t)
    if breath:
        a = pygame.transform.scale(a, (ART_W, ART_H + breath))
    return px_up(a)


# ---------------------------------------------------------------------  ARTE: tentaculos (cadena de segmentos)
T_DARK, T_BASE, T_LIGHT = (12, 20, 26), (28, 44, 54), (58, 86, 96)


def chain(x, y, a, seg, n, bend):
    """Puntos de un tentaculo: arranca en (x, y) con angulo a; bend(i) devuelve cuanto gira cada segmento."""
    pts = [(x, y)]
    for i in range(n):
        a += bend(i)
        x += math.cos(a) * seg
        y += math.sin(a) * seg
        pts.append((x, y))
    return pts


def _dense(pts, rs):
    """Interpola puntos para que los circulos se solapen (separacion <= 40% del radio): brazo CONTINUO, sin cuentas."""
    out = [(pts[0][0], pts[0][1], rs[0])]
    for i in range(1, len(pts)):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i]
        r0_, r1_ = rs[i - 1], rs[i]
        d = math.hypot(x1 - x0, y1 - y0)
        k = max(1, int(d / max(1.5, 0.4 * min(r0_, r1_))))
        for j in range(1, k + 1):
            t = j / float(k)
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r0_ + (r1_ - r0_) * t))
    return out


def draw_tentacle(s, pts, r0, r1, flash=False):
    """Brazo de Tentass por PASADAS: contorno -> sombra -> cuerpo -> franja de brillo -> grieta verde -> GANCHOS de
    hueso del lado de abajo (en vez de ventosas rosas) -> garra curva en la punta."""
    n = len(pts)
    rs = [r0 + (r1 - r0) * i / max(1, n - 1) for i in range(n)]
    dp = _dense(pts, rs)
    for x, y, r in dp:
        pygame.draw.circle(s, OUT, (int(x), int(y)), int(r) + 2)
    for x, y, r in dp:
        pygame.draw.circle(s, T_DARK, (int(x), int(y)), int(r))
    base = (220, 240, 240) if flash else T_BASE
    for x, y, r in dp:
        pygame.draw.circle(s, base, (int(x - r * 0.15), int(y - r * 0.2)), max(1, int(r * 0.72)))
    for x, y, r in dp:
        if r > 3:
            pygame.draw.circle(s, T_LIGHT, (int(x - r * 0.35), int(y - r * 0.42)), max(1, int(r * 0.24)))
    for i in range(0, len(dp), 7):                             # grieta bioluminiscente a lo largo
        x, y, r = dp[i]
        if r > 5:
            pygame.draw.rect(s, VEIN, (int(x) // 2 * 2, int(y) // 2 * 2, 2, 2))
    for i in range(1, n - 1, 2):                               # ganchos de hueso del lado de abajo
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]
        nx, ny = norm(-(y1 - y0), x1 - x0)
        if ny < 0:
            nx, ny = -nx, -ny
        r = rs[i]
        if r < 4:
            continue
        bx, by = pts[i][0] + nx * r * 0.8, pts[i][1] + ny * r * 0.8
        tx, ty = bx + nx * r * 0.45 + (x1 - x0) * 0.08, by + ny * r * 0.45 + (y1 - y0) * 0.08
        pygame.draw.line(s, OUT, (bx, by), (tx, ty), 4)
        pygame.draw.line(s, BONE[1], (bx, by), (tx, ty), 2)
    (xa, ya), (xb, yb) = pts[-2], pts[-1]                      # garra en la punta
    dx, dy = norm(xb - xa, yb - ya)
    tip = (xb + dx * 10 - dy * 4, yb + dy * 10 + dx * 4)
    pygame.draw.polygon(s, OUT, [(xb - dy * 4, yb + dx * 4), (xb + dy * 4, yb - dx * 4), tip], 0)
    pygame.draw.polygon(s, BONE[1], [(xb - dy * 2, yb + dx * 2), (xb + dy * 2, yb - dx * 2), tip], 0)


_tele = {}


def telegraph(s, x, y, w, h, k, col=(255, 60, 50)):
    """Zona de peligro: rayado diagonal en pixeles + borde + barra que se llena (k = 0..1 hasta el impacto)."""
    hot = int(k * 12) % 2 == 0 or k > 0.7
    key = (w, h, col, hot)
    srf = _tele.get(key)
    if srf is None:
        srf = pygame.Surface((w, h), pygame.SRCALPHA)
        srf.fill((*col, 60 if hot else 34))
        for i in range(-h, w, 14):
            for j in range(0, h, 2):
                xx = i + j
                if 0 <= xx < w - 1:
                    srf.fill((*col, 120 if hot else 70), (xx // 2 * 2, j, 4, 2))
        pygame.draw.rect(srf, (*shade(col, 40), 255 if hot else 170), (0, 0, w, h), 2)
        _tele[key] = srf
    s.blit(srf, (x, y))
    fill = int((w if w >= h else h) * min(1.0, k))
    if w >= h:
        pygame.draw.rect(s, (*shade(col, 40),), (x, y + h - 4, fill // 2 * 2, 4))
    else:
        pygame.draw.rect(s, (*shade(col, 40),), (x + w - 4, y, 4, fill // 2 * 2))


# ---------------------------------------------------------------------  PELIGROS (objetos independientes)
class InkShot:
    """Bala de tinta (magenta, con contorno) o PERLA rosa (devolvible). Plano del suelo como todos los proyectiles."""
    friendly = False
    parryable = False
    kind = "ink"
    h = 0.0

    def __init__(self, x, y, a, speed, dmg, pearl=False):
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * speed, math.sin(a) * speed
        self.dmg, self.pearl = dmg, pearl
        self.parryable = pearl
        self.r = 9 if pearl else 8
        self.alive = True
        self.back = False                 # devuelta hacia el jefe
        self.t = 0.0
        self.crit = False

    def parry(self, w):
        if self.back or not self.pearl:
            return
        self.back = True
        self.parryable = False
        a = math.atan2(WATER_Y - 30 - self.y, HEAD_X - self.x)
        self.vx, self.vy = math.cos(a) * 560, math.sin(a) * 560
        w.fx.append(Ring(self.x, self.y - 10, 40, (255, 150, 210), 0.25, 4))
        w.fx.append(DmgText(self.x, self.y - 34, "¡DEVUELTA!", False, (255, 150, 210)))
        burst(w, self.x, self.y - 10, (255, 170, 220), 10, 160, 3, 0.35)
        w.game.hitstop(0.06)
        sfx("crit")

    def update(self, dt, w):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        p = w.player
        if self.back:
            m = getattr(w, "monster", None)
            if m and dist(self.x, self.y, HEAD_X, WATER_Y - 30) < 60:
                self.alive = False
                m.take(w, 110 + G.damage() * 2.0, True, "¡PERLA!")
                burst(w, self.x, self.y - 20, (255, 170, 220), 18, 220, 3, 0.5)
            if self.y < -40:
                self.alive = False
            return
        if self.pearl:                                       # un proyectil del heroe la toca -> se devuelve
            for pr in w.projs:
                if (getattr(pr, "friendly", False) and getattr(pr, "alive", False) and getattr(pr, "z", 0) < 30
                        and dist(pr.x, pr.y, self.x, self.y) < self.r + getattr(pr, "r", 6) + 6):
                    pr.alive = False
                    self.parry(w)
                    return
        if p.alive and dist(self.x, self.y, p.x, p.y) < self.r + p.r:
            if p.inv <= 0:
                p.hurt(w, self.dmg, self.vx / 200.0, self.vy / 200.0)
                self.alive = False
                burst(w, self.x, self.y - 12, (200, 60, 170), 8, 120, 3, 0.3)
        if not (-60 < self.x < W + 60 and -60 < self.y < H + 60):
            self.alive = False

    def draw(self, s, ox, oy):
        x, y = int(self.x), int(self.y) - 12
        if self.pearl:
            pulse = 1 if int(self.t * 10) % 2 else 0
            pygame.draw.circle(s, OUT, (x, y), 11 + pulse)
            pygame.draw.circle(s, (255, 110, 180), (x, y), 9 + pulse)
            pygame.draw.circle(s, (255, 200, 230), (x - 3, y - 3), 4)
            pygame.draw.rect(s, (255, 255, 255), (x - 4, y - 5, 2, 2))
        else:
            pygame.draw.circle(s, OUT, (x, y), 10)
            pygame.draw.circle(s, (120, 30, 120), (x, y), 8)
            pygame.draw.circle(s, (220, 80, 200), (x - 1, y - 1), 5)
            pygame.draw.rect(s, (255, 190, 245), (x - 4, y - 4, 2, 2))
        k = int(self.t * 20) % 3                              # gotitas que deja atras
        pygame.draw.rect(s, (90, 20, 90), (int(self.x - self.vx * 0.05) // 2 * 2, int(self.y - self.vy * 0.05) - 12 + k, 4, 4))


class TentacleHit:
    """Punto golpeable de un tentaculo tirado en la cubierta (va en w.enemies): el daño pasa al jefe.
    Se coloca cada frame en el punto del tentaculo mas cercano al heroe."""
    kind = "tentaculo"
    minion = True
    r = 26
    vis_h = 30

    def __init__(self, monster, hz):
        self.m, self.hz = monster, hz
        self.x, self.y = hz.lx, DECK_TOP + 40
        self.alive = True
        self.dying = False

    def ignite(self, dps, secs):
        pass

    def hurt(self, w, amount, crit, dx, dy):
        self.hz.flash = 0.08
        self.m.take(w, amount * getattr(self, "mult", 0.9), crit, None)

    def update(self, dt, w):
        pass

    def draw(self, s, ox, oy):
        pass


class Slam:
    """TENTAZO vertical: carril marcado -> cae -> queda tirado (golpeable) -> se retira."""
    WARN, FALL, LIE, BACK = 0.85, 0.14, 1.7, 0.4

    def __init__(self, lx, warn=None, lie=None):
        self.lx = max(DECK_LX + 34, min(DECK_RX - 34, lx))
        self.t = 0.0
        self.warn = warn or self.WARN
        self.lie = lie or self.LIE
        self.hit_done = False
        self.target = None
        self.flash = 0.0
        self.alive = True

    def phase(self):
        t = self.t
        if t < self.warn:
            return "warn", t / self.warn
        t -= self.warn
        if t < self.FALL:
            return "fall", t / self.FALL
        t -= self.FALL
        if t < self.lie:
            return "lie", t / self.lie
        t -= self.lie
        if t < self.BACK:
            return "back", t / self.BACK
        return "done", 1.0

    def update(self, dt, w, m):
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        ph, k = self.phase()
        p = w.player
        if ph == "lie" and not self.hit_done:
            self.hit_done = True
            w.game.shake(9, 0.3)
            sfx("quake")
            for i in range(10):
                yy = DECK_TOP + i * (DECK_BOT - DECK_TOP) / 9.0
                burst(w, self.lx + random.uniform(-26, 26), yy, (170, 220, 255), 2, 140, 3, 0.4)
            w.fx.append(Ring(self.lx, DECK_BOT - 10, 60, (190, 230, 255), 0.3, 4))
            if abs(p.x - self.lx) < 32 + p.r and DECK_TOP - 20 < p.y < DECK_BOT + 20:
                p.hurt(w, m.dmg(30), 1 if p.x > self.lx else -1, 0)
            self.target = TentacleHit(m, self)
            w.enemies.append(self.target)
        if ph == "lie" and self.target:
            self.target.x = self.lx
            self.target.y = max(DECK_TOP + 10, min(DECK_BOT - 10, p.y))
        if ph in ("back", "done") and self.target:
            self.target.alive = False
            self.target = None
        if ph == "done":
            self.alive = False

    def on_top(self, p):
        """y-sort: mientras CAE viene desde arriba (tapa al heroe); tirado en la cubierta queda debajo."""
        return self.phase()[0] == "fall"

    def pts(self, t):
        ph, k = self.phase()
        bx, by = self.lx, WATER_Y + 4
        n, seg = 13, (DECK_BOT - 16 - WATER_Y) / 12.0              # la punta termina DENTRO de la cubierta
        if ph == "warn":                                      # alzado y enroscado (anticipacion), tiembla al final
            tr = math.sin(t * 40) * (2 if k > 0.6 else 0)
            return chain(bx + tr, by, -math.pi / 2, seg * 0.62, n, lambda i: -0.05 + (0.32 if i > 7 else 0.0) * (1 + k))
        if ph in ("fall", "back"):
            u = k if ph == "fall" else 1 - k
            a0 = -math.pi / 2 + u * math.pi                    # del cielo a la cubierta, como un martillo
            return chain(bx, by, a0, seg * (0.62 + 0.38 * u), n, lambda i: (1 - u) * 0.1)
        wob = lambda i: math.sin(t * 5 + i * 0.7) * 0.012 * i      # tirado: la punta se retuerce
        return chain(bx, by, math.pi / 2, seg, n, wob)

    def draw_under(self, s, t):
        ph, k = self.phase()
        if ph == "warn":
            telegraph(s, int(self.lx - 34) // 2 * 2, DECK_TOP - 14, 68, DECK_BOT - DECK_TOP + 28, k)

    def draw_over(self, s, t):
        ph, k = self.phase()
        if ph == "done":
            return
        draw_tentacle(s, self.pts(t), 20, 7, self.flash > 0)


class Sweep:
    """BARRIDO horizontal: franja marcada -> el tentaculo entra por la izquierda y barre hasta la derecha."""
    WARN, GO, BACK = 0.95, 0.5, 0.35

    def __init__(self, top):
        self.top = top
        self.cy = (DECK_TOP + 50) if top else (DECK_BOT - 50)
        self.t = 0.0
        self.alive = True
        self.hit = False

    def front(self):
        t = self.t - self.WARN
        if t < 0:
            return None
        if t < self.GO:
            return DECK_LX - 40 + (DECK_RX - DECK_LX + 120) * (t / self.GO)
        t -= self.GO
        if t < self.BACK:
            return DECK_RX + 80 - (DECK_RX - DECK_LX + 120) * (t / self.BACK)
        return "done"

    def update(self, dt, w, m):
        self.t += dt
        f = self.front()
        if f == "done":
            self.alive = False
            return
        p = w.player
        if f is not None and self.t - self.WARN < self.GO and not self.hit:
            if abs(p.y - self.cy) < 46 + p.r and p.x < f + 10:
                self.hit = True
                p.hurt(w, m.dmg(26), 1, 0)
            if int(self.t * 30) % 3 == 0:
                burst(w, f, self.cy, (180, 225, 255), 2, 100, 3, 0.3)

    def on_top(self, p):
        """y-sort: si el heroe esta mas arriba (detras) de la franja, el tentaculo pasa por delante suyo."""
        return p.y < self.cy

    def draw_under(self, s, t):
        if self.t < self.WARN:
            telegraph(s, DECK_LX - 20, int(self.cy - 46) // 2 * 2, DECK_RX - DECK_LX + 60, 92, self.t / self.WARN)

    def draw_over(self, s, t):
        f = self.front()
        if f is None or f == "done":
            if self.t < self.WARN:                             # asoma del agua por la izquierda
                k = self.t / self.WARN
                pts = chain(DECK_X - 10, self.cy + 30, -math.pi / 2 - 0.3, 14, 8, lambda i: 0.22 * k + math.sin(t * 9) * 0.03)
                draw_tentacle(s, pts, 16, 6)
            return
        bx, by = DECK_X - 30, self.cy
        n = 16
        seg = max(8.0, (f - bx) / n)
        pts = chain(bx, by, 0.0, seg, n, lambda i: math.sin(t * 12 + i * 0.6) * 0.03)
        draw_tentacle(s, pts, 19, 8)


class Lash:
    """LATIGAZO DE TENTACULO (#7): el tentaculo sale del agua, se enrosca hacia atras (telegrafo: zona de impacto
    marcada en la cubierta) y RESTALLA contra el barco. La garra queda CLAVADA en las tablas unos segundos: el
    tentaculo queda EXPUESTO (TentacleHit) y los personajes cuerpo a cuerpo pueden pegarle (el daño pasa al jefe).
    Despues lo arranca con astillas y vuelve al agua."""
    WARN, STRIKE, PULL = 0.8, 0.13, 0.42
    N = 14
    ZONE = 34                                  # radio del impacto

    def __init__(self, m, w, tx, ty, stuck=None):
        self.tx, self.ty = m.deck_spot(w, tx, ty)
        self.lx = self.tx                       # TentacleHit lo usa como posicion inicial
        side = random.choice((-1, 1))
        self.bx = max(210.0, min(750.0, self.tx + side * random.uniform(90, 170)))
        self.by = WATER_Y + 4
        self.side = 1 if self.tx >= self.bx else -1
        self.stuck = stuck if stuck is not None else (3.4, 3.0, 2.6)[m.phase - 1]
        self.t = 0.0
        self.flash = 0.0
        self.hit_done = False
        self.target = None
        self.alive = True

    def phase(self):
        t = self.t
        for name, d in (("warn", self.WARN), ("strike", self.STRIKE), ("stuck", self.stuck), ("pull", self.PULL)):
            if t < d:
                return name, t / d
            t -= d
        return "done", 1.0

    # ---- poses (todas con N+1 puntos para poder interpolar)
    def _raised(self, t, k=1.0):
        """Alzado y enroscado HACIA ATRAS (anticipacion del latigazo), tiembla al final del aviso."""
        tr = math.sin(t * 40) * (2 if k > 0.6 else 0)
        seg = (self.ty - self.by) / self.N * 0.55 + 6
        a0 = -math.pi / 2 - self.side * 0.25
        return chain(self.bx + tr, self.by, a0, seg, self.N,
                     lambda i: -self.side * (0.05 + (0.30 if i > 8 else 0.0) * (0.6 + 0.6 * k)))

    def _stuck(self, t, struggle=1.0):
        """Arco desde el agua (sobre la borda) hasta la garra CLAVADA en (tx, ty); el cuerpo se retuerce, la punta no."""
        bx, by, tx, ty = self.bx, self.by, self.tx, self.ty
        cx, cy = (bx + tx) / 2.0, by + (ty - by) * 0.3 - 46
        dx, dy = norm(tx - bx, ty - by)
        px_, py_ = -dy, dx
        out = []
        for i in range(self.N + 1):
            u = i / float(self.N)
            x = (1 - u) ** 2 * bx + 2 * (1 - u) * u * cx + u * u * tx
            y = (1 - u) ** 2 * by + 2 * (1 - u) * u * cy + u * u * ty
            wob = math.sin(math.pi * u) * math.sin(t * 7.0 + u * 6.0) * 5.0 * struggle
            out.append((x + px_ * wob, y + py_ * wob))
        return out

    def pts(self, t):
        ph, k = self.phase()
        if ph == "warn":
            return self._raised(t, k)
        if ph == "strike":
            u = k * k                                          # acelera: restallido
            a, b = self._raised(t, 1.0), self._stuck(t, 0.0)
            return [(a[i][0] + (b[i][0] - a[i][0]) * u, a[i][1] + (b[i][1] - a[i][1]) * u) for i in range(len(a))]
        if ph == "stuck":
            tug = 1.0 + (1.6 if k > 0.75 else 0.0)              # al final tironea mas (aviso de que se va)
            return self._stuck(t, tug)
        u = k                                                  # pull: lo arranca y se recoge al agua
        b = self._stuck(t, 1.0)
        return [(self.bx + (x - self.bx) * (1 - u), self.by + (y - self.by) * (1 - u) - math.sin(u * math.pi) * 30)
                for x, y in b]

    def _exposed_point(self, p):
        """Punto del tentaculo (sobre la cubierta) mas cercano al heroe: ahi se le pega."""
        best, bd = (self.tx, self.ty), 1e9
        for x, y in self._stuck(0.0, 0.0):
            if y < DECK_TOP:
                continue
            d = (x - p.x) ** 2 + (y - p.y) ** 2
            if d < bd:
                best, bd = (x, y), d
        return best

    def update(self, dt, w, m):
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        ph, k = self.phase()
        p = w.player
        if ph == "stuck" and not self.hit_done:
            self.hit_done = True
            w.game.shake(10, 0.32)
            w.game.hitstop(0.05)
            sfx("quake"); sfx("hit")
            for _ in range(14):                                # astillas de la cubierta
                burst(w, self.tx + random.uniform(-14, 14), self.ty, random.choice(((150, 104, 60), (214, 180, 130))),
                      1, 170, 3, 0.45)
            w.fx.append(Ring(self.tx, self.ty, 56, (255, 220, 160), 0.3, 4))
            if dist(p.x, p.y, self.tx, self.ty) < self.ZONE + p.r:
                p.hurt(w, m.dmg(28), (p.x - self.tx) / 30.0, (p.y - self.ty) / 30.0)
            w.fx.append(DmgText(self.tx, self.ty - 50, "¡Tentáculo enganchado!", False, (255, 220, 120)))
            self.target = TentacleHit(m, self)
            self.target.mult = 1.0                             # expuesto: daño completo al jefe
            w.enemies.append(self.target)
        if ph == "stuck" and self.target:
            self.target.x, self.target.y = self._exposed_point(p)
        if ph in ("pull", "done") and self.target:
            self.target.alive = False
            self.target = None
            sfx("swing")
            for _ in range(10):
                burst(w, self.tx + random.uniform(-10, 10), self.ty, (150, 104, 60), 1, 200, 3, 0.4)
        if ph == "done":
            self.alive = False

    def on_top(self, p):
        """y-sort: mientras restalla viene desde arriba (tapa al heroe); clavado queda en el piso de la cubierta."""
        return self.phase()[0] == "strike"

    def draw_under(self, s, t):
        ph, k = self.phase()
        x0, y0 = int(self.tx - self.ZONE) // 2 * 2, int(self.ty - self.ZONE) // 2 * 2
        if ph in ("warn", "strike"):
            telegraph(s, x0, y0, self.ZONE * 2, self.ZONE * 2, k if ph == "warn" else 1.0)
        elif ph in ("stuck", "pull"):                          # tablas rajadas alrededor de la garra
            cx, cy = int(self.tx) // 2 * 2, int(self.ty) // 2 * 2
            for i in range(6):
                a = i * TAU / 6 + 0.4
                ln = 10 + (i * 7) % 9
                for j in range(0, ln, 2):
                    pygame.draw.rect(s, (52, 32, 20), (int(cx + math.cos(a) * j) // 2 * 2, int(cy + math.sin(a) * j * 0.6) // 2 * 2, 2, 2))
            pygame.draw.rect(s, (30, 18, 12), (cx - 6, cy - 2, 12, 4))

    def draw_over(self, s, t):
        ph, k = self.phase()
        if ph == "done":
            return
        draw_tentacle(s, self.pts(t), 18, 6, self.flash > 0)
        if ph == "stuck" and self.target is not None:          # marca de "golpeable" donde le vas a pegar
            x, y = int(self.target.x) // 2 * 2, int(self.target.y) // 2 * 2
            on = int(t * 6) % 2 == 0
            col = (255, 230, 120) if on else (255, 170, 60)
            for dx, dy in ((-14, -14), (10, -14), (-14, 10), (10, 10)):
                pygame.draw.rect(s, col, (x + dx, y + dy, 4, 4))


class Wave:
    """ONDA EXPANSIVA con un HUECO: el anillo cruza toda la cubierta; solo el hueco es seguro."""
    def __init__(self, gap, speed=270.0, delay=0.0):
        self.gap, self.speed = gap, speed
        self.R = -speed * delay
        self.alive = True
        self.hit = False

    def update(self, dt, w, m):
        self.R += self.speed * dt
        if self.R > 720:
            self.alive = False
            return
        p = w.player
        if self.R > 0 and not self.hit:
            d = dist(p.x, p.y, HEAD_X, WATER_Y)
            ang = math.atan2(p.y - WATER_Y, p.x - HEAD_X)
            if abs(d - self.R) < 12 + p.r and abs(ang_diff(ang, self.gap)) > 0.30:
                self.hit = True
                p.hurt(w, m.dmg(22), *norm(p.x - HEAD_X, p.y - WATER_Y))

    def draw_under(self, s, t):
        pass

    def draw_over(self, s, t):
        if self.R <= 4:
            return
        R = self.R
        step = max(0.012, 5.0 / R)
        a = 0.0
        while a < math.pi:                                     # solo la mitad de abajo (hacia la cubierta)
            if abs(ang_diff(a, self.gap)) > 0.30:
                x = int(HEAD_X + math.cos(a) * R) // 2 * 2
                y = int(WATER_Y + math.sin(a) * R) // 2 * 2
                pygame.draw.rect(s, (40, 90, 150), (x - 4, y - 4, 8, 10))
                pygame.draw.rect(s, (236, 250, 255), (x - 3, y - 3, 6, 4))
                pygame.draw.rect(s, (120, 196, 236), (x - 3, y + 1, 6, 4))
                xi = int(HEAD_X + math.cos(a) * (R - 12)) // 2 * 2
                yi = int(WATER_Y + math.sin(a) * (R - 12)) // 2 * 2
                pygame.draw.rect(s, (150, 210, 240), (xi, yi, 4, 2))
            a += step
        # bordes del hueco marcados en dorado (se lee "por aca")
        for sgn in (-1, 1):
            a = self.gap + sgn * 0.30
            x, y = HEAD_X + math.cos(a) * R, WATER_Y + math.sin(a) * R
            pygame.draw.rect(s, (255, 220, 110), (int(x) // 2 * 2 - 3, int(y) // 2 * 2 - 3, 6, 6))


class Splash:
    """SALPICADURA DE TINTA en una ZONA MARCADA de la cubierta: circulo rojo que se va llenando (telegrafo) ->
    revienta un geiser de tinta (daño a quien quede adentro) -> queda una mancha que se seca. Siempre esquivable."""
    R = 38
    BURST = 0.4

    def __init__(self, x, y, warn=1.05):
        self.x, self.y = x, y
        self.warn = warn
        self.t = 0.0
        self.alive = True
        self.hit = False
        self.popped = False

    def update(self, dt, w, m):
        self.t += dt
        if self.t >= self.warn and not self.popped:
            self.popped = True
            sfx("hit")
            w.game.shake(3, 0.12)
            burst(w, self.x, self.y - 10, (90, 40, 130), 10, 160, 4, 0.5)
            burst(w, self.x, self.y - 10, (210, 120, 255), 6, 120, 3, 0.4)
            p = w.player
            if dist(p.x, p.y, self.x, self.y) < self.R + p.r and not self.hit:
                self.hit = True
                dx, dy = norm(p.x - self.x, p.y - self.y)
                p.hurt(w, m.dmg(24), dx, dy)
        if self.t > self.warn + self.BURST + 0.9:
            self.alive = False

    def on_top(self, p):
        return self.warn <= self.t < self.warn + self.BURST         # el geiser sube por delante del heroe

    def draw_under(self, s, t):
        x, y, R = int(self.x) // 2 * 2, int(self.y) // 2 * 2, self.R
        if self.t < self.warn:                                      # zona marcada: anillo de pixeles + relleno
            k = self.t / self.warn
            hot = int(k * 12) % 2 == 0 or k > 0.7
            key = ("spl", R, hot)
            srf = _tele.get(key)
            if srf is None:
                srf = pygame.Surface((R * 2 + 4, R + 4), pygame.SRCALPHA)
                pygame.draw.ellipse(srf, (255, 60, 50, 60 if hot else 34), (2, 2, R * 2, R))
                pygame.draw.ellipse(srf, (255, 120, 100, 255 if hot else 170), (2, 2, R * 2, R), 2)
                _tele[key] = srf
            s.blit(srf, (x - R - 2, y - R // 2 - 2))
            ir = max(2, int(R * k))
            pygame.draw.ellipse(s, (255, 90, 70), (x - ir, y - ir // 2, ir * 2, max(2, ir)), 2)
        else:                                                       # mancha de tinta que se va secando
            k = min(1.0, (self.t - self.warn) / (self.BURST + 0.9))
            r = int(R * (1.0 - 0.3 * k))
            pygame.draw.ellipse(s, (34, 16, 52), (x - r, y - r // 2, r * 2, r))
            pygame.draw.ellipse(s, (70, 34, 104), (x - r + 6, y - r // 2 + 3, r * 2 - 12, r - 6), 2)

    def draw_over(self, s, t):
        if not (self.warn <= self.t < self.warn + self.BURST):
            return
        k = (self.t - self.warn) / self.BURST
        hgt = int(70 * math.sin(k * math.pi))                        # geiser: sube y cae
        x, y = int(self.x) // 2 * 2, int(self.y) // 2 * 2
        for i in range(0, hgt, 4):
            wv = 10 + int(6 * math.sin(i * 0.3 + t * 20))
            pygame.draw.rect(s, (40, 18, 60), (x - wv, y - i - 4, wv * 2, 4))
            pygame.draw.rect(s, (150, 80, 210), (x - wv + 4, y - i - 4, 4, 2))
        for j in range(6):
            a = j * TAU / 6 + t * 3
            pygame.draw.rect(s, (200, 140, 255), ((x + int(math.cos(a) * 18)) // 2 * 2, (y - hgt + int(math.sin(a) * 8)) // 2 * 2, 4, 4))


class Bite:
    """MORDISCO al frente de la cubierta (castiga quedarse pegado a la cabeza)."""
    WARN, GO = 0.75, 0.3

    def __init__(self):
        self.t = 0.0
        self.alive = True
        self.hit = False

    def update(self, dt, w, m):
        self.t += dt
        if self.t > self.WARN + self.GO + 0.35:
            self.alive = False
        p = w.player
        if self.WARN <= self.t < self.WARN + self.GO and not self.hit:
            if p.y < DECK_TOP + 62 and 300 < p.x < 660:
                self.hit = True
                p.hurt(w, m.dmg(34), 0, 1)
                w.game.shake(8, 0.25)

    def lunge(self):
        if self.t < self.WARN:
            return -6 * (self.t / self.WARN)
        t = self.t - self.WARN
        if t < self.GO:
            return 70 * math.sin(t / self.GO * math.pi)
        return 0

    def draw_under(self, s, t):
        if self.t < self.WARN:
            telegraph(s, 300, DECK_TOP - 16, 360, 78, self.t / self.WARN)

    def draw_over(self, s, t):
        pass


# ---------------------------------------------------------------------  QTE (entrada aislada)
# teclas posibles del QTE (acciones remapeables). Cada agarre suma teclas nuevas: cada vez mas variado.
QTE_POOLS = (
    ("attack", "skill", "skill2", "interact"),
    ("attack", "skill", "skill2", "interact", "dash", "up", "down"),
    ("attack", "skill", "skill2", "interact", "dash", "up", "down", "left", "right"),
)
QTE_ACTS = QTE_POOLS[-1]


class LeviathanQTE:
    """Secuencia de teclas VARIADAS (ESPACIO, Q, X, E, SHIFT, W/A/S/D... segun como las tengas configuradas).
    Game.frame llama feed() una vez por frame ANTES que nadie y despues borra esas pulsaciones: nada se dispara por
    error (ni ataques, ni habilidades, ni el dash). El heroe queda bloqueado mientras dure."""
    def __init__(self, monster, n, window, level=0):
        self.m = monster
        acts = QTE_POOLS[max(0, min(level, len(QTE_POOLS) - 1))]
        self.seq = []
        for _ in range(max(1, n)):                           # nunca la misma tecla dos veces seguidas
            opts = [a for a in acts if not self.seq or a != self.seq[-1]]
            self.seq.append(random.choice(opts))
        self.i = 0
        self.window = window
        self.t = 0.0
        self.grace = 0.18
        self.intro = 1.1
        self.results = []
        self.flash = 0.0
        self.bad = 0.0
        self.active = True
        self.done_t = 0.0

    def label(self, act):
        return S.label(act).upper()

    def feed(self, w, inp):
        if not self.active or self.intro > 0 or self.grace > 0 or self.i >= len(self.seq):
            return
        want = self.seq[self.i]
        hits = [a for a in QTE_ACTS if inp.a_hit(a)]
        if want == "attack" and inp.clicks:
            hits.append("attack")
        if hits:
            self.resolve(w, want in hits)                     # la correcta (aunque se aprieten dos a la vez) = acierto

    def resolve(self, w, ok):
        p = w.player
        self.results.append(ok)
        if ok:
            self.flash = 0.25
            self.m.take(w, 55, True, None, qte=True)
            for _ in range(10):
                burst(w, 480 + random.uniform(-80, 80), DECK_TOP + 60, (255, 230, 150), 2, 200, 3, 0.4)
            w.game.shake(5, 0.15)
            sfx("crit")
        else:
            self.bad = 0.3
            pun = 12 * self.m.DIFF                          # castigo directo por tecla fallada (24; antes 120)
            p.hp = max(1, p.hp - pun)
            w.fx.append(DmgText(p.x, p.y - 40, pun, False, (255, 90, 90)))
            w.game.vignette()
            sfx("hurt")
        self.i += 1
        self.t = 0.0
        self.grace = 0.12
        if self.i >= len(self.seq):
            self.done_t = 0.9

    def update(self, dt, w):
        if not self.active:
            return
        self.flash = max(0.0, self.flash - dt)
        self.bad = max(0.0, self.bad - dt)
        if self.intro > 0:
            self.intro -= dt
            return
        if self.done_t > 0:
            self.done_t -= dt
            if self.done_t <= 0:
                self.finish(w)
            return
        if self.grace > 0:
            self.grace -= dt
            return
        self.t += dt
        if self.t >= self.window:
            self.resolve(w, False)

    def finish(self, w):
        self.active = False
        ok = all(self.results)
        if ok:
            self.m.take(w, 140, True, "¡TENTÁCULO CORTADO!", qte=True)
            self.m.daze = 2.2
            w.fx.append(Banner(480, DECK_TOP + 20, "¡PERFECTO!", (255, 220, 110)))
        else:
            fails = self.results.count(False)
            todo = [sid for sid in BREAK_ORDER if sid not in getattr(w, "broken", [])]
            n = min(len(todo), 1 + (fails * 2 > len(self.results)))      # mas de la mitad mal: arranca DOS pedazos
            for k in range(n):
                self.m.hazards.append(DeckBreak(todo[k], delay=k * 0.5))
            if n:
                w.fx.append(Banner(480, DECK_TOP + 20, "¡TENTASS DESTROZA EL BARCO!", (255, 110, 100)))
            else:
                w.fx.append(Banner(480, DECK_TOP + 20, "¡Te soltaste!", (200, 220, 255)))
        w.player.locked = False
        self.m.qte = None
        self.m.rest = self.m.REST_AFTER_GRAB                # RESPIRO: unos segundos sin ataques tras soltarte

    def _reach(self):
        k = min(1.0, (1.1 - self.intro) / 0.5) if self.intro > 0 else 1.0
        if self.done_t > 0:
            k = self.done_t / 0.9
        return max(0.0, k)

    def _arm(self, p, t):
        """Puntos del brazo: sale del agua por babor (izquierda) y llega justo hasta el heroe (no cruza el barco)."""
        k = self._reach()
        sx, sy = DECK_X - 24, max(DECK_TOP + 20, min(DECK_BOT - 20, p.y - 10))
        tx, ty = p.x, p.y - 16
        d = max(40.0, dist(sx, sy, tx, ty))
        n = 14
        a0 = math.atan2(ty - sy, tx - sx)
        return chain(sx, sy, a0, d * k / (n - 1) + 0.5, n, lambda i: math.sin(t * 6 + i * 0.6) * 0.025)

    def draw_world(self, s, t, p):
        """Brazo del tentaculo gigante (debajo del heroe) + tajos que vas haciendo."""
        pts = self._arm(p, t)
        draw_tentacle(s, pts, 28, 12, self.flash > 0)
        for j, ok in enumerate(self.results):                  # tajos hechos, a lo largo del brazo
            if ok and len(pts) > 3:
                x, y = pts[min(len(pts) - 2, 2 + j * 2)]
                pygame.draw.line(s, (255, 240, 200), (int(x) - 12, int(y) - 14), (int(x) + 12, int(y) + 14), 4)

    def draw_coil(self, s, t, p):
        """La punta ENVUELVE al heroe: dos vueltas que pasan por DELANTE de su cuerpo (se dibuja despues de el)."""
        if self._reach() < 0.95:
            return
        for j, yy in enumerate((p.y - 30, p.y - 14)):
            wob = math.sin(t * 7 + j) * 2
            pts = [(p.x - 16 + i * 4, yy + wob + math.sin(i * 0.9 + t * 5) * 2) for i in range(9)]
            draw_tentacle(s, pts, 8, 6, self.flash > 0)

    def draw_ui(self, s):
        if not self.active:
            return
        cx, cy = W // 2, 150
        if self.intro > 0:
            text(s, "¡TENTASS ATRAPA EL BARCO!", cx, cy - 10, 30, (255, 120, 110), center=True, outline=True, bold=True)
            text(s, "Preparate: presioná las teclas que aparezcan", cx, cy + 30, 17, (230, 230, 240), center=True, outline=True)
            return
        if self.i >= len(self.seq):
            ok = all(self.results)
            text(s, "¡PERFECTO!" if ok else "¡Liberado!", cx, cy, 34, (255, 220, 110) if ok else (200, 220, 255), center=True, outline=True, bold=True)
            return
        act = self.seq[self.i]
        lab = self.label(act)
        bw = max(80, 22 * len(lab) + 40)
        dx = int(math.sin(self.bad * 60) * 6) if self.bad > 0 else 0
        x, y = cx - bw // 2 + dx, cy - 30
        pygame.draw.rect(s, (8, 6, 12), (x - 4, y - 4, bw + 8, 72), border_radius=10)
        face = (255, 228, 140) if self.flash > 0 else ((255, 120, 110) if self.bad > 0 else (236, 230, 214))
        pygame.draw.rect(s, (60, 54, 70), (x, y + 6, bw, 60), border_radius=8)       # tecla en relieve
        pygame.draw.rect(s, face, (x, y, bw, 58), border_radius=8)
        pygame.draw.rect(s, (255, 255, 255), (x + 6, y + 4, bw - 12, 6), border_radius=3)
        text(s, lab, cx + dx, y + 12, 32, (30, 24, 36), center=True, shadow=False, bold=True)
        k = 1 - (self.t / self.window if self.grace <= 0 else 0)          # tiempo restante (barra de pixeles)
        tw = 220
        pygame.draw.rect(s, (8, 6, 12), (cx - tw // 2 - 2, y + 76, tw + 4, 10))
        pygame.draw.rect(s, (255, 90, 70) if k < 0.35 else (255, 210, 90), (cx - tw // 2, y + 78, int(tw * k) // 2 * 2, 6))
        text(s, "¡CORTÁ EL TENTÁCULO!", cx, y + 92, 18, (255, 220, 160), center=True, outline=True, bold=True)
        for j in range(len(self.seq)):                          # progreso
            c = (60, 64, 80) if j >= len(self.results) else ((120, 230, 110) if self.results[j] else (230, 80, 70))
            pygame.draw.rect(s, (8, 6, 12), (cx - len(self.seq) * 9 + j * 18, y + 116, 12, 12))
            pygame.draw.rect(s, c, (cx - len(self.seq) * 9 + j * 18 + 2, y + 118, 8, 8))


# ---------------------------------------------------------------------  CUBIERTA QUE SE ROMPE (QTE fallado)
# Si fallas las teclas cuando Tentass atrapa el barco, ARRANCA un pedazo de la cubierta: queda agua en su lugar y ya
# no se puede pisar. Cada pedazo achica el espacio para esquivar (estilo Cuphead: cada error se paga caro).
# Rectangulos en PANTALLA (la camara del mar es fija). El centro (270..660 x 344..468) nunca se rompe.
SECTIONS = {
    "proa": ("la PROA", (660, 280, 150, 262), "right"),
    "popa": ("la POPA", (150, 280, 120, 262), "left"),
    "babor_d": ("la borda de BABOR", (465, 280, 195, 64), "top"),
    "estribor_i": ("la borda de ESTRIBOR", (270, 468, 195, 74), "bottom"),
    "babor_i": ("la borda de BABOR", (270, 280, 195, 64), "top"),
    "estribor_d": ("la borda de ESTRIBOR", (465, 468, 195, 74), "bottom"),
}
BREAK_ORDER = ("proa", "popa", "babor_d", "estribor_i", "babor_i", "estribor_d")


def in_section(sid, x, y, r=0):
    sx, sy, sw, sh = SECTIONS[sid][1]
    return sx - r < x < sx + sw + r and sy - r < y < sy + sh + r


class DeckBreak:
    """Un tentaculo gigante cae sobre una seccion del barco y la ARRANCA: aviso rojo (0.7 s) -> golpe -> astillas,
    tablas volando, salpicadura y temblor. Si el heroe esta encima: daño fuerte y lo tira al centro."""
    WARN, GO = 0.7, 0.22

    def __init__(self, sid, delay=0.0):
        self.sid = sid
        self.t = -delay
        self.alive = True
        self.done = False

    def _path(self, k):
        sx, sy, sw, sh = SECTIONS[self.sid][1]
        side = SECTIONS[self.sid][2]
        cx, cy = sx + sw / 2, sy + sh / 2
        start = {"right": (W + 40, cy - 60), "left": (-40, cy - 60), "top": (cx, WATER_Y + 10), "bottom": (cx, H + 40)}[side]
        ex, ey = start[0] + (cx - start[0]) * k, start[1] + (cy - start[1]) * k
        n = 12
        return [(start[0] + (ex - start[0]) * i / n + math.sin(i * 0.8) * 10 * (1 - k), start[1] + (ey - start[1]) * i / n)
                for i in range(n + 1)]

    def update(self, dt, w, m):
        self.t += dt
        if self.t >= self.WARN + self.GO and not self.done:
            self.done = True
            w.break_section(self.sid)
        if self.t > self.WARN + self.GO + 0.6:
            self.alive = False

    def draw_under(self, s, t):
        if 0 <= self.t < self.WARN:
            sx, sy, sw, sh = SECTIONS[self.sid][1]
            x0, y0 = max(sx, DECK_X), max(sy, DECK_Y)
            x1, y1 = min(sx + sw, DECK_X + DECK_L * PX), min(sy + sh, DECK_Y + DECK_H * PX)
            telegraph(s, x0, y0, x1 - x0, y1 - y0, self.t / self.WARN)

    def draw_over(self, s, t):
        if self.t < self.WARN * 0.4:
            return
        if self.t < self.WARN:
            k = 0.35 * (self.t - self.WARN * 0.4) / (self.WARN * 0.6)
        elif self.t < self.WARN + self.GO:
            k = 0.35 + 0.65 * (self.t - self.WARN) / self.GO
        else:
            k = max(0.0, 1.0 - (self.t - self.WARN - self.GO) / 0.6)
        if k > 0.02:
            draw_tentacle(s, self._path(k), 26, 12)


def draw_broken(s, sid, t):
    """Hueco en la cubierta: agua (alineada con el mar) + tablas astilladas en el borde que queda."""
    sx, sy, sw, sh = SECTIONS[sid][1]
    side = SECTIONS[sid][2]
    key = ("hole", sw, sh)
    tmp = _tele.get(key)
    if tmp is None:
        tmp = _tele[key] = pygame.Surface((sw, sh)).convert() if pygame.display.get_surface() else pygame.Surface((sw, sh))
    draw_water(tmp, sx, sy, t)
    s.blit(tmp, (sx, sy))
    rnd = random.Random(hash(sid) & 0xffff)
    if side in ("left", "right"):                             # borde vertical que queda (tablas rotas hacia el agua)
        ex = sx + sw if side == "left" else sx
        d = -1 if side == "right" else 1
        for y in range(max(sy, DECK_Y + 6), min(sy + sh, DECK_Y + DECK_H * PX - 6), 6):
            ln = rnd.randrange(4, 20)
            x0 = ex if d > 0 else ex - ln
            pygame.draw.rect(s, (40, 24, 14), (x0 - 2, y - 2, ln + 4, 6))
            pygame.draw.rect(s, (150, 104, 60) if (y // 6) % 2 else (120, 82, 46), (x0, y, ln, 2))
            tip = ex + d * ln
            pygame.draw.rect(s, (214, 180, 130), (tip - (2 if d > 0 else 0), y, 2, 2))
    else:                                                     # borde horizontal
        ey = sy + sh if side == "top" else sy
        d = -1 if side == "bottom" else 1
        for x in range(sx, sx + sw, 6):
            ln = rnd.randrange(4, 16)
            y0 = ey if d > 0 else ey - ln
            pygame.draw.rect(s, (40, 24, 14), (x - 2, y0 - 2, 6, ln + 4))
            pygame.draw.rect(s, (150, 104, 60) if (x // 6) % 2 else (120, 82, 46), (x, y0, 2, ln))
            tip = ey + d * ln
            pygame.draw.rect(s, (214, 180, 130), (x, tip - (2 if d > 0 else 0), 2, 2))
    k = int(t * 5) % 3                                        # espuma en el hueco
    for i in range(0, sw, 14):
        pygame.draw.rect(s, (220, 240, 250), (sx + i + k * 2, sy + 4 + (i // 14 % 3) * 20, 8, 2))


# ---------------------------------------------------------------------  BARRILES EXPLOSIVOS
_barrel = {}


def barrel_sprite():
    if "b" not in _barrel:
        a = pygame.Surface((12, 14), pygame.SRCALPHA)
        for y in range(14):
            for x in range(1, 11):
                c = (150, 96, 54) if x not in (1, 10) else (104, 66, 38)
                if y in (2, 11):
                    c = (120, 124, 132)
                elif 5 <= y <= 8:
                    c = (200, 40, 34) if x not in (1, 10) else (150, 30, 26)
                a.set_at((x, y), c)
        for x in (4, 7):
            a.set_at((x, 6), (255, 230, 120)); a.set_at((x, 7), (255, 230, 120))
        pygame.draw.rect(a, (60, 50, 40), (5, 0, 2, 1))
        outline_art(a, OUT)
        _barrel["b"] = px_up(a)
    return _barrel["b"]


class ThrownBarrel:
    """Barril lanzado en arco hasta la cabeza: explosion enorme + MAREO."""
    def __init__(self, x, y):
        self.x0, self.y0 = x, y
        self.t = 0.0
        self.T = 0.7
        self.alive = True
        self.x, self.y = x, y

    def update(self, dt, w, m):
        self.t += dt
        k = min(1.0, self.t / self.T)
        self.x = self.x0 + (HEAD_X - self.x0) * k
        self.y = self.y0 + (WATER_Y - 40 - self.y0) * k - math.sin(k * math.pi) * 120
        if k >= 1.0:
            self.alive = False
            if m.sink > 0.5:                                   # se habia hundido: explota en el agua
                w.fx.append(Ring(self.x, self.y, 70, (255, 160, 60), 0.4, 6))
                w.fx.append(DmgText(self.x, self.y - 30, "¡Fallaste! Estaba sumergido", False, (200, 210, 230)))
                return
            w.fx.append(Ring(self.x, self.y, 120, (255, 170, 60), 0.45, 8))
            w.fx.append(Ring(self.x, self.y, 70, (255, 240, 180), 0.3, 4))
            burst(w, self.x, self.y, (255, 160, 60), 30, 260, 4, 0.7)
            w.game.shake(12, 0.4)
            w.game.hitstop(0.1)
            sfx("boss")
            m.take(w, 170 + G.damage() * 2.5, True, "¡BOOM!")
            m.daze = 2.6
            w.fx.append(Banner(HEAD_X, WATER_Y - 150, "¡MAREADO!", (255, 210, 90)))

    def draw_under(self, s, t):
        pass

    def draw_over(self, s, t):
        b = barrel_sprite()
        r = pygame.transform.rotate(b, int(self.t * 720) // 90 * 90)
        s.blit(r, (int(self.x) - r.get_width() // 2, int(self.y) - r.get_height() // 2))


# =====================================================================  EL JEFE
class SeaMonster:
    """El Leviatan Abisal. Este objeto es la CABEZA (hitbox en la linea de agua). Esta en w.enemies para que todas
    las armas lo encuentren, pero se dibuja desde Sea (detras de la cubierta) con draw_back/draw_front."""
    r = 74
    kind = "kraken"
    minion = False
    vis_h = 120
    # VIDA = la de EL MALDITO (entities.Boss.MAX_HP, 3200), leida de ahi mismo: sin multiplicadores (antes 32000 y
    # despues 8000). El daño sigue con DIFF = 2.0 (tentazo 57 en fase 1 / 66 en fase 3, tinta 29, QTE fallado 24).
    DIFF = 2.0                        # multiplicador de TODO su daño (dmg() y el castigo del QTE fallado)

    def __init__(self, x=HEAD_X, y=WATER_Y - 30):
        self.x, self.y = x, y
        self.maxhp = self.hp = float(Boss.MAX_HP)    # misma vida maxima que El Maldito
        self.grabs = 0                         # agarres del barco ya hechos (QTE) -> ver GRAB_AT
        self.alive = True
        self.dying = False
        self.die_t = 0.0
        self.phase = 1
        self.t = 0.0
        self.flash = 0.0
        self.sink = 1.0                  # 1 = bajo el agua, 0 = emergido
        self.sink_to = 0.0
        self.mouth = 0.0
        self.mouth_to = 0.0
        self.charge = False
        self.eyes = "open"
        self.blink = 3.0
        self.daze = 0.0
        self.hazards = []
        self.act = None
        self.wait = 0.0
        self.gap = 2.6                   # intro
        self.queue = []
        self.qte = None
        self.qte_pending = []
        self.camp_t = 0.0
        self.intro = True
        self.roared = False
        self.burn = 0.0
        self.rest = 0.0                       # respiro tras un agarre (no ataca)
        self.grab_cd = 0.0                    # tiempo minimo entre agarres
        self.sub_t = 0.0                      # aviso "Sumergido" (sin spam)

    @property
    def immune(self):
        """No recibe daño (y la barra lo dice): emergiendo, hundido o mientras te tiene atrapado."""
        return self.intro or self.qte is not None or self.sink > 0.6

    # ---- daño
    def ignite(self, dps, secs):
        self.burn = max(self.burn, secs)

    # FASES por vida: 1 = 100-66 %, 2 = 66-33 %, 3 = 33-0 %. El AGARRE (QTE) es el golpe de entrada a cada fase
    # nueva: uno solo por fase, nunca dos seguidos (si un golpe enorme salta dos fases, hay un unico agarre),
    # con GRAB_GAP s minimos entre agarres y REST_AFTER_GRAB s de respiro despues.
    GRAB_AT = (0.66, 0.33)
    QTE_KEYS = ((5, 0.6), (6, 0.5))           # (teclas, segundos por tecla): reaccion MAS CORTA (antes 1.1 / 0.95)
    GRAB_GAP = 14.0
    REST_AFTER_GRAB = 3.0
    PHASE_NAMES = {2: "FASE 2: ¡Tentass se enfurece!", 3: "FASE 3: ¡Furia del abismo!"}

    def dmg(self, base):
        return base * (1.1 + 0.16 * (self.phase - 1)) * self.DIFF

    def hurt(self, w, amount, crit, dx, dy):
        self.take(w, amount, crit, None)

    def take(self, w, amount, crit, label, qte=False):
        if self.dying or (self.qte is not None and not qte):
            return
        if self.sink > 0.6 and not qte:
            if self.sub_t <= 0:                                  # siempre se avisa (sin spamear)
                self.sub_t = 0.8
                w.fx.append(DmgText(self.x, self.y - 40, "Sumergido: sin daño", False, (160, 190, 220)))
            return
        if self.daze > 0:
            amount *= 1.5
        self.hp -= amount
        self.flash = 0.08
        if label:
            w.fx.append(DmgText(self.x, self.y - 120, label, False, (255, 220, 120)))
        w.fx.append(DmgText(self.x + random.uniform(-40, 40), self.y - 90, amount, crit))
        new = 1 if self.hp > self.maxhp * 0.66 else 2 if self.hp > self.maxhp * 0.33 else 3
        crossed = self.grabs
        while crossed < len(self.GRAB_AT) and self.hp > 0 and self.hp < self.maxhp * self.GRAB_AT[crossed]:
            crossed += 1
        if crossed > self.grabs:                                 # UN solo agarre aunque se crucen dos umbrales
            if not self.qte_pending and self.qte is None:
                self.qte_pending.append(crossed - 1)
            self.grabs = crossed
        if new > self.phase and self.hp > 0:
            self.phase = new
            self.queue = []                                      # el repertorio cambia ya mismo
            w.fx.append(Banner(HEAD_X, WATER_Y - 170, self.PHASE_NAMES[new], (255, 120, 140) if new == 3 else (255, 200, 120)))
            w.game.shake(8, 0.4)
            if new == 3:
                self.eyes = "rage"
        if self.hp <= 0 and not self.dying:
            self.hp = 0
            self.dying = True
            self.alive = False
            self.hazards = []
            for e in w.enemies:
                if isinstance(e, TentacleHit):
                    e.alive = False
            w.projs = [p for p in w.projs if not isinstance(p, InkShot)]
            self.qte = None
            w.player.locked = False
            w.game.story.sea_won(self)

    # ---- IA: corutinas de ataque (yield = segundos de espera)
    # Repertorio por fase (ademas del AGARRE al entrar a la fase 2 y a la 3):
    #   golpe telegrafiado (tentazo en carril / barrido de franja), proyectiles de tinta (abanico / espiral, con perlas
    #   devolvibles), zonas marcadas en la cubierta (salpicaduras), onda con hueco. Fase 2 = mas cadencia y combos;
    #   fase 3 = todo combinado y casi sin pausa entre ataques.
    def patterns(self):
        if self.phase == 1:
            return [self.a_fan, self.a_slam, self.a_lash, self.a_sweep, self.a_fan, self.a_wave, self.a_slam]
        if self.phase == 2:
            return [self.a_spiral, self.a_lash, self.a_splash, self.a_slam2, self.a_sweep_fan, self.a_wave, self.a_lash2, self.a_splash]
        return [self.a_spiral_slam, self.a_lash2, self.a_splash_rain, self.a_sweep_fan, self.a_wave2, self.a_slam3, self.a_lash_fan,
                self.a_splash]

    def deck_spot(self, w, x, y):
        """Punto PISABLE de la cubierta lo mas cerca posible de (x, y) (nunca sobre un pedazo arrancado)."""
        broken = getattr(w, "broken", [])
        for k in range(12):
            cx = max(DECK_LX + 24, min(DECK_RX - 24, x))
            cy = max(DECK_TOP + 24, min(DECK_BOT - 24, y))
            if not any(in_section(sid, cx, cy, 20) for sid in broken):
                return cx, cy
            x, y = random.uniform(300, 640), random.uniform(DECK_TOP + 40, DECK_BOT - 40)
        return 480, (DECK_TOP + DECK_BOT) / 2

    def a_splash(self, w):
        """Escupe tinta: 3 zonas marcadas (una donde estas parado) que revientan en orden."""
        self.mouth_to, self.charge = 10, True
        sfx("boss")
        yield 0.5
        p = w.player
        spots = [(p.x, p.y)] + [(random.uniform(DECK_LX + 40, DECK_RX - 40), random.uniform(DECK_TOP + 30, DECK_BOT - 30)) for _ in range(2)]
        for i, (x, y) in enumerate(spots):
            self.hazards.append(Splash(*self.deck_spot(w, x, y), warn=1.05 + i * 0.25))
            sfx("shoot")
            yield 0.15
        self.mouth_to, self.charge = 0, False
        yield 1.2

    def a_splash_rain(self, w):
        """Lluvia de tinta (fase 3): dos tandas de zonas; la segunda cae donde te moviste."""
        self.mouth_to, self.charge = 12, True
        yield 0.45
        for v in range(2):
            p = w.player
            pts = [(p.x, p.y)] + [(random.uniform(DECK_LX + 40, DECK_RX - 40), random.uniform(DECK_TOP + 30, DECK_BOT - 30)) for _ in range(3)]
            for x, y in pts:
                self.hazards.append(Splash(*self.deck_spot(w, x, y), warn=0.95))
            sfx("shoot")
            yield 0.9
        self.mouth_to, self.charge = 0, False
        yield 0.8

    def mouth_ok(self):
        return HEAD_X, WATER_Y - 40                         # centro de la boca de lamprea

    def fire(self, w, a, speed, pearl=False):
        x, y = self.mouth_ok()
        w.projs.append(InkShot(x, y, a, speed, self.dmg(13), pearl))

    def a_fan(self, w):
        self.mouth_to, self.charge = 10, True
        sfx("boss")
        yield 0.6
        n = (7, 9, 11)[self.phase - 1]
        for v in range(1 + self.phase):
            p = w.player
            base = math.atan2(p.y - WATER_Y, p.x - HEAD_X)
            pearl = random.randrange(n)
            for i in range(n):
                a = base + (i - (n - 1) / 2.0) * (1.25 / (n - 1)) + (0.05 if v % 2 else 0)
                self.fire(w, a, 175 + 15 * self.phase, i == pearl)
            sfx("shoot")
            yield 0.45
        self.mouth_to, self.charge = 0, False
        yield 0.3

    def a_spiral(self, w):
        self.mouth_to, self.charge = 12, True
        yield 0.55
        arms = 2 if self.phase < 3 else 3
        a0 = random.uniform(0, TAU)
        k = 0
        t = 0.0
        while t < 1.9:
            for j in range(arms):
                a = a0 + t * 2.3 + j * TAU / arms
                if 0.25 < (a % TAU) < math.pi - 0.25:            # solo hacia la cubierta
                    self.fire(w, a % TAU, 150, k % 11 == 5)
                    k += 1
            t += 0.1
            yield 0.1
        self.mouth_to, self.charge = 0, False
        yield 0.3

    def a_slam(self, w):
        self.hazards.append(Slam(w.player.x))
        sfx("boss")
        yield 0.9 + 0.3

    def a_slam2(self, w):
        p = w.player
        self.hazards.append(Slam(p.x))
        yield 0.55
        self.hazards.append(Slam(w.player.x + random.choice((-120, 120))))
        yield 1.4

    def a_slam3(self, w):
        xs = sorted([DECK_LX + 60, 480, DECK_RX - 60], key=lambda x: random.random())
        for x in xs:
            self.hazards.append(Slam(x, warn=0.7, lie=1.2))
            yield 0.4
        yield 1.0

    def a_sweep(self, w):
        self.hazards.append(Sweep(w.player.y < (DECK_TOP + DECK_BOT) / 2))
        yield 1.6

    # LATIGAZO (#7): restalla contra el barco y la garra queda clavada -> ventana para el cuerpo a cuerpo
    def a_lash(self, w):
        p = w.player
        self.hazards.append(Lash(self, w, p.x, p.y))
        sfx("boss")
        yield Lash.WARN + Lash.STRIKE + 0.9

    def a_lash2(self, w):
        p = w.player
        self.hazards.append(Lash(self, w, p.x, p.y))
        sfx("boss")
        yield 0.6
        p = w.player
        self.hazards.append(Lash(self, w, p.x + random.choice((-110, 110)), p.y + random.uniform(-40, 40)))
        yield Lash.WARN + Lash.STRIKE + 0.8

    def a_lash_fan(self, w):
        p = w.player
        self.hazards.append(Lash(self, w, p.x, p.y))
        yield Lash.WARN + Lash.STRIKE + 0.2
        yield from self.a_fan(w)

    def a_wave(self, w):
        self.sink_to = 1.0
        yield 0.8
        p = w.player
        gap = random.uniform(0.45, math.pi - 0.45)
        if abs(ang_diff(gap, math.atan2(p.y - WATER_Y, p.x - HEAD_X))) < 0.5:   # el hueco NUNCA te cae encima solo
            gap = gap + 0.9 if gap < math.pi / 2 else gap - 0.9
        self.hazards.append(Wave(gap))
        w.game.shake(6, 0.3)
        sfx("quake")
        yield 1.3
        self.sink_to = 0.0
        yield 0.8

    def a_wave2(self, w):
        self.sink_to = 1.0
        yield 0.7
        g1 = random.uniform(0.6, math.pi - 0.6)
        g2 = g1 + random.choice((-1, 1)) * random.uniform(0.7, 1.1)
        g2 = max(0.45, min(math.pi - 0.45, g2))
        self.hazards.append(Wave(g1, 280))
        self.hazards.append(Wave(g2, 280, delay=0.75))
        sfx("quake")
        yield 2.0
        self.sink_to = 0.0
        yield 0.6

    def a_spiral_slam(self, w):
        self.hazards.append(Slam(w.player.x, warn=1.0))
        yield from self.a_spiral(w)

    def a_sweep_fan(self, w):
        self.hazards.append(Sweep(w.player.y < (DECK_TOP + DECK_BOT) / 2))
        yield 0.4
        yield from self.a_fan(w)

    def a_bite(self, w):
        self.mouth_to = 12
        self.hazards.append(Bite())
        yield 1.2
        self.mouth_to = 0
        yield 0.3

    # ---- bucle
    def update(self, dt, w):
        self.t += dt
        self.flash = max(0.0, self.flash - dt)
        self.mouth += max(-dt * 40, min(dt * 40, self.mouth_to - self.mouth))
        self.sink += max(-dt * 1.4, min(dt * 1.4, self.sink_to - self.sink))
        if self.burn > 0:
            self.burn -= dt
            self.hp -= 6 * dt
        if self.dying:
            self.die_t += dt
            self.sink = min(1.0, self.die_t / 3.0)
            self.mouth_to = 12
            self.eyes = "closed" if self.die_t > 2.0 else "dizzy"
            return
        for hz in self.hazards:
            hz.update(dt, w, self)
        self.hazards = [h for h in self.hazards if h.alive]
        # parpadeo / estado de ojos
        self.blink -= dt
        if self.daze > 0:
            self.daze -= dt
            self.eyes = "dizzy"
        elif self.blink < 0:
            self.eyes = "closed"
            if self.blink < -0.12:
                self.blink = random.uniform(2.5, 5.0)
        else:
            self.eyes = "rage" if self.phase == 3 else "open"
        self.sub_t = max(0.0, self.sub_t - dt)
        self.grab_cd = max(0.0, self.grab_cd - dt)
        if self.qte is not None:
            self.qte.update(dt, w)
            return
        if not w.player.alive:
            return
        if self.rest > 0:                                     # respiro tras el agarre: no ataca
            self.rest -= dt
            return
        # intro: emerge y ruge
        if self.intro:
            self.gap -= dt
            if self.gap < 1.3 and not self.roared:
                self.roared = True
                self.mouth_to = 12
                w.game.shake(12, 0.8)
                sfx("boss")
                w.fx.append(Banner(HEAD_X, WATER_Y - 170, "¡TENTASS!", (255, 120, 140)))
            if self.gap <= 0:
                self.intro = False
                self.mouth_to = 0
                self.gap = 0.6
            return
        # QTE de fase (cuando termina el ataque en curso)
        if (self.qte_pending and self.act is None and self.sink < 0.3 and self.grab_cd <= 0
                and not any(isinstance(h, DeckBreak) for h in self.hazards)):
            ph = self.qte_pending.pop(0)
            self.start_qte(w, ph)
            return
        if self.daze > 0:                                     # mareado: no ataca (ventana de castigo)
            return
        # anti-campeo: pegado al frente de la cubierta -> mordisco
        p = w.player
        self.camp_t = self.camp_t + dt if p.y < DECK_TOP + 62 and 300 < p.x < 660 else max(0.0, self.camp_t - dt * 2)
        if self.act is None and self.camp_t > 2.2:
            self.camp_t = 0.0
            self.act = self.a_bite(w)
            self.wait = 0.0
        if self.act is None:
            self.gap -= dt
            if self.gap <= 0:
                if not self.queue:
                    self.queue = self.patterns()
                self.act = self.queue.pop(0)(w)
                self.wait = 0.0
            return
        self.wait -= dt
        while self.act is not None and self.wait <= 0:
            try:
                self.wait += next(self.act)
            except StopIteration:
                self.act = None
                self.mouth_to, self.charge, self.sink_to = 0, False, 0.0
                self.gap = (0.85, 0.6, 0.42)[self.phase - 1]

    def start_qte(self, w, ph):
        self.act = None
        self.hazards = [h for h in self.hazards if isinstance(h, DeckBreak)]
        for e in w.enemies:
            if isinstance(e, TentacleHit):
                e.alive = False
        w.projs = [p for p in w.projs if not isinstance(p, InkShot)]
        w.player.locked = True
        w.player.carry = False
        n, win = self.QTE_KEYS[min(ph, len(self.QTE_KEYS) - 1)]
        self.qte = LeviathanQTE(self, n, win, level=min(ph + 1, 2))
        self.grab_cd = self.GRAB_GAP
        w.game.shake(10, 0.5)
        sfx("boss")

    # ---- dibujo (lo llama Sea; la lista de enemigos no lo dibuja)
    def draw(self, s, ox, oy):
        pass

    def head_pos(self):
        bite = 0
        for hz in self.hazards:
            if isinstance(hz, Bite):
                bite = hz.lunge()
        breath = 1 if math.sin(self.t * 1.8) > 0.2 else 0
        breath += 1 if math.sin(self.t * 1.8) > 0.8 else 0
        sway = 2 if math.sin(self.t * 0.9) > 0.5 else (-2 if math.sin(self.t * 0.9) < -0.5 else 0)
        # al MORIR se hunde COMPLETO: baja mas que el alto total de la cabeza (118 px de arte x PX = 236), asi no
        # queda la punta asomando sobre el agua (antes bajaba solo 210 px y quedaban ~26 px a la vista)
        depth = (ART_H * PX + 24) if self.dying else 210
        return HEAD_X + sway, WATER_Y + self.sink * depth + bite, breath

    def bg_tentacles(self, s, t):
        """6 tentaculos COLOSALES de fondo saliendo del agua (amenaza constante, se mecen y se enroscan)."""
        for i, (bx, ph, n, r0) in enumerate(((70, 0.0, 12, 19), (170, 2.3, 10, 15), (290, 1.7, 11, 17), (670, 3.1, 11, 17),
                                             (790, 5.2, 10, 15), (895, 4.4, 12, 19))):
            up = 1.0 - self.sink * (1.0 if self.dying else 0.8)   # muerto: los brazos tambien se van al fondo
            if up < 0.06:
                continue
            side = -1 if bx < HEAD_X else 1
            pts = chain(bx, WATER_Y + 14, -math.pi / 2 + side * 0.3, 16 * up + 1, n,
                        lambda k: math.sin(t * 1.3 + k * 0.55 + ph) * 0.15 - side * (0.07 if k > n - 4 else 0) * (1.4 + math.sin(t + ph)))
            if self.dying:                                    # se afinan mientras se hunden
                draw_tentacle(s, pts, max(4, r0 * up), max(2, 4 * up))
            else:
                draw_tentacle(s, pts, r0, 4)
            k = int(t * 4 + i) % 3                            # espuma en la base
            pygame.draw.rect(s, (220, 240, 250), (bx - 18 + k * 2, WATER_Y + 18, 10, 2))
            pygame.draw.rect(s, (220, 240, 250), (bx + 6 - k * 2, WATER_Y + 20, 12, 2))

    def draw_head(self, s, t, w):
        x, y, breath = self.head_pos()
        p = w.player
        look = max(-2, min(2, (p.x - HEAD_X) / 90.0))
        hs = head_surface(self.mouth, self.eyes, look, breath, self.charge, self.flash > 0, t)
        hw, hh = hs.get_size()
        top = int(y - hh)
        cut = max(0, int(y) - (WATER_Y + 4)) if not any(isinstance(h, Bite) for h in self.hazards) else 0
        vis = hh - cut
        if vis > 4:
            s.blit(hs, (int(x - hw / 2) // 2 * 2, top // 2 * 2), (0, 0, hw, vis))
        # espuma de la linea de agua sobre la cabeza
        if self.sink < 0.98:
            k = int(t * 6) % 4
            for i in range(0, hw + 20, 8):
                xx = int(x - hw / 2 - 10 + i) // 2 * 2
                pygame.draw.rect(s, (226, 244, 252), (xx, WATER_Y + 2 + ((i // 8 + k) % 2) * 2, 6, 2))
            pygame.draw.rect(s, (130, 190, 225), (int(x - hw / 2 - 6) // 2 * 2, WATER_Y + 6, hw + 12, 2))
        if self.charge:                                       # particulas que la garganta "aspira"
            for i in range(4):
                a = t * 3 + i * TAU / 4
                r = 60 - (t * 120 + i * 15) % 60
                pygame.draw.rect(s, (255, 120, 200), (int(HEAD_X + math.cos(a) * r) // 2 * 2, int(WATER_Y - 40 + math.sin(a) * r * 0.5) // 2 * 2, 4, 4))

    def lights(self):
        """Luces para la capa de iluminacion: ojos, garganta y perlas."""
        if self.sink > 0.85 and not self.dying:
            return []
        x, y, _ = self.head_pos()
        hh = (ART_H) * PX
        out = []
        if self.eyes not in ("closed",):
            col = (255, 80, 60) if self.eyes == "rage" else (255, 190, 70)
            for ex, ey in EYES:
                out.append((x - ART_W + ex * PX, y - hh + ey * PX, 70, col))
        if self.charge:
            out.append((HEAD_X, WATER_Y - 40, 110, (255, 70, 150)))
        if self.eyes not in ("closed",):                    # los seis ojos chicos tambien alumbran (rojo)
            for ex, ey in SMALL_EYES[:2]:
                out.append((x - ART_W + ex * PX, y - hh + ey * PX, 34, (230, 40, 40)))
        return out
