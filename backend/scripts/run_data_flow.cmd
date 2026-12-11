@echo off
chcp 65001 >nul
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
"..\.venv\Scripts\python.exe" -m app.etl.data_flow --spot-interval 300 --poll-interval 30
