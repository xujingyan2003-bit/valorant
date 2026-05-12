@echo off
REM Valorant Champions Data Analysis System Startup Script

cd /d "%~dp0"

echo Starting Flask application...
echo Access address: http://127.0.0.1:5000
echo.
echo Press CTRL+C to stop the server
echo.

python app.py

pause
