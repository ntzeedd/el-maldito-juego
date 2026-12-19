# Plan hacia la versión 1.0 (checklist)

## Hecho en esta tanda (v1.0 beta)
- [x] Menú principal rediseñado: un solo título, subtítulo, botones animados, panel de controles con teclas dibujadas, brasas de fondo
      (`ui.py`: `_build_menu_bg`, `Menu`, `keycap`). Se eliminó el uso de `assets/menu.png` (traía su propio título y textos, por eso se duplicaba).
- [x] Fundidos entre pantallas: menú → juego, → menú, game over, pausa/inventario/tiendas (`game.py`: `transition`, `draw_fade`, fade-in de modales).
- [x] Texto nítido: fuente DejaVu incluida en `assets/fonts` + caché de texto con contorno/sombra (`core.py`: `font`, `_render`, `text`).
- [x] Barras con brillo, borde y estela de daño (`ui.py`: `draw_bar`, `Hud.draw`).
- [x] Partículas: chispas al golpear, estela del dash (`AfterImage`), polvo al caminar (`Puff`), recogida de objetos, subida de nivel,
      ambiente por zona (`Mote`, `Game.ambient`), muerte de enemigos con desvanecido (`Ghost`).
- [x] Flash de daño: blanco → rojo en héroe, mobs y jefe, con sprites cacheados (`core.fx_img`), viñeta roja al ser golpeado y con poca vida.
- [x] Animación del héroe: squash/stretch al atacar y hacer dash, inclinación al caminar (`entities.py`: `Player.draw`).
- [x] Rendimiento: suelo en bloques de 256 px cacheados, nada de `copy()` por frame, simulación en subpasos ≤ 20 ms. **F3** muestra FPS.

## Hecho en la tanda beta 2
- [x] Escalas coherentes (heroe 56 px, mobs 50-76, arboles 62-74, gnomos ~40).
- [x] Tragaperras directa con E (rodillos dentro de la maquina, sin popup) y cartel corregido.
- [x] Atajos reparados (causa raiz: el panel se cerraba en el mismo frame que se abria) + R/F pociones rapidas + botones clicables en el HUD.
- [x] Menu de Opciones: teclas remapeables, volumen, graficos Bajo/Medio/Alto, resolucion, pantalla completa y limite de FPS.

## Hecho en la tanda beta 3
- [x] Una sola espada (se quito la linea fantasma hacia el cursor).
- [x] Pantalla virtual fija 960x576 escalada a cualquier resolucion/ventana, sin deformar.
- [x] Animaciones con interpolacion, squash & stretch, knockback y estocada de los orcos.
- [x] Colores de personaje por recolor de paleta (conserva sombras y contrastes).

## Hecho en la tanda beta 4
- [x] Espada/baston/arco que se mueven de verdad (rig por capas) con estela de la hoja.
- [x] Caminata con piernas alternadas (sin saltitos), tambien en orcos y monturas.
- [x] 11 colores de atuendo, incluido Rosa, conservando sombras.
- [x] Base 960x540: 1920x1080 es x2 exacto (nitido); escalado "sharp bilinear" en tamanos intermedios.

## Hecho en la RC1
- [x] Acabado de pixel art detallado (contornos, sombreado, arboles y suelo nuevos).
- [x] Oscuridad ambiental con luz dinamica (heroe, magia, botin, farolas, luciernagas).
- [x] Clases con atributo propio y mecanicas unicas (mana, carcaj, esquiva/espalda, regeneracion, derribo) + ficha completa.
- [x] Mercader del carro eliminado.
- [x] Pociones, monedas y orbes de XP que caen al estilo Minecraft.
- [x] Muerte en trozos, optimizaciones de render.

## Hecho en la RC2
- [x] Bug de los rectangulos negros detras de heroes y orcos (set_alpha(None)).
- [x] Acabado de pixel art unificado para todos los personajes + limpieza de PNG (halo del jefe, nombres pintados).
- [x] Inventario compacto y translucido estilo ARK.
- [x] Menu con "Consejo del Dia" y heroes a color animados.
- [x] Habilidades de clase espectaculares (Q).

## Hecho en la 1.0
- [x] Escala unica de pixel (2 px) para todo el mundo, sin excepciones.
- [x] Musica ambiental suave (explorar / oleadas / jefe), sintetizada sin trabas.
- [x] Jefe con rig animado, caida exacta y grietas en el punto de impacto.
- [x] Inventario sin ficha; ventana de Atributos (C) con 6 atributos y 7 estadisticas fundamentales.

## Pendiente (post 1.0) (en orden de prioridad)
1. [ ] Probar en tu PC: FPS reales (F3), colisiones, textos. Pasame capturas/errores y los corrijo.
2. [ ] Mascotas, gnomos y jefe con el mismo rig (hoy solo heroes y mobs).
3. [ ] Música/sonidos reales en `assets/audio` (ahora son sintetizados).
4. [ ] Balance: curva de dificultad de oleadas 1–4, vida del jefe, precios de tiendas, oro por mob.
5. [ ] Más contenido tras el kraken: jefe del continente, misiones nuevas, más objetos.
6. [ ] Opciones extra: mando/gamepad, idioma, VSync.
7. [ ] Firma digital del .exe (evita el aviso de SmartScreen) y versión instalable opcional.
