@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Execute instalar.bat primeiro. & pause & exit /b 1)
echo Abra http://127.0.0.1:8000 no navegador.
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause
