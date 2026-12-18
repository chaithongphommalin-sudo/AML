@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv (
  echo First run: setting up, this takes a minute...
  %PY% -m venv .venv || (echo Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & pause & exit /b 1)
  .venv\Scripts\python -m pip install --upgrade pip >nul
  .venv\Scripts\python -m pip install -r requirements.txt || (pause & exit /b 1)
)
echo Starting AML Adverse News Check at http://127.0.0.1:5000  (close this window to stop)
.venv\Scripts\python app.py
pause
