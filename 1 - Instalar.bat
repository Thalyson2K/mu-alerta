@echo off
cd /d "%~dp0"
echo Instalando o que o MU Alerta precisa...
python --version >nul 2>&1 || (echo Python nao encontrado. Instale pelo python.org marcando "Add python.exe to PATH". & pause & exit /b)
python -m pip install --upgrade -r requirements.txt
echo.
echo Pronto. Agora abra "2 - Abrir MU Alerta.bat".
pause
