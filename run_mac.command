#!/bin/bash
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "First run: setting up, this takes a minute..."
  python3 -m venv .venv || { echo "Python 3.10+ is needed: https://www.python.org/downloads/"; read; exit 1; }
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt || { read; exit 1; }
fi
echo "Starting AML Adverse News Check at http://127.0.0.1:5000 (close this window to stop)"
.venv/bin/python app.py
