@echo off
cd /d "%~dp0.."
"..\.venv\Scripts\python.exe" -m app.etl.minute_poll --interval 60
