"""Genera los sprites de los GNOMOS ENEMIGOS (campamento y fortaleza) desde mapas de pixeles.

ESTILO: el MISMO gnomo de la aldea (maldito/world.py, GNOME / gnome_sprite): gorro puntiagudo con la franja de brillo a
la izquierda, ala del gorro como linea oscura, carita angosta con ojos de un pixel y nariz rosada, barba blanca ancha,
mangas a los costados con la mano de piel, cinturon y piernitas cortas con zapatos. Lo unico que cambia entre los tres
es el COLOR del gorro y de la ropa y el ARMA que llevan en la mano:
  gnomo_guardia   gorro de ACERO (casco con la misma forma), ropa de placas gris, MARTILLO DE GUERRA
  gnomo           gorro ROJO, ropa VERDE (como los de la aldea), MAZA CON CLAVOS
  gnomo_honda     gorro de CUERO marron, ropa marron, HONDA (horqueta con piedra)

Grilla del rig (maldito/rig.py, igual que los orcos): cada celda = bloque de 4x4 px en un PNG de 240x240; en el juego
1 celda = 1 pixel de arte.
  - columnas 19..24 (x >= 152 en el PNG) = ARMA (gira alrededor de la mano; la mano va dibujada en el arma),
  - filas desde la 19 (y >= legs_top = 176) = PIERNAS (se separan en x = 120, columna 11),
  - 'z' = sombra horneada (el juego la reemplaza por la sombra dinamica).
Uso (desde la carpeta ElMalditoJuego):  python herramientas/gnomos_pixelart.py
(funciona con Pillow o, si no esta instalado, con pygame)
"""
import os

CELL = 4
X0, Y0 = 76, 100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sprites", "enemigos")

# colores BASE = los del gnomo de la aldea (world.GNOME): piel, ojos, nariz, barba, cinturon, pantalon y zapatos
BASE = {
    "o": (22, 14, 12),
    "S": (236, 196, 160), "E": (30, 22, 26), "N": (214, 130, 110),
    "B": (240, 240, 236), "b": (196, 196, 200),
    "K": (70, 46, 26), "U": (232, 192, 72),
    "P": (70, 54, 44), "p": (54, 40, 32), "O": (50, 34, 26),
    "F": (236, 196, 160),                                              # mano (en el arma) = misma piel
    # arma
    "M": (196, 200, 210), "m": (128, 132, 144), "j": (226, 232, 242), "D": (150, 24, 30),
    "C": (130, 88, 52), "c": (88, 58, 34), "A": (120, 84, 52), "s": (236, 236, 228),
    "T": (120, 116, 110), "t": (170, 166, 158),
}


def _shade(c, k):
    return tuple(max(0, min(255, v + k)) for v in c)


def kind_pal(hat, cloth):
    """H gorro, h brillo del gorro (+40, como world.gnome_sprite), Q ropa, q ropa en sombra."""
    return {"H": hat, "h": _shade(hat, 40), "Q": cloth, "q": _shade(cloth, -28)}


PALS = {
    "gnomo": kind_pal((200, 52, 44), (64, 120, 64)),                   # = GN_HATS[0] / GN_CLOTH[0] de la aldea
    "gnomo_honda": kind_pal((120, 84, 52), (120, 84, 54)),             # cuero
    "gnomo_guardia": kind_pal((150, 158, 172), (124, 130, 146)),       # acero
}
SHADOW = (0, 0, 0, 102)

# Cuerpo: el GNOME de la aldea corrido 2 columnas y 1 fila (para que las piernas caigan en la zona del rig), con el
# brazo derecho estirado hasta el arma (la mano esta dibujada en el arma, columnas 20-21, filas 15-16).
BODY = [
    "...................",
    ".........o.........",
    "........oHo........",
    "........oHHo.......",
    ".......oHHHo.......",
    ".......oHHHHo......",
    "......oHhHHHHo.....",
    ".....oHhHHHHHHo....",
    ".....oooooooooo....",
    "......oSSSSSSo.....",
    "......oSEoSESo.....",
    "......oSSNNSSo.....",
    ".....oBBBBBBBBo....",
    "....oQBBBBBBBBQQQo.",
    "....oQQBBBBBBQQQQQo",
    "....oSQQBBBBQQqqQQo",
    ".....oQQQQQQQQooooo",
    ".....oKKKKUKKKo....",
    ".....oQQQQQQQQo....",
    "......oPPooPPo.....",
    "......oPpooPpo.....",
    "......oPPooPPo.....",
    ".....oOOOooOOOo....",
    ".....oooooooooo....",
    "...zzzzzzzzzzzzzz..",
    ".....zzzzzzzzzz....",
]

WEAPONS = {
    # martillo de guerra: cabeza de acero con banda, mango largo con cuero
    "gnomo_guardia": [
        "......", "......", "......", "......", "oooooo", "oMMMjo", "oMmMMo", "oDDDDo", "oMMmMo", "omMMmo",
        "oooooo", "..oCo.", "..oCo.", "..oco.", "..oAo.", ".oFFo.", ".oFFo.", "..oAo.", "..oco.", "..oCo.",
        "..ooo.",
    ],
    # maza de madera con clavos
    "gnomo": [
        "......", "......", "......", "......", ".s..s.", "ooooo.", "oCCCos", "oCDCo.", "sCCco.", "occCos",
        "oCcCo.", ".ooo..", "..oCo.", "..oco.", "..oCo.", ".oFFo.", ".oFFo.", "..oco.", "..oo..", "......",
    ],
    # honda de horqueta con la goma tensa y una piedra
    "gnomo_honda": [
        "......", "......", "......", "......", "......", "......", "o...o.", "oC.Co.", "oCtCo.", ".oTo..",
        ".oCo..", "..oCo.", "..oCo.", "..oco.", "..oCo.", ".oFFo.", ".oFFo.", "..oco.", "..oo..", "......",
    ],
}


def rows_for(name):
    wpn = WEAPONS[name]
    rows = []
    for i, b in enumerate(BODY):
        assert len(b) == 19, (name, "cuerpo", i, len(b), b)
        w_ = (wpn[i][1:] + ".") if i < len(wpn) else "......"      # el arma pegada a la mano (sin hueco)
        assert len(w_) == 6, (name, "arma", i, len(w_), w_)
        rows.append(b + w_)
    return rows


def color_of(name, ch):
    if ch == "z":
        return SHADOW
    pal = PALS[name]
    return (pal[ch] if ch in pal else BASE[ch]) + (255,)


def build(name):
    rows = rows_for(name)
    path = os.path.join(OUT, name + ".png")
    try:
        from PIL import Image
        im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        px = im.load()
        put = lambda x, y, c: px.__setitem__((x, y), c)
        save = lambda: im.save(path)
    except ImportError:                                                  # sin Pillow: pygame
        import pygame
        im = pygame.Surface((240, 240), pygame.SRCALPHA)
        put = lambda x, y, c: im.set_at((x, y), c)
        save = lambda: pygame.image.save(im, path)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            col = color_of(name, ch)
            for yy in range(CELL):
                for xx in range(CELL):
                    put(X0 + c * CELL + xx, Y0 + r * CELL + yy, col)
    save()
    return path


if __name__ == "__main__":
    for nm in ("gnomo_guardia", "gnomo", "gnomo_honda"):
        print(build(nm))
