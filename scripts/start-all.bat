@echo off
setlocal

cd /d %~dp0\..

python -m venv .venv
call .venv\Scripts\activate
pip install -r backend\requirements.txt

start "" /B cmd /c "call .venv\Scripts\activate && python mock_services\app.py"
start "" /B cmd /c "call .venv\Scripts\activate && python backend\app.py"

call scripts\start-frontend.bat
