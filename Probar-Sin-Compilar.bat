@echo off
setlocal
cd /d "%~dp0"
rem Prueba rapida SIN compilar (usa el entorno creado por Crear-EXE.bat o instala pygame solo).
set "PY="
for %%V in (3.12 3.13 3.11 3.10) do ( if not defined PY ( py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V" ) )
if not defined PY ( python -c "import sys" >nul 2>&1 && set "PY=python" )
if not defined PY ( echo Instala Python 3.12 primero (o usa Crear-EXE.bat, que lo hace solo^). & pause & exit /b 1 )
if not exist ".play-venv" ( %PY% -m venv ".play-venv" && ".play-venv\Scripts\python.exe" -m pip install pygame-ce )
".play-venv\Scripts\python.exe" main.py
if errorlevel 1 pause
