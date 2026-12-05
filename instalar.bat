@echo off
cd /d "%~dp0"
where py >nul 2>&1 || (echo Instale Python 3.12 x64 pelo python.org e abra novamente. & pause & exit /b 1)
py -3.12 -m venv .venv || (echo Python 3.12 nao encontrado ou falha ao criar ambiente. & pause & exit /b 1)
.venv\Scripts\python.exe -m pip install --retries 10 --timeout 60 -r requirements.txt || (pause & exit /b 1)
echo Dependencias Python instaladas. Instale FFmpeg conforme o README. Nenhum modelo de linguagem adicional e necessario.
pause
