@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" run_qtclean.py %*
) else (
  start "" pythonw run_qtclean.py %*
)
