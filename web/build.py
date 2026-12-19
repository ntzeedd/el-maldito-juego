"""Arma y compila la version web con Pygbag (lo usa .github/workflows/pages.yml; tambien sirve en local).

    python web/build.py            -> build/web-src/ (fuente) y build/web-src/build/web/ (sitio listo)
    python web/build.py --serve    -> ademas lo sirve en http://localhost:8000 para probarlo

Copia SOLO lo que el juego necesita (maldito/, assets/ y web/main.py como main.py), asi Pygbag no empaqueta
entornos virtuales, compilados ni documentacion. Despues aplica web/pixel.css a la pagina: el lienzo se escala
con image-rendering: pixelated (pixel art nitido, sin desenfoque del navegador).
"""
import os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "build", "web-src")
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")


def stage():
    if os.path.isdir(SRC):
        shutil.rmtree(SRC)
    os.makedirs(SRC)
    shutil.copytree(os.path.join(ROOT, "maldito"), os.path.join(SRC, "maldito"), ignore=SKIP)
    shutil.copytree(os.path.join(ROOT, "assets"), os.path.join(SRC, "assets"), ignore=SKIP)
    shutil.copy2(os.path.join(ROOT, "web", "main.py"), os.path.join(SRC, "main.py"))
    shutil.copy2(os.path.join(ROOT, "assets", "sprites", "heroes", "guerrero.png"), os.path.join(SRC, "favicon.png"))


def pixel_css(site):
    """Inserta web/pixel.css en el index.html que genera Pygbag."""
    page = os.path.join(site, "index.html")
    with open(os.path.join(ROOT, "web", "pixel.css"), encoding="utf-8") as f:
        css = f.read()
    with open(page, encoding="utf-8") as f:
        html = f.read()
    if "image-rendering: pixelated" not in html.split("</head>")[0]:
        html = html.replace("</head>", "<style>\n" + css + "</style>\n</head>", 1)
    with open(page, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    stage()
    cmd = [sys.executable, "-m", "pygbag", "--build", "--title", "EL MALDITO JUEGO", "--app_name", "ElMalditoJuego",
           "--width", "960", "--height", "540", SRC]
    subprocess.check_call(cmd, cwd=SRC)
    site = os.path.join(SRC, "build", "web")
    pixel_css(site)
    print("Sitio web listo en:", site)
    if "--serve" in sys.argv:
        subprocess.call([sys.executable, "-m", "http.server", "8000", "--directory", site])


if __name__ == "__main__":
    main()
