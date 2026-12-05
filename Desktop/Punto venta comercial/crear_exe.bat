@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== Creando el programa con el logo RamosDev ====

echo [1/4] Instalando requisitos...
python -m pip install --upgrade pip
python -m pip install customtkinter pillow openpyxl cryptography pyinstaller
if errorlevel 1 goto error

echo [2/4] Generando logos e icono desde mi_logo.png...
python convertir_icono.py
if errorlevel 1 goto error

echo [3/4] Limpiando compilaciones anteriores...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo [4/4] Compilando el .exe...
set EXTRA=
if exist servidor_movil.py set EXTRA=--hidden-import servidor_movil
python -m PyInstaller --noconfirm --onefile --windowed ^
  --name "PuntoDeVenta" ^
  --icon "icono.ico" ^
  --collect-all customtkinter ^
  --hidden-import PIL._tkinter_finder ^
  --hidden-import cryptography.hazmat.primitives.asymmetric.ed25519 ^
  %EXTRA% ^
  --add-data "logo.png;." ^
  --add-data "logo_panel.png;." ^
  --add-data "logo_ticket.png;." ^
  --add-data "icono.png;." ^
  --add-data "icono.ico;." ^
  main_licencia.py
if errorlevel 1 goto error

echo.
echo ==== LISTO ====  Tu programa esta en: dist\PuntoDeVenta.exe
pause
exit /b 0

:error
echo.
echo *** Algo fallo. Revisa el mensaje de arriba. ***
pause
exit /b 1
