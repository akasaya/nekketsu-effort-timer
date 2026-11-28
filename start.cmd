@echo off
cd /d "%~dp0"
if exist "..\.venv\Scripts\pythonw.exe" (
  start "" "..\.venv\Scripts\pythonw.exe" "%~dp0app.py"
  exit /b 0
)
where pyw >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 "%~dp0app.py"
  exit /b 0
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0app.py"
  exit /b 0
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0app.py"
  if errorlevel 1 pause
  exit /b
)
echo Install Python 3.12 or newer with Tkinter, then run start.cmd again.
pause
exit /b 1
