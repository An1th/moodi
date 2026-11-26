@echo off
cd /d "%~dp0"
where py >nul 2>&1
if %errorlevel% equ 0 (
  py -3 -m venv .venv
) else (
  python -m venv .venv
)
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe main.py --install-autostart
if errorlevel 1 goto failed
echo Ready. Double-click start-windows.bat to start MOODI.
pause
exit /b 0
:failed
echo Setup did not complete. Check that Python with Tkinter and venv is installed and you have an internet connection.
pause
exit /b 1
