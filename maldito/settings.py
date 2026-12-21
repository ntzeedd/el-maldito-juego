"""Opciones del jugador: teclas (remapeables), audio, calidad grafica, resolucion y limite de FPS.

Se guardan en %APPDATA%/ElMalditoJuego/opciones.json. Un unico objeto global: `S`.
  - S.key(accion)         -> codigo de tecla actual de una accion
  - S.quality_k()         -> multiplicador de particulas segun calidad
  - S.apply_audio()       -> empuja los volumenes a core.VOL
  - S.apply_display(game) -> aplica resolucion / pantalla completa
Para agregar una accion nueva: sumala a ACTIONS (+ ALIAS si tiene teclas fijas) y usala con inp.a_hit / inp.a_down.
"""
import json, os
import pygame
from . import core
from .core import save_dir, web_persist

# (id, nombre visible, tecla por defecto)
ACTIONS = [
    ("up", "Mover arriba", pygame.K_w), ("down", "Mover abajo", pygame.K_s),
    ("left", "Mover izquierda", pygame.K_a), ("right", "Mover derecha", pygame.K_d),
    ("attack", "Atacar", pygame.K_SPACE), ("dash", "Dash", pygame.K_LSHIFT),
    ("skill", "Habilidad 1", pygame.K_q), ("skill2", "Habilidad 2", pygame.K_x),
    ("potion_hp", "Poción de vida", pygame.K_r),
    ("potion_buff", "Poción de efecto", pygame.K_f), ("interact", "Interactuar", pygame.K_e),
    ("inventory", "Inventario", pygame.K_i), ("quests", "Misiones", pygame.K_j), ("character", "Inventario y estadísticas", pygame.K_c),
    ("pause", "Pausa", pygame.K_p),
]
# teclas fijas que SIEMPRE funcionan ademas de la remapeada (flechas, Tab, Esc...)
ALIAS = {
    "up": (pygame.K_UP,), "down": (pygame.K_DOWN,), "left": (pygame.K_LEFT,), "right": (pygame.K_RIGHT,),
    "dash": (pygame.K_RSHIFT,), "inventory": (pygame.K_TAB,), "pause": (pygame.K_ESCAPE,),
}
DEFAULT_BINDS = {a: k for a, _, k in ACTIONS}

QUALITY = ("Bajo", "Medio", "Alto")
RESOLUTIONS = [(960, 540), (1280, 720), (1600, 900), (1920, 1080)]     # todas 16:9; 1920x1080 = x2 exacto
FPS_CAPS = (30, 60, 120, 144, 0)               # 0 = sin limite
SCALE_MODES = ("Nítido", "Píxel exacto")        # como se estira la pantalla virtual a la ventana


def fps_label(v):
    return "Sin límite" if v == 0 else "%d FPS" % v


_NAMES = {pygame.K_SPACE: "Espacio", pygame.K_LSHIFT: "Shift", pygame.K_RSHIFT: "Shift der.", pygame.K_LCTRL: "Ctrl",
          pygame.K_RCTRL: "Ctrl der.", pygame.K_TAB: "Tab", pygame.K_ESCAPE: "Esc", pygame.K_RETURN: "Enter",
          pygame.K_UP: "↑", pygame.K_DOWN: "↓", pygame.K_LEFT: "←", pygame.K_RIGHT: "→", pygame.K_LALT: "Alt"}


def key_label(code):
    if code in _NAMES:
        return _NAMES[code]
    try:
        n = pygame.key.name(code).strip()
        if n:
            return n.upper() if len(n) <= 2 else n.capitalize()
    except Exception:
        pass
    return chr(code).upper() if 32 <= code < 127 else "Tecla %d" % code


# MIRA (crosshair) de partida: pixel art estilo Streets of Rogue, personalizable como en Valorant.
XH_COLORS = (("Blanco", (255, 255, 255)), ("Verde", (0, 255, 0)), ("Lima", (173, 255, 47)), ("Limón", (223, 255, 0)),
             ("Amarillo", (255, 255, 0)), ("Cian", (0, 255, 255)), ("Rosa", (255, 0, 255)), ("Rojo", (255, 60, 60)))
XH_DEFAULT = dict(xh_on=True, xh_col=0, xh_thick=2, xh_len=6, xh_gap=4, xh_outline=True, xh_dot=True, xh_alpha=1.0)
XH_LIMITS = dict(xh_thick=(1, 4), xh_len=(0, 12), xh_gap=(0, 12))

VIEW_CHUNKS = (2, 3, 4, 6)
VIEW_LABELS = ("Corta (2)", "Media (3)", "Larga (4)", "Máxima (6)")


class Settings:
    def __init__(self):
        self.binds = dict(DEFAULT_BINDS)
        self.master, self.music, self.sfx = 0.8, 0.7, 0.8      # 0..1
        self.quality = 2                                       # 0 bajo, 1 medio, 2 alto
        self.res = 0                                           # indice en RESOLUTIONS
        self.fullscreen = False
        self.scale_mode = 0                                    # 0 suave (smoothscale) / 1 pixel exacto (scale)
        self.fps = 1                                           # indice en FPS_CAPS (60 por defecto)
        self.show_fps = False
        self.lighting = True                                   # oscuridad + luz dinamica alrededor del heroe
        self.view = 1                                          # indice en VIEW_CHUNKS (distancia de vision del continente)
        for k_, v_ in XH_DEFAULT.items():                      # mira: color, grosor, largo, apertura, contorno, punto, opacidad
            setattr(self, k_, v_)
        self.path = os.path.join(save_dir(), "opciones.json")

    # ---- persistencia
    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return self
        for a, k in d.get("binds", {}).items():
            if a in self.binds and isinstance(k, int):
                self.binds[a] = k
        self.master = _f(d.get("master"), self.master); self.music = _f(d.get("music"), self.music); self.sfx = _f(d.get("sfx"), self.sfx)
        self.quality = _i(d.get("quality"), self.quality, len(QUALITY)); self.res = _i(d.get("res"), self.res, len(RESOLUTIONS))
        self.fps = _i(d.get("fps"), self.fps, len(FPS_CAPS)); self.fullscreen = bool(d.get("fullscreen", False))
        self.show_fps = bool(d.get("show_fps", False))
        self.lighting = bool(d.get("lighting", True))
        self.scale_mode = _i(d.get("scale_mode"), self.scale_mode, len(SCALE_MODES))
        self.view = _i(d.get("view"), self.view, len(VIEW_CHUNKS))
        self.xh_on = bool(d.get("xh_on", self.xh_on))
        self.xh_outline = bool(d.get("xh_outline", self.xh_outline))
        self.xh_dot = bool(d.get("xh_dot", self.xh_dot))
        self.xh_col = _i(d.get("xh_col"), self.xh_col, len(XH_COLORS))
        for k_, (lo, hi) in XH_LIMITS.items():
            v_ = d.get(k_)
            if isinstance(v_, int) and lo <= v_ <= hi:
                setattr(self, k_, v_)
        self.xh_alpha = max(0.1, _f(d.get("xh_alpha"), self.xh_alpha))
        return self

    def xhair(self):
        """Configuracion actual de la mira (tupla: sirve de clave de cache del dibujo)."""
        return (XH_COLORS[self.xh_col][1], self.xh_thick, self.xh_len, self.xh_gap, self.xh_outline, self.xh_dot,
                round(self.xh_alpha, 2))

    def reset_xhair(self):
        for k_, v_ in XH_DEFAULT.items():
            setattr(self, k_, v_)

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(dict(binds=self.binds, master=self.master, music=self.music, sfx=self.sfx, quality=self.quality,
                               res=self.res, fps=self.fps, fullscreen=self.fullscreen, show_fps=self.show_fps, scale_mode=self.scale_mode, lighting=self.lighting, view=self.view,
                               **{k_: getattr(self, k_) for k_ in XH_DEFAULT}), f, indent=1)
        except OSError:
            pass
        web_persist(self.path)                       # solo en la version web (localStorage)

    # ---- teclas
    def key(self, action):
        return self.binds[action]

    def keys(self, action):
        return (self.binds[action],) + ALIAS.get(action, ())

    def label(self, action):
        return key_label(self.binds[action])

    def rebind(self, action, code):
        """Asigna la tecla; si otra accion la usaba, intercambian (nunca quedan dos acciones con la misma tecla)."""
        for a, k in self.binds.items():
            if k == code and a != action:
                self.binds[a] = self.binds[action]
        self.binds[action] = code

    def reset_binds(self):
        self.binds = dict(DEFAULT_BINDS)

    # ---- calidad grafica (nivel de "shaders" por software)
    def view_chunks(self):
        """Radio (en cuadrillas de 256 px) que se genera alrededor del heroe en el Nuevo Continente."""
        return VIEW_CHUNKS[self.view]

    def quality_k(self):
        """Multiplicador de particulas: bajo 0.3, medio 0.7, alto 1.0."""
        return (0.3, 0.7, 1.0)[self.quality]

    def ambient_on(self):
        return self.quality >= 1

    def vignette_on(self):
        return self.quality >= 1

    def trail_on(self):
        return self.quality >= 1

    # ---- aplicar
    def apply_audio(self):
        core.VOL["sfx"] = self.master * self.sfx
        core.VOL["music"] = self.master * self.music
        core.refresh_music_volume()

    def apply_display(self, game):
        """Aplica resolucion de ventana / pantalla completa. El juego SIEMPRE se dibuja en la pantalla virtual 960x576
        (Game.canvas) y Game.present() la escala a la ventana conservando proporciones (ver game.py)."""
        game.set_video(RESOLUTIONS[self.res], self.fullscreen)

def _f(v, d):
    return max(0.0, min(1.0, float(v))) if isinstance(v, (int, float)) else d


def _i(v, d, n):
    return v if isinstance(v, int) and 0 <= v < n else d


S = Settings()
