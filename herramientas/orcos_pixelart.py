"""Genera los sprites de los ORCOS (orco, arquero, brujo) desde mapas de pixeles.  REHECHOS DE CERO (pedido #10).

Criterio: el ESPIRITU de la primera version (orco bruto con rodete y cuchilla, arquero con capucha de cuero y arco,
brujo con capucha violeta de cuernos y baston de fuego verde) pero con el nivel de pixel art actual y MUCHO MENOS
recargado: zonas de color limpias, sombreado de 3 tonos con luz desde arriba a la izquierda, contorno oscuro de 1
pixel de arte, ojos rojos y casi sin accesorios (nada de cicatrices, correas, calaveras ni runas por todos lados).

Cada celda del mapa = un bloque de 4x4 px en el PNG de 240x240: la MISMA grilla y escala de siempre (en el juego,
1 celda = 1 pixel de arte). Se respetan las zonas que usa el rig (maldito/rig.py) para que las animaciones (piernas
que se separan, arma que gira alrededor de la mano) sigan funcionando igual:
  - columnas 19..24 (x >= 152 en el PNG) = ARMA + MANO (gira alrededor del agarre "grip" de rig.py),
  - filas desde legs_top = PIERNAS (se separan en x = 120, columna 11),
  - 'z' = sombra horneada (negro translucido; el juego la reemplaza por la sombra dinamica).
  orco     origen (76, 80)  piernas desde la fila 22 (y 168)  mano en (21, 17) = grip (160, 148)
  arquero  origen (76, 80)  piernas desde la fila 22 (y 168)  mano en (20, 12) = grip (156, 128)
  brujo    origen (76, 56)  piernas desde la fila 30 (y 176)  mano en (21, 21) = grip (160, 140)

Uso (desde la carpeta ElMalditoJuego):  python herramientas/orcos_pixelart.py   (con Pillow o, si no esta, pygame)
"""
import os
try:
    from PIL import Image
except ImportError:                       # sin Pillow: se genera igual con pygame (viene con el juego)
    Image = None

CELL = 4
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sprites", "enemigos")

PAL = {
    "o": (22, 16, 18),                                                   # contorno
    "L": (150, 196, 90), "G": (104, 152, 64), "g": (68, 110, 52), "d": (44, 74, 46),   # piel verde (3 tonos + fondo)
    "E": (236, 44, 32),                                                  # ojos rojos
    "b": (96, 22, 28), "T": (240, 232, 206),                             # boca y dientes / colmillos
    "H": (40, 30, 34), "h": (78, 62, 66),                                # pelo (rodete)
    "c": (160, 110, 66), "A": (116, 76, 46), "a": (80, 52, 34),          # cuero
    "M": (214, 220, 228), "m": (150, 158, 172), "n": (90, 96, 114),      # hierro
    "B": (176, 26, 30),                                                  # sangre (solo 2 gotas en la cuchilla)
    "s": (50, 36, 30),                                                   # cinturon / cuerda
    "P": (70, 54, 50), "p": (48, 36, 36), "F": (58, 40, 30),             # pantalon y botas
    "W": (126, 84, 48), "w": (86, 56, 34),                               # madera
    "K": (232, 224, 198),                                                # hueso (cuernos)
    "V": (130, 74, 160), "v": (96, 52, 124), "u": (64, 32, 86),          # tunica violeta
    "Q": (170, 255, 150), "q": (70, 200, 96),                            # fuego verde
}
SHADOW = (0, 0, 0, 102)


def row(*parts):
    """Une segmentos y valida el ancho del CUERPO (19 columnas)."""
    s = "".join(parts)
    assert len(s) == 19, (len(s), s)
    return s


# ------------------------------------------------------------------------------------------------ ORCO (bruto)
ORCO_BODY = [
    row("........ooo........"),
    row(".......oHhHo......."),                                          # rodete negro
    row(".......oHHHo......."),
    row(".....ooooooooo....."),
    row("....oLLLLGGGGGo...."),
    row("...oLLGGGGGGGGgo..."),
    row("oo.oLGGGGGGGGGgo.oo"),                                          # orejas puntiagudas
    row("oLooGgggGGGgggGoogo"),                                          # ceño
    row(".oLoGEoGGGGGEogogo."),                                          # ojos rojos
    row("..ooGGGGgGgGGGgoo.."),
    row("...oGbbbbbbbbbgo..."),                                          # bocaza abierta
    row("...oGTbTbbbTbTgo..."),
    row("...ogTTGGGGGTTgo..."),                                          # colmillos de abajo
    row("....ogggggggggo...."),
    row(".ooo.", "oGGGGGGGo", ".ooo."),
    row("oMMMo", "oAAGGGAAo", "oGGgo"),                                  # hombrera de hierro + chaleco abierto
    row("oMmno", "oAAGGGAAo", "oGGgo"),
    row("onnno", "oAcGgGcAo", ".oGGG"),                                  # brazo derecho a la mano del arma
    row("oGGgo", "oAAGgGAAo", "..oGg"),
    row("oAAao", "oAAgggAAo", "...oo"),                                  # brazalete
    row("oGGgo", "osssMssso", "....."),                                  # cinturon con hebilla
    row(".ooo.", "oPPPpPPPo", "....."),
    row(".....oPPPpooPPPpo.."),
    row(".....oPPPpooPPPpo.."),
    row(".....oPPPpooPPPpo.."),
    row("....oFFFFFooFFFFFo."),
    row("....oFFFFFooFFFFFo."),
    row("....oooooooooooooo."),
    row("..zzzzzzzzzzzzzzzz."),
    row("...zzzzzzzzzzzzzz.."),
    row("......zzzzzzzz....."),
]
ORCO_WPN = [   # cuchilla de hierro con filo claro y dos gotas de sangre; mango de madera
    "......", "oooo..", "oMMMo.", "oMmmno", "oMmmno", "oMBmno", "oMmmno", "oMmBno", "oMmmno", "onnnno",
    ".oWWo.", "..oWo.", "..oWo.", "..owo.", "..oWo.", "..oWo.", "oGGGo.", "GLGGo.", "gGgdo.", "oooo..",
    "..oWo.", "..oo..",
]

# ------------------------------------------------------------------------------------------------ ARQUERO ORCO
ARQ_BODY = [
    row("..................."),
    row("........ooo........"),
    row("......ooAAAoo......"),                                          # capucha de cuero
    row(".....oAcccAAAo....."),
    row("....oAcAAAAAAao...."),
    row("...oAAoooooooaAo..."),
    row("...oAoLGGGGGGgoAo.."),
    row("...oaoGEoGGEogoao.."),                                          # ojos rojos
    row("...oaoGGGgGGGgoao.."),
    row("....aoGTbbbbTgoa..."),                                          # colmillos
    row(".....ooggggggoo...."),
    row(".ooo.", "oocAAAcoo", "oGGGG"),                                  # brazo del arco ESTIRADO al frente
    row("oGGGo", "oAcAAAcAo", "oGLGG"),
    row("oGGgo", "oAAcAcAAo", "ogggg"),
    row("oGGgo", "oAAAcAAAo", "ooooo"),
    row("oGGgo", "oAAAAcAAo", "....."),                                  # correa de la aljaba
    row("oAAao", "oAAAAAcAo", "....."),
    row("oGGgo", "oAAAAAAco", "....."),
    row("oggdo", "osssMssso", "....."),
    row(".ooo.", "oPPPpPPpo", "....."),
    row(".....", "oPPPpPPpo", "....."),
    row(".....", "ooooooooo", "....."),
    row(".....oPPpo.oPPpo..."),
    row(".....oPPpo.oPPpo..."),
    row(".....oPPpo.oPPpo..."),
    row(".....oFFFo.oFFFo..."),
    row("....oFFFFo.oFFFFo.."),
    row("....oooooo.oooooo.."),
    row("..zzzzzzzzzzzzzzz.."),
    row("....zzzzzzzzzzz...."),
]
ARQ_WPN = [   # arco largo de madera con puño de cuero y cuerda; la mano lo toma en (20, 12)
    "......", "..oo..", "..oWo.", "...oWo", "...osW", "....oW", "....oW", "....oW", "...osw", "...oow",
    "....oW", "GGooAw", "GLGoAw", "ggooAw", "....oW", "....oW", "...osw", "....oW", "....oW", "...oWo",
    "..oWo.", "..oo..",
]

# ------------------------------------------------------------------------------------------------ BRUJO ORCO
BRU_BODY = [
    row("..................."),
    row("..o...........o...."),
    row("..Ko.........oK...."),                                          # cuernos de hueso
    row("..oKo.......oKo...."),
    row("...oKoooooooKo....."),
    row("...oVVVVVVVVVo....."),                                          # capucha violeta
    row("..oVVvvvvvvvVVo...."),
    row("..oVvooooooovVo...."),
    row("..oVvoLGGGGgovVo..."),
    row("..oVvoGEoGEoovVo..."),                                          # ojos rojos en la sombra
    row("..oVvoGGgGGgovVo..."),
    row("..oVvoGTbbTgovVo..."),                                          # colmillos
    row("..oVvuoggggouvVo..."),
    row("...oVvuoooouvVo...."),
    row("..oVVVVVVVVVVVo...."),
    row(".oVVVvVVVVVvVVVo..."),
    row(".oVVvVVVVVVVvVVo..."),
    row(".oVvVVVVqVVVVvVVo.."),                                          # UNA runa verde en el pecho
    row(".oVvVVVqQqVVVvVVo.."),
    row(".oVvVVVVqVVVVvVVVo."),
    row(".oVvVVVVVVVVVvVVVVo"),                                          # manga hacia el baston
    row(".oVvVVVVVVVVVvVuuuo"),
    row(".oVvVVVVVVVVVvVoooo"),
    row(".oVvVVVVVVVVVvVo..."),
    row("..oVvVVVVVVVVvVo..."),
    row("..oVvVVVVVVVVvVo..."),
    row("..oVvVVVVVVVVvVo..."),
    row("..ouvVuVVVVuVvuo..."),
    row("..ouuuuuuuuuuuuo..."),
    row("..oooooooooooooo..."),
    row(".....oPpo.oPpo....."),
    row(".....oPpo.oPpo....."),
    row("....oFFFo.oFFFo...."),
    row("....ooooo.ooooo...."),
    row("..zzzzzzzzzzzzzzz.."),
    row("...zzzzzzzzzzzzz..."),
    row(".....zzzzzzzzz....."),
]
BRU_WPN = [   # baston de madera con FUEGO VERDE sobre una horquilla de hueso; mano en (21, 21)
    "...Q..", "..QqQ.", ".QqQqQ", "..qQq.", "..oqo.", ".oKKKo", "..oWo.", "..oWo.", "..owo.", "..oWo.",
    "..oWo.", "..owo.", "..oWo.", "..oWo.", "..owo.", "..oWo.", "..oWo.", "..owo.", "..oWo.", "..oWo.",
    "..owo.", "oGGGo.", "GLGgo.", "ggdoo.", "..oWo.", "..owo.", "..oWo.", "..oWo.", "..owo.", "..oWo.",
    "..oWo.", "..oKo.", "...o..",
]


def build(body, wpn, x0, y0, name):
    rows = []
    for i, b in enumerate(body):
        assert len(b) == 19, (name, "cuerpo", i, len(b), b)
        w_ = wpn[i] if i < len(wpn) else "......"
        assert len(w_) == 6, (name, "arma", i, len(w_), w_)
        rows.append(b + w_)
    path = os.path.join(OUT, name + ".png")
    cells = [(c, r, SHADOW if ch == "z" else PAL[ch] + (255,))
             for r, row_ in enumerate(rows) for c, ch in enumerate(row_) if ch != "."]
    if Image is not None:
        im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        px = im.load()
        for c, r, col in cells:
            for yy in range(CELL):
                for xx in range(CELL):
                    px[x0 + c * CELL + xx, y0 + r * CELL + yy] = col
        im.save(path)
    else:
        import pygame
        im = pygame.Surface((240, 240), pygame.SRCALPHA)
        im.fill((0, 0, 0, 0))
        for c, r, col in cells:
            im.fill(col, (x0 + c * CELL, y0 + r * CELL, CELL, CELL))
        pygame.image.save(im, path)
    return path


if __name__ == "__main__":
    print(build(ORCO_BODY, ORCO_WPN, 76, 80, "orco"))
    print(build(ARQ_BODY, ARQ_WPN, 76, 80, "arquero"))
    print(build(BRU_BODY, BRU_WPN, 76, 56, "brujo"))
