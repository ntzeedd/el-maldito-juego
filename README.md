# EL MALDITO JUEGO

RPG de acción en pixel art: elegí una clase (Guerrero, Mago, Druida, Asesino o Tirador), sobreviví a las oleadas,
derrotá a **El Maldito**, cruzá el mar contra **Tentass** y descubrí la nueva isla. Versión **beta pública 1.0.19 — "Ojo Ajeno & La Cueva de BaBouss"**.

## Jugar en el navegador (sin descargar nada)
**▶ https://ntzeedd.github.io/el-maldito-juego/**

- Funciona en Chrome, Edge y Firefox de escritorio. La primera carga baja unos MB y tarda unos segundos.
- Si aparece una pantalla gris, **hacé clic** en ella: los navegadores piden un clic antes de habilitar el sonido.
- La partida se guarda en tu navegador (si borrás los datos del sitio, se borra la partida).
- En el navegador no hay pantalla completa con F11 propia del juego: usá la del navegador.

## Descargar para Windows
**⬇ https://github.com/ntzeedd/el-maldito-juego/releases/latest**

| Archivo | Para qué |
|---|---|
| `ElMalditoJuego-Setup.exe` | Instalador: accesos directos en Escritorio y menú Inicio, y desinstalador. |
| `ElMalditoJuego-Portable.zip` | Sin instalar: extraé el ZIP y doble clic en `ElMalditoJuego.exe`. |

**Aviso de SmartScreen:** el juego no tiene firma digital (cuesta dinero por año), así que Windows puede mostrar
"Windows protegió tu PC". Hacé clic en **Más información → Ejecutar de todas formas**. Pasa con cualquier juego
nuevo sin firma; descargalo solo desde el enlace de arriba.

Tu partida en Windows se guarda sola en `%APPDATA%\ElMalditoJuego`. **La muerte es permanente.**

## Controles
Todas las teclas se pueden cambiar en **Opciones → Controles**.

| Tecla | Acción |
|---|---|
| WASD / Flechas | Moverse |
| Clic izquierdo / Espacio | Atacar (el arma gira hacia el mouse) |
| Shift | Dash (invulnerable un instante) |
| Q | Habilidad de clase |
| R / F | Poción de vida rápida / poción de efecto |
| 1 / 2 / 3 | Pociones rápidas |
| E | Interactuar (hablar, abrir, entrar, pescar) |
| I / Tab / C | Inventario y estadísticas |
| J | Libro de misiones |
| P / Esc | Pausa |
| F11 / F3 | Pantalla completa (Windows) / FPS |

## Para desarrolladores
Python 3.12 + [pygame-ce](https://github.com/pygame-community/pygame-ce).

- `Probar-Sin-Compilar.bat`: abre el juego con Python sin compilar.
- `Crear-EXE.bat`: arma `ElMalditoJuego.exe` y el ZIP portable con PyInstaller.
- `python web/build.py --serve`: arma la versión web con Pygbag y la sirve en http://localhost:8000.
- Publicar una versión: crear y subir un tag `v*` (por ejemplo `git tag v1.0.19` y `git push origin v1.0.19`);
  GitHub Actions compila el `.exe`, el ZIP y el instalador y los sube a Releases.

Cambios por versión: [`CHANGELOG.md`](CHANGELOG.md) · devlog de la última: [`docs/DEVLOG_1.0.19.md`](docs/DEVLOG_1.0.19.md).
Documentación interna: [`docs/LEEME-DESARROLLADOR.md`](docs/LEEME-DESARROLLADOR.md) y [`docs/PLAN-1.0.md`](docs/PLAN-1.0.md).

## Licencia
© 2026 ntzeedd. Todos los derechos reservados: podés jugarlo y leer el código, pero no redistribuirlo ni reutilizarlo.
Ver [`LICENSE`](LICENSE) (incluye las licencias de las fuentes DejaVu y de pygame-ce).
