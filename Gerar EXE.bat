@echo off
cd /d "%~dp0"
echo Gerando o "MU Alerta.exe" (leva alguns minutos)...
python -m pip install --upgrade pyinstaller -r requirements.txt || (pause & exit /b)
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name "MU Alerta" --icon icone.ico --collect-all winocr --collect-all winrt --hidden-import pystray._win32 main.py || (pause & exit /b)
copy /y "dist\MU Alerta.exe" "MU Alerta.exe" >nul
echo.
echo Pronto: "MU Alerta.exe" esta nesta pasta. Pode apagar as pastas build e dist.
pause
