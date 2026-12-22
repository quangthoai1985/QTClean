@echo off
rem Đóng gói QTClean: thư mục chạy được, .zip, bộ cài và SHA256SUMS
rem Dùng: build.bat [thư-mục-xuất]   (mặc định: dist)
cd /d "%~dp0"
set "OUT=%~1"
if "%OUT%"=="" set "OUT=dist"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" tools\build_release.py --out "%OUT%"
