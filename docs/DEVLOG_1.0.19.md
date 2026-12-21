# Devlog v1.0.19 — "Ojo Ajeno & La Cueva de BaBouss"

*Base anterior: v1.0.18.*

¡Llegó la primera mazmorra! Esta versión cierra el arco del Viejo Pescador y el Cíclope, y abre la Cueva del Bosque
con su jefe, BaBouss.

## Novedades
- **OJO DE REPUESTO:** pescá en la punta del muelle; la 3.ª picada es la épica y sale un Cíclope. Vencelo, subite a su
  cabeza y arrancale el ojo con `E` (logro **OJO AJENO**). Una flecha te guía de vuelta al pescador.
- **Cueva del Bosque:** si el pescador te dice que tu nivel es muy bajo para zarpar, preguntale cómo mejorar en un
  pueblo lleno de gnomos. Te manda por un sendero escondido entre árboles hasta la cueva: arañas mutantes, murciélagos,
  serpientes con veneno, esqueletos que revolean huesos y 6 cofres de botín.
- **BaBouss:** una babosa gigante y gorda, con corona, rodeada de gnomos que la alientan. Deja charcos de baba que
  frenan, escupe mocos y embiste. Si un moco te pega, quedás clavado al piso: apretá **ESPACIO** para dar saltitos cada
  vez más altos hasta despegarte (mientras tanto, se ríe de vos).
- **Recompensa:** una Botella con baba venenosa y un equipable **épico de tu clase**. Una cuerda te sube al pozo del
  pueblo. Llevale la botella al pescador: con eso pueden escapar de este mundo y volver a casa.
- **Combate a puños:** sin arma equipada, cualquier clase pega trompadas.
- **Mira personalizable** (estilo Streets of Rogue, opciones tipo Valorant): color, grosor, largo, separación,
  contorno, punto central y opacidad, en *Opciones → Mira*.
- **Dormir se siente:** la pantalla oscurece de a poco mientras un reloj gira hasta las 9:00.

## Ajustes
- HUD de mejoras de la tragaperras abajo a la derecha, en filas de hasta 5 que crecen hacia arriba.
- Diálogos con bordes de pixel art nítidos y teclas 1/2 más chicas; las respuestas largas se cortan en 2–3 renglones.
- "Son las 9:00 de la mañana." ahora es un cartel arriba al centro.
- El pescador tira su parche al agua al recibir el ojo; "ese parece ser grande. . . " sale como globo sobre él.
- El Cíclope pega más fuerte y tiene un golpe al piso si te quedás cerca.
- La puerta del cuarto abre y cierra igual que la del baño.
- Antorchas, cofres, telarañas, cuerda y arañas rehechos con el mismo pixel art que el resto del juego.

## Correcciones
- La arena de BaBouss ya no se cierra con el jugador afuera.
- Zeed ya no aparece en la cama, desaparece y reaparece en la puerta.
- La puerta del cuarto ya no se ve invertida al abrir y cerrar.
- `/ir babouss` (consola F1) ya no devuelve "Tramo desconocido".

## Eliminados
- El cuerpo de segmentos tipo serpiente de BaBouss.
- El cartel "Cueva" del pueblo (ahora es un lugar secreto).

## Notas de parche
- **Partidas:** las partidas de la 1.0.18 se cargan sin problema.
- **Guardar dentro de la cueva:** si guardás o salís del juego estando dentro de la `cueva`, al volver a cargar aparecés
  en el **pueblo** (igual que con las otras zonas especiales). Lo que ya hiciste adentro (cofres abiertos, BaBouss
  vencido) queda guardado.
- **Para testers:** `/ir cueva` y `/ir babouss` en la consola (F1).

## Pendiente conocido
- El cartel de las 9:00 AM todavía usa esquinas redondeadas en lugar del borde escalonado de pixel art de los diálogos.
