@echo off
setlocal enableextensions
cd /d "%~dp0"
title EL MALDITO JUEGO - Crear el .exe (un solo clic)
echo.
echo  ==================================================
echo    EL MALDITO JUEGO  -  creando tu .exe portable
echo  ==================================================
echo  (La primera vez tarda unos minutos: descarga lo necesario.)
echo.

rem ---------- 1) Buscar Python (se prefiere 3.12) ----------
set "PY="
for %%V in (3.12 3.13 3.11 3.10) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo  No encontre Python. Lo instalo ahora con winget (es automatico^)...
  winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
  py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
)
if not defined PY (
  echo.
  echo  Python se acaba de instalar pero esta ventana no lo ve todavia.
  echo  CERRA esta ventana y volve a hacer doble clic en Crear-EXE.bat
  echo  Si sigue fallando, instala Python 3.12 desde https://www.python.org/downloads/
  echo  marcando la casilla "Add python.exe to PATH", y repeti.
  pause
  exit /b 1
)
echo  Python encontrado: %PY%

rem ---------- 2) Entorno limpio + dependencias ----------
if exist ".build-venv" rmdir /s /q ".build-venv"
%PY% -m venv ".build-venv"
if errorlevel 1 goto :fallo
set "VPY=.build-venv\Scripts\python.exe"
"%VPY%" -m pip install --upgrade pip >nul 2>&1
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fallo

rem ---------- 3) Empaquetar en UN solo .exe ----------
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name ElMalditoJuego --icon "assets\icon.ico" --add-data "assets;assets" main.py
if errorlevel 1 goto :fallo

rem ---------- 4) Armar el ZIP para repartir ----------
if exist "Entrega" rmdir /s /q "Entrega"
mkdir "Entrega\El Maldito Juego"
copy /y "dist\ElMalditoJuego.exe" "Entrega\El Maldito Juego\ElMalditoJuego.exe" >nul
copy /y "LEEME-JUGADOR.txt" "Entrega\El Maldito Juego\LEEME.txt" >nul
if exist "ElMalditoJuego-Portable.zip" del /q "ElMalditoJuego-Portable.zip"
powershell -NoProfile -Command "Compress-Archive -Path 'Entrega\El Maldito Juego' -DestinationPath 'ElMalditoJuego-Portable.zip' -Force"
rmdir /s /q "build" 2>nul
del /q "ElMalditoJuego.spec" 2>nul
echo.
echo  ==================================================
echo    LISTO!
echo    - El juego:  Entrega\El Maldito Juego\ElMalditoJuego.exe
echo    - Para repartir:  ElMalditoJuego-Portable.zip
echo    Quien lo descargue: extrae el ZIP y doble clic al .exe.
echo  ==================================================
explorer "Entrega"
pause
exit /b 0

:fallo
echo.
echo  *** Algo fallo. Copia el texto de arriba y pegaselo a Claude para que lo arregle. ***
pause
exit /b 1
