"""Pantalla de OPCIONES (se abre desde el menu principal y desde la pausa).

Pestanas: Controles (remapeo) | Audio (sliders) | Graficos (calidad) | Pantalla (resolucion y FPS) | Mira (crosshair).
Uso:  self.sub = Options();   luego   if self.sub.update_draw(s, inp, game) == "close": self.sub = None
Todo se guarda en opciones.json al cerrar (settings.S.save()).
"""
import pygame
from .core import *
from .settings import S, ACTIONS, ALIAS, QUALITY, RESOLUTIONS, FPS_CAPS, SCALE_MODES, VIEW_LABELS, fps_label, key_label, \
    XH_COLORS, XH_LIMITS
from .ui import panel, btn, GOLD, dim, crosshair_art

TABS = ("Controles", "Audio", "Gráficos", "Pantalla", "Mira")
QUALITY_INFO = (
    "Bajo: sin luciérnagas/polvo, sin viñeta ni estela del dash, 30% de partículas, solo la luz del héroe. Para PCs lentas.",
    "Medio: ambiente y viñeta activados, estela del dash, 70% de partículas.",
    "Alto: todos los efectos y el 100% de partículas.",
)
PX, PY, PW, PH = 90, 18, 780, 504            # panel principal


class Options:
    def __init__(self):
        self.tab = 0
        self.listen = None                    # accion que espera una tecla nueva
        self.drag = None                      # slider que se esta arrastrando
        self.msg = ""
        self.msg_t = 0.0

    # ---------- widgets
    def slider(self, s, inp, x, y, w, label, val, key):
        """Slider 0..1 (arrastrable). Devuelve el nuevo valor."""
        text(s, label, x, y - 2, 22)
        tx, tw = x + 230, w - 230 - 70
        pygame.draw.rect(s, (14, 16, 24), (tx, y + 8, tw, 10), border_radius=5)
        pygame.draw.rect(s, (255, 160, 40), (tx, y + 8, int(tw * val), 10), border_radius=5)
        pygame.draw.rect(s, (90, 94, 116), (tx, y + 8, tw, 10), 1, border_radius=5)
        hx = tx + int(tw * val)
        pygame.draw.circle(s, (20, 20, 30), (hx, y + 13), 12)
        pygame.draw.circle(s, GOLD if self.drag == key else (230, 200, 130), (hx, y + 13), 10)
        text(s, "%d%%" % round(val * 100), x + w, y - 2, 22, right=True)
        for c in list(inp.clicks):                                      # un clic ya mueve el slider (aunque sea muy corto)
            if inside(c, tx - 10, y - 6, tw + 20, 38):
                inp.clicks.remove(c)
                self.drag, val = key, clamp((c[0] - tx) / tw, 0.0, 1.0)
                sfx("ui")
        if self.drag == key:
            if inp.mouse_down():
                val = clamp((inp.mouse[0] - tx) / tw, 0.0, 1.0)
            else:
                self.drag = None
                sfx("coin")                    # sonido de prueba al soltar con el volumen nuevo
        return val

    def choices(self, s, inp, x, y, labels, sel, w=None, h=40, gap=8, size=20):
        """Fila de botones tipo 'radio'. Devuelve el indice pulsado o -1."""
        n = len(labels)
        bw = w or (PW - 80 - gap * (n - 1)) // n
        out = -1
        for i, lb in enumerate(labels):
            if btn(s, inp, x + i * (bw + gap), y, bw, h, lb, selected=(i == sel), size=size):
                out = i
        return out

    def toggle(self, s, inp, x, y, label, on):
        if btn(s, inp, x, y, 70, 34, "SÍ" if on else "NO", selected=on, size=20):
            on = not on
        text(s, label, x + 84, y + 2, 22)
        return on

    # ---------- pestanas
    def tab_controls(self, s, inp):
        text(s, "Hacé clic en una tecla y pulsá la nueva (Esc cancela). Si ya está en uso, se intercambian.", PX + 30, PY + 112, 17, (190, 195, 210))
        half = (len(ACTIONS) + 1) // 2
        for i, (a, nombre, _) in enumerate(ACTIONS):
            col, row = (0, i) if i < half else (1, i - half)
            x, y = PX + 30 + col * 370, PY + 140 + row * 35         # 8 filas por columna (Q / X / V incluidas)
            text(s, nombre, x, y + 4, 20)
            waiting = self.listen == a
            lab = "Pulsá una tecla…" if waiting else S.label(a)
            kw = 150
            if btn(s, inp, x + 190, y, kw, 31, lab, selected=waiting, size=20, color=(255, 215, 120) if waiting else None):
                self.listen = None if waiting else a
        text(s, "Siempre activas: flechas, Tab (inventario), Esc (pausa), 1-2-3 (pociones rápidas), clic izq. (atacar)",
             PX + 30, PY + PH - 78, 16, (150, 156, 175))
        if self.listen:                                                 # captura de la tecla nueva
            for k in sorted(inp.pressed):
                if k == pygame.K_ESCAPE:
                    self.listen = None
                else:
                    S.rebind(self.listen, k)
                    self.msg, self.msg_t = "%s = %s" % (dict((a, n) for a, n, _ in ACTIONS)[self.listen], key_label(k)), 2.0
                    self.listen = None
                break

    def tab_audio(self, s, inp):
        x, w = PX + 50, PW - 100
        S.master = self.slider(s, inp, x, PY + 150, w, "Volumen general", S.master, "m")
        S.music = self.slider(s, inp, x, PY + 215, w, "Música", S.music, "mu")
        S.sfx = self.slider(s, inp, x, PY + 280, w, "Efectos de sonido", S.sfx, "fx")
        S.apply_audio()
        text(s, "Los sonidos y la música se generan dentro del juego; los cambios se oyen al instante.", x, PY + 350, 17, (150, 156, 175))

    def tab_graphics(self, s, inp, game):
        text(s, "Nivel de gráficos / efectos", PX + 40, PY + 124, 24, GOLD)
        i = self.choices(s, inp, PX + 40, PY + 164, QUALITY, S.quality, h=48, size=24)
        if i >= 0:
            S.quality = i
        text_block(s, QUALITY_INFO[S.quality], PX + 40, PY + 226, 19, PW - 80, (205, 210, 225))
        S.lighting = self.toggle(s, inp, PX + 40, PY + 290, "Iluminación dinámica (oscuridad y luces)", S.lighting)
        S.show_fps = self.toggle(s, inp, PX + 40, PY + 336, "Mostrar FPS en pantalla (también F3)", S.show_fps)
        game.show_fps = S.show_fps
        text(s, "Distancia de visión (cuadrillas del Nuevo Continente)", PX + 40, PY + 384, 20, GOLD)
        v = self.choices(s, inp, PX + 40, PY + 412, VIEW_LABELS, S.view, h=36, size=18)
        if v >= 0:
            S.view = v
        text(s, "Menos cuadrillas = más FPS y más niebla cerca; la niebla siempre tapa el borde del mundo.",
             PX + 40, PY + 456, 15, (150, 156, 175))

    def tab_display(self, s, inp, game):
        text(s, "Resolución de la ventana", PX + 40, PY + 112, 24, GOLD)
        i = self.choices(s, inp, PX + 40, PY + 142, ["%dx%d" % r for r in RESOLUTIONS], S.res, h=40, size=19)
        changed = False
        if i >= 0:
            S.res, S.fullscreen, changed = i, False, True
        if self.toggle_fs(s, inp):
            changed = True
        text(s, "Límite de FPS", PX + 40, PY + 244, 24, GOLD)
        j = self.choices(s, inp, PX + 40, PY + 274, [fps_label(v) for v in FPS_CAPS], S.fps, h=40, size=19)
        if j >= 0:
            S.fps = j
        text(s, "Escalado de la imagen", PX + 40, PY + 326, 24, GOLD)
        k = self.choices(s, inp, PX + 40, PY + 356, SCALE_MODES, S.scale_mode, w=240, h=40, size=19)
        if k >= 0:
            S.scale_mode = k
        text_block(s, "El juego se dibuja en 960x540 (16:9). 1920x1080 = exactamente x2: nítido sin trucos. "
                      "Nítido: en tamaños intermedios escala x2 por píxel y recién después suaviza (sin borroso). "
                      "Píxel exacto: bordes duros siempre.", PX + 40, PY + 408, 16, PW - 80, (150, 156, 175))
        if changed:
            S.apply_display(game)

    def stepper(self, s, inp, x, y, label, key):
        """Fila "Etiqueta  [-] valor [+]" para un entero de la mira (limites en settings.XH_LIMITS)."""
        lo, hi = XH_LIMITS[key]
        v = getattr(S, key)
        text(s, label, x, y + 4, 20)
        if btn(s, inp, x + 180, y, 34, 30, "-", enabled=v > lo, size=20):
            v = max(lo, v - 1)
        text(s, "%d px" % v, x + 252, y + 4, 20, center=True)
        if btn(s, inp, x + 290, y, 34, 30, "+", enabled=v < hi, size=20):
            v = min(hi, v + 1)
        setattr(S, key, v)

    def tab_crosshair(self, s, inp):
        """MIRA de partida (estilo Streets of Rogue) personalizable como en Valorant. Se guarda en opciones.json."""
        x = PX + 40
        S.xh_on = self.toggle(s, inp, x, PY + 112, "Mostrar la mira en partida (si no, el puntero del sistema)", S.xh_on)
        text(s, "Color", x, PY + 156, 20, GOLD)
        c = self.choices(s, inp, x, PY + 180, [n for n, _ in XH_COLORS], S.xh_col, w=82, h=30, gap=5, size=15)
        if c >= 0:
            S.xh_col = c
        self.stepper(s, inp, x, PY + 226, "Grosor", "xh_thick")
        self.stepper(s, inp, x, PY + 264, "Longitud", "xh_len")
        self.stepper(s, inp, x, PY + 302, "Apertura (gap)", "xh_gap")
        S.xh_outline = self.toggle(s, inp, x, PY + 342, "Contorno", S.xh_outline)
        S.xh_dot = self.toggle(s, inp, x + 210, PY + 342, "Punto central", S.xh_dot)
        S.xh_alpha = max(0.1, self.slider(s, inp, x, PY + 396, 400, "Opacidad", S.xh_alpha, "xa"))
        bx, by, bw, bh = PX + PW - 300, PY + 226, 256, 150      # vista previa (x2, sobre pasto y sobre oscuro)
        pygame.draw.rect(s, (52, 92, 48), (bx, by, bw // 2, bh))
        pygame.draw.rect(s, (20, 18, 28), (bx + bw // 2, by, bw - bw // 2, bh))
        pygame.draw.rect(s, (90, 94, 116), (bx, by, bw, bh), 2)
        sp, o = crosshair_art(S.xhair())
        big = pygame.transform.scale(sp, (sp.get_width() * 2, sp.get_height() * 2))
        for cx in (bx + bw // 4, bx + 3 * bw // 4):
            s.blit(big, (cx - 2 * o, by + bh // 2 - 2 * o))
        text(s, "Vista previa (x2)", bx + bw // 2, by + bh + 6, 16, (150, 156, 175), center=True)

    def toggle_fs(self, s, inp):
        fs = S.fullscreen
        if btn(s, inp, PX + 40, PY + 194, 70, 34, "SÍ" if fs else "NO", selected=fs, size=20):
            S.fullscreen = not fs
            return True
        text(s, "Pantalla completa (también F11)", PX + 124, PY + 198, 22)
        return False

    # ---------- bucle
    def update_draw(self, s, inp, game):
        was_listening = self.listen is not None            # Esc cancela el remapeo SIN cerrar la pantalla
        dim(s, (6, 6, 12, 225))
        panel(s, PX, PY, PW, PH, 245)
        text(s, "OPCIONES", W // 2, PY + 10, 40, GOLD, center=True, outline=True, bold=True)
        tw = (PW - 60) // len(TABS)
        for i, t in enumerate(TABS):
            if btn(s, inp, PX + 30 + i * tw, PY + 62, tw - 8, 40, t, selected=(i == self.tab), size=22):
                self.tab, self.listen, self.drag = i, None, None
        if self.tab == 0:
            self.tab_controls(s, inp)
        elif self.tab == 1:
            self.tab_audio(s, inp)
        elif self.tab == 2:
            self.tab_graphics(s, inp, game)
        elif self.tab == 3:
            self.tab_display(s, inp, game)
        else:
            self.tab_crosshair(s, inp)
        if self.msg_t > 0:
            self.msg_t -= game.dt_real
            text(s, self.msg, W // 2, PY + PH - 42, 18, (150, 255, 170), center=True, outline=True)
        by = PY + PH - 52
        if btn(s, inp, PX + 30, by, 200, 40, "Restaurar valores", size=19):
            if self.tab == 0:
                S.reset_binds()
            elif self.tab == 1:
                S.master, S.music, S.sfx = 0.8, 0.7, 0.8; S.apply_audio()
            elif self.tab == 2:
                S.quality, S.show_fps, S.lighting = 2, False, True; game.show_fps = False
            elif self.tab == 3:
                S.res, S.fullscreen, S.fps, S.scale_mode = 0, False, 1, 0; S.apply_display(game)
            else:
                S.reset_xhair()
        close = btn(s, inp, PX + PW - 230, by, 200, 40, "Volver", size=22)
        if (inp.hit(pygame.K_ESCAPE) and not was_listening) or close:
            S.save()
            return "close"
        return None
