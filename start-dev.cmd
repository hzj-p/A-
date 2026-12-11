@echo off
echo Starting AStock backend on http://127.0.0.1:8001 ...
start "AStock API" cmd /k "cd /d %~dp0backend && ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload"

echo Starting AStock frontend on http://127.0.0.1:3000 ...
start "AStock Web" cmd /k "cd /d %~dp0frontend && npm run dev -- --port 3000"

echo.
echo Backend: http://127.0.0.1:8001/docs
echo Frontend: http://127.0.0.1:3000
echo Development login: any 11-digit phone + 123456
