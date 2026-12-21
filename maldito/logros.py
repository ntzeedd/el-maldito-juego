"""LOGROS (achievements) persistentes.

Contrato:
  - ACHIEVEMENTS: id -> (titulo, descripcion, icono). Agregar un logro = agregar una entrada aca.
  - unlock(game, aid): lo desbloquea UNA vez (devuelve True solo la primera), muestra la placa de premio
    (Game.award) y lo guarda en DOS lugares:
      1) %APPDATA%/ElMalditoJuego/logros.json  -> sobrevive a la muerte permanente (la partida se borra, el logro no);
      2) G.flags["logros"]                     -> queda tambien dentro de la partida (partida.json).
  - unlocked(aid) / all_unlocked(): consulta (para menus o pruebas).
En la version web, core.web_persist copia el archivo a localStorage (igual que la partida).
"""
import json, os
from .core import save_dir, web_persist, sfx
from .state import G

ACHIEVEMENTS = {
    "ojo_ajeno": ("OJO AJENO", "Le arrancaste el ojo a un Cíclope recién pescado.", "zey"),
}

FILE = "logros.json"
_cache = []          # [set de ids] (cargado una sola vez)


def path():
    return os.path.join(save_dir(), FILE)


def _load():
    if not _cache:
        ids = set()
        try:
            with open(path(), encoding="utf-8") as f:
                data = json.load(f)
            ids.update(k for k in data.get("unlocked", []) if k in ACHIEVEMENTS)
        except (OSError, ValueError, AttributeError):
            pass
        _cache.append(ids)
    return _cache[0]


def _write(ids):
    try:
        with open(path(), "w", encoding="utf-8") as f:
            json.dump({"unlocked": sorted(ids)}, f, ensure_ascii=False)
    except OSError:
        pass
    web_persist(path())


def unlocked(aid):
    return aid in _load() or aid in (G.flags.get("logros") or [])


def all_unlocked():
    return sorted(_load() | set(G.flags.get("logros") or []))


def unlock(game, aid):
    """Desbloquea el logro `aid`. Devuelve True si es NUEVO (para esta partida o para el archivo global)."""
    if aid not in ACHIEVEMENTS:
        return False
    ids = _load()
    run = G.flags.setdefault("logros", [])
    new_global = aid not in ids
    new_run = aid not in run
    if new_run:
        run.append(aid)
    if new_global:
        ids.add(aid)
        _write(ids)
    if new_global or new_run:
        title, desc, icon = ACHIEVEMENTS[aid]
        if game is not None and hasattr(game, "award"):
            game.award("¡LOGRO DESBLOQUEADO!", title, desc, (255, 206, 70), sub="LOGRO", life=5.0)
        if game is not None and hasattr(game, "notify"):
            game.notify("¡Logro desbloqueado: %s!" % title, icon)
        sfx("win")
        return True
    return False


def reset_cache():
    """Solo para pruebas: vuelve a leer el archivo la proxima vez."""
    del _cache[:]
