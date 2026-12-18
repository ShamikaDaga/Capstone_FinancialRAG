@echo off
rem Double-click to run the web UI. Opens http://127.0.0.1:5173 in your browser. Close this window to stop it.
rem The UI needs the backend too (python backend\run_server.py), or open it with ?mock=1 for demo mode.
cd /d "%~dp0"
start "" "http://127.0.0.1:5173/"
"C:\Users\shami\anaconda3\python.exe" serve.py 5173
pause
