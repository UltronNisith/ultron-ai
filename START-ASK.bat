@echo off
cd /d "%~dp0"
if "%~1"=="" (
  set /p "QUESTION=Question: "
) else (
  set "QUESTION=%~1"
)
python ask.py "%QUESTION%"
if errorlevel 1 pause
