# EL MALDITO JUEGO (Python + Pygame)

## Generar el .exe (un clic)
Doble clic en **Crear-EXE.bat**. Instala Python 3.12 si falta (winget), crea un entorno aislado, instala `pygame-ce` y `pyinstaller`
y deja:
- `Entrega\El Maldito Juego\ElMalditoJuego.exe` (un solo archivo, con los sprites adentro)
- `ElMalditoJuego-Portable.zip` (para repartir: extraer y doble clic)

`Probar-Sin-Compilar.bat` abre el juego directo con Python, sin armar el .exe (para probar cambios rápido).

## Estructura
```
main.py                 punto de entrada (guarda error.log si algo falla)
maldito/core.py         rutas (PyInstaller), imágenes, texto, sonidos y música sintetizados, entrada
maldito/data.py         clases, objetos (assets/items.json), gustos de mascotas, pesca, tiendas, noticias
maldito/state.py        estado global G: fórmulas de stats, equipo, perks, guardado
maldito/entities.py     jugador (estados de ataque), mobs, jefe, proyectiles, drops, efectos, daño crítico real
maldito/pets.py         Paco, Zeed y Lucky (zona muerta, vuelta a casa, Cannonball)
maldito/world.py        zonas: Campo, Aldea+puerto, Cabaña, Mar, Bosque de entrenamiento, Continente procedural
maldito/hudicons.py     iconos del HUD (corazones, gotas, rayos, llamas, flechas, barra de XP)
maldito/ui.py           HUD, diálogos, inventario ARK, tiendas, mascotas, misiones, tragaperras, menús
maldito/story.py        guiones (corrutinas): jefe, llave y Paco, portal, aldea, feria, pescador, barco, kraken, fortaleza
maldito/fortaleza.py    fortaleza gnoma: exterior, campamento, disfraz, calabozo, General y Gigante Gnomo
maldito/game.py         bucle principal, zonas, modales
assets/                 sprites e items.json
```

## Números que se tocan seguido
- Vida/daño/velocidad de clases: `data.py` (`CLASSES`). Fórmulas: `state.py`. Crítico: `crit_chance()`, `CRIT_MULT`.
- Jefe: `entities.py` clase `Boss` (vida 3200, básico 50, árbol 100, terremoto 45).
- Oleadas: `world.py` `Field.start_wave`. Jefe en la oleada 5 (cada múltiplo de 5).
- Nivel para el barco ("Máxima Potencia"): `story.py` `boat_use` (nivel 6).
- Hora del juego: 1 hora = 20 s (`game.py`, `village_tick`).

## Cómo seguir "vibecodeando"
Pegale a Claude la idea ("quiero que Zeed ladre", "más jefes", "nuevo mapa"), él modifica estos archivos y te devuelve el ZIP; volvés a hacer doble clic en Crear-EXE.bat.


## Novedades v1.0 beta (pulido visual)
- Fuentes en `assets/fonts` (DejaVu). Texto cacheado: `core.text/_render`. Sprites con efectos cacheados: `core.fx_img` (white/red/burn/dark).
- Fundidos: `Game.transition(fn)` ejecuta `fn` en negro total. Usalo para cualquier cambio de pantalla.
- Particulas: `entities.burst`, `AfterImage`, `Ghost`, `Mote`, `Puff`. Ambiente por zona en `Game.ambient`.
- HUD y barras: `ui.draw_bar`, `ui.Hud`. Menu: `ui.Menu` (`_build_menu_bg`, `keycap`). Game over: `ui.DeathScreen`.
- F3 muestra FPS. Escalado suave: variable `SDL_RENDER_SCALE_QUALITY` en `game.py` ("linear"; poner "nearest" para pixeles duros).
- Plan hacia la 1.0: ver `PLAN-1.0.md`.


## Novedades v1.0 beta 2 (escalas, tragaperras, teclas, opciones)
| Tema | Archivo / funcion |
|---|---|
| Escalas (un solo lugar) | `entities.py`: `HERO_H`, `TREE_H`, `MOB_TYPES[..]["h"]`. `core.py`: `TRIM_PREFIX` recorta el margen transparente de los PNG para que `h` sea la altura VISIBLE |
| Tragaperras directa | `slot.py`: `SlotMachine.pull` (E), `resolve`, `draw`. Se instancia en `world.py: Field.build`. Se borro `SlotUI` |
| Cartel "RAGAPERP" | Estaba pintado dentro de `assets/sprites/mundo/tragaperra.png`; se recorto el PNG y el texto "Tragaperras" se dibuja en `SlotMachine.draw` |
| Atajos | `settings.py: ACTIONS`, `ALIAS`; `core.py: Input.a_hit/a_down`; `game.py: frame()` (bloque "atajos GLOBALES") |
| Bug raiz de I/J/Esc | La tecla que abria el panel seguia en `inp.pressed` y el panel la leia en el mismo frame como "cerrar". `game.py` ahora descarta la entrada en el primer frame de cada panel (`fresh`) |
| J ya no ataca | `entities.py: Player.machine` usa `inp.a_down("attack")` (solo Espacio / clic) |
| Opciones | `options.py: Options` (pestanas Controles, Audio, Graficos, Pantalla). Se abre desde `ui.Menu` y `ui.Pause`. Guarda `opciones.json` |
| Calidad grafica | `settings.py: quality_k / ambient_on / vignette_on / trail_on`; usados en `entities.burst`, `game.ambient`, `game.draw_vignette`, `Player.update` |
| FPS / resolucion | `game.py: run` (`FPS_CAPS[S.fps]`), `settings.py: apply_display` |
| Volumen | `core.py: VOL`, `sfx`, `music`, `refresh_music_volume`; `settings.apply_audio` |


## Novedades v1.0 beta 3 (espada, escalado virtual, animacion, recolor)
| Tema | Archivo / funcion |
|---|---|
| Espada fantasma | Era `Player.draw_weapon`: sin arma equipada dibujaba una linea desde el centro hacia el cursor ENCIMA de la espada del sprite. Se elimino por completo. El golpe se ve con el cuerpo (`Player.animate`) + el arco `Trail` (`Player.strike`) |
| Resolucion virtual | `game.py`: `set_video`, `_layout`, `present`, `to_virtual`. Todo se dibuja en `Game.canvas` (960x540, fijo) y `present()` lo escala a la ventana con letterbox. `core.Input.map` convierte el mouse a coordenadas virtuales |
| Escalado | `settings.SCALE_MODES`: Suave (`smoothscale`) o Pixel exacto (`scale`). Escala entera o Calidad Baja = pixel exacto |
| Animacion heroe | `entities.py: Player.animate` (pose objetivo -> pose suavizada con amortiguacion), velocidad interpolada en `Player.update`, knockback en `Player.hurt`, parpadeo de invulnerabilidad en `Player.draw` |
| Animacion orcos/mobs | `entities.py: Mob.animate / Mob._think / Mob.melee` (anticipacion + estocada con dano diferido, resorte al ser golpeado, pop al nacer, polvo en toro/elefante) |
| Deformacion cacheada | `core.posed(sprite, sx, sy, rot)` cuantizada y con cache |
| Personalizacion | `core.recolor` / `_recolor_px`: recolor por paleta (solo ropa; conserva piel, metal, madera, oro, ojos y sombras). Colores en `data.TINTS`. Se aplica en `core.img` a `sprites/heroes/*` |


## Novedades v1.0 beta 4 (rig, espada real, caminata, rosa, 1920x1080)
| Tema | Archivo / funcion |
|---|---|
| Rig de sprites (capas) | `rig.py`: `RIGS` (tabla por sprite: piernas, arma, agarre), `rig()` (cacheado), `draw_rig()`, `Pose`. Cada PNG se separa al cargar en cuerpo / pierna izq / pierna der / arma. La sombra negra horneada se quita (la reemplaza la dinamica) |
| Espada real | `entities.py: Player.animate` (balanceo: atras-arriba -> adelante-abajo; baston: carga y estocada; arco: apunta, tensa, suelta) + `Player.draw_swish` (estela de la hoja real). Los proyectiles salen de la punta del arma (`Player.strike`) |
| Caminata | `entities.py: walk_legs` (piernas alternadas que se levantan al avanzar, cuerpo baja 1 px en el apoyo, brazo contrario). Cadencia ligada a la distancia: no patinan. `amp` entra/sale suave al arrancar/frenar |
| Mobs | `entities.py: Mob.animate / Mob.draw`: piernas, garrote que se levanta y descarga, arquero que apunta al jugador, brujo que alza el baston con orbe, toro/elefante con garrote atras al cargar |
| Colores | `data.TINTS` (11, incluido **Rosa**), `core._recolor_px` (matiz + brillo hacia el tinte, conserva sombras), selector nuevo en `ui.Menu` (eleccion de clase) |
| Resolucion | `core.W, H = 960, 540` (16:9). `settings.RESOLUTIONS` 960x540 / 1280x720 / 1600x900 / 1920x1080. `game.present`: escala entera = pixel exacto; no entera = "sharp bilinear" (x N por pixel + smoothscale) |
| Layouts ajustados a 540 | `ui.py`: InventoryUI, ShopUI, PetMenu, QuestBook, Menu; `options.py: PY`; `world.Sea` |
| Polvo | `entities.Puff.draw` se desvanece con transparencia (antes se oscurecia hasta negro) |


## Novedades v1.0 beta 5 (combate)
| Tema | Archivo / funcion |
|---|---|
| Modelo de colision | TODO choca en el plano del SUELO (x, y = pies). Los proyectiles tienen `h` = altura visual (`entities.Proj`). `AIM_H` (24 px) = altura del pecho del heroe |
| Punteria 360 | `Player.begin`: el cursor se baja `AIM_H` al suelo y se mide `atan2` desde los pies. Si el cursor esta encima del heroe se usa la mirada |
| Proyectiles a quemarropa | `Player.strike`: nacen a 12 px pero el primer barrido empieza en el heroe (`origin`). `Proj.update`: colision barrida con `core.seg_point_dist` contra el enemigo mas cercano del recorrido |
| Antes (bug) | La bola volaba a la altura del pecho y se comparaba con los PIES del enemigo: al apuntar al cuerpo pasaba ~20 px por encima. Ademas nacia en la punta del baston del frame anterior (corrida de lado) |
| Asesino | `data.CLASSES["asesino"]`: rng 44 -> 64, arc 1.5 -> 2.0 rad. `Player.strike`: tolerancia angular + tamano angular del enemigo + "pegado = siempre conecta" + avance de 10 px |
| Impactos | `entities.Impact` (estrella + anillo en el punto de contacto), `hit_enemy(..., at=, color=)` chispas en la direccion del golpe, knockback x1.35 en criticos; `Proj.draw` estela y sombra |


## Novedades v1.0 RC1 (grafica, luz, clases, botin, rendimiento)
| Tema | Archivo / funcion |
|---|---|
| Pase de pixel art "32x32" | `core.pixel_enhance` (contorno oscuro 1 px, luz de borde, sombra, lineas entre zonas de color, micro-textura). Se aplica en `core.img` a `ENHANCE_PREFIX` y a las capas del rig (`rig._build`) |
| Arboles | `world.make_tree` (procedurales: copa en 4 tonos, hojas, tronco con corteza, frutos, contorno). Paletas en `world.TREE_PALETTES`; cada zona elige con `tree_pal` |
| Suelo | `world.ground_block` (manchas irregulares, matas con luz, piedritas, flores) a media resolucion x2 |
| Iluminacion | `game.ambient_light` (color de ambiente por zona y hora) + `game.draw_lighting` (capa oscura + `core.light_tex` sumadas con BLEND_RGB_ADD y multiplicadas). Luces: heroe, esferas, monedas, objetos, enemigos en llamas, tragaperras, luciernagas, farolas (`world.draw_lamp`, `Village.lights`). Opcion en Opciones > Graficos. Textos encima de la oscuridad: `Fx.ui = True` |
| Clases | `data.CLASS_STATS` (atributo propio + base de critico, dano critico, esquiva, regeneracion, derribo, robo de vida, mana, carcaj). `state.py`: `focus`, `crit_mult`, `dodge`, `regen`, `lifesteal`, `knock`, `mana_*`, `aoe_radius`, `ammo_max`, `reload_time`, `proj_speed`, `snapshot`, `stat_sheet` |
| Mecanicas de clase | `entities.py`: `Player.begin` (mana / flechas), `Player.update` (regen druida, mana, recarga), `Player.hurt` (esquiva), `hit_enemy` (espalda asesino, derribo guerrero, robo de vida druida), `Proj.update` (explosion en area del mago) |
| UI de clase | `ui.Hud` (barra de mana / muescas de flechas), `ui.InventoryUI` (4 atributos, pestana "Ficha de clase" con `sheet()`) |
| Mercader del carro | ELIMINADO (`world.Field`, `data.cart_stock`) |
| Botin | `entities.Drop` (salto con rebote, flota, giro 3D, sombra, haz por rareza, iman). Orbes de XP (`Game.gain_xp`), monedas multiples, pociones (`Game.on_kill`: 9% vida, 4% regeneracion; doble si tenes <40% de vida). Iconos de materiales: `entities.material_icon` |
| Muerte de enemigos | `entities.Shatter` (el sprite se parte en trozos que saltan) |
| Rendimiento | paneles y capas oscuras cacheadas (`ui.panel`, `ui.dim`), fundido cacheado, polvo cacheado (`entities._dot`), lienzo de personaje reutilizado (`rig.draw_rig(owner=)`), dt suavizado (`Game.run`) |


## Novedades v1.0 RC2 (acabado unificado, inventario ARK, menu, habilidades)
| Tema | Archivo / funcion |
|---|---|
| BUG rectangulos negros | `rig.draw_rig`: usaba `set_alpha(None)` en una superficie con alfa por pixel; en pygame-ce eso DESACTIVA la mezcla y lo transparente se copia negro. Ahora `set_alpha(P.alpha)`. Prueba de regresion `t24.py` (el simulador ya imita a pygame-ce real) |
| Pixel art unificado | `core.pixel_enhance` reescrito: esquinas redondeadas, sombreado en 4 tonos con desplazamiento de matiz (`core._ramp`), oclusion entre zonas, especular en metal, textura en piel/tela, brillo de ojos, contorno selectivo coloreado. Lo usan TODOS: heroes, orcos, gnomos, mascotas, jefe y objetos |
| PNG con defectos | `core.clean_sprite`: quita el halo semitransparente del jefe y los nombres pintados en mascotas ("Paco", "Zeed") y en el carro del mercader |
| Inventario estilo ARK | `ui.InventoryUI` (720x440, fondo translucido, retrato con 4 ranuras a los costados, atributos compactos, rejilla 7x5, barra de detalle, tooltip, cofre en dos rejillas con "Tomar todo", pestana Ficha). Casillas cacheadas `ui.cell_bg`. El HUD se oculta mientras esta abierto |
| Menu | `ui.Menu.heroes` (5 heroes A COLOR animados con su rig), `ui.Menu.tip_panel` + `ui.TIPS` ("Consejo del Dia", rota cada 8 s, clic = siguiente). Sin lista de teclas |
| Habilidades | `entities.Player.skill`: Guerrero onda de choque + burbuja + "Bloqueo"; Mago anillos + esquirlas (`Shard`) + enemigos congelados (modo `ice`); Druida hojas de curacion (`Leaf`) + estela verde; Asesino bomba de humo + "Desde las sombras" (1er golpe invisible: critico x1.5); Tirador lluvia de flechas real sobre el cursor (`FallingArrow`). Comun: `Banner`, hit-stop, temblor y `Game.pulse` |


## Novedades v1.0 (escala unica, musica, jefe, inventario, estadisticas)
| Tema | Archivo / funcion |
|---|---|
| LEY de escala unica | `core.PX = 2`. TODO el mundo pasa por `core.pixelate()` (en `Game.frame`, antes de la luz): nada puede quedar con otra densidad. Sprites a media resolucion + acabado + x2: `core.to_px_grid` (via `core.img`), `rig._build`, `world.make_tree`, `world.ground_block`. Los textos del mundo se difieren (`core.DEFER_TEXT`, `flush_text`) para seguir nitidos. Sombras suaves: `core.shadow` |
| Musica | `core._MusicJob` + `core.music_tick()` (sintesis por trozos, sin trabar). Pistas: `calma` (pads + campanitas), `combate` (oleadas, pulso grave suave), `tension` (jefe). Cambio con fundido. Progresiones en `core._PROG` |
| Jefe | `rig.RIGS["sprites/enemigos/jefe_fase*.png"]` (piernas + maza). `entities.Boss.animate` (pisadas con temblor, maza que se levanta y golpea por estado). `BOSS_H` |
| Caida del jefe | `story.boss_event`: cae delante del heroe (`world.Field.near_free`, sin saltar a otro lado), sombra creciente en ese punto, impacto con `add_crack` EN EL PUNTO, `Debris`, polvo, temblor e hit-stop |
| Grietas | `world.Crack` (procedurales, ramificadas, crecen; las del jefe quedan, las de los mazazos se borran). `Field.add_crack`, `Field.cracks`. La grieta del portal es la de la caida |
| Inventario | `ui.InventoryUI`: sin ficha ni atributos; ranuras de equipo arriba + rejilla 8x4 + detalle. Cofre: 5x4 + 5x4 |
| Atributos (C) | `ui.CharacterUI`: 6 atributos + 7 estadisticas fundamentales + combate, con vista previa en verde |
| Estadisticas | `state.ATTRS` (fuerza, vitalidad, agilidad, espiritu, defensa, focus de clase), `state.core_stats()` (vida, regen vida, mana/aguante, regen, poder, velocidad, armadura), `hp_regen`, `mana_max`, `mana_regen`, `dash_cost`. El dash gasta aguante/mana (`Player.update`) |


## Novedades v1.0.1 (iconos de todos los objetos + inventario estilo Minecraft con estadisticas)
| Tema | Archivo / funcion |
|---|---|
| Iconos | `icons.py`: `icon(id, h)` -> arte 16x16 + `core.pixel_enhance` (contorno y sombreado) ampliado por un ENTERO. Orden: `DIBUJOS[id]` (procedurales) -> PNG de `sprites/objetos` (128 px = 16 celdas exactas) -> variantes `_r`/`_e` (icono base + gema de rareza y destellos) -> `generic(tipo)`. Ningun objeto puede quedar sin icono (prueba `t33.py`: 130/130) |
| Dibujos nuevos | anillos r5-r7, pociones p5-p7, hueso/cuero/cristal, cañas zr1-zr3, Ojo de Ciclope, 6 peces, 6 tesoros, Churu, y los 3 "Brillo" (w1-w3) redibujados. Los iconos de mascotas pierden el nombre pintado |
| Inventario | `ui.InventoryUI` estilo Minecraft hibrido: casillas con bisel (`ui.mc_slot`), equipo en columna + retrato animado + rapidas 1-2-3 \| mochila 9x4 + detalle (con comparacion contra lo equipado) \| ESTADISTICAS integradas: 6 atributos con +1 y 10 estadisticas con vista previa en verde (al pasar el mouse o elegir un atributo). Cofre: 9x3 arriba + mochila 9x4 abajo. I, Tab y C lo abren y cierran (`CharacterUI` = alias) |

## Novedades v1.0.2 / v1.0.3 (panel de atributos + HUD con iconos)
- v1.0.2: en el inventario, cada atributo es una fila compacta con un botón "+" cuadrado de 26x26 (dorado si hay puntos, apagado si no).
- v1.0.3: HUD sin barras. `hudicons.py` define plantillas de texto en grilla de arte (9x9; flecha 5x10) que se amplían solo x`PX` (=2), igual que el mundo.
  - Vida: 10 corazones, se vacían por columnas; lo recién perdido parpadea en blanco; con <=25% tiemblan; el panel se sacude al recibir daño.
  - Maná (Mago): 10 gotas azules. Aguante (resto): 10 rayos amarillos. Se vacían de abajo hacia arriba. El número se pone rojo si no alcanza para disparar/dash.
  - Furia: 5 llamas (20 c/u); con 40 la habilidad [Q] está lista y el contorno de las llamas late en dorado.
  - Tirador: carcaj con una flecha por proyectil; al recargar se rellenan de izquierda a derecha.
  - XP: barra segmentada estilo Minecraft con "Nv N" y los puntos sin gastar.
  - Todo cacheado por estado en `hudicons.icon(kind, fill, ghost, glow)`: dibujar el HUD son solo blits.
  - Para cambiar cuántos iconos hay: `Hud.HEARTS`, `Hud.ORBS`, `Hud.FLAMES` en ui.py. Para retocar un dibujo: editar la plantilla (letras = colores de `PAL`).

## Novedades v1.0.4 (costa, barco y permiso de navegacion)
- Costa en la grilla de arte (x PX, igual que pasto y arboles), en `world.py`:
  - `coast_layer`: arena con textura, borde de pasto irregular con matas, conchas y piedritas, arena humeda con tramado, aguas someras turquesa en degradado y sombra del muelle.
  - `foam_frame`: 8 cuadros de espuma que avanza y retrocede. `pier_art`: muelle de tablones con juntas, clavos, vigas, postes, frente, pilotes y noray. `sign_sprite`: cartel "PRIVADO".
  - Caminable: arena hasta la orilla y el muelle `PIER = (968, 994, 64, 256)`; el agua bloquea.
- `core.py`: `px_up` (ampliacion entera), `outline_art` (contorno de 1 pixel de arte), `shade`, `water_block` (agua tileable, 4 cuadros) y `draw_water` (deriva animada).
- `entities.py`: barco nuevo (`boat_art`, `boat_reflection`, `Boat`) en vista lateral de 86x62 pixeles de arte: tracas con franja roja, cubierta 3/4, mastil, botavara, vela mayor y foque con costuras, jarcia, banderin animado, reflejo ondulado y espuma; se mece 1 pixel de arte. `ship_deck_art`: cubierta vista desde arriba para la zona del mar.
- Permiso de navegacion (`G.sea["permit"]`, `world.boat_unlocked()`):
  - (REEMPLAZADO por OJO DE REPUESTO: ver esa sección) El barco esta bloqueado (cartel PRIVADO, sin pasarela) hasta completar el cuestionario del Viejo Pesquero (`story.fisher_talk`). Intentar usarlo antes activa la mision "Permiso de navegacion".
  - Al terminar el cuestionario: permiso + caña + misiones "Maxima Potencia" y "El Ojo de Ciclope" (ahora opcional, con recompensa: Caña del Pesquero + 150 oro). Aparece la pasarela.
  - Nivel 6 pasa a ser recomendacion: el Pesquero pregunta si zarpas igual.
  - Partidas viejas: si ya habias hecho el cuestionario, conservas el permiso.

## Novedades v1.0.5 (texto nitido + menu de mascotas)
- Texto en alta resolucion (`core.HIRES`, `core.text`, `core.draw_hires`, `Game.present`):
  - Antes el texto se dibujaba en el lienzo de 960x540 y se ampliaba con toda la imagen (pixelado a x2, borroso en escalas no enteras).
  - Ahora `text()` sobre la pantalla solo ANOTA el texto (posicion virtual + estilo) y `present()` lo renderiza directo en la ventana con la fuente vectorial al tamaño real (size x escala). Los anchos que devuelve `text()` siguen siendo del lienzo: el layout no cambia.
  - Capas: 0 = mundo/HUD, 1 = paneles modales (se dibujan en `Game.ui_layer` transparente para tapar el texto del HUD), 2 = tooltips via `overlay(s, fn)`. El fundido a negro se aplica en la ventana (tapa tambien el texto).
  - Con la ventana a 960x540 (escala 1) todo funciona como antes.
  - Si un texto se dibuja sobre una superficie intermedia (no la pantalla), sale como antes (no se difiere).
- Menu de mascotas nuevo (`ui.PetMenu`), botones `pbtn` y `close_btn` estilo inventario:
  - Retrato en escala ENTERA de la grilla de arte, respira 1 pixel de arte, se agacha bajo la mano, mastica, Zeed se sacude.
  - Mano de pixel art que se apoya en el perfil superior REAL del sprite (calculado de su silueta): nunca lo atraviesa. Se acaricia con el boton o arrastrando el mouse (`Input.mdown`).
  - Corazones, destellos, migas y polvo como particulas de pixel; globo de dialogo; estado de animo; cariño en 10 corazones; tamaño de Lucky segmentado; gustos en tarjetas; bandeja de comida con vuelo en arco hasta la boca.

## Novedades v1.0.6 (Leviatan Abisal: rework total del jefe marino)
- Modulo nuevo `maldito/leviatan.py` (el jefe, sus ataques, el QTE y su arte). La zona `Sea` de world.py lo usa.
- Arte en la grilla de arte (x PX): cabeza de 136x100 pixeles de arte con tramado, percebes, manchas bioluminiscentes,
  cejas oseas, ojos que siguen al heroe y parpadean, mandibula con dientes y garganta que se enciende antes de escupir;
  respira, emerge y se hunde con espuma. Tentaculos dibujados por pasadas sobre puntos densos (brazo continuo, con
  brillo y ventosas), con movimiento organico.
- Ataques (todos con aviso claro y tiempo de reaccion fijo):
  - Tinta: abanicos apuntados y espirales de balas. Las PERLAS ROSAS se devuelven pegandoles (cuerpo a cuerpo o proyectil).
  - Tentazo: carril rojo -> cae el tentaculo y queda TIRADO en la cubierta (pegarle daña al jefe).
  - Barrido: franja marcada (mitad de arriba o de abajo) -> barre de lado a lado.
  - Onda expansiva: anillo de agua con un HUECO donde hay que pararse.
  - Mordisco: castiga quedarse pegado al frente de la cubierta.
  - Barriles explosivos: E para levantar, E o ataque para lanzarlo: gran daño y lo deja MAREADO (recibe x1.5).
  - Fases al 66% y 33%: QTE de [Q]/[Espacio] con un tentaculo gigante; en fase 3, ojos rojos y patrones mas densos.
- Bug de Q/Espacio corregido: el QTE (`LeviathanQTE.feed`) recibe las teclas en Game.frame ANTES que nadie y despues
  se borran; ni la habilidad ni el ataque las ven, y el heroe queda bloqueado durante el QTE. No depende de los FPS.
- Prueba: t38.py recorre intro, abanico, tentazo, onda, perla devuelta, barril, QTE (sin disparar la habilidad),
  fase 3 y muerte.

## Novedades v1.0.7 (correcciones puntuales pedidas; nada mas se toco)
1. Mobs anti-atasco (world.py `nav_update` / `nav_dir` / `los`, entities.py `Mob.update`): campo de flujo por BFS desde
   la celda del jugador (celdas de 24 px, radio 42, sin cortar esquinas). Si el mob no ve al jugador en linea recta,
   va a la celda vecina con menos pasos. Caminable cacheado; se recalcula solo cuando el jugador cambia de celda (~3 ms).
2. Barra del jefe gotica (hudicons.py `boss_bar`): marco de hierro con pinchos, calavera con ojos que laten, garra,
   grietas, sangre con gotas, herida naranja que baja, colmillos de fase y latido con poca vida. La usan el jefe y el Leviatan.
3. Muerte del jefe (story.py `boss_death`, entities.py `Boss.draw/draw_pit`): se abre un pozo con lava, dice su linea
   y se HUNDE recortado en la linea del suelo, temblando, con humo, fuego y escombros; columna de fuego final.
   Camara (`Game.cam_focus`, `World.camera`): paneo suave a la grieta cuando nace el portal, sin importar donde este
   el jugador; despues vuelve suave. El portal se ve tambien del lado de la aldea (Village, si G.flags["portal"]).
4/5. Llegada (story.py `arrival`): gnomos en panico "¡ES EL MALDITO! ¡ES EL MALDITO!" -> el heroe escribe su nombre en
   su burbuja "No, yo soy ___" -> "no soy el maligno, no les voy a hacer daño" -> el Alcalde Bartolo llega caminando
   desde la PLAZA (ahora vive ahi), dice su texto y lo guia caminando hasta la puerta de la cabaña ->
   "Mañana a las 9 es la feria de bienvenida y todo el pueblo estará ahí" -> vuelve a la plaza.
   Caminata guiada: `auto_to` en Player y Npc.
6. Cabaña nueva (world.py `Cabin`): paredes solidas, dormitorio / cocina / baño (con puerta) / living, entrada abajo;
   cama, heladera, mesada, mesa, TV, sillon, inodoro, lavatorio y ducha SOLIDOS con su huella; TV de tubo animada con el
   Noticiero Gnomo (E), luces interiores. Todo en pixel art (grilla x PX).
7. Dialogos en BURBUJAS sobre quien habla (ui.py `Dialogue`); narracion en caja compacta centrada; opciones en botones
   compactos numerados. Notificaciones compactas que se ajustan al texto (ui.py `notes`). Libro de misiones compacto
   con secciones En curso / Cumplidas y rueda del mouse. Tooltips siempre encima (core `overlay` + `flush_late`).
8. Tipografia unica: DejaVu Sans para todo, tamaño minimo 14 (`core.MIN_TEXT`) y negrita automatica solo en titulos
   (`core.TITLE_SIZE`).
9. Despertar (story.py `sleep`): 9:00, Zeed llora en la puerta de la cabaña; "¿Qué es ese ruido tan temprano?", el heroe
   mira hacia la puerta y "¡Ah, es Zeed, quiere salir!".
Pruebas nuevas: t39 (mobs en U de arboles), t40 (muerte del jefe + camara + portal), t41 (llegada), t42 (cabaña + Zeed),
t43 (notificaciones, misiones, burbujas, opciones).

## Novedades v1.0.8 (menu de seleccion de clase + habilidades nuevas)
- Teclas: Habilidad 1 = Q, Habilidad 2 = X, Habilidad 3 = V (solo Druida). Remapeables en Opciones > Controles.
- `data.SKILLS`: lista de habilidades por clase (accion, nombre, nombre corto, coste de furia, descripcion). La leen el menu,
  el HUD (fila de llamas: [tecla]nombre en dorado si esta lista) y `entities.Player.skill_press(w, n)`.
- GUERRERO: Q Escudo (estado 4 s, 70% de bloqueo; Q otra vez lo baja). X Guardia de hierro (3 s): sin escudo resiste el 60%
  y cura el 30% de lo absorbido; con el escudo arriba = ESPEJITO REBOTADOR: los proyectiles enemigos vuelven a su dueño
  (`Proj.owner`, +50% de daño) y los golpes cuerpo a cuerpo se devuelven al atacante (`Player.hurt(..., src=)`).
- MAGO: Q Bola de fuego (`Proj` kind "fire" + `Proj.explode`: 95 px, 100%/60% y quemadura). X Pose Buda: levita quieto,
  mana x6.5 hasta 5 s; un golpe la corta; recarga 10 s.
- DRUIDA (arte nuevo por codigo: `form_sprite` rino / anaconda / avestruz, grilla de arte x PX con contorno):
  - Q Rinoceronte: mantener carga (hasta 1.5 s), soltar embiste. 100 a 200 de daño; los que mueren salen volando
    (`FlyingCorpse`); choca contra paredes.
  - X Anaconda: 1ª vez se traga a un enemigo con radio <= orco (no toros, elefantes ni jefes) que queda guardado fuera del
    mapa (`Mob.held`); 2ª vez lo escupe (`SpitBody`): revienta en moco acido (daño fuerte + area + `AcidPool`).
    Si pasan 8 s, lo digiere (baja normal) y cura 15%.
  - V Avestruz del bosque: 6 s, velocidad x1 -> x1.9, regenera 3%/s y roba el 30% del daño.
- Menu de seleccion de clase (`ui.Menu.class_menu`): tarjetas con marco gotico (`gframe`), heroe animado sobre pedestal
  con aura del color de la clase, 6 estadisticas comparables en barras, habilidades con su tecla, 11 colores (incluido
  ROSA) como gemas de pixel con nombre al pasar el mouse, botones Volver / ¡Comenzar! (`menu_btn`) con hover.
  Teclado: flechas = clase y color, Enter = comenzar, Esc = volver.
- Pruebas nuevas: t44 (todas las habilidades), t45 (menu de clases).

## Novedades v1.0.9 (11 puntos del pedido; nada fuera de lo pedido)
1. DRUIDA: se elimino el avestruz por completo (arte, habilidad, tecla V/"skill3", velocidad y robo de vida). Quedan
   Q Rinoceronte y X Anaconda. ASESINO: X Shurikens (`Proj` kind "shuriken", `entities.shuriken_sprite`), maximo
   `data.SHURIKEN_MAX` = 5, recarga 1 shuriken por segundo (`Player.shur_t`), fila de shurikens en el HUD.
2. TIRADOR: Lluvia de flechas con recarga estricta `data.RAIN_CD` = 15 s (`Player.rain_cd`) ademas del coste.
3. Pantalla de muerte (`ui.DeathScreen`): viñeta de sangre, brasas, banda negra, "HAS CAÍDO" gigante, epitafio, frase
   cruel (`DEATH_TAUNTS`) y estadisticas; boton "Aceptar la derrota" (o Enter) a los 3.2 s.
4. Botones unificados en pixel art: `ui.button_surf` (cacheado) + `ui.ui_button`; los usan btn, pbtn, close_btn,
   fancy_btn, menu_btn y los atajos del HUD.
5. Oleadas: `ui.wave_panel` arriba a la derecha con la tipografia unica: "OLEADA N", calavera de pixel, enemigos restantes
   grandes, barra, "¡Últimos!" y "Próxima en N s". `World.wave_total` guarda el total de la oleada.
6. Navegacion "GPS" (`world.nav_update` / `nav_dir`): campo de flujo BFS por tamaño ("s" y "b", `NAV_CLEAR`), suavizado
   de ruta (mira 6 pasos adelante), escape si quedo dentro de un arbol, vigia de atasco (`watch_t`, `force_nav`),
   separacion entre mobs; arqueros y brujos solo disparan con linea de vision. Prueba t47: 24/24 llegan.
7. Recursos por clase (`data.SKILL_RES`): Guerrero = furia; Mago = mana; Druida/Asesino/Tirador = aguante (barra azul).
   La furia solo sube para el Guerrero.
8. Muerte del jefe (story `boss_death`): camara centrada en el jefe (`g.cam_focus`), grieta al inframundo, absorcion de
   poderes con `entities.PowerOrb` (orbes curvos con nombres de habilidades/Nivel/Fuerza/Vitalidad hacia la boca del
   jefe), destellos, `G.steal_powers()`, y luego se hunde. La camara vuelve al heroe despues.
9. Flecha guia de misiones en pixel art (`hudicons.guide_arrow` 8 direcciones + `chevron`), con distancia en metros.
10. Aldea de los gnomos estilo hobbit: casas de tierra con cupula (`hobbit_house`), herreria con humo y fragua animada
   (`smithy_art`, `anvil_art`, chispas al martillar), puestos rusticos (`stall_art`), pozo, plaza empedrada. Portal
   siempre abierto del lado gnomo. Se quito el mercader del caballo: su oferta diaria la vende el gnomo del
   "Puesto del día"; las armas, el Herrero. Todas las tiendas tienen vendedor (`Npc.prio` = 1 gana la interaccion).
   Gnomos con 4 cuadros de caminata y 10 variantes (`gnome_sprite`); Bartolo camina con piernas (rig).
   Señor de los gatitos en la plaza con caja (`kitten_box`) que solo tiene a Lucky.
11. Noche y mañana: al cruzar el portal es noche cerrada (`G.hour` = 22.5). Cama solida. Al despertar ya no se dice ni se
   ve a Paco en la cama. A las 9:00 Zeed aparece en la puerta y llora cada 2.5 s exactos (`Game.zeed_cry`,
   `Game.ZEED_EVERY`), cada vez mas molesto (desde el 3º, maullido doble y texto mas grande), hasta que el heroe sale.
Pruebas nuevas: t46 (oleadas, botones, muerte), t47 (laberinto de arboles), t48 (aldea y vendedores), t49 (noche,
cama, Zeed cada 2.5 s).

## Novedades v1.0.10 (7 puntos del pedido; nada fuera de lo pedido)
1. Pantalla de muerte nueva (`ui.DeathScreen`): la pantalla se tiñe de rojo negro y se RASGA (grietas que avanzan desde
   los bordes, `_crack`), cae ceniza con brasas, chorrea sangre del borde de arriba. Titulo "HAS MUERTO" en letra
   gotica de PIXEL hecha por codigo (`BLACKLETTER` + `blackletter()`), cae de golpe (x8 -> x6) con temblor y gotea
   sangre desde los remates. Debajo: "El Maldito Juego te reclama", ornamento con calavera, epitafio con el nombre del
   heroe, QUIEN lo mato (`Player.killer`, `KILLERS`) y una frase cinica (`DEATH_TAUNTS`). Boton "Aceptar la derrota".
2. Sonido de golpes y muertes (`core.SFX_LAYERED`): sintesis por capas (cuerpo grave que cae de tono + ataque de ruido
   + crunch + acero en el critico + squelch y crujidos de hueso en la muerte), saturacion suave, 3 variantes con tono
   al azar y anti-ametralladora (`SFX_GAP`). Sonidos: "hit", "crit", "kill" (`Mob.die`), "kill_big" (toro, elefante y
   pantalla de muerte). El mezclador ahora tiene 24 canales.
3. El jefe "El Maldito" cae SIEMPRE justo encima de la tragaperras (story `boss_event`): sombra, impacto, grietas y
   temblor ahi; la camara mira la caida; la tragaperras estalla en chispas, monedas, chapa y vidrio, y su colision se
   quita. Si el heroe estaba pegado a la maquina, retrocede de un salto.
4. Rinoceronte: mientras se carga apunta al cursor (`Player.rhino_aim`, desde el centro del cuerpo) y se dibuja una guia
   de huellas con punta de flecha del largo REAL de la embestida (`rhino_reach`); al soltar sale exactamente hacia el
   cursor.
5. Se elimino el bosque de entrenamiento (`world.Woods`, zona "woods", `Game.go_woods`, cartel de la aldea). Partidas
   viejas guardadas alli vuelven a la aldea. El Viejo Pesquero (story `fisher_warning`, nivel `FISHER_LEVEL` = 6)
   advierte que el heroe no tiene las fuerzas ni los poderes; el heroe: "¿Y tú qué sabes, maldito viejo?"; el viejo:
   "Al perder mi ojo comencé a tener visiones... cosas que nadie puede ver. Ten cuidado, mijo". Sale al hablarle y al
   intentar zarpar.
6. Mejoras de la tragaperras en el HUD: fichas de pixel art (`ui.PERK_ART`, `perk_art`, `perk_tile`): icono 13x13 con
   contorno, placa con bisel y remaches y gemas de nivel (1 a 5). Los rodillos de la maquina no cambian.
7. El segundo jefe (calamar gigante) se llama TENTASS: barra de vida, carteles, dialogos y la mision.
Prueba nueva: t50 (jefe sobre la tragaperras, rino al cursor, sonidos, mejoras, muerte, pescador, Tentass).

## Novedades v1.0.11 (6 puntos del pedido; nada fuera de lo pedido)
1. EQUIPO VISIBLE (modulo nuevo `gear.py`): el heroe se dibuja con `gear.hero_rig()` (copia del rig con el equipo):
   - 20 armas en pixel art (`W_ART`: espadas, hacha, bastones, garrote, cetros, dagas; `BOWS`: 4 arcos generados),
     con la mano agarrandolas; la rareza cambia la gema del pomo (raro azul, epico violeta).
   - Armaduras (`ARMOR`): el torso se repinta respetando el sombreado del PNG (cuero + cinturon, malla, placas con
     hombreras, coraza del jefe con puas, egida con ribete de oro y gema).
   - Anillo: gema en el dedo + destello cada ~1.6 s (`ring_color`, Player.draw).
   - Skins de la feria: ahora se pueden PONER desde la mochila (boton Ponerse/Quitarse, `G.wear`, `G.looks`, se
     guarda). Atuendo (s1..s5): color de ropa + corona / hoja / gorro de gnomo / ojos rojos. Brillo (w1..w3): halo de
     color en el arma + chispas en la punta.
   - Cacheado por combinacion de equipo; el retrato del inventario usa lo mismo.
2. TENTASS (leviatan.py): arte nuevo (manto-craneo colosal con puas de hueso, arpones y ancla clavados, grietas que
   brillan, racimo de 9 ojos, boca de lamprea con tres coronas de dientes y tentaculos alrededor; tentaculos con
   ganchos y garra). 3200 de vida (antes 1800), mas daño y menos pausa entre ataques. Te atrapa el barco 4 veces
   (`GRAB_AT`), con QTE cada vez mas largos y rapidos (`QTE_KEYS`). QTE FALLADO = `DeckBreak`: un tentaculo cae y
   ARRANCA una seccion de la cubierta (`SECTIONS`/`BREAK_ORDER`: proa, popa, bordas); queda agua (`draw_broken`),
   no se pisa (`Sea.extra_block`) y si estabas encima te golpea y te tira al centro. Mas de la mitad mal = 2 secciones.
3. Viejo Pesquero: la advertencia de las visiones SOLO al querer zarpar (`boat_use`), nunca en el cuestionario ni
   en la charla.
4. Continente por CUADRILLAS (world.Continent): CH = 256, radio configurable en Opciones > Graficos > Distancia de
   vision (2/3/4/6, `S.view_chunks`), generacion por cercania con presupuesto de tiempo, DESCARGA de lo que queda
   fuera (arboles, tesoros, cache de navegacion), tesoros abiertos recordados (`G.flags["opened_chests"]`). Niebla
   densa con tramado de pixel en el borde del radio y sobre cuadrillas sin generar. GPS de mobs: recalculo cada
   0.3 s (`NAV_MIN_DT`) y radio 27 en el continente; ya no se borra toda la cache por cada arbol nuevo.
5. Viaje con TORMENTA (world.Sea): el agua corre hacia atras (el barco avanza), oleaje, lluvia en diagonal, rayos
   con destello y trueno (`storm_tick`, `lightning`, `draw_swell`, `draw_rain`), cabeceo fuerte; secuencia de zarpe
   antes de Tentass. Al ganar, la tormenta amaina y el barco ENCALLA en la playa (story `beach_landing`): choque,
   arena y astillas, temblor, casco torcido que queda varado (`wreck_sprite`).
6. SAN DIEGO (costa sur del continente: arena y mar) con la carpa y la palmera de ELGOMEZ (`Elgomez`, arte
   `elgomez_sprite` tirado / caminando / sentado fumando). Dialogo obligatorio exacto (story `elgomez_talk`) ->
   mision "Rescata a la princesa de esos traviesos" (`princesa`). Elgomez te sigue como guia (la flecha apunta a
   `Elgomez.TRAIL`), no pelea y se cansa: se sienta a fumar 8 s y la flecha se apaga hasta que descansa.
Pruebas nuevas: t51 (pescador, tormenta, cubierta rota, encallamiento, Elgomez), t52 (cinematica del choque),
t53 (equipo visible y skins). t38 actualizada (agarres encadenados).

## Novedades v1.0.12 (8 puntos del pedido; nada fuera de lo pedido)
8. CRASHEOS (causa real encontrada en el error.log del jugador): en la pelea contra Tentass, la Lluvia de flechas del
   Tirador (`FallingArrow`) no tenia el atributo `r` que la perla de Tentass consulta -> AttributeError y cierre.
   Corregido, y TODOS los objetos de `world.projs` tienen ahora los atributos comunes (kind, friendly, crit, r, h,
   parryable); los bucles genericos usan getattr. Ademas el juego ya no se cierra en silencio:
   - `Game.run`: guardia por cuadro -> `core.log_error` (error.log acumulado con fecha/version/zona) + `recover()`
     (corta guiones/dialogo/cinematica, luego vacia proyectiles y efectos) y, si se repite, `draw_crash_screen()`
     (Enter = menu con la partida guardada). Guiones rotos se cortan solos. `faulthandler` -> crash-nativo.log.
   - main.py: si algo revienta fuera del bucle, cartel de Windows con el error y la ruta del log.
   QTE de Tentass con teclas VARIADAS (`QTE_POOLS`): Espacio, Q, X, E, Shift, W/A/S/D segun el agarre; nunca la misma
   dos veces seguidas. Prueba t58 = fuzz de las peleas con las 5 clases. (Shim de pruebas mas estricto: anchos float,
   superficies negativas, subsurface fuera de rango, poligonos con pocos puntos.)
1. El Maldito ya no se traba con arboles: si un arbol le tapa el paso lo ARRANCA (`Boss.uproot`, lo levanta sobre la
   cabeza y te lo tira) o, en plena embestida, lo PATEA hacia el heroe (`kick_tree`). `World.remove_tree`.
2. Llegada a la aldea: "¡ES EL MALDITO, ES REAL!", un gnomo corre a abrazarte ("¡TOMENME UNA FOTO CON EL MALDITO ES
   REAL!"), lo pateas y queda tirado con estrellitas (`Npc.fallen`); Bartolo: "¿Cómo es tu nombre, forastero?" ->
   "Soy ..." con el nombre que escribis. Paco ya no aparece ni va a la plaza (solo cuando roba la llave).
3. Dialogos: margenes internos reales (`Dialogue.PAD_X/PAD_Y`), la caja se mide con el texto completo (no crece
   mientras se escribe), escritura letra por letra con sonidito (la misma E que abre la charla ya no la salta),
   mensajes largos partidos solos (`Dialogue.paginate`, max 92 letras) y los de Bartolo acortados. Carteles de madera
   de pixel (`core.wood_sign`) en lugar de texto flotante: EMPEÑOS, ALCALDÍA, PRIVADO, TRAGAPERRAS; avisos, Banner,
   "¡EL MALDITO JEFE!", Zeed, Elgomez y etiquetas en letra de pixel.
4. LETRA DE PIXEL propia (`core.ptext`, `pfont_surf`, `key_cap`): aviso de interaccion con teclita ("[E] Entrar a la
   cabaña", `ui.prompt_plate`), habilidades "[Q] Lluvia", reloj, clase, nivel, oro, vida/mana y pociones.
   Reloj ESTRICTO de 24 h (`Hud.clock`, `village_tick`, `State.load` arregla horas viejas como 29:15).
   Interior de la casa coherente con la casa hobbit de afuera: pared de revoque con vigas y ventanas redondas,
   puerta redonda azul (`round_door_inside`).
5. Casa: sin letrero BAÑO; sillon corrido (la puerta queda libre); cama solida, se duerme desde cualquier lado y el
   heroe se ACUESTA (`Cabin.draw_bed`); Zeed duerme en la cama desde la primera vez que entras; tele a pantalla
   completa (`ui.NewsTV`). Zeed a las 9:00 sigue igual (maulla cada 2.5 s hasta que salis).
6. Plaza: escenas que arrancan solas al acercarte (`Village.auto_scenes`): bienvenida de la feria, mercader del dia
   (te ofrece lo de hoy) y el señor de los gatitos (solo le queda UN gatito: Lucky). Caja sin cartel. El portal quedo
   al costado del camino (`Village.PORTAL`): sigue abierto pero no tapa la entrada a la plaza.
7. PESCA: la caña se EQUIPA en Herramienta (`data.slot_of`, `G.rod()`); `ui.FishingGame`: lanzar (boya en arco y
   salpicadura), esperar, ¡PICÓ! (clavar a tiempo), recoger con barra de progreso y TENSION (se corta si tirás sin
   aflojar). Las mejores cañas dan mas tiempo y aguantan mas.
Pruebas nuevas: t54 (crash real + guardia + QTE), t55 (arboles), t56 (llegada/dialogos), t57 (pesca, casa, TV,
reloj), t58 (fuzz de jefes).

## Publicación: versión web, Releases e instalador
- **Web (GitHub Pages):** `web/main.py` es el punto de entrada para el navegador (Pygbag 0.9.3, CPython 3.12 en
  WebAssembly). Llama a `Game.run_async()`, que corre el mismo cuadro (`Game._tick`) que `run()` pero con
  `await asyncio.sleep(0)`. `web/build.py` arma `build/web-src/` solo con `maldito/` y `assets/` y la compila;
  `web/pixel.css` hace que el navegador escale el lienzo pixelado (sin desenfoque).
  Prueba local: `python web/build.py --serve`. Si da un error, agregá `?debug#debug` a la URL y lo vas a ver en la
  terminal de Pygbag.
- **`core.WEB`** (True solo en el navegador):
  - `save_dir()` usa el disco en memoria del navegador.
  - `partida.json` y `opciones.json` se copian a `localStorage` (`core.web_persist`, se llama desde `State.save`,
    `State.delete_save` y `Settings.save`).
  - No se usan `faulthandler`, F11 ni la pantalla completa.
  - `main.py` de la raíz (con su cartel de error de Windows) no se usa en la web.
- **Releases:** `.github/workflows/release.yml` corre con cada tag `v*` en `windows-latest`. Compila
  `ElMalditoJuego.exe` (con los mismos argumentos de PyInstaller que `Crear-EXE.bat`), el ZIP portable (sin
  `.bat`) e `installer/ElMalditoJuego.iss` (Inno Setup), y los sube al Release.
- **Pages:** `.github/workflows/pages.yml` publica la versión web en cada push a `main`.

## Correcciones de la cueva y BaBouss (entrega 6)
- PUERTA DEL CUARTO (`world.Door`, orient "v"): el problema venía del PIVOTE / proyección, no del flip ni del tile de
  colisión. La hoja giraba hacia el cuarto y se dibujaba DE FRENTE abierta y DE CANTO cerrada: exactamente al revés que
  el baño (de frente cerrada, de canto abierta), por eso parecía invertida. Ahora es el baño girado a su pared: cerrada
  llena el vano y al abrir se acorta hacia la bisagra de la jamba de arriba (`L * cos th`) hasta quedar de canto. La
  colisión abierta es ese canto en la línea del muro (`open_rect` = `(x0, y0, th, 6)`) y `leaf_line` recorre el muro.
  Prueba caminando: abrir pasa, cerrar choca, abrir pasa de nuevo.
- RESPUESTAS LARGAS (`Dialog._choice_layout` / `_chat` / `opt_lines`): ancho de texto máximo `CH_TXT_W` = 300 px,
  word-wrap con `pwrap`, alto dinámico (`CH_H + (renglones - 1) * CH_LH`) y la tecla centrada en la caja.
- CUEVA ESCONDIDA: `Village.CAVE` = (1918, 166) en la punta noreste, lejos de la alcaldía; sendero en zigzag
  `Village.CAVE_PATH` entre árboles nuevos (`Village.CAVE_TREES`). Se quitó el cartel "Cueva" (es un lugar secreto;
  la misión pone la flecha).
- ARTE DE LA CUEVA unificado: todo pasa por `cueva._finish` (margen, contorno #121015 de 1 px de arte, `px_up` x PX).
  Rehechos como arte: antorchas (`torch_art`), cofres (`chest_art`), telarañas (`_web`, hilo + sombra), cuerda
  (`rope_art`), huesos (`bone_art`), mocos (`moco_art`), charcos (`puddle_art`) y la capa de moco (pixel de PX).
  ARAÑAS nuevas de perfil 3/4 (`spider_art`, patas arqueadas, 2 cuadros + pose de ataque).
- BaBOUSS (`babouss_art`): babosa gigante y gorda de un solo sprite (74x48 de arte): joroba con manchas, faldón con
  flecos, cuernos con ojos, boca con dientes y coronita. Se fue el cuerpo de segmentos (`segs`, `trail`, `blob_art`,
  `babouss_head`); el choque usa `body_pts()` (cola, centro y cabeza) y la baba sale por la cola.
- ARENA: `cueva.in_arena` (75 % del óvalo y 90 px por encima del derrumbe) dispara el encuentro; `close_arena` acomoda
  al héroe adentro (`ARENA_SAFE`) si hiciera falta. Ya no se cierra con el héroe en el pasillo.
- CONSOLA: `/ir cueva` y `/ir babouss` (`consola.CAVE_STAGES`, fuera de `ORDER`: no cambian los otros tramos).
  "Tramo desconocido" salía porque la cueva nunca se había agregado a `STAGE_ALIASES`.

## Cueva del bosque, BaBouss, mira y sueño (entregas 4 y 5)
- HUD DE MEJORAS (`Hud.perk_row`): siempre abajo a la derecha, fuera de la barra inferior; filas de 5 fichas que se
  apilan HACIA ARRIBA (`perk_top` = borde superior del bloque). Se quitó `PERK_UP_FROM`.
- PUÑO más chico (`entities.fist_art`: 3x3 de arte = 10 px), proporcional a la mano.
- PUERTA DEL CUARTO = misma lógica y dibujo que la del baño (tabla superior desde la bisagra + panel frontal que se
  angosta hacia la bisagra, sin deslizar ni invertirse). Postes de la puerta exterior simétricos (x 323 / 385).
- SUEÑO estilo Zomboid (`Story.sleep` + `ui.sleep_clock_layer`): oscurece de a poco y un reloj de pared gira rápido
  hasta las 9:00 ("Día N", Zzz). La primera vez Zeed ya duerme en la cama (`Cabin.update` esconde la mascota del
  Tirador mientras tanto) y se ubica en la puerta MIENTRAS la pantalla está negra: al despertar ya está maullando
  ahí. "Son las 9:00 de la mañana." es un cartel centrado arriba (`ui.time_card`), debajo de las barras de jefe.
- DIÁLOGOS: bordes nítidos de pixel art (`ui.pix_box`, `pix_tail`, `pix_tail_h`: esquinas escalonadas alineadas a
  PX) y teclas más chicas (10x11 de arte) con margen dentro de la caja.
- PESCADOR: al recibir el ojo tira el parche al agua (`pescador.throw_patch`) y muestra los dos ojos
  (`fisher_sprite(eyes2=True)`). "ese parece ser grande. . . " es un globo sobre él (`FishingGame._epic_say`).
  Opción nueva en `Story.fisher_warning`: "y como piensas que mejore en un pueblo lleno de gnomos sin poderes?" ->
  explica el sendero detrás de la alcaldía y activa la misión `cueva` (flecha a `Village.CAVE`). Con la botella
  `zbb` en la mochila, `fisher_talk` llama a `Story.fisher_baba` (escapar de este mundo, misión `baba` hecha).
- CÍCLOPE: más daño (`ciclope.DMG`) y golpe al piso nuevo (`slam`, radio 92) si te quedás cerca. Al extraer el ojo
  el héroe se sube a la cabeza (`Player.sort_y` ordena el dibujo delante del cadáver).
- MIRA (`ui.crosshair_art` / `draw_crosshair`, pestaña "Mira" en Opciones): color, grosor, largo, separación,
  contorno, punto central y opacidad; se guarda en `opciones.json` (`xh_*`, `Settings.xhair()` / `reset_xhair()`).
  Oculta el cursor del sistema en juego (`Game.cursor_vis`).
- CUEVA DEL BOSQUE (`maldito/cueva.py`, zona `"cueva"`, `Game.go_cave` / `leave_cave`): mapa de celdas de 16 px con
  bordes orgánicos (`grid`, `floor_at`, `extra_block`), pre-dibujado una vez (`cave_map`). Salas: boca (A), nido de
  arañas (B), gruta del lago (C), foso de serpientes (D), cripta de esqueletos (E), arena de BaBouss (F) y sala
  circular de la cuerda (G). `CaveMob` (araña salta, murciélago en picada, serpiente con veneno que frena,
  esqueleto con espada + `BoneShot`). 6 `LootChest` (persisten en `G.flags["cave_chests"]`). En el pueblo: sendero
  `Village.CAVE_PATH` (se agrega DESPUÉS de plantar los árboles para no cambiar el resto del mapa) y la boca
  `cave_mouth_art` en `Village.CAVE`.
- BaBOUSS (`cueva.BaBouss`, 1500 HP, `bossbar`): cuerpo de segmentos que siguen la cabeza (culebra), deja
  `SlimePuddle` (frenan y se borran), escupe `MocoShot` en arco (el del medio cae donde estás) y embiste. Se ríe
  cuando estás pegado. Encuentro `boss_intro` con las 3 frases exactas y la arena se cierra; `boss_death`: botella
  `zbb` + 1 épico de la clase, misión `cueva` hecha / `baba` activa, se abre la roca de la salida.
- MOCO PEGAJOSO: `cueva.stick` pone `Player.goo`; `goo_tick` (desde `Cave.update`) lo deja clavado y cada ESPACIO es
  un saltito más alto (`Player.lift`, dibujado en `Player.draw`) hasta soltarse (máx 7 s). Capa verde en pantalla con
  el gancho nuevo `World.draw_overlay` (lo llama `Game.draw_overlays` si la zona lo tiene).
- CUERDA (`cueva.climb_rope`): trepa, fundido y aparecés al pie del pozo (`Village.WELL_OUT`).
- Ítem nuevo en `assets/items.json`: `zbb` "Botella con baba venenosa" (tipo q, ícono poción verde en
  `icons.DIBUJOS`). Misiones nuevas en `ui.QUEST_INFO`: `cueva`, `baba`.
- Pruebas: `herramientas/prueba_cueva_y_babouss.py` (nueva); `prueba_ojo_de_repuesto.py` ahora acepta el globo del
  pescador y el golpe al piso del Cíclope.

## Puños sin arma y ajuste de puertas (sobre la entrega de la cabaña)
- A PUÑOS (`data.FIST`, `State.unarmed` / `kind() == "fist"`): con el hueco de arma vacío cualquier clase pega
  trompadas: daño físico = 60 % del base de la clase, alcance 46 px, arco 1.5 rad, 0.36 s por golpe; no gasta maná
  ni flechas. El rig ya no dibuja el arma del PNG de la clase (`gear.gear_key` marca `data.FISTS` y `hero_rig` deja
  `wpn = None`); el puño (`entities.fist_art` / `draw_fist`) se dibuja en la mano, en partida y en el retrato del
  inventario, con piña animada (`Player.jab`). Reequipar un arma vuelve todo a la normalidad.
- Puertas: la exterior quedó a ras de su vano (jambas en x 327 y 385, pie de la hoja sobre el umbral). La del cuarto
  GIRA sobre la bisagra de la jamba de arriba (`Door.leaf_line`): se dibuja por columnas de arte que apoyan sobre el
  segmento bisagra -> punta libre (antes se angostaba como corrediza y se cerraba hacia el lado opuesto).
- Pruebas: secciones [8] y [9] de `herramientas/prueba_cabana_y_equipo.py` (119 chequeos en total).

## Cabaña, puertas, equipo inicial, herrero, chatboxes y Cíclope nuevo (sobre OJO DE REPUESTO)
- Puertas (`world.Door`): las 3 puertas de la cabaña (cuarto, baño y entrada) son INTERACTUABLES (E: abrir / cerrar)
  con el MISMO vano de 50 px entre jambas (`door_post`) y la misma hoja de tableros (`panel_door_art` 25 x 30 de arte;
  la de entrada en azul `BLUE_DOOR`, 22 de alto para no tapar la habitación). Muro horizontal: la hoja se ve de frente
  y al girar se angosta hasta quedar de canto (`door_edge_art`). Tabique vertical (cuarto): cerrada se ve desde arriba
  (`door_top_art`, roble: se distingue del muro), abierta queda de frente contra la jamba. Colisión sincronizada: el
  vano es sólido al EMPEZAR a cerrar y se libera al TERMINAR de abrir; abierta solo bloquea la tabla junto a la
  bisagra; no cierra si alguien está en el vano. La de entrada es la salida ("E: Salir": abre y viaja).
  Se borraron `entry_door_inside`, `bedroom_door_art` y `Cabin.draw_entry`. Vanos nuevos: cuarto y 296..346, entrada
  x 335..385 (los muros de `Cabin.WALLS` y `draw_ground` siguen esas medidas).
- Spawn: `Cabin.SPAWN = (360, 372)` (entrar, consola y `Game.set_zone`), lejos de la hoja; Zeed espera a las 9:00 en
  `Cabin.ZEED_DOOR` (al costado de la puerta). Dormido fuera de casa (medianoche) se despierta en la cabaña, al pie de
  la cama (`Cabin.BEDSIDE[1]`).
- Despertar (`story.sleep`): el primer día TODAS las clases (Tirador incluido) tienen la misma escena de las 9:00:
  Zeed va a la puerta y maúlla cada 2.5 s (`Game.zeed_cry`); para el Tirador es SU Zeed (mascota con `scripted`), sin
  duplicado, y su burbuja la dibuja `Cabin.draw_front`.
- Equipo inicial (`data.START_KIT`, `State.start_kit`): arma básica de la clase + Túnica de cuero EQUIPADAS desde el
  primer segundo. `State.equip`: si el hueco está ocupado, primero saca lo que había a la mochila (con aviso en
  `G.equip_msg`, que `InventoryUI._equip` muestra); si la mochila (`data.BAG_CELLS` = 36) está llena, no cambia nada y
  avisa. Equipar la caña sobre un arma recuerda esa arma (`flags["rod_prev_w"]`).
- Herrero: el golpe sordo (`sfx("hit")`, que sonaba a pasos) se reemplazó por `core.anvil_hit(dist)`: martillazo de
  acero sobre el yunque (parciales inarmónicos, 4 variantes de tono), atenuado por distancia (`ANVIL_RANGE`), con
  cadencia irregular (`smith.hammer_rate`) y sincronizado con el dibujo del martillo (`smith.hammer_ph`).
- Diálogos (`ui`): `balanced_wrap` (renglones parejos, sin palabras huérfanas), `Dialogue.paginate` deja entera una
  oración de hasta `PAGE_ONE` letras y corta las larguísimas en páginas parejas (`_even_split`); el globo es al menos
  tan ancho como la etiqueta del nombre y esquiva el panel de recursos del HUD (`dlg.hud_ph`). Respuestas en la letra
  de pixel con TECLAS físicas (`keycap_art`: reposo, hover y presionada).
- Cíclope (`ciclope.py`): arte de bloques (3 tonos por material, contorno #121015, sin elipses ni degradados) y
  cadáver propio acostado (`corpse_art`, con el ojo estirándose: `pull`). La caída son 3 cuadros de pixel (sin rotar
  el sprite). `pescador.extract_eye` es una animación de ~2 s: se acerca, 2 tajos, 3 tirones y el ojo vuela a la
  mano (`_EyeFly`); recién al final se suma el ojo, el logro OJO AJENO y la flecha.
- Pruebas: `herramientas/prueba_cabana_y_equipo.py` (72 chequeos) y `prueba_ojo_de_repuesto.py` (68).

## OJO DE REPUESTO — Viejo Pescador rehecho de cero, pesca épica, Cíclope y logro OJO AJENO
Reemplaza al cuestionario del Viejo Pesquero (v1.0.4) y a su encargo opcional "El Ojo de Cíclope": se borraron
`data.QUIZ`, las misiones `pesquero` y `ojo` y el ojo que salía al azar pescando.
- `pescador.py` (nuevo): estado de la misión (`QID = "ojo_repuesto"`), textos exactos (`HOWTO`, `BIG_LINE`), sprite
  HUMANO del viejo (`fisher_sprite`, 18x28 de arte: sombrero de lluvia, parche, barba, impermeable, pipa), conteo de
  picadas, `spawn_scene` (entrada del Cíclope), `extract_eye` (E sobre el cadáver) y `tick` (cadáver persistente +
  flecha guía; lo llama `Game.update` cada cuadro).
- `story.fisher_talk` / `fisher_deliver` / `fish` / `boat_use`: diálogo nuevo con el nombre del personaje
  ("Que tal <nombre>"), opciones "no, nada" / "porque eres el unico humano aqui?", caña sin duplicados,
  recordatorios, entrega con la historia del viejo (náufrago rescatado por los gnomos; el cíclope le sacó el ojo).
  Recompensa: Caña del Abismo (o +200 oro extra si ya la tenías), 200 oro y el PERMISO DEL BARCO (antes lo daba el
  cuestionario; partidas que ya lo tenían lo conservan).
- Caña en el HUECO DE ARMAS: `data.is_rod`, `data.slot_of(caña) == "w"`; `G.rod()` = caña equipada; `G.has_rod()`,
  `G.equip_rod()`, `G.rearm()` (al salir el Cíclope se guarda la caña y vuelve el arma anterior,
  `flags["rod_prev_w"]`). Con la caña equipada no se ataca y el héroe la lleva en la mano.
- `ui.FishingGame(rod, epic=True)`: 3a picada; frase del viejo letra por letra, tirones avisados ("¡TIRÓN!"),
  sacudón, gotas de agua y sonido de carrete (`core.SFX`: `splash`, `roar`, `reel`).
- `ciclope.py` (nuevo): `Cyclops` (124 px; vida = `Boss.MAX_HP * HP_RATIO` leída en vivo -> siempre la mitad de
  El Maldito Jefe), embestida / peces / chorro de agua (mojado = lento, `Player.wet_t`) / grito (empuje +
  `Player.stun_t`), fase 2 bajo 50 %. `on_death`: 320 XP, oro, `roll_loot` (1 equipable SIN legendarios) y `Corpse`.
- `logros.py` (nuevo): logros persistentes en `logros.json` (sobreviven a la muerte permanente) + `G.flags["logros"]`.
  Primer logro: `ojo_ajeno` = OJO AJENO. Placa con `Game.award`.
- Flecha guía: `Game.arrow_to` + `Game.arrow_icon` (insignia; antes fija en la llave).
- Claves de guardado nuevas: `quests["ojo_repuesto"]`, `flags["ojo_picadas"]`, `flags["ojo_cadaver"]`,
  `flags["ciclope_muerto"]`, `flags["logros"]`, `flags["rod_prev_w"]`. Migración en `State.load`.
- Consola F1: `/ir ciclope` deja la misión lista en la punta del muelle (caña equipada, 2 picadas).
- Prueba: `herramientas/prueba_ojo_de_repuesto.py` (headless, APPDATA temporal; 68 chequeos).

## Pedido de 3 puntos: vida de Tentass = El Maldito, unión barco/agua y cierre con E / Esc
1. `entities.Boss.MAX_HP = 3200.0` es la vida de El Maldito; `leviatan.SeaMonster` la lee directamente
   (`float(Boss.MAX_HP)`), así que ya no hay `HP_K` ni otros multiplicadores de vida. El daño de Tentass no cambia
   (`DIFF = 2.0`).
2. La unión barco/agua ya estaba corregida en el pedido anterior (`isle_stop_x`, la espuma sigue el casco). Se
   volvió a verificar con zoom: queda una franja de agua con espuma entre la proa y la costa.
3. `BetaEndScreen` cierra con E, Esc o Enter (el clic no). Además, `Game.continue_game` rechaza y borra cualquier
   partida con `beta_closed`.

## Pedido de 2 puntos: unión barco/agua en "La nueva isla" y cierre definitivo de la beta
1. `world.isle_stop_x()`: la isla deja de entrar fila por fila a `ISLE_GAP` (44 px) de agua abierta a la derecha
   del casco (borde de `deck_span` + sombra + espuma). Antes se metía debajo de la proa y la cubierta quedaba
   apoyada sobre la arena y el pasto. La espuma del casco sigue la forma real de la cubierta: abajo solo dentro de
   la fila inferior y una línea nueva pegada a la proa. Antes era una tira recta del ancho de la caja.
2. `ui.BetaEndScreen` es lo último de la versión. Al aparecer marca `G.flags["beta_closed"]` y borra la partida;
   `State.save` con esa bandera borra en vez de guardar, así que tampoco queda "Continuar" si se cierra la ventana.
   Enter o E (el clic no) cortan los guiones y llevan al menú principal con `Game.delete_and_menu`.
   `story.sea_victory` termina en esa pantalla: el desembarco ya no sigue. `beach_landing` queda para `/ir isla`.

## Pedido de 3 puntos: balance de Tentass, consejo de muerte y consola F1 (nada fuera de lo pedido)
1. Tentass (`leviatan.SeaMonster`): la vida y el daño van por separado. `HP_K = 2.5` (8000 de vida, antes 32000) y
   `DIFF = 2.0` (todo su daño y el castigo del QTE fallado, antes x10). Un tentazo saca 57 en fase 1 y 66 en fase 3
   (antes 286), la tinta 29 y cada tecla fallada del QTE 24. Fases, agarres, latigazos y hundimiento sin cambios.
2. Pantalla de muerte: `G.build_profile()` cuenta ELECCIONES reales por rubro (ofensa, aguante, movilidad, recurso:
   cartas de nivel / valor de una carta, épicas, niveles de tragaperras, puntos viejos de atributo).
   `ui.build_advice` elige el rubro: verde, cristal, tanque, recurso, frágil, lento (contra un jefe) o pareja, y una
   frase de `BUILD_ADVICE`. El consejo reemplaza la burla al azar (que queda solo para nivel 1 sin cartas), va en
   gótica x2 partido en 2 líneas como máximo (nunca re-escalado) y debajo se ve el resumen real ("Tus mejoras: ...").
3. Consola de pruebas `maldito/consola.py` (F1 abre/cierra, Esc cierra). Es modal: congela mundo, combate y guiones,
   y el juego no recibe teclas. Lee el texto con TEXTINPUT (`Input.text`: tildes y ñ). Historial con flechas,
   RePag/AvPag. `/eu zeed aumentame ... a N` fija la stat DERIVADA en N resolviendo su carta (bisección; topes del
   juego avisados). `/oleada`, `/jefe` e `/ir` usan `consola.prepare(tramo)`: deja todo lo anterior hecho y todo lo
   que sigue sin hacer, y arma la escena con las funciones de `story`.

## Pedido de 6 puntos (despues del de 10; nada fuera de lo pedido)
NORMA VISUAL aplicada a todo lo nuevo: arte en la grilla NATIVA (1 px = 1 pixel de arte) ampliado SOLO por
`px_up` (factor entero PX), contorno `#121015` (`OUTLINE_DARK` / `LK_OUT`), sombreado por bloques con luz
arriba-izquierda y sombra abajo-derecha, sin degradados suaves ni escalados borrosos (las apariciones van en 4 pasos).
1. Mejoras nuevas (`data.LEVEL_CARDS`, cada una con su icono 16x16 en `icons.CARD_ART` y efecto real en `state`):
   Daño de ataque (`dmg`) + Daño físico (`phys`, %), Daño mágico (`mag`, %), Daño crítico (`critx`, % sobre el
   multiplicador), Vida máxima (`hp`) + Regeneración (`regen`, vida/s), Maná máximo (`mana`) + Recarga de maná
   (`mregen`). `G.damage(magic)` elige físico/mágico (hechizos, fuego, veneno y ácido = mágico);
   `CARD_CLASSES` evita ofrecer cartas que la clase no usa. Las partidas viejas con `res` se migran a mana/mregen.
2. Puertas de la cabaña (`world`): entrada con marco de madera, dintel, umbral y hoja de casa (`entry_door_inside`;
   se fue el arco de piedra); dormitorio y baño con hoja de 4 paneles, picaporte y bisagras (`panel_door_art`),
   jambas (`door_post`) y umbral (`threshold_art`); la hoja del baño va abierta contra la pared y bloquea solo su lugar.
3. Dormir (`story.sleep` + `Cabin.draw_bed`): camina hasta el costado de la cama (`Cabin.BEDSIDE`), se sube con un
   `Tween` suave (salto de 14 px, posiciones en la grilla) y la manta lo tapa; al despertar baja igual. Sin teleport.
4. HUD: desde 4 mejoras de tragaperras la fila va debajo del panel de recursos (izquierda, 8 por fila,
   `Hud.perk_bottom`); el centro de arriba queda libre y nunca tapa la barra rápida.
5. Lucky en el muelle: poses de pixel art nativo en `pets.lucky_*_art` (bola de 8 cuadros que gira de verdad,
   enroscado con cara, aplastado, echado y durmiendo con respiración). `story.lucky_dock`: se enrosca, rueda (cuadro
   según la distancia), impacto aplastado + chispas al tirar al gnomo, rebote, salto en bola al barco, aterriza,
   se desenrosca, se echa y se duerme ANTES de "¿En serio compraste a esa bola de pelos?". En el mar sigue durmiendo.
6. Tras Tentass (`story.sea_victory`): franjas de cine (`Sea.cine`, sin HUD), el barco pierde impulso y queda a la
   deriva, LA NUEVA ISLA entra por la derecha (`world.new_isle_art`, 220x270 de arte) con su cartel, y al final
   `ui.BetaEndScreen` ("Fin de la beta pública" / "Próximamente nuevas aventuras llegarán en la nueva isla", escena
   de 480x270 de arte). Enter/E/clic: queda en negro y sigue el desembarco de siempre (`beach_landing`).
   Bandera `G.flags["beta_end"]`.

## Pedido de 10 puntos (despues del de 13; nada fuera de lo pedido)
1. Mejoras de tragaperras en el HUD: iconos mas chicos (`ui.perk_micro`); desde 4 van en una fila ORDENADA
   centrada arriba (`Hud.perk_row`, debajo de la barra del jefe o del panel de oleadas si estan), nunca a media
   pantalla ni sobre la hotbar.
2. Pesca: se elimino la ranura de herramienta "t" (`data.SLOT_NAMES`, `slot_of`, `state._drop_tool_slot` devuelve
   la caña de saves viejos a la mochila; `G.rod()` busca la mejor caña en la mochila). El heroe guarda el arma
   mientras pesca (`Player.fishing_rod` + `icons.rod_held`). Caña en pixel art real (`icons.rod`, `ROD_PAL`,
   `bobber_sprite`). Minijuego rehecho en pixel (`ui.FishingGame`: linea de puntos, corcho, ondas, "!" de pique,
   carteles `gframe` con tecla, barras `HI.xp_bar`, pez `_fish_icon`), siempre por ENCIMA de la hotbar (`_panel_rect`).
3. Gato en el Continente: solo llega si subio al barco (`world.boat_boarders` / `traveled_by_boat`,
   `G.flags["boat_pets"]`); las mascotas que viajaron aparecen junto al heroe DESPUES del choque (`beach_landing`).
4. Tirador: el menu de clase avisa "COMPAÑERO: ZEED — Va con vos a todas partes" con su sprite. Zeed siempre en
   `G.pets` (`Game.tirador_zeed`), sin duplicados y reubicado al cambiar de zona (`Game.ensure_zeed`), sube al
   barco y baja en la playa; el primer despertar no usa la escena de Zeed llorando en la puerta.
5. Serpiente fluida: 8 cuadros con fase continua (`_snake_path`), cabeza que sigue al cuello, escupida en 3 etapas
   (preparar / boca abierta con veneno / recuperar), y transicion de forma (`start_morph` / `draw_morph`, 0.42 s).
6. Gnomos del campamento y la fortaleza con el estilo de los de la aldea (`herramientas/gnomos_pixelart.py`
   reescrito, `fortaleza.gnome_body_art`, publico de la arena con `world.gnome_sprite`).
7. Tentass x10 (`SeaMonster.DIFF = 10`: vida 32000, daño x10, castigo del QTE x10) y QTE mas corto
   (`QTE_KEYS = ((5, 0.6), (6, 0.5))`).
8. Las pociones de vida (p1, p5, p6) no se usan con la vida al 100% (`Game.use_item`, aviso "Tu vida ya esta al
   maximo").
9. Fortaleza epica: exterior 3/4 nuevo (patio, murallas con almenas, torres, torre del homenaje con estandartes,
   portón en arco) dibujado en 12 franjas y-ordenadas y translucidas si el heroe queda detras
   (`FZ.draw_fort_slice`); colision = huella exacta `FZ.fortress_rect()`. Interior: pilares 2x2, alfombra, trono,
   estandartes, braseros; auditoria de colision 0 bloqueos falsos / 0 paredes atravesables.
10. Orcos rehechos de cero, simples y en el espiritu de la primera version (`herramientas/orcos_pixelart.py`:
    orco con rodete y cuchilla, arquero con capucha de cuero y arco, brujo con capucha violeta de cuernos y baston
    de fuego verde; misma grilla/zonas del rig).

## Pedido de 13 puntos (sobre v1.0.18; nada fuera de lo pedido)
1. Cartas de nivel con iconos de PIXEL ART reales (`icons.CARD_ART` 16x16 + `card_px`/`blit_card`, mismo acabado
   que HUD y personajes). `card_vec` se elimino.
2. Paco: la llave cae en el INTERIOR del campo y Paco aparece en un arbol del interior (`story`). IA de huida nueva
   (`pets.Paco.flee`): 16 rumbos puntuados (alejarse, evitar bordes mirando a 90 y 180 px, tiron al centro), quiebre
   de costado si lo acorralan, pique y cansancio, se frena a mirarte de lejos, fatiga con el tiempo y `_flee_step`
   que resbala por los obstaculos (nunca queda clavado ni pegado al limite).
3. Cabaña: puerta del cuarto a escala real con marco (`bedroom_door_art`), arco de entrada con la puerta azul
   abierta y bien proporcionada (`round_door_inside`, `Cabin.draw_entry`), y-sort correcto.
4. Cofres de pixel art (`world.chest_art` / `draw_chest_at`: madera, tesoro, fortaleza) y franjas de pared con
   textura (`_wall_strip`).
5. Inventario: clic AGARRA, clic en otra casilla SUELTA (mover a vacia o intercambiar; cofre <-> mochila; a ranuras
   de equipo y rapidas). Esc / clic derecho cancela. Orden persistente en `G.inv_order` / `G.chest_order`.
6. Pesca libre: con la caña (zr1/zr2/zr3) `World.interact_target` ofrece "E: Pescar" junto a CUALQUIER agua
   (`World.water_at` / `fish_spot`; Aldea: todo el mar menos el muelle; Continente: playa de San Diego).
7. Tentass: ataque nuevo LATIGAZO (`leviatan.Lash`): telegrafo, restalla contra el barco y la garra queda CLAVADA
   unos segundos como `TentacleHit` golpeable (daño completo al jefe). Al morir se hunde ENTERO (cabeza y brazos).
8. Easter egg de Lucky (solo comprado y siguiendote): gnomo del muelle (`Village.dock_gnome`), el viejo te acompaña
   al barco, "¡CUIDADO!" / "¡BOLA DE PELOS GIGANTE!", Lucky rueda, tira al gnomo al agua (`wet_gnome_obj`), salta al
   barco y se duerme; "¿En serio compraste a esa bola de pelos?" y zarpan (`story.lucky_dock` + `set_sail`).
9. Zeed a las 9 AM: solo los maullidos (sin burbuja de chat con E).
10. Orcos rediseñados desde cero (`herramientas/orcos_pixelart.py`, misma grilla y zonas del rig).
11. Druida serpiente: arte nuevo (`entities._snake_art`), CLIC = escupe veneno (`spit_venom`, Proj "venom"), se
    mantiene tragar/escupir con la habilidad.
12. Inventario: pestaña "Mejoras" (cartas elegidas + tragaperras). HUD: iconos mas chicos; desde 4 mejoras van en
    una fila arriba a la derecha, nunca encima de la hotbar (`Hud.perk_row`).
13. El Maldito ya no dice que roba habilidades: se lleva TODAS las mejoras de la tragaperras, la EXP y el nivel
    (a 0) y pone en 0 todo lo subido (`G.steal_powers`, `G.stolen_labels`). El HUD solo muestra `G.perks`.

## v1.0.18 — Pulido de UI, gnomos, caminos, pasos, Nigromante (próximamente) y la FORTALEZA GNOMA
BLOQUE 1 (UI)
1. Tragaperras: chau al cartel central "¡MEJORA OBTENIDA!". Ahora un solo aviso COMPACTO de una línea
   (`ui.award_banner`): placa de pixel a la izquierda, debajo del panel de recursos (`Hud.ph`), con ícono, nombre,
   efecto corto y "Nv x/5"; entra deslizando y se desvanece. Sin notify ni texto flotante duplicados
   (`slot.resolve`). El nombre de la clase ya no se corta (fila clase/oro dentro del panel: `Hud.ph`).
2. Respuestas del héroe: burbujas más compactas y separadas (`CH_H`, `CH_GAP`, `CH_FS`), texto nítido en la capa
   de alta resolución, nombre con mayúscula (`_hero_label`), ancladas cerca del personaje sin tapar la barra.
3. Cartas de nivel: íconos con sombra, luz y detalle (`icons.py`); márgenes del texto (`LevelUpUI`: 200x322).
BLOQUE 2
4. Barras de vida de los enemigos en pixel-art (`entities.mob_bar`): borde oscuro, relleno en 3 tonos, segmentos y
   estela del daño reciente.
5. Orcos más fieros (`herramientas/orcos_pixelart.py`): boca rugiendo con dientes ensangrentados, cejas pesadas,
   púas de hueso, sangre y calaveras. Misma grilla, rig, y-sort y animación.
6. Casas de la aldea rediseñadas (`world.hobbit_house`): techo de tejas con alero y cumbrera, entramado de madera,
   zócalo de piedra, puerta en arco con marco, ventanas con postigos y macetas, chimenea, farol, hiedra. Mismo
   lienzo: colisiones y profundidad iguales.
7. Caminos de tierra procedurales (`world.road_layer`, cacheada): bordes orgánicos con el pasto (ruido suave),
   canto hundido, matas que invaden el borde, 3 tonos, huellas de carro, pisadas y piedritas; los cruces se funden.
8. PASOS: `core.footstep(surf)` (ruido filtrado sintetizado, 3 variantes, `STEP_VOL` = 11% del canal de efectos).
   Suenan SOLO si el héroe se desplaza de verdad (> 30 px/s en ese cuadro) y no hay diálogo; quieto = silencio.
   Superficie por zona: `World.surface_at` (pasto, tierra, piedra, madera, arena).
9. NIGROMANTE: `data.CLASSES["nigromante"]` (locked), `SKILLS` (Alzar no-muertos / Drenaje de almas, maná),
   `CLASS_STATS`, `LOCKED_CLASSES`. En el menú: 6ª tarjeta gris con candado y "Próximamente"; no se elige ni puede
   iniciar partida (`Menu.class_menu`, `Game.new_game`). Sprite: `sprites/heroes/nigromante.png`.
10. Mago: el arma base ahora es un bastón arcano con orbe azul (sprites/heroes/mago.png + `rig.RIGS`).
BLOQUE 3 — LA FORTALEZA GNOMA (`maldito/fortaleza.py`, guiones en `story.py`, estado en `G.flags["fort"]`)
11. Elgomez guía (flecha = `Continent.quest_target`) hasta la fortaleza (noreste). Dos guardias acorazados con
    martillo bloquean el portón y no dejan pasar -> misión "Explorá los alrededores" (muralla oeste y este) ->
    Elgomez ve el humo del CAMPAMENTO a unos metros.
12. Campamento: los gnomos detectan al héroe, gritan amenazas de muerte por la princesa (también durante la pelea)
    y atacan. Al vencerlos: el diálogo exacto (Elgomez / héroe / Elgomez). E: Desnudar sobre los cuerpos
    (`GnomeBody`, quedan desnudos con mosaico de censura) -> objeto `s6` "Ropa de gnomo" (atuendo: túnica verde,
    gorro alto y barba, `gear._accessory("disfraz")`). Al equiparla: "Bueno, llegó el momento", fundido a negro,
    caminan al portón y el interrogatorio exacto ("Alberte y Einstein"... "Está bien, pasen."). Se abre el portón.
13. Zona "fortaleza" (calabozo): salas con gnomos (guardia acorazado, gnomo con maza, hondero), cofres con objetos
    raros/épicos, mucho oro y XP. En el Gran Salón el GENERAL los intercepta, lo encadenan (`Chains`) y lo llevan a
    la ARENA. GIGANTE GNOMO (`GnomeGiant`): mucha vida y daño, 3 fases y 3 FORMAS (mazo / ancla / desatado) en
    orden AL AZAR; ataques al azar con peso: arena a los ojos (nubla la vista), finta + patada baja, trampas de oso,
    bombas, yunques, emboscadas desde las gradas, embestidas, pisotones, combos; rachas de FURIA y pausas
    irregulares (ritmo impredecible). Al vencerlo: gran botín y salida al Gran Salón.
Gnomos enemigos: `herramientas/gnomos_pixelart.py` -> `assets/sprites/enemigos/gnomo*.png`.
Prueba nueva: t61 (incluye toda la historia de la fortaleza y el Gigante).

## v1.0.17 — Cartas temáticas con íconos nítidos y épicas elementales; respuestas como chat del héroe

1. **Cartas de nivel** (`ui.LevelUpUI`, `ui._card_surface`, `icons.CARD_ICONS / card_vec`, `core.vec`, `data`, `state`):
   - **Fondo translúcido:** velo muy suave (alfa 50) + viñeta solo en los bordes: el mundo se ve detrás. La pausa
     es la misma (modal: enemigos, proyectiles y timers congelados).
   - **Temática por stat:** cada carta tiene color tema (`LEVEL_CARDS[..][4]`): rojo = Vitalidad,
     naranja/dorado = Fuerza y Precisión, celeste/aqua = Celeridad y Frenesí, verde = Aliento,
     acero = Coraza. Degradado del color, halo detrás del ícono, marco y nombre en ese color.
   - **Íconos nítidos:** figuras vectoriales (corazón, espada, diana, chevrones, espadas cruzadas, hoja con gota,
     escudo, llama, copo, rayo, gota con colmillos). `core.vec()` las dibuja en la capa de alta resolución,
     a la escala real de la ventana (no son pixeles estirados). El inventario usa los mismos íconos.
   - **Valores notorios** (normal / épica x2): Fuerza +9, Precisión +7%, Celeridad +28, Frenesí +15%,
     Vitalidad +50, Aliento +30 (+3/s de regeneración), Coraza +9%.
   - **Hito cada 5 niveles:** 2 normales + 2 **ÉPICAS ELEMENTALES** al centro (`EPIC_CARDS`, hasta nivel III
     cada una). Si un elemento ya está al máximo, su lugar lo ocupa una estadística épica x2.
     - Ignición: cada nivel = +2 de fuego; quemadura y brasas al pegar.
     - Escarcha: efecto nuevo `G.perk("ice")`; ralentiza al 50% durante 1,2 + 0,6 s por nivel, con tinte de
       hielo, copos, estallido y anillo.
     - Tormenta: cada nivel = +2 de rayo en cadena.
     - Vampirismo: cada nivel = +2 de robo de vida; gotitas rojas al pegar.
     Las épicas llevan marco dorado y violeta, cinta "ÉPICA · ELEMENTAL" y partículas de su elemento (brasas,
     copos, chispas). En el inventario se muestran con ícono y nivel romano.
   - Partidas viejas: las cartas elementales arrancan en 0. El jefe también roba las elementales.
2. **Respuestas como chat del héroe** (`ui.Dialogue.draw_choices / _choice_layout / _chat / update_reply`):
   - Las opciones salen como burbujas de chat pegadas al héroe: numeradas, con colita hacia él, etiqueta con
     su nombre ("Vos" si no tiene) y del lado opuesto a la burbuja del NPC (si la pisan, bajan). Nunca tapan la
     barra inferior. Clic o 1-9.
   - Al elegir, el héroe dice esa línea en su propia burbuja (mismo estilo que los NPC, escribiéndose).
     El diálogo sigue con clic / E / Espacio o solo a los `REPLY_HOLD = 1,3 s`.
   - Si el héroe está fuera de cuadro, las burbujas van centradas sobre la barra inferior.

## v1.0.16 — Cartas de nivel, personalización, tragaperras, tooltips y orcos nuevos

1. **Dificultad por clase** (`ui.Menu.DIFF`, `Menu.diff_tag`): plaquita en cada tarjeta y "Dificultad: …" en la ficha
   (junto a "Habilidades"). Guerrero y Asesino = Difícil (rojo), Druida y Mago = Media (amarillo), Tirador = Fácil (verde).
2. **Nivelación con CARTAS** (`data.LEVEL_CARDS`, `state.roll_cards / take_card / card_queue / up`, `ui.LevelUpUI`):
   - Se eliminó el reparto de puntos de atributo: sin aviso "+1 punto", sin botones "+" ni panel de atributos.
     El inventario muestra "Mejoras de nivel" (lo acumulado con las cartas, solo lectura).
   - Cada nivel encola una elección (`G.card_queue`). `Game.update` abre `LevelUpUI` en cuanto no hay otro panel,
     diálogo, cinemática ni agarre de Tentass. Es un modal: el mundo (enemigos, proyectiles, timers) queda congelado.
   - 3 cartas normales; cada `CARD_EVERY_EPIC = 5` niveles, 4 cartas con 2 ÉPICAS (marco violeta, valor x2).
   - Cartas: Fuerza (+4 poder), Precisión (+3% crítico), Celeridad (+12 velocidad), Frenesí (+7% vel. de ataque),
     Vitalidad (+20 vida), Aliento (+12 aguante/maná y +1.2/s), Coraza (+4% armadura).
   - Clic o 1-4. 0,45 s sin entrada al abrir (un clic de ataque no elige sin querer); salida animada de 0,28 s.
   - Partidas viejas: los puntos sin gastar pasan a elecciones de cartas; los atributos ya gastados se conservan.
   - El jefe también roba las cartas (`steal_powers`).
3. **Respuestas de diálogo** (`ui.OPTS_BOTTOM`, `Dialogue._opts_h`): el bloque de respuestas termina 14 px por encima
   de la barra inferior; la caja/burbuja sube lo necesario (fila o columna).
4. **Tragaperras** (`slot.py`, `game.award`, `ui.award_banner`, `data.PERK_BANNER`):
   - Cartel central al ganar: "¡MEJORA OBTENIDA!" + nombre grande ("GOLPES ELÉCTRICOS") + qué hace + nivel.
     También para el oro de la pareja y para la mejora ya al máximo.
   - Oleadas 1-4: 45% mejora / 30% oro / 25% nada, y la mejora sale de una que no esté al máximo. Después: 10/28/62.
5. **Tooltip de equipables + SHIFT** (`InventoryUI._tooltip`): al pasar el mouse, estadísticas en filas y
   "Mantené SHIFT para comparar". Con SHIFT: doble columna (este objeto | equipado en esa ranura) y cambio en verde ▲ / rojo ▼.
6. **Personalización** (`data.LOOK_HEADS / LOOK_SUITS / HAIR_COLS / HEADWEAR_COL`, `gear.custom_body`, `ui.Menu`):
   - 3 cabezas y 3 trajes por clase; colores independientes de traje (`G.tint`), sombrero/accesorio y pelo
     (con rosa). Se guarda en `G.looks` (head, suit, hair, hat) → `partida.json`.
   - El héroe se arma SIEMPRE a la escala del juego (`gear.LOOK_H = 62`) y se amplía x entero para el retrato
     (x2) y la vista previa (x3): lo que ves al crear es pixel por pixel lo que ves jugando. La armadura se pinta
     encima del traje; cabeza, pelo y pantalón conservan tus colores.
7. **Consejo del Día** sin contador "3/18".
8. **Orcos nuevos** (`assets/sprites/enemigos/orco.png`, `arquero.png`, `brujo.png`, generados con
   `herramientas/orcos_pixelart.py`): misma grilla de 4 px y mismas zonas del rig. Orco con cuchilla dentada y
   ensangrentada, colmillos, cicatriz y hombreras con púas; arquero con gorro de hueso, pintura de guerra y aljaba;
   brujo con capucha de cuernos, collar de huesos y bastón de calavera con fuego verde. Toro y elefante sin cambios.

## v1.0.15 — Tragaperras, portal, cabaña, noticiero, barco, Tentass e inventario

1. **Tragaperras** (`slot.py`, `world.py`, `game.py`): se eliminó el cartel suelto "Tragaperras". La máquina lleva una
   marquesina "SLOT" integrada (`slot._marquee`, 34x15 celdas x PX, lamparitas que titilan y se ponen naranjas al
   girar), dibujada en `SlotMachine.draw`: se mueve y desaparece con la máquina. `SlotMachine.lamps()` le da luz propia
   de noche; `Game.draw_lighting` ahora suma `o.lamps()` de cualquier objeto que lo defina.
2. **Portal de la plaza** (`world.py`, `story.py`): solo existe mientras el héroe llega. `Story.cross_portal` lo cierra
   (`Village.portal_close`, se encoge en 0,6 s) y marca `G.flags["portal_closed"]`; la aldea ya no lo crea ni le pone
   luz al volver a la zona ni al cargar partida.
3. **Cabaña** (`world.py`, `ui.py`):
   - Mesa sólida en toda su huella (344,182,68,46).
   - Dormir solo pegado a la cama: `Obj.near_d` (gancho nuevo en `World.interact_target`) mide la distancia al borde
     del colchón; alcance 30 px.
   - Al dormir el héroe queda acostado A LO LARGO del colchón (cabeza en la almohada, frazada desde el pecho), recortado
     al ancho de la cama.
   - Puerta despejada: `Cabin.hud_gap = 150` abre un hueco centrado en la barra inferior (habilidades a la izquierda,
     rápidas a la derecha) y la barra se vuelve translúcida cuando el héroe pasa por detrás (`Hud.hotbar` dibuja en una
     banda aparte).
   - TV, alfombra y sillón comparten el eje `Cabin.LIVING_X = 462`: el sillón queda centrado frente a la pantalla y el
     paso desde la puerta sigue libre.
   - Maullido de Zeed: globito chico (letra 12, borde fino, colita) en lugar del texto x4.
4. **Noticiero** (`ui.py`, `story.py`): `NewsTV` recibe `next_fn=Story.next_news`; cada titular completo queda
   `EVERY = 6 s` (ciclo ~7,5 s con la escritura) y pasa solo al siguiente con un corte de estática y una barrita de progreso.
5. **Cartel PRIVADO** (`entities.py`, `world.py`): placa de chapa 31x9 celdas con letra 3x5 (`private_plate`), borde
   oscuro, fondo claro y letras rojo oscuro, en el casco cerca de la popa (`PRIV_AT`); se mece con el barco
   (`Boat.draw(plate=...)`). Se quitó el cartel clavado del muelle.
6. **Tentass** (`leviatan.py`, `world.py`, `game.py`, `ui.py`):
   - Fases por vida 100-66 / 66-33 / 33-0 con cartel de fase. Repertorio: F1 abanico, tentazo, barrido, onda; F2 +
     espiral, salpicaduras (zonas marcadas, `Splash`), combos; F3 todo combinado con lluvia de tinta y menos pausa.
   - Agarre (QTE) solo al entrar a la fase 2 y a la 3, uno por vez (un golpe que salta dos fases da UN agarre),
     `GRAB_GAP = 14 s` mínimo entre agarres y `REST_AFTER_GRAB = 3 s` de respiro sin ataques.
   - Inmunidad clara: `SeaMonster.immune`; la barra dice "INMUNE (sumergido / atrapándote / emergiendo)" y el aviso
     "Sumergido: sin daño" sale siempre (sin spam).
   - y-sort: los peligros tienen `on_top(p)`; lo que cae o pasa por delante del héroe se dibuja en `Sea.draw_front`. El
     tentazo termina dentro de la cubierta; el brazo del agarre va del agua hasta el héroe y lo envuelve por delante.
   - Barra del jefe: con jefe en pantalla, los botones Inv/Mis/Pausa y los avisos bajan (`ui.boss_bar_on`).
7. **Inventario** (`ui.py`): marco gótico opaco con filete dorado, tres columnas en "pozos", casillas `rpg_slot`
   (fondo oscuro opaco, bisel, filo de bronce; dorado al pasar o elegir; rareza en filete y esquinas). Solo el
   inventario/cofre usa esta casilla. **E equipa** el objeto bajo el mouse en la mochila (o el seleccionado): ranura,
   estadísticas y aspecto se actualizan al instante y la ranura destella; si no es de tu clase, avisa. El botón dice
   "Equipar [E]".

## v1.0.14 — HUD limpio y tipografía de pixel unificada

**1. HUD**
- Panel superior izquierdo: solo recursos (corazones, recurso de clase, furia/flechas, XP con "Nv", clase y oro). Las habilidades salieron de ahí.
- El aviso "+N punto(s) de atributo [I]" va en una placa propia DEBAJO del panel: no pisa barras ni oro.
- Barra inferior unificada y centrada (`Hud.hotbar`): habilidades Q/X con iconos (`icons.skill_icon`) + separador + rápidas 1-2-3. Mismo marco para todas; la tecla y la cantidad/costo van en pestañitas sobre el borde (`Hud._tab`), sin tapar el icono. Recarga = segundos al centro. Shurikens del asesino en su casilla X.
- Oleada/enemigos: placa centrada arriba (`Hud.wave_panel`). FPS con margen abajo a la izquierda.

**2. Tipografía**
- `core.PixelFont` reemplaza a la fuente del sistema en TODO `text()`/`font()`/`draw_hires`: letra de pixel a tamaño entero, contorno oscuro + sombra dura para texto claro (`_text_style`). Glifos nuevos: flechas, ▲▼ × | ~ ° ª º.

**3. Pantallas**
- Selección de clase: el subtítulo de la tarjeta se parte en 2 renglones si no entra; la ficha reparte el alto según lo que necesita cada habilidad (sin "…"); "ESPEJITO REBOTADOR" → «espejito rebotador».
- Cartel Tragaperras (`core.ground_sign`): tabla de madera oscura + letra crema gruesa con contorno.
- Inventario: casillas de equipo vacías con silueta del tipo de objeto y nombre al pasar el mouse (`SLOT_NAME`, `_ghost_icon`); todos los atributos con la misma marca dorada (sin la barra celeste de Temple); etiquetas de estadísticas que se abrevian si pisarían el valor.

## v1.0.13 — correcciones del testeo (bloque 1: tipografias, carteles fisicos, criticos y jugabilidad)
A. TIPOGRAFIA UNIFICADA: la letra de pixel del juego ahora tiene MINUSCULAS y descendentes (`core._PF_LOW`,
   modo `mixed=True` en `ptext`/`pfont_surf`, `pm_width`, `pwrap`, coma con colita, «», …, ;, _, etc.). Todas las
   cajas de dialogo (burbujas, narracion, etiquetas de nombre, opciones numeradas, cartelito del nombre), los
   avisos de arriba a la derecha y el Consejo del Dia usan esa letra (antes: DejaVu). La escritura letra por letra
   recorta el renglon ya dibujado (`ptext(..., upto=n)`), sin re-dibujar la letra cada frame. El HUD sigue en
   mayusculas como siempre (`mixed=False` por defecto).
   PANTALLA DE MUERTE: epitafio, asesino y frase en letra GOTICA de pixel (`core.gothic_surf`: trazo doble,
   banderines y espolones, degradado hueso->sangre, contorno y sombra dura), centrada; "EL MALDITO JUEGO TE
   RECLAMA" y la linea de oleada/nivel/oro en letra de pixel.
B. CARTELES FISICOS: `core.ground_sign` / `draw_ground_sign` (tabla con el texto tallado en letra de pixel, postes
   clavados, pasto al pie, sombra) como objetos del mundo ordenados por y con el heroe. Tragaperras (al costado de la
   maquina; se va cuando el jefe la aplasta), Empeños y Alcaldia (frente a cada casa, con postes solidos,
   `Village.ground_sign`) y Privado (clavado en el muelle). Ya no hay carteles flotando sobre techos ni maquinas.
C. #9 "Nueva partida" con partida guardada pide confirmacion (`Menu.confirm_new`, muestra nombre/clase/nivel/dia/
   oro; Esc o Cancelar vuelve). #35 la COMIDA se come desde el inventario (boton "Comer") y va a las rapidas 1/2/3
   (`Game.use_item`, `FOOD_HEAL`: pollo 25 %, carne 35 %, jamon 30 %). #26 "E: Zarpar en el barco" cubre todo el
   tramo del muelle junto al barco (la punta queda para pescar). #20 flecha guia sobre Paco durante la persecucion y
   Paco termina ACURRUCADO al lado del heroe (`Pet.curl`). #38 paso del dormitorio alineado con el dibujo
   (y 280..362). #40 la grilla del cofre/mochila no se reordena mientras la ventana esta abierta
   (`InventoryUI.stable_ids`: huecos estables). #36 descripcion de la caña: "apretá E en la punta del muelle".
Prueba nueva: t59.
