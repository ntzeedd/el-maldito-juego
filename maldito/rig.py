"""RIG de sprites: separa cada personaje en CUERPO + PIERNA IZQ + PIERNA DER + ARMA.

Los PNG del juego son pixel art de una sola pose con el arma pintada al costado. En vez de redibujarlos,
al cargarlos se clasifica cada pixel (por posicion y color, segun la tabla RIGS) en una capa. Asi:
  - las piernas se mueven por separado (ciclo de caminata real, sin "saltitos"),
  - el arma rota alrededor de la mano (balanceo de espada, estocada de baston, tensado del arco),
  - el tinte de ropa (core.recolor) se aplica SOLO al cuerpo: la hoja y el baston conservan su color.

Uso:
    R = rig("sprites/heroes/guerrero.png", 56, tint, flip)      # cacheado
    frame, tip = draw_rig(surf, R, x, y, pose)                    # pose: ver Pose
Para un sprite nuevo: agregar su entrada a RIGS (coordenadas en pixeles del PNG original).
"""
import math
import pygame
from .core import res, recolor, fx_surface, pixel_enhance, clean_sprite, PX
import os

SKIN = (232, 195, 158)
_HERO = dict(legs_top=168, split_x=92, shadow_y=176)


def _gray_light(c):
    return min(c) >= 180 and max(c) - min(c) < 24


# kind: "sword" | "staff" | "bow" | "club".  rest: hacia donde APUNTA el arma en el PNG (grados de pantalla, -90 = arriba)
RIGS = {
    "sprites/heroes/guerrero.png": dict(_HERO, kind="sword", rest=-90, grip=(120, 132),
        wpn=lambda x, y, c: (x >= 104 and c in ((207, 216, 220), (233, 237, 239), (201, 162, 39), (90, 58, 26))) or (x >= 112 and y >= 120 and c == SKIN)),
    "sprites/heroes/asesino.png": dict(_HERO, kind="sword", rest=-90, grip=(120, 132),
        wpn=lambda x, y, c: (x >= 104 and c in ((204, 204, 221), (85, 85, 85))) or (x >= 112 and y >= 120 and c == SKIN)),
    "sprites/heroes/mago.png": dict(_HERO, kind="staff", rest=-90, grip=(120, 136),
        wpn=lambda x, y, c: (x >= 104 and c in ((181, 138, 74), (225, 208, 182), (106, 74, 34), (110, 170, 255), (60, 96, 200),
                                                (230, 245, 255))) or (x >= 112 and y >= 120 and c == SKIN)),   # baston con orbe
    "sprites/heroes/druida.png": dict(_HERO, kind="staff", rest=-90, grip=(120, 132),
        wpn=lambda x, y, c: (x >= 104 and c in ((74, 138, 42), (138, 90, 50))) or (x >= 112 and y >= 120 and c == SKIN)),
    "sprites/heroes/tirador.png": dict(_HERO, kind="bow", rest=0, grip=(120, 136),
        wpn=lambda x, y, c: (96 <= y < 176 and x >= 112 and c not in ((90, 58, 26), (138, 106, 46), (101, 77, 33), (17, 17, 17)))
                            or (x >= 104 and 120 <= y < 176 and _gray_light(c))),
    "sprites/enemigos/orco.png": dict(legs_top=168, split_x=120, shadow_y=168, kind="club", rest=-90, grip=(160, 148),
        wpn=lambda x, y, c: x >= 152),
    "sprites/enemigos/arquero.png": dict(legs_top=168, split_x=120, shadow_y=168, kind="bow", rest=0, grip=(156, 128),
        wpn=lambda x, y, c: x >= 152),
    "sprites/enemigos/brujo.png": dict(legs_top=176, split_x=120, shadow_y=176, kind="staff", rest=-90, grip=(160, 140),
        wpn=lambda x, y, c: x >= 152),
    "sprites/enemigos/orco_toro.png": dict(legs_top=200, split_x=136, shadow_y=9999, kind="club", rest=-90, grip=(180, 130),
        wpn=lambda x, y, c: x >= 176 and y < 144),
    "sprites/enemigos/orco_elefante.png": dict(legs_top=224, split_x=168, shadow_y=9999, kind="club", rest=-90, grip=(204, 124),
        wpn=lambda x, y, c: x >= 200 and y < 136),
}
# GNOMOS de la fortaleza (v1.0.18, herramientas/gnomos_pixelart.py): bajitos, pies en la misma linea que los orcos
for _g in ("gnomo_guardia", "gnomo", "gnomo_honda"):
    RIGS["sprites/enemigos/%s.png" % _g] = dict(legs_top=176, split_x=120, shadow_y=196, kind="club", rest=-90,
                                                grip=(156, 164), wpn=lambda x, y, c: x >= 152)
# ALCALDE BARTOLO: su dibujo original, separado en cuerpo / piernas / baston para que camine de verdad
RIGS["sprites/npc/alcalde_bartolo.png"] = dict(legs_top=182, split_x=96, shadow_y=197, kind="staff", rest=-90, grip=(133, 170),
    wpn=lambda x, y, c: x >= 124)
# EL MALDITO JEFE (las 3 fases comparten forma): piernas abajo, maza a la derecha (cabeza arriba + mango largo)
for _ph in (1, 2, 3):
    RIGS["sprites/enemigos/jefe_fase%d.png" % _ph] = dict(legs_top=600, split_x=292, shadow_y=9999, kind="club", rest=-90,
        grip=(522, 330), wpn=lambda x, y, c: (x >= 466 and y < 226) or (498 <= x < 548 and y >= 226))


class Rig:
    """Capas ya escaladas. body/legl/legr miden w x h (lienzo comun, pies abajo). wpn va recortada con su pivote."""
    __slots__ = ("w", "h", "body", "legl", "legr", "wpn", "wpiv", "grip", "kind", "rest", "wlen", "flipped", "fx")

    def mirror(self):
        m = Rig()
        m.w, m.h, m.kind, m.wlen, m.flipped, m.fx = self.w, self.h, self.kind, self.wlen, not self.flipped, {}
        fl = lambda sf: pygame.transform.flip(sf, True, False)
        m.body, m.legl, m.legr = fl(self.body), fl(self.legr), fl(self.legl)   # al espejar, la pierna "izq" pasa a la derecha
        m.wpn = fl(self.wpn) if self.wpn is not None else None
        m.wpiv = (self.wpn.get_width() - self.wpiv[0], self.wpiv[1]) if self.wpn is not None else (0, 0)
        m.grip = (self.w - self.grip[0], self.grip[1])
        m.rest = 180 - self.rest
        return m

    def tinted_fx(self, mode):
        """Variante de flash (white / red / burn / dark) de todas las capas, cacheada en el propio rig."""
        v = self.fx.get(mode)
        if v is None:
            v = Rig()
            for k in Rig.__slots__:
                if k != "fx":
                    setattr(v, k, getattr(self, k))
            v.fx = {}
            v.body, v.legl, v.legr = fx_surface(self.body, mode), fx_surface(self.legl, mode), fx_surface(self.legr, mode)
            v.wpn = fx_surface(self.wpn, mode) if self.wpn is not None else None
            self.fx[mode] = v
        return v


_rigs = {}


def rig(rel, h, tint=None, flip=False):
    tint = tuple(tint) if tint and tuple(tint) != (255, 255, 255) else None
    key = (rel, h, tint, flip)
    r = _rigs.get(key)
    if r is None:
        if flip:
            r = rig(rel, h, tint, False).mirror()
        else:
            r = _build(rel, h, tint)
        _rigs[key] = r
    return r


def _build(rel, h, tint):
    cfg = RIGS[rel]
    raw = clean_sprite(pygame.image.load(res(os.path.join("assets", rel))).convert_alpha(), rel)
    full = raw.get_bounding_rect()                       # bbox CON sombra: misma escala que core.img (tamanos coherentes)
    W0, H0 = raw.get_size()
    layers = [pygame.Surface((W0, H0), pygame.SRCALPHA) for _ in range(4)]   # 0 cuerpo, 1 pierna izq, 2 pierna der, 3 arma
    used = [None, None, None, None]
    wpn, lt, sx_, sy_ = cfg["wpn"], cfg["legs_top"], cfg["split_x"], cfg["shadow_y"]
    for y in range(full.y, full.y + full.h):
        for x in range(full.x, full.x + full.w):
            c = raw.get_at((x, y))
            if c[3] == 0:
                continue
            rgb = (c[0], c[1], c[2])
            if y >= sy_ and rgb == (0, 0, 0):            # sombra negra horneada: la reemplaza la sombra dinamica
                continue
            if wpn(x, y, rgb):
                k = 3
            elif y >= lt:
                k = 1 if x < sx_ else 2
            else:
                k = 0
            layers[k].set_at((x, y), c)
            u = used[k]
            used[k] = (x, y, x, y) if u is None else (min(u[0], x), min(u[1], y), max(u[2], x), max(u[3], y))
    # lienzo comun = union de cuerpo y piernas (el arma va aparte)
    boxes = [u for u in used[:3] if u]
    bx0, by0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    bx1, by1 = max(b[2] for b in boxes) + 1, max(b[3] for b in boxes) + 1
    s = h / float(full.h) / PX                       # se trabaja a MEDIA resolucion (rejilla de pixel unica)
    R = Rig()
    R.fx, R.flipped, R.kind, R.rest = {}, False, cfg["kind"], cfg["rest"]
    R.w, R.h = max(1, round((bx1 - bx0) * s)), max(1, round((by1 - by0) * s))

    def cut(i):
        sub = layers[i].subsurface((bx0, by0, bx1 - bx0, by1 - by0)).copy()
        if tint and i < 3:
            sub = recolor(sub, tint)
        return pygame.transform.scale(sub, (R.w, R.h))
    x2 = lambda sf: pygame.transform.scale(sf, (sf.get_width() * PX, sf.get_height() * PX))
    R.body, R.legl, R.legr = x2(pixel_enhance(cut(0))), x2(pixel_enhance(cut(1))), x2(pixel_enhance(cut(2)))
    R.w, R.h = (R.w + 2) * PX, (R.h + 2) * PX
    gx, gy = cfg["grip"]
    R.grip = (((gx - bx0) * s + 1) * PX, ((gy - by0) * s + 1) * PX)
    if used[3]:
        x0, y0, x1, y1 = used[3]
        sub = layers[3].subsurface((x0, y0, x1 - x0 + 1, y1 - y0 + 1)).copy()
        ww, wh = max(1, round(sub.get_width() * s)), max(1, round(sub.get_height() * s))
        R.wpn = x2(pixel_enhance(pygame.transform.scale(sub, (ww, wh))))
        R.wpiv = (((gx - x0) * s + 1) * PX, ((gy - y0) * s + 1) * PX)
        # largo del arma: del agarre al pixel mas lejano en la direccion de reposo
        ra = math.radians(cfg["rest"])
        R.wlen = max(((cx - gx) * math.cos(ra) + (cy - gy) * math.sin(ra)) for cx, cy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))) * s * PX
    else:
        R.wpn, R.wpiv, R.wlen = None, (0, 0), 0.0
    return R


class Pose:
    """Pose de un frame. Offsets en pixeles de pantalla (se redondean: pixel art nitido)."""
    __slots__ = ("bdy", "lx", "ly", "rx", "ry", "sx", "sy", "ox", "oy", "wa", "wdx", "wdy", "alpha")

    def __init__(self):
        self.bdy = self.lx = self.ly = self.rx = self.ry = 0.0
        self.sx = self.sy = 1.0
        self.ox = self.oy = 0.0
        self.wa = None            # angulo del arma en grados de pantalla (None = como en el PNG)
        self.wdx = self.wdy = 0.0
        self.alpha = 255


_rot_cache = {}


def _rotated(surf, deg):
    q = int(round(deg / 3.0)) * 3 % 360                 # 3 grados: suave y cacheable
    key = (id(surf), q)
    r = _rot_cache.get(key)
    if r is None:
        if len(_rot_cache) > 4000:
            _rot_cache.clear()
        r = _rot_cache[key] = (pygame.transform.rotate(surf, q) if q else surf, q)
    return r


def draw_rig(s, R, x, y, P, weapon=True, owner=None):
    """Dibuja el rig con los pies en (x, y). Devuelve (frame, (pivote, punta)) en coords de pantalla.
    frame = cuerpo+piernas compuestos (sirve para estelas / fantasmas)."""
    pad = 4
    fw, fh = R.w + pad * 2, R.h + pad * 2
    fr = getattr(owner, "_rbuf", None)                    # se reutiliza el lienzo de cada entidad (sin crear uno por frame)
    if fr is None or fr.get_size() != (fw, fh):
        fr = pygame.Surface((fw, fh), pygame.SRCALPHA)
        if owner is not None:
            owner._rbuf = fr
    else:
        fr.fill((0, 0, 0, 0))
    fr.blit(R.legl, (pad + round(P.lx), pad + round(P.ly)))
    fr.blit(R.legr, (pad + round(P.rx), pad + round(P.ry)))
    fr.blit(R.body, (pad, pad + round(P.bdy)))          # el cuerpo solo BAJA (nunca se abre hueco con las piernas)
    out = fr
    sx, sy = P.sx, P.sy
    if abs(sx - 1) > 0.02 or abs(sy - 1) > 0.02:
        out = pygame.transform.scale(fr, (max(1, round(fw * sx)), max(1, round(fh * sy))))
    else:
        sx = sy = 1.0
    # OJO: NUNCA set_alpha(None) en una superficie con alfa por pixel: en pygame-ce desactiva la mezcla y lo
    # transparente se copia NEGRO (era el bug de los rectangulos negros detras del heroe y los orcos).
    out.set_alpha(P.alpha)
    left = round(x + P.ox - out.get_width() / 2)
    top = round(y + P.oy + pad * sy + 2 - out.get_height())
    s.blit(out, (left, top))
    piv = (left + (pad + R.grip[0]) * sx + P.wdx, top + (pad + R.grip[1] + P.bdy) * sy + P.wdy)
    tip = piv
    if weapon and R.wpn is not None:
        ang = R.rest if P.wa is None else P.wa
        rs, q = _rotated(R.wpn, -(ang - R.rest))
        # rotar el vector centro->pivote del arma igual que la imagen
        cx, cy = R.wpn.get_width() / 2.0, R.wpn.get_height() / 2.0
        vx, vy = R.wpiv[0] - cx, R.wpiv[1] - cy
        th = math.radians(q)
        rvx, rvy = vx * math.cos(th) + vy * math.sin(th), -vx * math.sin(th) + vy * math.cos(th)
        if P.alpha < 255:
            rs = rs.copy(); rs.set_alpha(P.alpha)
        s.blit(rs, (round(piv[0] - rvx - rs.get_width() / 2), round(piv[1] - rvy - rs.get_height() / 2)))
        a = math.radians(ang)
        tip = (piv[0] + math.cos(a) * R.wlen, piv[1] + math.sin(a) * R.wlen)
    return out, (piv, tip)
