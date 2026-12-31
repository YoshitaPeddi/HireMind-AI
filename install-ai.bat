@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (py -3.12 -m venv .venv || python -m venv .venv || goto fail)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe -m pip install llama-cpp-python==0.3.2 --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu || goto fail
.venv\Scripts\python.exe install_model.py || goto fail
.venv\Scripts\python.exe -m pip install -r extras.txt || goto fail
.venv\Scripts\python.exe install_extras.py || goto fail
echo AI installed. Restart start.bat and select Use AI feedback.
pause
exit /b 0
:fail
echo AI setup failed. Check Python 3.12 x64, internet access and available disk space.
pause
exit /b 1
