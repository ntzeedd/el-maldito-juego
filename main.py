"""EL MALDITO JUEGO — punto de entrada. Se empaqueta con Crear-EXE.bat (PyInstaller)."""
import sys, os, traceback


def main():
    from maldito.game import Game
    Game().run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        msg = traceback.format_exc()
        path = None
        try:
            from maldito.core import log_error
            path = log_error(msg, "arranque / cierre")
        except Exception:
            pass
        try:                                                    # en Windows: cartel con el error (nunca en silencio)
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, "El juego se cerró por un error.\n\n%s\n\nDetalle completo en:\n%s"
                                             % (msg.strip().splitlines()[-1], path or "error.log"), "EL MALDITO JUEGO", 0x10)
        except Exception:
            pass
        raise
