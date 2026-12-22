@echo off
title AI Helper Launcher
cd /d "%~dp0"

echo Starting app.py and first.py together...
start "AI Helper Web App" cmd /k python app.py
start "AI Helper Background Tool" cmd /k python first.py
start https://parakram-2026.onrender.com/


exit

