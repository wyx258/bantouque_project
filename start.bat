@echo off
cd /d %~dp0
if not exist .env copy .env.example .env
py -m pip install -r requirements.txt
start http://127.0.0.1:8000
py -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
pause
