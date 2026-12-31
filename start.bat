@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || python -m venv .venv || goto fail
)
.venv\Scripts\python.exe -c "import uvicorn, server, langgraph.checkpoint.sqlite" 2>nul || .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe main.py || goto fail
exit /b 0
:fail
echo Setup or launch failed. Check Python 3.12 x64, internet access and the error above.
pause
exit /b 1
