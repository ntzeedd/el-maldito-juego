"""EL MALDITO JUEGO - punto de entrada de la VERSION WEB (Pygbag / WebAssembly).

No se usa en Windows: ahi sigue siendo el main.py de la raiz (PyInstaller / Probar-Sin-Compilar.bat).
web/build.py arma una carpeta con este archivo como main.py + maldito/ + assets/ y Pygbag la compila.
El navegador necesita que el bucle ceda el control en cada cuadro: Game.run_async() hace `await asyncio.sleep(0)`.
"""
import asyncio
import traceback

import pygame          # Pygbag decide que paquetes cargar mirando los import de ESTE archivo: sin esto, pygame queda a medias

pygame.init()


async def main():
    from maldito.game import Game
    try:
        await Game().run_async()
    except Exception:
        traceback.print_exc()                       # en el navegador queda en la consola (F12)
        raise


asyncio.run(main())
