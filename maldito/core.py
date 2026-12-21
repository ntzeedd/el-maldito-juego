"""Utilidades base: rutas (compatibles con PyInstaller), imagenes, fuentes, texto, sonido, entrada."""
import os, sys, json, math, random, array, colorsys
import pygame

W, H = 960, 540                 # pantalla VIRTUAL 16:9 (x2 exacto = 1920x1080)
TAU = math.pi * 2


def res(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


# VERSION WEB (Pygbag / WebAssembly, ver web/main.py): no hay %APPDATA% ni disco real. Los archivos van al sistema
# de archivos en memoria del navegador y partida.json / opciones.json se copian a localStorage para no perderlos al
# recargar la pagina. En Windows (WEB = False) nada de esto se usa.
WEB = sys.platform == "emscripten"
_WEB_FILES = ("partida.json", "opciones.json", "logros.json")
_web_restored = False


def _web_storage():
    try:
        import platform                         # en Pygbag, platform.window es el objeto window de JavaScript
        return platform.window.localStorage
    except Exception:
        return None


def web_persist(path):
    """Solo en la web: copia el archivo (o su borrado) a localStorage. En Windows no hace nada."""
    if not WEB or os.path.basename(path) not in _WEB_FILES:
        return
    ls = _web_storage()
    if ls is None:
        return
    key = "ElMalditoJuego/" + os.path.basename(path)
    try:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                ls.setItem(key, f.read())
        else:
            ls.removeItem(key)
    except Exception:
        pass


def _web_restore(d):
    """Solo en la web, una vez al arrancar: trae de localStorage las partidas y opciones guardadas."""
    global _web_restored
    _web_restored = True
    ls = _web_storage()
    if ls is None:
        return
    for name in _WEB_FILES:
        try:
            txt = ls.getItem("ElMalditoJuego/" + name)
            if txt:
                with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                    f.write(str(txt))
        except Exception:
            pass


def save_dir():
    if WEB:
        base = os.path.expanduser("~") or "/tmp"
    else:
        base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = os.path.join(base, "ElMalditoJuego")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        d = os.path.expanduser("~")
    if WEB and not _web_restored:
        _web_restore(d)
    return d


def log_error(msg, where=""):
    """Agrega un error al final de error.log (con fecha, version y donde paso). El archivo nunca pasa de ~200 KB."""
    try:
        import time as _t
        p = os.path.join(save_dir(), "error.log")
        old = ""
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                old = f.read()[-150000:]
        head = "\n===== %s | v%s | %s =====\n" % (_t.strftime("%Y-%m-%d %H:%M:%S"), VERSION, where)
        with open(p, "w", encoding="utf-8") as f:
            f.write(old + head + msg)
        if WEB:                                  # en el navegador el log no se ve: tambien va a la consola (F12)
            print(head + msg)
        return p
    except Exception:
        return None


# ---------------- imagenes ----------------
_cache = {}


# Sprites con mucho margen transparente en el PNG: se recortan al contenido real para que "h" sea la altura VISIBLE.
# (Antes un heroe de h=52 medía ~37 px reales y los arboles eran gigantes en comparacion.)
TRIM_PREFIX = ("sprites/heroes/", "sprites/enemigos/orco", "sprites/enemigos/arquero", "sprites/enemigos/brujo",
               "sprites/npc/", "sprites/tiles/arbol")


# ---------------- personalizacion de color de los heroes (recolor por paleta, NO filtro plano) ----------------
def _recolor_px(c, th, ts, tv=0.8):
    """Devuelve el color nuevo de un pixel de ROPA (o el mismo si es piel, metal, madera, oro, ojos u contorno).
    Mantiene el brillo (V) original: asi las sombras y luces del pixel art se conservan y solo cambia el matiz."""
    h, s_, v = colorsys.rgb_to_hsv(c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)
    h *= 360.0
    dark = False
    if s_ >= 0.45 and v <= 0.9:
        if 24 <= h <= 36:                       # piel y madera: no se tocan
            return c
        if 42 <= h <= 50 and s_ > 0.75 and v > 0.7:   # dorado (empuñadura, hebillas)
            return c
    elif 230 <= h <= 250 and v < 0.3 and 0.2 <= s_ < 0.4:   # tela oscura del asesino
        dark = True
    else:
        return c                                # grises/metal/negros/blancos: intactos
    if ts < 0.15:                               # tinte "gris": desatura la ropa
        ns = s_ * 0.12
        nv = v
    elif dark:
        ns = min(1.0, 0.28 + ts * 0.45)
        nv = min(1.0, v * 0.95 + tv * 0.3)          # tela oscura: sigue oscura, pero se nota el color
    else:
        ns = min(1.0, s_ * 0.5 + ts * 0.5)
        nv = min(1.0, v * 0.65 + tv * 0.35 * (v / 0.6))   # acerca el brillo al del tinte (rosa = claro, noche = oscuro)
    r, g, b = colorsys.hsv_to_rgb(th / 360.0, ns, nv)
    return (int(r * 255 + 0.5), int(g * 255 + 0.5), int(b * 255 + 0.5))


def recolor(surf, tint):
    """Copia de `surf` con la ropa recoloreada hacia `tint` (rgb). Solo se calcula una vez por sprite (cache de img)."""
    th, ts, tv = colorsys.rgb_to_hsv(tint[0] / 255.0, tint[1] / 255.0, tint[2] / 255.0)
    th *= 360.0
    out = surf.copy()
    memo = {}
    for y in range(out.get_height()):
        for x in range(out.get_width()):
            c = out.get_at((x, y))
            if c[3] == 0:
                continue
            k = (c[0], c[1], c[2])
            n = memo.get(k)
            if n is None:
                n = memo[k] = _recolor_px(k, th, ts, tv)
            if n != k:
                out.set_at((x, y), (n[0], n[1], n[2], c[3]))
    return out


# ---------------- PASE DE PIXEL ART "HD" ----------------
# Los PNG son pixel art de bloques grandes (cada pixel del arte = ~3 px en pantalla). Este pase, aplicado UNA vez por
# sprite ya escalado, le da el acabado de un sprite 32x32 detallado: contorno oscuro de 1 px, luz de borde arriba-izq,
# sombra abajo-der, lineas de separacion entre zonas de color (ropa definida) y una micro-textura en zonas lisas.
ENHANCE_PREFIX = ("sprites/heroes/", "sprites/enemigos/", "sprites/npc/", "sprites/mascotas/", "sprites/objetos/",
                  "sprites/mundo/", "sprites/transformaciones/")
ENHANCE_MAX_H = 340             # el jefe (160-300 px) tambien recibe el acabado
OUTLINE = (20, 12, 26)


def _lum(r, g, b):
    return r * 0.3 + g * 0.59 + b * 0.11


def _ramp(c, k):
    """Rampa de color con DESPLAZAMIENTO DE MATIZ (tecnica clasica de pixel art):
    luces hacia amarillo calido, sombras hacia azul/violeta frio. k en [-1, 1]."""
    r, g, b = c
    if k > 0:
        return (min(255, int(r + (255 - r) * k * 1.00 + 6 * k)), min(255, int(g + (246 - g) * k * 0.95)), min(255, int(b + (200 - b) * k * 0.75)))
    k = -k
    return (max(0, int(r * (1 - k * 1.10))), max(0, int(g * (1 - k * 1.00))), max(0, int(b * (1 - k * 0.72) + 10 * k)))


def pixel_enhance(surf, outline=True, shade=True):
    """Acabado de pixel art unificado para TODOS los personajes (heroes, orcos, gnomos, mascotas, jefe) y objetos.
    Trabaja a la resolucion final (1 px) sobre el sprite ya escalado:
      1) esquinas convexas redondeadas (siluetas menos "de bloques"),
      2) sombreado en 4 tonos por zona de color con desplazamiento de matiz (luz arriba-izquierda),
      3) oclusion ambiental donde una zona toca a otra mas oscura (ropa y cuerpo "dibujados"),
      4) brillo especular en metal, textura sutil en piel/tela/cuero, brillo en los ojos,
      5) contorno selectivo coloreado (oscuro del color vecino; arriba algo mas claro).
    Devuelve una copia (1 px mas grande por lado si outline). Trabaja sobre bytes: rapido."""
    w, h = surf.get_size()
    src = pygame.image.tobytes(surf, "RGBA")
    A = [[src[(y * w + x) * 4 + 3] > 40 for x in range(w)] for y in range(h)]
    C = [[(src[(y * w + x) * 4], src[(y * w + x) * 4 + 1], src[(y * w + x) * 4 + 2]) for x in range(w)] for y in range(h)]

    def op(x, y):
        return 0 <= x < w and 0 <= y < h and A[y][x]

    # 1) redondeo de esquinas convexas (solo si el bloque es grande: no se pierden detalles finos)
    if shade and w > 10 and h > 10:
        kill = []
        for y in range(h):
            for x in range(w):
                if not A[y][x]:
                    continue
                for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                    if not op(x + dx, y) and not op(x, y + dy) and op(x - dx, y) and op(x, y - dy) and op(x - dx, y - dy) \
                            and op(x - 2 * dx, y) and op(x, y - 2 * dy):
                        kill.append((x, y))
                        break
        for x, y in kill:
            A[y][x] = False

    def col(x, y):
        return C[y][x] if op(x, y) else None

    pad = 1 if outline else 0
    W2, H2 = w + pad * 2, h + pad * 2
    out = bytearray(W2 * H2 * 4)
    for y in range(-pad, h + pad):
        for x in range(-pad, w + pad):
            o = ((y + pad) * W2 + (x + pad)) * 4
            c = col(x, y)
            if c is None:
                if not outline:
                    continue
                dn, up_, lf, rt = col(x, y + 1), col(x, y - 1), col(x - 1, y), col(x + 1, y)
                n = dn or lf or rt or up_
                if n is not None:                                   # 5) contorno selectivo coloreado
                    k = -0.62 if dn is not None else -0.80          # el borde superior un poco mas claro (luz)
                    oc = _ramp(n, k)
                    oc = (int(oc[0] * 0.55 + OUTLINE[0] * 0.45), int(oc[1] * 0.55 + OUTLINE[1] * 0.45), int(oc[2] * 0.55 + OUTLINE[2] * 0.45))
                    out[o:o + 4] = bytes((oc[0], oc[1], oc[2], 255))
                continue
            r, g, b = c
            a = src[(y * w + x) * 4 + 3]
            if shade:
                up, dn, lf, rt = col(x, y - 1), col(x, y + 1), col(x - 1, y), col(x + 1, y)
                dn2 = col(x, y + 2)
                L = _lum(r, g, b)
                mx, mn = max(c), min(c)
                sat = (mx - mn) / mx if mx else 0
                k = 0.0
                if up is None:
                    k = 0.34                                        # 2) luz de borde superior
                elif up != c and _lum(*up) < L - 20:
                    k = 0.16                                        #    borde superior de una zona clara bajo una oscura
                elif lf is None:
                    k = 0.14
                if dn is None:
                    k = -0.30                                       #    sombra inferior
                elif dn != c and _lum(*dn) < L - 14:
                    k = -0.20                                       # 3) oclusion: zona que apoya sobre otra mas oscura
                elif dn2 is None or (dn2 != c and dn == c):
                    k = min(k, -0.11) if k <= 0 else k              #    segunda banda de sombra (volumen)
                if rt is None and k >= 0:
                    k = -0.16
                if k == 0.0:                                        # 4) interiores
                    if sat < 0.16 and L > 140:                      #    metal / tela clara: brillo especular diagonal
                        if (x - y) % 6 == 0:
                            k = 0.40
                        elif (x - y) % 6 == 1:
                            k = 0.15
                    elif sat > 0.22 and (x * 3 + y * 5) % 7 == 0:   #    piel, cuero, tela: micro-textura
                        k = -0.08
                    elif sat > 0.22 and (x * 5 + y * 3) % 11 == 0:
                        k = 0.07
                if L < 40 and up is not None and lf is not None and rt is not None and dn is not None and up != c:
                    pass
                if k:
                    r, g, b = _ramp(c, k)
                # brillo de ojos: pixel muy oscuro o rojo intenso rodeado de piel/cara -> punto claro arriba-izq
                if (L < 30 or (r > 200 and g < 70 and b < 70)) and lf is not None and lf != c and up is not None and up != c \
                        and rt == c and dn == c:
                    r, g, b = (255, 250, 235) if L < 30 else (255, 200, 190)
            out[o] = r; out[o + 1] = g; out[o + 2] = b; out[o + 3] = a
    return pygame.image.frombytes(bytes(out), (W2, H2), "RGBA").convert_alpha()


def clean_sprite(surf, rel):
    """Limpia defectos que vienen pintados en algunos PNG (se hace al cargar, una sola vez):
    - jefe: halo/caja semitransparente alrededor (alfa < 140) -> se quita (la sombra la dibuja el juego);
    - mascotas y carro del mercader: el NOMBRE pintado arriba ("Paco", "Zeed", "MERCADER") -> se borra todo lo que
      esta por encima del hueco transparente que lo separa del cuerpo."""
    jefe = rel.startswith("sprites/enemigos/jefe")
    label = rel.startswith(("sprites/mascotas/", "sprites/mundo/mercader"))
    if not (jefe or label):
        return surf
    w, h = surf.get_size()
    b = bytearray(pygame.image.tobytes(surf, "RGBA"))
    if jefe:
        for i in range(3, len(b), 4):
            if b[i] < 140:
                b[i] = 0
    if label:
        rows = [any(b[(y * w + x) * 4 + 3] > 20 for x in range(w)) for y in range(h)]
        top = next((y for y in range(h) if rows[y]), 0)
        cut = None
        y = top
        while y < int(h * 0.45):                       # primer hueco vacio debajo del texto
            if not rows[y] and y > top:
                g0 = y
                while y < h and not rows[y]:
                    y += 1
                if y - g0 >= 2:
                    cut = y
                    break
            y += 1
        if cut is not None:
            for i in range(0, cut * w * 4, 4):
                b[i + 3] = 0
    return pygame.image.frombytes(bytes(b), (w, h), "RGBA").convert_alpha()


def to_px_grid(s, h, outline=True, shade=True):
    """Lleva un sprite (ya escalado a alto h) a la rejilla de PX: lo reduce a h/PX con vecino mas cercano,
    le aplica el acabado de pixel art ALLI (contorno de 1 pixel de arte = 2 px de pantalla) y lo amplia x PX."""
    hh = max(2, int(round(h / PX)))
    ww = max(2, int(round(s.get_width() * hh / max(1, s.get_height()))))
    half = pygame.transform.scale(s, (ww, hh))
    half = pixel_enhance(half, outline, shade)
    return pygame.transform.scale(half, (half.get_width() * PX, half.get_height() * PX))


def img(rel, h=None, flip=False, tint=None):
    """Carga assets/<rel>, la escala a alto h (manteniendo proporcion), opcionalmente espejada/teñida.
    Heroes: el tinte es un RECOLOR de la ropa (conserva piel, metal, sombras). Otros sprites: tinte multiplicativo suave."""
    key = (rel, h, flip, tint)
    s = _cache.get(key)
    if s is None:
        try:
            s = clean_sprite(pygame.image.load(res(os.path.join("assets", rel))).convert_alpha(), rel)
            if rel.startswith(TRIM_PREFIX) or rel.startswith(("sprites/enemigos/jefe", "sprites/mascotas/", "sprites/mundo/mercader")):
                r = s.get_bounding_rect()
                if r.w > 0 and r.h > 0:
                    s = s.subsurface(r).copy()
            if tint and rel.startswith("sprites/heroes/"):
                if tuple(tint) != (255, 255, 255):
                    s = recolor(s, tint)
                tint = None
        except Exception:
            s = pygame.Surface((32, 32), pygame.SRCALPHA)
            s.fill((255, 0, 255, 255))
        if h:
            w = max(1, int(s.get_width() * h / s.get_height()))
            s = pygame.transform.scale(s, (w, int(h)))
        if h and h <= ENHANCE_MAX_H and rel.startswith(ENHANCE_PREFIX):
            s = to_px_grid(s, s.get_height())                      # acabado a MEDIA resolucion y x2 (rejilla unica)
        if flip:
            s = pygame.transform.flip(s, True, False)
        if tint and tuple(tint) != (255, 255, 255):
            s = s.copy()
            s.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
        _cache[key] = s
    return s


# ---------------- SOMBRAS SUAVES ----------------
_shadow = {}


def shadow(s, x, y, w, h, a=110):
    """Sombra ovalada semitransparente (cacheada) en vez de un ovalo negro solido."""
    w, h = max(4, int(w)), max(2, int(h))
    key = (w, h, a)
    sf = _shadow.get(key)
    if sf is None:
        sf = _shadow[key] = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(sf, (0, 0, 0, a), (0, 0, w, h))
        if w > 10:
            pygame.draw.ellipse(sf, (0, 0, 0, min(255, a + 40)), (w // 5, h // 5, w * 3 // 5, h * 3 // 5))
    s.blit(sf, (round(x), round(y)))


# ---------------- ILUMINACION ----------------
_light_cache = {}


def light_tex(r, color=(255, 255, 255), power=1.0):
    """Mancha de luz radial (centro brillante, borde 0) para sumar sobre la capa de oscuridad. Cacheada."""
    r = max(8, int(r) // 4 * 4)
    key = (r, color, round(power, 2))
    t = _light_cache.get(key)
    if t is None:
        t = pygame.Surface((r * 2, r * 2))
        t.fill((0, 0, 0))
        steps = max(12, r // 3)
        for i in range(steps, 0, -1):
            f = i / steps
            k = (1 - f) ** 1.6 * power                    # caida suave
            pygame.draw.circle(t, (min(255, int(color[0] * k)), min(255, int(color[1] * k)), min(255, int(color[2] * k))), (r, r), int(r * f))
        t = t.convert()
        _light_cache[key] = t
    return t


_pose_cache = {}


def posed(sp, sx=1.0, sy=1.0, rot=0.0):
    """Sprite deformado (squash & stretch + inclinacion), anclado luego por el llamador abajo-centro.
    Se cuantiza (1/24 de escala, 1 grado) y se cachea: animacion suave sin recalcular escalados por frame."""
    qx, qy, qr = round(sx * 24), round(sy * 24), int(round(rot))
    if qx == 24 and qy == 24 and qr == 0:
        return sp
    key = (id(sp), qx, qy, qr)
    r = _pose_cache.get(key)
    if r is None:
        if len(_pose_cache) > 1500:
            _pose_cache.clear()
        r = sp
        if qx != 24 or qy != 24:
            r = pygame.transform.scale(r, (max(1, int(sp.get_width() * qx / 24)), max(1, int(sp.get_height() * qy / 24))))
        if qr:
            r = pygame.transform.rotate(r, qr)
        _pose_cache[key] = r
    return r


def item_icon(icon, h=40):
    return img("sprites/objetos/" + icon, h) if icon else None


# ---------------- texto (TTF incluida + cache: nitido y rapido) ----------------
VERSION = "1.0.19"
_fonts = {}
_text_cache = {}
_FONT_REG = res("assets/fonts/DejaVuSans.ttf")
_FONT_BOLD = res("assets/fonts/DejaVuSans-Bold.ttf")


# ---------------- TIPOGRAFIA UNICA DEL JUEGO ----------------
# UNA sola familia para todo (titulos, menus, inventario, dialogos, HUD): DejaVu Sans (assets/fonts, va dentro del
# .exe). Reglas fijas para que no "cambie" de un menu a otro:
#   - tamaño minimo legible MIN_TEXT (nada de letras diminutas);
#   - negrita automatica SOLO en titulos (>= TITLE_SIZE); el resto es regular salvo que se pida bold=True.
MIN_TEXT = 14
TITLE_SIZE = 34


def tsize(size):
    return max(MIN_TEXT, size)


# v1.0.14: TODO el texto del juego (titulos, botones, menus, inventario, avisos, carteles, opciones) usa la LETRA DE
# PIXEL del juego (core._PF / _PF_LOW, con minusculas). Ya no hay fuente vectorial "de oficina": font() devuelve un
# objeto con la misma interfaz de medida (size / render / get_height) para que todo el layout existente siga
# funcionando, y text() dibuja con pixeles de arte enteros (en la ventana real, con la capa de alta resolucion,
# cada pixel de arte mide un numero ENTERO de pixeles de pantalla: nitido, sin borroneo).
TEXT_K = 0.078            # pixeles de arte por punto de tamaño (size 14..16 -> 2 px de pantalla por pixel de arte)


def _text_pix(size):
    """Tamaño del pixel de arte para un tamaño de texto: (pixeles enteros en la superficie destino, unidad en el lienzo)."""
    if HIRES["on"]:
        sc = HIRES["sc"]
        pix = max(2, int(size * TEXT_K * sc + 0.5))
        return pix, pix / sc
    pix = max(1, int(size * TEXT_K + 0.5))
    return pix, float(pix)


def _ink(s, bold):
    """Ancho en pixeles de arte de s en la letra mixta (sin margenes)."""
    b = 1 if bold else 0
    return max(0, sum(_pm_glyph(c)[1] + 1 + b for c in s) - 1)


class PixelFont:
    """Reemplazo de pygame.font.Font con las medidas de la letra de pixel (para wrap, anchos de botones, etc.)."""

    def __init__(self, size, bold):
        self.sz, self.bold = size, bold

    def size(self, s):
        pix, u = _text_pix(self.sz)
        return (int(round(_ink(str(s), self.bold) * u)), int(round(11 * u)))

    def get_height(self):
        return int(round(11 * _text_pix(self.sz)[1]))

    get_linesize = get_height

    def render(self, s, aa=True, color=(255, 255, 255), bg=None):
        pix, u = _text_pix(self.sz)
        return pfont_surf(str(s), tuple(color[:3]), max(1, int(u + 0.5)), None, False, True, self.bold)


def font(size, bold=None):
    """Fuente del juego (letra de pixel, ver PixelFont)."""
    size = tsize(size)
    if bold is None:
        bold = size >= TITLE_SIZE
    key = (size, bold)
    f = _fonts.get(key)
    if f is None:
        f = _fonts[key] = PixelFont(size, bold)
    return f


def _text_style(color, outline, shadow):
    """Contorno oscuro + sombra dura para la letra clara (peso visual, se lee sobre cualquier fondo); la letra oscura
    (sobre papel o botones claros) va limpia."""
    lum = 0.3 * color[0] + 0.59 * color[1] + 0.11 * color[2]
    if lum < 90 or not (outline or shadow):
        return None, False
    return (10, 7, 12), True


def _render(s, size, color, outline, bold):
    """Texto en letra de pixel con contorno/sombra, para superficies que no son la pantalla (cacheado)."""
    pix, u = _text_pix(size)
    oc, sh = _text_style(color, outline, True)
    return pfont_surf(s, tuple(color[:3]), pix, oc, sh, True, bold), pix


# Mientras se dibuja el MUNDO, los textos se guardan aca y se dibujan DESPUES de la rejilla de pixeles (siguen nitidos).
TEXT_QUEUE = []
DEFER_TEXT = [False]


def flush_text(surf):
    q = TEXT_QUEUE[:]
    del TEXT_QUEUE[:]
    for args, kw in q:
        text(surf, *args, **kw)


# ---------------- ESCALA UNICA DE PIXEL ----------------
# LEY: todo lo que pertenece al mundo vive en una rejilla de PX = 2 pixeles de pantalla (1 "pixel de arte" = 2x2).
#  - los sprites se generan a media resolucion y se duplican (img, rig, arboles, suelo);
#  - y el mundo entero pasa por pixelate() antes de la luz: cualquier efecto, rotacion o particula queda en la rejilla.
PX = 2
_pix_buf = [None]


def pixelate(surf):
    """Bloquea la imagen del mundo a la rejilla de PX px (reduce x2 por vecino mas cercano y vuelve a ampliar)."""
    w, h = surf.get_size()
    b = _pix_buf[0]
    if b is None or b.get_size() != (w // PX, h // PX):
        b = _pix_buf[0] = pygame.Surface((w // PX, h // PX)).convert()
    pygame.transform.scale(surf, (w // PX, h // PX), b)
    pygame.transform.scale(b, (w, h), surf)


# ---------------- FUENTE DE PIXEL (HUD, carteles, avisos de interaccion) ----------------
# Letra de pixel propia, 5x7 (mayusculas) + 2 filas arriba para tildes, dibujada en la grilla de ARTE y ampliada
# x PX como el resto del mundo, con contorno oscuro de 1 pixel de arte. Ancho proporcional (se recortan las columnas
# vacias). Las minusculas se muestran en mayuscula (estilo de los RPG de pixel clasicos).
_PF = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#..##", "#...#", "#...#", ".####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"),
    "J": ("..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": (".#.", "##.", ".#.", ".#.", ".#.", ".#.", "###"),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("#...#", "#...#", "#...#", "#####", "....#", "....#", "....#"),
    "5": ("#####", "#....", "#....", "####.", "....#", "....#", "####."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    ":": (".", "#", ".", ".", "#", ".", "."),
    ".": (".", ".", ".", ".", ".", ".", "#"),
    ",": ("..", "..", "..", "..", "..", ".#", "#."),
    "!": ("#", "#", "#", "#", "#", ".", "#"),
    "¡": ("#", ".", "#", "#", "#", "#", "#"),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "¿": ("..#..", ".....", "..#..", ".#...", "#....", "#...#", ".###."),
    "/": ("....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", ".#.##", "#..##"),
    "+": ("...", ".#.", ".#.", "###", ".#.", ".#.", "..."),
    "-": ("...", "...", "...", "###", "...", "...", "..."),
    "=": ("...", "...", "###", "...", "###", "...", "..."),
    "(": (".#", "#.", "#.", "#.", "#.", "#.", ".#"),
    ")": ("#.", ".#", ".#", ".#", ".#", ".#", "#."),
    "[": ("##", "#.", "#.", "#.", "#.", "#.", "##"),
    "]": ("##", ".#", ".#", ".#", ".#", ".#", "##"),
    "'": ("#", "#", ".", ".", ".", ".", "."),
    '"': ("#.#", "#.#", "...", "...", "...", "...", "..."),
    "<": ("...#", "..#.", ".#..", "#...", ".#..", "..#.", "...#"),
    ">": ("#...", ".#..", "..#.", "...#", "..#.", ".#..", "#..."),
    "·": (".", ".", ".", "#", ".", ".", "."),
    "…": (".....", ".....", ".....", ".....", ".....", ".....", "#.#.#"),
    "_": ("....", "....", "....", "....", "....", "....", "####"),
    ";": ("..", ".#", "..", "..", ".#", ".#", "#."),
    "*": (".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."),
    "–": ("....", "....", "....", "####", "....", "....", "...."),
    "—": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "«": (".....", ".....", "..#.#", ".#.#.", "#.#..", ".#.#.", "..#.#"),
    "»": (".....", ".....", "#.#..", ".#.#.", "..#.#", ".#.#.", "#.#.."),
    "$": ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    "&": (".##..", "#..#.", ".##..", ".#...", "#.#.#", "#..#.", ".##.#"),
    "#": (".#.#.", "#####", ".#.#.", ".#.#.", ".#.#.", "#####", ".#.#."),
    "←": (".....", "..#..", ".#...", "#####", ".#...", "..#..", "....."),
    "→": (".....", "..#..", "...#.", "#####", "...#.", "..#..", "....."),
    "↑": ("..#..", ".###.", "#.#.#", "..#..", "..#..", "..#..", "..#.."),
    "↓": ("..#..", "..#..", "..#..", "..#..", "#.#.#", ".###.", "..#.."),
    "▲": (".....", ".....", "..#..", ".###.", "#####", ".....", "....."),
    "▼": (".....", ".....", "#####", ".###.", "..#..", ".....", "....."),
    "×": (".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    "|": ("#", "#", "#", "#", "#", "#", "#"),
    "~": (".....", ".....", ".#...", "#.#.#", "...#.", ".....", "....."),
    "`": ("#.", ".#", "..", "..", "..", "..", ".."),
    "\\": ("#....", "#....", ".#...", "..#..", "...#.", "....#", "....#"),
    "ª": (".##", "..#", "###", "#.#", "###", "...", "..."),
    "º": (".#.", "#.#", ".#.", "...", "###", "...", "..."),
    "°": (".#.", "#.#", ".#.", "...", "...", "...", "..."),
    "♥": (".....", "##.##", "#####", "#####", ".###.", "..#..", "....."),
    " ": ("..", "..", "..", "..", "..", "..", ".."),
}
_PF_ACC = {"Á": "A", "É": "E", "Í": "I", "Ó": "O", "Ú": "U", "Ñ": "N", "Ü": "U"}
_pf_cache = {}

# MINUSCULAS de la letra de pixel (modo "mixto", para dialogos, carteles y cajas de texto largas): 7 filas de letra
# (las 2 de arriba son la parte alta de b, d, h, k, l, t) + 2 filas de descendentes (g, j, p, q, y). Mismo grosor y
# contorno que las mayusculas: es la MISMA tipografia del juego, solo que se lee mejor en parrafos.
_PF_LOW = {
    "a": (".....", ".....", ".###.", "....#", ".####", "#...#", ".####"),
    "b": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    "c": ("....", "....", ".###", "#...", "#...", "#...", ".###"),
    "d": ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    "e": (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
    "f": ("..##", ".#..", ".#..", "####", ".#..", ".#..", ".#.."),
    "g": (".....", ".....", ".####", "#...#", "#...#", "#...#", ".####", "....#", ".###."),
    "h": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "i": ("#", ".", "#", "#", "#", "#", "#"),
    "j": ("..#", "...", "..#", "..#", "..#", "..#", "..#", "#.#", ".#."),
    "k": ("#...", "#...", "#..#", "#.#.", "##..", "#.#.", "#..#"),
    "l": ("##.", ".#.", ".#.", ".#.", ".#.", ".#.", "..#"),
    "m": (".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"),
    "n": (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "o": (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    "p": (".....", ".....", "####.", "#...#", "#...#", "#...#", "####.", "#....", "#...."),
    "q": (".....", ".....", ".####", "#...#", "#...#", "#...#", ".####", "....#", "....#"),
    "r": ("....", "....", "#.##", "##..", "#...", "#...", "#..."),
    "s": ("....", "....", ".###", "#...", ".##.", "...#", "###."),
    "t": (".#..", ".#..", "####", ".#..", ".#..", ".#..", "..##"),
    "u": (".....", ".....", "#...#", "#...#", "#...#", "#...#", ".####"),
    "v": (".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "w": (".....", ".....", "#...#", "#...#", "#.#.#", "#.#.#", ".#.#."),
    "x": (".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    "y": (".....", ".....", "#...#", "#...#", "#...#", "#...#", ".####", "....#", ".###."),
    "z": (".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"),
}
_PF_LOW_ACC = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ñ": "n", "ü": "u"}


def _pf_glyph(ch):
    """(filas de 9: 2 de tilde + 7 de letra, ancho) de un caracter."""
    ch = ch.upper()
    if ch in _PF:
        rows = _PF[ch]
        return ("." * len(rows[0]),) * 2 + tuple(rows), len(rows[0])
    base = _PF_ACC.get(ch)
    if base:
        rows = _PF[base]
        w = len(rows[0])
        if ch == "Ñ":
            top = (".##.#", "#..#.")
        elif ch == "Ü":
            top = (".....", ".#.#.")
        else:
            c = w // 2
            top = ("." * (c + 1) + "#" + "." * (w - c - 2), "." * c + "#" + "." * (w - c - 1))
            top = tuple(t[:w].ljust(w, ".") for t in top)
        return top + tuple(rows), w
    return _pf_glyph("?")


_pm_cache = {}
_pw_cache = {}


def _pm_glyph(ch):
    """Glifo del modo MIXTO (con minusculas): 11 filas = 2 de tilde + 7 de letra + 2 de descendentes. Cacheado."""
    r = _pm_cache.get(ch)
    if r is None:
        r = _pm_cache[ch] = _pm_glyph_build(ch)
    return r


def _pm_glyph_build(ch):
    if ch in _PF_LOW:
        rows = _PF_LOW[ch]
        w = len(rows[0])
        rows = tuple(rows) + ("." * w,) * (9 - len(rows))
        return ("." * w,) * 2 + rows, w
    base = _PF_LOW_ACC.get(ch)
    if base:
        rows, w = _pm_glyph_build(base)
        rows = list(rows)
        if ch == "ñ":
            acc = (".##.#", "#..#.")
        elif ch == "ü":
            acc = ("." * w, ".#.#."[:w].ljust(w, "."))
        elif ch == "í":
            return ("...", "...", "..#", ".#.", "...", ".#.", ".#.", ".#.", ".#.", "...", "..."), 3
        else:
            c = w // 2
            acc = (("." * (c + 1) + "#").ljust(w, ".")[:w], ("." * c + "#").ljust(w, ".")[:w])
        rows[2], rows[3] = acc[0][:w].ljust(w, "."), acc[1][:w].ljust(w, ".")
        return tuple(rows), w
    if ch == ",":                                                     # coma con colita (baja a los descendentes)
        return ("..",) * 6 + (".#", ".#", ".#", "#.", ".."), 2
    if ch == ";":
        return ("..",) * 4 + (".#", "..", "..", ".#", ".#", "#.", ".."), 2
    rows, w = _pf_glyph(ch)
    return tuple(rows) + ("." * w,) * 2, w


def pm_width(txt, scale=PX):
    """Ancho en pixeles de pantalla de txt en el modo MIXTO (sin dibujar nada). Cacheado."""
    k = (txt, scale)
    r = _pw_cache.get(k)
    if r is None:
        if len(_pw_cache) > 4000:
            _pw_cache.clear()
        r = _pw_cache[k] = (sum(_pm_glyph(c)[1] + 1 for c in str(txt)) + 3) * scale
    return r


def pm_prefix(txt, n, scale=PX):
    """Ancho de los primeros n caracteres (para el efecto de maquina de escribir sin re-dibujar la linea)."""
    return (1 + sum(_pm_glyph(c)[1] + 1 for c in str(txt)[:n]) + 1) * scale


_wrap_cache = {}


def pwrap(txt, width, scale=PX):
    """Corta txt en renglones que entren en width (letra de pixel, modo mixto). Respeta los saltos de linea."""
    k = (txt, width, scale)
    r = _wrap_cache.get(k)
    if r is not None:
        return list(r)
    if len(_wrap_cache) > 600:
        _wrap_cache.clear()
    r = _wrap_cache[k] = tuple(_pwrap(txt, width, scale))
    return list(r)


def _pwrap(txt, width, scale):
    out = []
    for para in str(txt).split("\n"):
        cur = ""
        for wd in para.split(" "):
            t = (cur + " " + wd) if cur else wd
            if cur and pm_width(t, scale) > width:
                out.append(cur)
                cur = wd
            else:
                cur = t
        out.append(cur)
    return out


def pfont_surf(txt, color=(255, 240, 200), scale=PX, outline=(16, 10, 14), shadow_=True, mixed=False, bold=False):
    """Superficie con txt en la letra de pixel (cacheada). scale = tamaño del pixel de arte (PX = 2 por defecto).
    mixed=True: con MINUSCULAS y descendentes (dialogos, carteles, cajas de texto); False: todo en mayusculas (HUD).
    bold=True: trazo doble (titulos, botones, numeros importantes)."""
    key = (txt, color, scale, outline, shadow_, mixed, bold)
    s = _pf_cache.get(key)
    if s is not None:
        return s
    if len(_pf_cache) > 2600:
        _pf_cache.clear()
    gl = [(_pm_glyph(c) if mixed else _pf_glyph(c)) for c in txt]
    b = 1 if bold else 0
    aw = sum(w + 1 + b for _, w in gl) + 2
    a = pygame.Surface((max(3, aw + 1), 14 if mixed else 12), pygame.SRCALPHA)
    x = 1
    hi = tuple(min(255, v + 40) for v in color)
    for rows, w in gl:
        for y, row in enumerate(rows):
            for i, c in enumerate(row):
                if c == "#":
                    cc = hi if y <= 3 else color                       # mitad de arriba un poco mas clara
                    a.set_at((x + i, 1 + y), cc)
                    if b:
                        a.set_at((x + i + 1, 1 + y), cc)
        x += w + 1 + b
    if outline:
        outline_art(a, outline)
        if shadow_:                                                    # sombra dura de 1 pixel abajo
            sh = pygame.Surface(a.get_size(), pygame.SRCALPHA)
            for yy in range(a.get_height() - 1):
                for xx in range(a.get_width()):
                    if a.get_at((xx, yy))[3] and not a.get_at((xx, yy + 1))[3]:
                        sh.set_at((xx, yy + 1), (*outline[:3], 200))
            sh.blit(a, (0, 0))
            a = sh
    s = _pf_cache[key] = pygame.transform.scale(a, (a.get_width() * scale, a.get_height() * scale))
    return s


def ptext(s, txt, x, y, color=(255, 240, 200), scale=PX, center=False, right=False, outline=(16, 10, 14), mixed=False,
          shadow_=True, upto=None):
    """Dibuja texto en la LETRA DE PIXEL (no pasa por la capa de texto en alta resolucion: es arte del juego).
    y = borde de arriba de las mayusculas. Devuelve el ancho en pixeles.
    mixed=True: con minusculas (dialogos, carteles). upto=n: solo los primeros n caracteres (maquina de escribir)."""
    sf = pfont_surf(str(txt), color, scale, outline, shadow_, mixed)
    w = sf.get_width()
    if center:
        x -= w // 2
    elif right:
        x -= w
    if upto is not None:
        cw = min(w, pm_prefix(txt, upto, scale) + scale) if mixed else w
        if cw > 0:
            s.blit(sf, (int(x), int(y) - 3 * scale), (0, 0, cw, sf.get_height()))
        return w
    s.blit(sf, (int(x), int(y) - 3 * scale))
    return w


def ptext_w(txt, scale=PX):
    return pfont_surf(str(txt), (255, 255, 255), scale).get_width()


_kcap = {}


def key_cap(label, scale=PX):
    """Teclita de pixel (para los avisos [E], [Q]...): tapa clara con borde, sombra abajo y la letra encima."""
    k = (label, scale)
    if k in _kcap:
        return _kcap[k]
    t = pfont_surf(label, (40, 30, 34), scale, None)
    tw = t.get_width() // scale
    aw = max(9, tw + 4)
    a = pygame.Surface((aw, 13), pygame.SRCALPHA)
    pygame.draw.rect(a, (16, 10, 14), (0, 0, aw, 13))
    pygame.draw.rect(a, (150, 136, 124), (1, 1, aw - 2, 11))
    pygame.draw.rect(a, (236, 228, 210), (1, 1, aw - 2, 9))
    pygame.draw.rect(a, (255, 252, 240), (2, 1, aw - 4, 1))
    sf = pygame.transform.scale(a, (aw * scale, 13 * scale))
    sf.blit(t, ((sf.get_width() - t.get_width()) // 2, -1 * scale))
    _kcap[k] = sf
    return sf


def wood_sign(txt, scale=PX):
    """Cartel de madera de pixel con el texto TALLADO (crema sobre tabla oscura), clavos y vetas. Cacheado."""
    k = ("sign", txt, scale)
    if k in _kcap:
        return _kcap[k]
    t = pfont_surf(txt, (255, 232, 170), 1, (40, 24, 12), False)
    tw = t.get_width()
    aw, ah = tw + 8, 14
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    pygame.draw.rect(a, (40, 24, 12), (0, 0, aw, ah))
    pygame.draw.rect(a, (138, 92, 52), (1, 1, aw - 2, ah - 2))
    pygame.draw.rect(a, (166, 116, 68), (1, 1, aw - 2, 1))
    for yy in (4, 8, 11):                                              # vetas
        pygame.draw.line(a, (118, 78, 44), (2, yy), (aw - 3, yy))
    for cx in (2, aw - 3):                                             # clavos
        a.set_at((cx, 2), (210, 210, 200)); a.set_at((cx, ah - 3), (210, 210, 200))
    a.blit(t, (4, 0))
    sf = _kcap[k] = pygame.transform.scale(a, (aw * scale, ah * scale))
    return sf


def ground_sign(txt, scale=PX, posts=2):
    """Cartel FISICO clavado en el suelo: tabla de madera con el texto tallado (letra de pixel, mixta), dos postes
    que entran en la tierra, matitas de pasto al pie. La superficie termina justo en el SUELO (anclar abajo-centro y
    ordenar por y con el resto del mundo). Cacheado."""
    k = ("gsign", txt, scale, posts)
    if k in _kcap:
        return _kcap[k]
    t = pfont_surf(txt, (255, 240, 196), 1, (22, 10, 4), False, True, True)    # letra clara, gruesa y con contorno
    tw = t.get_width()
    bw, bh = tw + 10, 15
    post_h = 11
    aw, ah = bw + 2, bh + post_h + 2
    a = pygame.Surface((aw, ah), pygame.SRCALPHA)
    px_ = (4, bw - 3) if posts == 2 else (bw // 2,)
    for p_ in px_:                                                     # postes (con lado claro y oscuro)
        pygame.draw.rect(a, (96, 62, 36), (p_, bh - 2, 3, post_h + 2))
        pygame.draw.rect(a, (138, 92, 52), (p_, bh - 2, 1, post_h + 2))
        pygame.draw.rect(a, (70, 44, 26), (p_ + 2, bh - 2, 1, post_h + 2))
        a.set_at((p_ - 1, ah - 2), (74, 120, 50)); a.set_at((p_ + 3, ah - 2), (74, 120, 50))   # pasto al pie
        a.set_at((p_ - 1, ah - 3), (96, 150, 62)); a.set_at((p_ + 4, ah - 3), (96, 150, 62))
    pygame.draw.rect(a, (30, 16, 8), (1, 0, bw, bh))                   # tabla de madera OSCURA (contraste con la letra)
    pygame.draw.rect(a, (92, 56, 30), (2, 1, bw - 2, bh - 2))
    pygame.draw.rect(a, (128, 84, 46), (2, 1, bw - 2, 1))
    pygame.draw.rect(a, (62, 36, 18), (2, bh - 2, bw - 2, 1))
    for yy in (5, 10):                                                 # vetas
        pygame.draw.line(a, (78, 46, 24), (3, yy), (bw - 2, yy))
    for cx in (3, bw - 2):                                             # clavos
        a.set_at((cx, 2), (214, 214, 204)); a.set_at((cx, bh - 3), (214, 214, 204))
    a.blit(t, (1 + (bw - tw) // 2, 0))
    outline_art(a, (34, 20, 12))
    sf = _kcap[k] = pygame.transform.scale(a, (aw * scale, ah * scale))
    return sf


def draw_ground_sign(s, txt, x, y, posts=2):
    """Dibuja el cartel con el pie de los postes en (x, y) = el suelo, con su sombra."""
    sg = ground_sign(txt, PX, posts)
    sk = ("gsh", sg.get_width())
    sh = _kcap.get(sk)
    if sh is None:
        sh = _kcap[sk] = pygame.Surface((sg.get_width() - 8, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 70), (0, 0, sg.get_width() - 8, 8))
    s.blit(sh, (int(x) - sh.get_width() // 2, int(y) - 5))
    s.blit(sg, (int(x) - sg.get_width() // 2, int(y) - sg.get_height() + 2))


_goth = {}


def gothic_surf(txt, scale=2, top=(236, 222, 200), bottom=(150, 40, 34), outline=(12, 0, 0)):
    """Letra GOTICA/EPICA de pixel para la pantalla de muerte: la misma letra mixta del juego pero con trazos dobles,
    banderines en diagonal arriba de cada asta y espolones abajo (estilo textura), degradado de hueso a sangre,
    contorno negro rojizo y sombra dura. Legible y retro. Cacheada."""
    key = (txt, scale, top, bottom, outline)
    r = _goth.get(key)
    if r is not None:
        return r
    if len(_goth) > 200:
        _goth.clear()
    gl = [_pm_glyph(c) for c in txt]
    aw = sum(w + 3 for _, w in gl) + 4
    hgt = 16
    a = pygame.Surface((aw, hgt), pygame.SRCALPHA)
    x = 2
    for rows, w in gl:
        on = set()
        for y, row in enumerate(rows):
            for i, c in enumerate(row):
                if c == "#":
                    on.add((i, y))
        pix = set()
        for (i, y) in on:
            pix.add((i, y)); pix.add((i + 1, y))                          # trazo doble
            if (i, y - 1) not in on and (i, y + 1) in on and (i - 1, y) not in on:
                pix.add((i - 1, y))                                        # banderin arriba-izquierda
            if (i, y + 1) not in on and (i, y - 1) in on and (i + 1, y) not in on:
                pix.add((i + 2, y))                                        # espolon abajo-derecha
        for (i, y) in pix:
            k = max(0.0, min(1.0, (y - 2) / 8.0))
            c = tuple(int(top[j] + (bottom[j] - top[j]) * k) for j in range(3))
            if (i - 1, y) not in pix:                                      # luz fria del lado izquierdo
                c = tuple(min(255, v + 26) for v in c)
            if 0 <= x + i < aw and 0 <= 2 + y < hgt:
                a.set_at((x + i, 2 + y), c)
        x += w + 3
    outline_art(a, outline)
    sh = pygame.Surface((aw + 1, hgt + 1), pygame.SRCALPHA)
    dark = a.copy()
    dark.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    sh.blit(dark, (1, 1))
    sh.blit(a, (0, 0))
    r = _goth[key] = pygame.transform.scale(sh, ((aw + 1) * scale, (hgt + 1) * scale))
    return r


# ---------------- TEXTO EN ALTA RESOLUCION (nitido a cualquier tamaño de ventana) ----------------
# El juego se dibuja en un lienzo de 960x540 que se amplia a la ventana. Si el texto se dibujara en ese lienzo,
# a 1920x1080 cada letra quedaria ampliada x2 (pixelada) y en escalas no enteras, borrosa.
# Solucion: el texto NO se pinta en el lienzo. Se anota (posicion virtual + estilo) y Game.present() lo renderiza
# DIRECTAMENTE en la ventana, con la fuente vectorial al tamaño real (size * escala). El layout no cambia: las
# medidas (anchos que devuelve text(), wrap()) siguen siendo las del lienzo virtual.
# Capas (para que un panel tape el texto que tiene abajo):
#   0 = mundo + HUD + notificaciones     1 = paneles modales (inventario, dialogos, menus de mascota...)
#   2 = superposiciones (tooltips): se dibujan con overlay(fn) al final, sobre todo lo demas.
HIRES = {"on": False, "sc": 1.0, "stage": 0, "targets": set(), "ops": ([], [], []), "over": [], "alpha": [255, 255, 255]}
_hi_fonts = {}
_hi_cache = {}


def hires_begin(sc, targets):
    """Lo llama Game al empezar cada frame. sc = escala ventana / lienzo. targets = superficies 'de pantalla'."""
    HIRES["on"] = sc > 1.05
    HIRES["sc"] = sc
    HIRES["stage"] = 0
    HIRES["targets"] = {id(t) for t in targets if t is not None}
    for q in HIRES["ops"]:
        del q[:]
    del HIRES["over"][:]
    del LATE[:]
    HIRES["alpha"][:] = [255, 255, 255]


def hires_stage(n, alpha=255):
    HIRES["stage"] = n
    HIRES["alpha"][n] = alpha


LATE = []


def overlay(s, fn):
    """Dibuja fn(superficie) por encima de TODO (tooltips): se difiere al final del cuadro (capa 2 con texto en alta
    resolucion; sin ella, flush_late() lo dibuja despues de todos los paneles). Asi nada lo tapa."""
    if HIRES["on"] and id(s) in HIRES["targets"]:
        HIRES["over"].append(fn)
    else:
        LATE.append((s, fn))


def flush_late():
    while LATE:
        s, fn = LATE.pop(0)
        fn(s)


def _hi_font(px, bold):
    key = (px, bold)
    f = _hi_fonts.get(key)
    if f is None:
        try:
            f = pygame.font.Font(_FONT_BOLD if bold else _FONT_REG, px)
        except Exception:
            f = pygame.font.Font(None, int(px / 0.72))
        _hi_fonts[key] = f
    return f


def _render_hi_ttf(s, size, color, outline, shadow, bold, sc):
    key = (s, size, color, outline, shadow, bold, round(sc, 3))
    surf = _hi_cache.get(key)
    if surf is not None:
        return surf
    if len(_hi_cache) > 900:
        _hi_cache.clear()
    f = _hi_font(max(8, int(round(size * 0.72 * sc))), bold)
    base = f.render(s, True, color)
    r = max(1, int(round((2 if outline else 1) * sc)))
    pad = r + 1
    surf = pygame.Surface((base.get_width() + pad * 2, base.get_height() + pad * 2), pygame.SRCALPHA)
    if outline or shadow:
        dark = f.render(s, True, (8, 8, 14))
        if outline:                                   # contorno redondo y fino (proporcional a la escala)
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if (dx or dy) and dx * dx + dy * dy <= r * r + 1:
                        surf.blit(dark, (pad + dx, pad + dy))
        else:                                         # sombra suave abajo a la derecha
            surf.blit(dark, (pad + r, pad + r))
    surf.blit(base, (pad, pad))
    _hi_cache[key] = (surf, pad)
    return surf, pad


def draw_hires(win, stage, ox, oy):
    """Renderiza en la ventana real los textos anotados en la capa 'stage' (letra de pixel a pixeles enteros)."""
    sc = HIRES["sc"]
    al = HIRES["alpha"][stage]
    for op in HIRES["ops"][stage]:
        if op[0] is _VEC:                                   # figura vectorial (iconos de cartas): a escala real
            _, fn, x, y, r = op
            if al < 255:
                R = int(r * sc) + 4
                tmp = pygame.Surface((R * 2, R * 2), pygame.SRCALPHA)
                fn(tmp, R, R, r * sc)
                tmp.set_alpha(al)
                win.blit(tmp, (int(ox + x * sc) - R, int(oy + y * sc) - R))
            else:
                fn(win, ox + x * sc, oy + y * sc, r * sc)
            continue
        (s, x, y, size, color, center, shadow, right, outline, bold) = op
        pix = max(2, int(size * TEXT_K * sc + 0.5))
        oc, sh = _text_style(color, outline, shadow)
        t = pfont_surf(s, tuple(color[:3]), pix, oc, sh, True, bold)
        w = _ink(s, bold) * pix
        X, Y = ox + x * sc, oy + y * sc
        tx = X - (w / 2.0 if center else (w if right else 0)) - pix
        if al < 255:
            t = t.copy()
            t.set_alpha(al)
        win.blit(t, (int(round(tx)), int(round(Y - pix))))


_VEC = object()


def vec(surf, fn, x, y, r):
    """Dibuja una figura VECTORIAL fn(destino, cx, cy, radio) centrada en (x, y) del lienzo. Con alta resolucion se
    dibuja directo en la ventana a su tamaño real (nitida, sin pixeles estirados); si no, en el lienzo."""
    if HIRES["on"] and id(surf) in HIRES["targets"] and not DEFER_TEXT[0]:
        HIRES["ops"][HIRES["stage"]].append((_VEC, fn, x, y, r))
    else:
        fn(surf, x, y, r)


def text(surf, s, x, y, size=22, color=(255, 255, 255), center=False, shadow=True, right=False, outline=False, bold=None):
    """Dibuja texto. outline=True: contorno grueso (HUD, numeros de dano). Devuelve el ancho (en el lienzo virtual)."""
    if not s:
        return 0
    if DEFER_TEXT[0]:
        TEXT_QUEUE.append(((s, x, y, size, color, center, shadow, right, outline, bold), {}))
        return 0
    size = tsize(size)
    if bold is None:
        bold = size >= TITLE_SIZE
    if HIRES["on"] and id(surf) in HIRES["targets"]:       # alta resolucion: se anota y lo dibuja present()
        HIRES["ops"][HIRES["stage"]].append((s, x, y, size, tuple(color), center, shadow, right, outline, bold))
        return font(size, bold).size(s)[0]
    pix, _u = _text_pix(size)
    oc, sh = _text_style(color, outline, shadow)
    t = pfont_surf(s, tuple(color[:3]), pix, oc, sh, True, bold)
    w = _ink(s, bold) * pix
    tx = x - (w // 2 if center else (w if right else 0)) - pix
    surf.blit(t, (int(tx), int(y - pix)))
    return w


def wrap(s, size, width):
    f = font(size)
    lines = []
    for para in s.split("\n"):
        cur = ""
        for w in para.split(" "):
            t = (cur + " " + w).strip()
            if f.size(t)[0] <= width or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text_block(surf, s, x, y, size, width, color=(235, 235, 235), gap=2):
    for ln in wrap(s, size, width):
        text(surf, ln, x, y, size, color)
        y += size + gap
    return y


# ---------------- variantes de sprite cacheadas (flash de dano, quemado, fantasma) ----------------
_fx_cache = {}


def fx_surface(surf, mode):
    """Igual que fx_img pero sobre cualquier superficie (la usa rig.py para las capas)."""
    s = surf.copy()
    if mode == "white":
        s.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
    elif mode == "red":
        s.fill((255, 110, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
    elif mode == "burn":
        s.fill((255, 185, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
    elif mode == "dark":
        s.fill((20, 6, 10, 255), special_flags=pygame.BLEND_RGBA_MULT)
    elif mode == "ice":
        s.fill((150, 205, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
        s.fill((40, 60, 90, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return s


def fx_img(rel, h, flip=False, mode="red", tint=None):
    """Version del sprite con efecto: 'white' (impacto), 'red' (herido), 'burn' (quemado), 'dark' (silueta).
    Cacheada: nunca se copia ni se pinta un sprite dentro del bucle de dibujo."""
    key = (rel, h, flip, mode, tint)
    s = _fx_cache.get(key)
    if s is None:
        base = img(rel, h, flip, tint)
        s = base.copy()
        if mode == "white":
            s.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_ADD)
        elif mode == "red":
            s.fill((255, 110, 110, 255), special_flags=pygame.BLEND_RGBA_MULT)
        elif mode == "burn":
            s.fill((255, 185, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
        elif mode == "dark":
            s.fill((20, 6, 10, 255), special_flags=pygame.BLEND_RGBA_MULT)
        _fx_cache[key] = s
    return s


# ---------------- sonido sintetizado (sin archivos) ----------------
_sounds = {}
_mixer_ok = None


def _mixer():
    global _mixer_ok
    if _mixer_ok is None:
        try:
            pygame.mixer.init(22050, -16, 1, 512)
            pygame.mixer.set_num_channels(24)            # golpes, muertes y musica se superponen sin cortarse
            _mixer_ok = True
        except Exception:
            _mixer_ok = False
    return _mixer_ok


def _tone(freqs, dur, vol=0.3, kind="square", slide=0.0, noise=0.0):
    rate = 22050
    n = int(rate * dur)
    buf = array.array("h")
    ph = 0.0
    for i in range(n):
        t = i / rate
        f = freqs[min(len(freqs) - 1, int(t / dur * len(freqs)))] * (1 + slide * t / dur)
        ph += f / rate
        v = (1.0 if (ph % 1.0) < 0.5 else -1.0) if kind == "square" else math.sin(ph * TAU)
        if noise:
            v = v * (1 - noise) + random.uniform(-1, 1) * noise
        env = min(1.0, i / 200) * max(0.0, 1 - i / n)
        buf.append(int(v * env * vol * 32000))
    return pygame.mixer.Sound(buffer=buf.tobytes())


SFX = {
    "blip": ([620, 560], 0.025, 0.07, "square", 0, 0),        # escritura de los dialogos (letra por letra)
    "hit": ([220, 160], 0.08, 0.3, "square", -0.4, 0.5), "crit": ([660, 880, 440], 0.16, 0.3, "square", 0.2, 0.2),
    "swing": ([300, 200], 0.06, 0.15, "sine", -0.5, 0.6), "hurt": ([150, 90], 0.18, 0.35, "square", -0.5, 0.4),
    "coin": ([880, 1320], 0.1, 0.25, "square", 0.0, 0.0), "win": ([523, 659, 784, 1046], 0.5, 0.25, "square", 0, 0),
    "boss": ([80, 70, 60], 0.7, 0.45, "square", -0.3, 0.3), "ui": ([500], 0.04, 0.15, "square", 0, 0),
    "shoot": ([700, 500], 0.07, 0.15, "sine", -0.4, 0.2), "quake": ([60, 50], 0.5, 0.5, "square", 0, 0.6),
    "meow": ([700, 900, 650], 0.25, 0.2, "sine", 0.1, 0.0), "horn": ([196, 196, 262], 0.6, 0.3, "square", 0, 0),
    # OJO DE REPUESTO: salpicon de agua, rugido del Cíclope y carrete forzado del minijuego epico
    "splash": ([320, 200, 140], 0.35, 0.3, "sine", -0.5, 0.85),
    "roar": ([110, 96, 80, 62], 0.9, 0.45, "square", -0.35, 0.45),
    "reel": ([1250, 980], 0.035, 0.1, "square", 0.0, 0.3),
    # puertas de la cabaña: crujido de bisagra al abrir y golpe sordo de madera al cerrar
    "door": ([210, 260, 190], 0.16, 0.12, "sine", 0.25, 0.35),
    "door_close": ([120, 90], 0.09, 0.28, "square", -0.4, 0.6),
}


# ---------------- PASOS (muy sutiles, de fondo) ----------------
# Un "paso" = rafaga corta de ruido filtrado con envolvente rapida; el filtro y el cuerpo cambian segun la superficie.
# Volumen MUY bajo (STEP_VOL x canal de efectos). Solo se llama cuando el heroe se DESPLAZA de verdad (ver Player).
STEP_VOL = 0.11
STEP_SURF = {  # superficie: (duracion s, corte del filtro 0..1, tono del cuerpo Hz o 0, mezcla del cuerpo)
    "pasto": (0.06, 0.18, 0, 0.0), "tierra": (0.07, 0.32, 110, 0.25), "piedra": (0.045, 0.6, 520, 0.18),
    "madera": (0.07, 0.3, 160, 0.5), "arena": (0.08, 0.12, 0, 0.0),
}
_step_snd = {}


def _make_step(surf, var):
    dur, cut, body, mix = STEP_SURF.get(surf, STEP_SURF["pasto"])
    rate = 22050
    n = int(rate * dur)
    rnd = random.Random(hash((surf, var)) & 0xFFFF)
    buf = array.array("h")
    lp = 0.0
    ph = 0.0
    for i in range(n):
        t = i / float(n)
        lp += (rnd.uniform(-1, 1) - lp) * cut                  # ruido pasabajos (pisada blanda)
        v = lp * 2.2
        if body:
            ph += body * (1.0 - 0.4 * t) / rate
            v = v * (1 - mix) + math.sin(ph * TAU) * mix
        env = min(1.0, i / 60.0) * (1.0 - t) ** 2.5
        buf.append(int(max(-1.0, min(1.0, v)) * env * 30000))
    return pygame.mixer.Sound(buffer=buf.tobytes())


def footstep(surf="pasto"):
    """Pasito sutil segun la superficie (pasto, tierra, piedra, madera, arena), con 3 variantes al azar."""
    if not _mixer():
        return
    try:
        vs = _step_snd.get(surf)
        if vs is None:
            vs = _step_snd[surf] = [_make_step(surf, k) for k in range(3)]
        snd = random.choice(vs)
        snd.set_volume(min(1.0, VOL["sfx"] * STEP_VOL * random.uniform(0.85, 1.15)))
        snd.play()
    except Exception:
        pass


VOL = {"sfx": 0.64, "music": 0.56}            # los fija settings.apply_audio() (maestro x canal)


# ---------------- MARTILLO DEL HERRERO (golpe de acero sobre el yunque) ----------------
# Sintesis por capas, sin archivos: CLANG = parciales metalicos INARMONICOS (relacion de un yunque: 1, 2.76, 5.40,
# 8.93) con caida larga + CHOQUE = rafaga de ruido brillante de 6 ms + CUERPO = seno grave cortito (el peso del
# martillo). 4 variantes de tono (x0.92..x1.08) para que no suene a loop. anvil_hit(dist) atenua con la distancia.
_anvil = []
ANVIL_RANGE = 420.0              # px: a esta distancia (o mas) ya no se oye


def _make_anvil(pitch):
    rate = 22050
    dur = 0.42
    n = int(rate * dur)
    buf = array.array("h")
    base = 1180.0 * pitch
    parts = ((1.0, 1.0, 0.10), (2.76, 0.55, 0.07), (5.40, 0.32, 0.045), (8.93, 0.18, 0.03))
    rnd = random.Random(int(pitch * 1000))
    for i in range(n):
        t = i / rate
        v = 0.0
        for r_, a_, tau in parts:
            v += math.sin(TAU * base * r_ * t) * a_ * math.exp(-t / tau)
        v += math.sin(TAU * 140 * pitch * t) * 0.6 * math.exp(-t / 0.03)            # cuerpo: el peso del golpe
        if t < 0.006:
            v += rnd.uniform(-1, 1) * 0.9 * (1 - t / 0.006)                           # choque
        v = math.tanh(v * 1.1) * min(1.0, i / 20.0)
        buf.append(int(v * 0.55 * 32000))
    return pygame.mixer.Sound(buffer=buf.tobytes())


def anvil_hit(d=0.0):
    """Martillazo sobre el yunque, con variacion de tono y volumen segun la distancia d (px) al heroe."""
    if not _mixer() or d >= ANVIL_RANGE:
        return
    try:
        if not _anvil:
            _anvil.extend(_make_anvil(p_) for p_ in (0.92, 0.97, 1.03, 1.08))
        snd = random.choice(_anvil)
        k = max(0.0, 1.0 - d / ANVIL_RANGE)
        snd.set_volume(min(1.0, VOL["sfx"] * 0.55 * (0.15 + 0.85 * k * k) * random.uniform(0.9, 1.05)))
        snd.play()
    except Exception:
        pass


# ---------------- GOLPES Y MUERTES (sintesis por capas, sin archivos) ----------------
# Cada sonido se arma como en un estudio, sumando capas cortas:
#   CUERPO  = seno grave que cae de tono muy rapido (el "pum" que se siente en el pecho)
#   ATAQUE  = rafaga de ruido brillante de pocos milisegundos (el "chas" del contacto)
#   CARNE   = ruido filtrado grave con envolvente corta (el "crunch")
#   CHOQUE  = parciales metalicos inarmonicos (solo el critico: suena a acero)
#   SQUELCH = ruido con filtro que se cierra (muerte: el cuerpo que revienta) + crujidos de hueso
# Se saturan suave (tanh) para que peguen fuerte sin distorsionar. Hay 3 variantes de cada uno con tono al azar,
# asi 20 golpes seguidos no suenan identicos.
RATE = 22050


def _env(t, tau):
    return math.exp(-t / tau)


def _lp(prev, x, k):
    """Filtro pasa-bajos de un polo (k 0..1: mas chico = mas grave)."""
    return prev + (x - prev) * k


def _render_snd(fn, dur, gain=1.0, drive=1.8):
    n = int(RATE * dur)
    buf = array.array("h")
    st = {}
    th = math.tanh(drive)
    for i in range(n):
        t = i / RATE
        v = fn(t, st)
        v = math.tanh(v * drive) / th                       # saturacion suave: pega fuerte sin romperse
        fade = min(1.0, i / 24.0) * min(1.0, (n - i) / 220.0)
        buf.append(int(max(-1.0, min(1.0, v * gain * fade)) * 32000))
    return pygame.mixer.Sound(buffer=buf.tobytes())


def _hit_fn(p):
    """Golpe que conecta: pum grave + chas + crunch corto."""
    def fn(t, st):
        ph = st.get("ph", 0.0) + (52 + 140 * p * math.exp(-t / 0.022)) / RATE
        st["ph"] = ph
        body = math.sin(ph * TAU) * _env(t, 0.055) * 0.95
        nz = random.uniform(-1, 1)
        lo = st["lo"] = _lp(st.get("lo", 0.0), nz, 0.18)
        click = (nz - lo) * _env(t, 0.006) * 0.9           # ataque brillante (paso-alto = ruido - grave)
        crunch = _lp(st.get("cr", 0.0), nz, 0.07)
        st["cr"] = crunch
        crunch *= _env(t, 0.03) * 2.6
        return body + click + crunch
    return fn


def _crit_fn(p):
    """Critico: golpe mas pesado + acero que resuena + sub-grave que empuja."""
    hit = _hit_fn(p * 0.85)
    parts = [(1180 * p, 0.6), (1777 * p, 0.45), (2630 * p, 0.3), (3410 * p, 0.18)]

    def fn(t, st):
        v = hit(t, st) * 1.1
        ring = sum(math.sin(TAU * f * t) * a for f, a in parts) * _env(t, 0.11) * 0.28
        sub = math.sin(TAU * (38 + 30 * math.exp(-t / 0.05)) * t) * _env(t, 0.12) * 0.7
        return v + ring + sub
    return fn


def _kill_fn(p, big=False):
    """Muerte: golpe seco, cuerpo que revienta (squelch: el filtro se cierra) y crujidos de hueso."""
    tb = 0.16 if big else 0.1
    sq_len = 0.42 if big else 0.26
    cracks = [0.0, 0.021, 0.047] + ([0.09, 0.13] if big else [])

    def fn(t, st):
        ph = st.get("ph", 0.0) + ((30 if big else 42) + (150 if big else 120) * p * math.exp(-t / 0.04)) / RATE
        st["ph"] = ph
        thud = math.sin(ph * TAU) * _env(t, tb) * 1.1
        nz = random.uniform(-1, 1)
        cut = 0.02 + 0.22 * math.exp(-t / (sq_len * 0.45))     # el filtro se cierra: "splorch"
        w = st["w"] = _lp(st.get("w", 0.0), nz, cut)
        wob = 0.65 + 0.35 * math.sin(TAU * (19 if big else 27) * t)
        squelch = w * 3.2 * wob * (1.0 - math.exp(-t / 0.012)) * _env(t, sq_len * 0.5)
        bone = 0.0
        for c in cracks:
            if c <= t < c + 0.008:
                hi = nz - st.get("lo", 0.0)
                bone += hi * _env(t - c, 0.0025) * 1.2
        st["lo"] = _lp(st.get("lo", 0.0), nz, 0.25)
        return thud + squelch + bone
    return fn


SFX_LAYERED = {     # nombre: (fabrica(pitch) -> fn, duracion, ganancia, saturacion)
    "hit": (lambda p: _hit_fn(p), 0.16, 0.55, 1.9),
    "crit": (lambda p: _crit_fn(p), 0.34, 0.6, 2.0),
    "kill": (lambda p: _kill_fn(p), 0.40, 0.62, 2.1),
    "kill_big": (lambda p: _kill_fn(p, True), 0.72, 0.7, 2.2),
}
_variants = {}
_last_play = {}
SFX_GAP = {"hit": 0.03, "crit": 0.05, "kill": 0.04, "kill_big": 0.08}    # anti-ametralladora (muchos golpes juntos)


def _layered(name):
    vs = _variants.get(name)
    if vs is None:
        mk, dur, gain, drive = SFX_LAYERED[name]
        rnd = random.Random(hash(name) & 0xffff)
        vs = []
        for i in range(3):
            random.seed(rnd.random())
            vs.append(_render_snd(mk(rnd.uniform(0.9, 1.12)), dur, gain, drive))
        random.seed()
        _variants[name] = vs
    return random.choice(vs)


def sfx(name):
    if not _mixer():
        return
    if name in SFX_LAYERED:
        now = pygame.time.get_ticks() / 1000.0
        if now - _last_play.get(name, -9.0) < SFX_GAP.get(name, 0.0):
            return
        _last_play[name] = now
        try:
            s = _layered(name)
            s.set_volume(min(1.0, VOL["sfx"] * 1.25))
            s.play()
        except Exception:
            pass
        return
    s = _sounds.get(name)
    if s is None:
        try:
            s = _sounds[name] = _tone(*SFX[name])
        except Exception:
            return
    try:
        s.set_volume(min(1.0, VOL["sfx"] * 1.25))
        s.play()
    except Exception:
        pass


_music = {}
_cur_music = [None]
_music_job = [None]          # pista que se esta generando de a poco (sin trabar el juego)
_channel = [None]

# ---------------- MUSICA AMBIENTAL ----------------
# Antes: 8 notas en onda cuadrada repetidas cada 7 s (cansaba). Ahora: ambiente de RPG clasico, suave y largo:
#  "calma"   (explorar): pads de acordes con ataque lento (Am9 - Fmaj7 - Cmaj7 - Gsus2, 8 s c/u) + campanitas
#            pentatonicas esporadicas + un bajo muy suave. 32 s de bucle sin costura.
#  "combate" (oleadas):  mismo colchon en menor, un pulso grave lento y sordo (latido) y nada estridente.
#  "tension" (jefe / kraken): dron grave + pulso mas marcado + pad menor que sube. Sigue siendo suave.
# Se sintetiza a media frecuencia de a trozos (music_tick() en cada frame) para no congelar el juego.
_SIN = [math.sin(i / 4096.0 * TAU) for i in range(4096)]

_PROG = {
    "calma": [(220.0, 261.6, 329.6, 392.0, 493.9), (174.6, 220.0, 261.6, 329.6, 392.0),
              (130.8, 196.0, 246.9, 329.6, 392.0), (196.0, 246.9, 293.7, 392.0, 440.0)],
    "combate": [(110.0, 164.8, 220.0, 261.6), (98.0, 146.8, 196.0, 233.1), (87.3, 130.8, 174.6, 220.0), (82.4, 123.5, 164.8, 207.7)],
    "tension": [(55.0, 110.0, 164.8, 207.7), (55.0, 110.0, 155.6, 207.7), (49.0, 98.0, 146.8, 185.0), (52.0, 103.8, 155.6, 196.0)],
}
_BELLS = [523.3, 587.3, 659.3, 784.0, 880.0]


class _MusicJob:
    def __init__(self, kind):
        self.kind = kind
        init = pygame.mixer.get_init() or (22050, -16, 1)
        self.out_rate, self.chans = init[0], init[2]
        self.rate = self.out_rate // 2                       # se sintetiza a media frecuencia (pads graves: alcanza)
        self.dur = 32.0
        self.n = int(self.rate * self.dur)
        self.i = 0
        self.buf = array.array("h", bytes(self.n * 2))
        rnd = random.Random({"calma": 3, "combate": 5, "tension": 9}[kind])
        self.bells = []
        if kind == "calma":                                   # campanitas esporadicas (posiciones fijas: bucle exacto)
            t = 1.5
            while t < self.dur - 2:
                self.bells.append((t, rnd.choice(_BELLS)))
                t += rnd.uniform(2.2, 4.5)
        self.ph = {}

    def step(self, budget=1500):
        """Genera `budget` muestras. Devuelve True cuando termina."""
        kind, rate, n = self.kind, self.rate, self.n
        prog = _PROG[kind]
        seg = n // len(prog)
        tab = _SIN
        amp = {"calma": 0.055, "combate": 0.06, "tension": 0.07}[kind]
        end = min(n, self.i + budget)
        for i in range(self.i, end):
            t = i / rate
            ci = i // seg
            chord = prog[min(ci, len(prog) - 1)]
            lt = (i - ci * seg) / seg                          # posicion dentro del acorde (0..1)
            env = min(1.0, lt * 4.0) * min(1.0, (1 - lt) * 4.0) * 0.6 + 0.4 * (0.5 + 0.5 * math.cos((lt - 0.5) * math.pi))
            v = 0.0
            for k, f in enumerate(chord):                     # pad: senos con leve vibrato lento
                v += tab[int((t * f * (1 + 0.0015 * tab[int(t * 0.3 * 4096 + k * 900) & 4095])) * 4096) & 4095] / (1 + k * 0.35)
            v *= env * 0.42
            if kind == "calma":
                v += tab[int(t * chord[0] * 0.5 * 4096) & 4095] * 0.25 * env          # bajo suave
                for bt, bf in self.bells:
                    if bt <= t < bt + 2.5:                      # campanita: seno + armonico con caida exponencial
                        d = t - bt
                        e = math.exp(-d * 2.2) * min(1.0, d * 60)
                        v += (tab[int(d * bf * 4096) & 4095] + 0.3 * tab[int(d * bf * 2.01 * 4096) & 4095]) * e * 0.5
            else:
                bpm = 64 if kind == "combate" else 84
                bt = (t * bpm / 60.0) % 1.0                    # pulso grave sordo (latido), nada de onda cuadrada
                e = math.exp(-bt * 9) * (1.0 if kind == "tension" else 0.7)
                v += tab[int(bt * 48 * 4096 / (1 + bt * 2)) & 4095] * e * 0.8
                v += tab[int(t * chord[0] * 4096) & 4095] * 0.35                   # dron
            self.buf[i] = int(max(-1.0, min(1.0, v * amp * 4)) * 32000)
        self.i = end
        return self.i >= n

    def sound(self):
        # costura del bucle: mezcla los ultimos 1.5 s sobre los primeros
        x = int(self.rate * 1.5)
        b, n = self.buf, self.n
        for i in range(x):
            k = i / x
            b[i] = int(b[i] * k + b[n - x + i] * (1 - k))
        b = b[:n - x]
        rep = (self.out_rate // self.rate) * self.chans        # x2 en el tiempo y x canales
        out = array.array("h", bytes(len(b) * rep * 2))
        for r in range(rep):
            out[r::rep] = b
        return pygame.mixer.Sound(buffer=out.tobytes())


def music(kind):
    """kind: 'calma' (explorar) | 'combate' (oleadas) | 'tension' (jefe) | None. Cambia con fundido."""
    if kind == _cur_music[0] or not _mixer():
        return
    _cur_music[0] = kind
    try:
        if _channel[0] is not None:
            _channel[0].fadeout(1200)
            _channel[0] = None
        if kind is None:
            return
        if kind in _music:
            _play_music(kind)
        elif _music_job[0] is None or _music_job[0].kind != kind:
            _music_job[0] = _MusicJob(kind)
    except Exception:
        pass


def _play_music(kind):
    snd = _music[kind]
    snd.set_volume(VOL["music"])
    _channel[0] = snd.play(loops=-1, fade_ms=2500)


def music_tick():
    """Llamar una vez por frame: avanza la sintesis de la pista pedida (unos pocos ms) y la arranca al terminar."""
    job = _music_job[0]
    if job is None:
        return
    try:
        if job.step():
            _music[job.kind] = job.sound()
            _music_job[0] = None
            if _cur_music[0] == job.kind:
                _play_music(job.kind)
    except Exception:
        _music_job[0] = None


def refresh_music_volume():
    """Aplica el volumen actual a la pista que esta sonando (para el slider de Opciones)."""
    try:
        m = _music.get(_cur_music[0])
        if m is not None:
            m.set_volume(VOL["music"])
    except Exception:
        pass


# ---------------- entrada ----------------
class Input:
    def __init__(self):
        self.down = set()
        self.pressed = set()
        self.clicks = []
        self.rclicks = []            # clic DERECHO (suelta/cancela lo que tenes agarrado en el inventario)
        self.mouse = (0, 0)
        self.mdown = False           # boton izquierdo mantenido (arrastrar: acariciar mascotas)
        self.typed = ""
        self.text = ""               # texto de TEXTINPUT (con tildes y ñ, incluso con teclas muertas): consola F1
        self.wheel = 0
        self.map = lambda p: p       # Game lo reemplaza: pixel de ventana -> pixel de la pantalla virtual 960x576
        self.binds = lambda a: ()    # Game lo reemplaza por settings.S.keys: accion -> tupla de teclas

    def begin(self):
        self.pressed.clear()
        self.clicks.clear()
        self.rclicks.clear()
        self.typed = ""
        self.text = ""
        self.wheel = 0
        self.mouse = self.map(pygame.mouse.get_pos())

    def feed(self, e):
        if e.type == pygame.KEYDOWN:
            self.down.add(e.key)
            self.pressed.add(e.key)
            if getattr(e, "unicode", ""):
                self.typed += e.unicode
        elif e.type == pygame.TEXTINPUT:
            self.text += e.text
        elif e.type == pygame.KEYUP:
            self.down.discard(e.key)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.clicks.append(self.map(e.pos))
            self.mdown = True
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            self.rclicks.append(self.map(e.pos))
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            self.mdown = False
        elif e.type == pygame.MOUSEWHEEL:
            self.wheel += e.y

    def key(self, *ks):
        return any(k in self.down for k in ks)

    def hit(self, *ks):
        return any(k in self.pressed for k in ks)

    # --- acciones remapeables (usar SIEMPRE estas en el juego en vez de teclas fijas)
    def a_down(self, action):
        return any(k in self.down for k in self.binds(action))

    def a_hit(self, action):
        return any(k in self.pressed for k in self.binds(action))

    def mouse_down(self):
        return pygame.mouse.get_pressed()[0]


def seg_point_dist(ax, ay, bx, by, px, py):
    """Distancia del punto P al segmento AB y el punto mas cercano (para colision 'barrida' de proyectiles)."""
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
    cx, cy = ax + vx * t, ay + vy * t
    return math.hypot(px - cx, py - cy), cx, cy


def inside(p, x, y, w, h):
    return x <= p[0] < x + w and y <= p[1] < y + h


def dist(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)


def norm(dx, dy):
    d = math.hypot(dx, dy)
    return (dx / d, dy / d) if d > 1e-6 else (0.0, 0.0)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def ang_diff(a, b):
    d = (a - b + math.pi) % TAU - math.pi
    return d


# =====================================================================  AYUDANTES DE PIXEL ART (grilla de arte)
def px_up(art):
    """Amplia un dibujo hecho en la grilla de ARTE (1 px = 1 pixel de arte) por el factor ENTERO PX.
    Es la unica forma permitida de llevar arte procedural a pantalla: nitido y con la misma densidad que todo."""
    w, h = art.get_size()
    return pygame.transform.scale(art, (w * PX, h * PX))


def outline_art(art, col=(30, 20, 18), skip=()):
    """Contorno de 1 pixel de arte alrededor de todo lo opaco (como el resto de sprites). Devuelve la misma superficie.
    skip: colores que no generan contorno (lineas finas como cuerdas)."""
    w, h = art.get_size()
    src = pygame.image.tobytes(art, "RGBA")

    def solid(x, y):
        i = (y * w + x) * 4
        return src[i + 3] > 40 and (src[i], src[i + 1], src[i + 2]) not in skip

    pts = []
    for y in range(h):
        for x in range(w):
            if src[(y * w + x) * 4 + 3] <= 40:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and solid(nx, ny):
                        pts.append((x, y))
                        break
    for p in pts:
        art.set_at(p, col)
    return art


def shade(c, k):
    """Aclara (k>0) u oscurece (k<0) un color en k unidades, sin salir de 0..255."""
    return tuple(max(0, min(255, v + k)) for v in c[:3])


_water_cache = {}


def water_block(frame=0):
    """Bloque de AGUA 256x256 (128x128 de arte, se repite sin costuras), 4 cuadros de animacion.
    Fondo profundo en manchas de 3 tonos, crestas de ola en forma de arco con sombra y destellos que titilan
    (cambian por cuadro). Cacheado y convertido: dibujar el mar son solo blits."""
    frame %= 4
    blk = _water_cache.get(frame)
    if blk is not None:
        return blk
    rnd = random.Random(4321)
    a = pygame.Surface((128, 128))
    a.fill((32, 90, 148))
    tones = ((29, 84, 140), (36, 98, 156), (27, 78, 132), (40, 104, 162))
    for _ in range(46):                                         # manchas de profundidad
        x0, y0, c = rnd.randrange(128), rnd.randrange(128), rnd.choice(tones)
        for _k in range(rnd.randint(3, 6)):
            x, y = x0 + rnd.randint(-9, 9), y0 + rnd.randint(-3, 3)
            rx, ry = rnd.randint(4, 9), rnd.randint(1, 3)
            for ox_ in (-128, 0, 128):
                for oy_ in (-128, 0, 128):
                    pygame.draw.ellipse(a, c, (x + ox_ - rx, y + oy_ - ry, rx * 2, ry * 2))
    for _ in range(300):                                        # textura fina horizontal (agua, no pasto)
        x, y = rnd.randrange(128), rnd.randrange(128)
        c = rnd.choice(((26, 76, 128), (44, 110, 168)))
        a.set_at((x, y), c); a.set_at(((x + 1) % 128, y), c)
    for _ in range(34):                                         # crestas: arco claro + sombra debajo
        x, y = rnd.randrange(128), rnd.randrange(2, 126)
        n = rnd.choice((3, 4, 5))
        for k in range(n):
            yy = y - (1 if 0 < k < n - 1 else 0)
            a.set_at(((x + k) % 128, yy), (104, 170, 214))
            a.set_at(((x + k) % 128, yy + 1), (24, 70, 122))
        a.set_at(((x + n // 2) % 128, y - 2), (150, 205, 235))
    r2 = random.Random(77 + frame * 13)                         # destellos: distintos en cada cuadro
    for _ in range(14):
        x, y = r2.randrange(1, 127), r2.randrange(1, 127)
        a.set_at((x, y), (215, 240, 255))
        if r2.random() < 0.4:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a.set_at((x + dx, y + dy), (130, 195, 235))
    blk = px_up(a).convert()
    _water_cache[frame] = blk
    return blk


def draw_water(s, ox, oy, t, top=None):
    """Pinta agua animada (deriva lenta + cambio de cuadro). top: y de pantalla desde donde empieza el agua."""
    blk = water_block(int(t * 3))
    dx = (int(t * 5) % 128) * PX                                # deriva de 1 pixel de arte por paso
    dy = int(math.sin(t * 0.6) * 2) * PX
    top = -10**6 if top is None else int(top)
    x0 = int((ox - dx) // 256) * 256 + dx
    y0 = int((oy - dy) // 256) * 256 + dy
    for gy in range(y0 - 256, int(oy + H) + 256, 256):
        sy = gy - oy
        if sy + 256 <= max(top, 0) or sy >= H:
            continue
        cut = max(0, top - sy)
        for gx in range(x0 - 256, int(ox + W) + 256, 256):
            sx = gx - ox
            if sx + 256 <= 0 or sx >= W:
                continue
            if cut:
                s.blit(blk, (sx, sy + cut), (0, cut, 256, 256 - cut))
            else:
                s.blit(blk, (sx, sy))
