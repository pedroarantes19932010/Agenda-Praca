@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not exist "main.py" goto erro
if not exist "requirements.txt" goto erro
if not exist "static\index.html" goto erro
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>&1
if errorlevel 1 goto python
py -3 -m venv .venv
if not errorlevel 1 goto deps
:python
python -m venv .venv
if errorlevel 1 goto erro
:deps
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,10), 'Use Python 3.10 ou superior'"
if errorlevel 1 goto erro
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto erro
echo.
echo Servidor local: http://127.0.0.1:8000
echo Mantenha esta janela aberta. Para parar, pressione Ctrl+C.
".venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto erro
exit /b 0
:erro
echo.
echo Nao foi possivel iniciar. Copie a mensagem de erro acima para diagnostico.
pause
exit /b 1
