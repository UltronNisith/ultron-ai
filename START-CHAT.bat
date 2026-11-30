@echo off
cd /d "%~dp0"
python chat.py
if errorlevel 1 pause
