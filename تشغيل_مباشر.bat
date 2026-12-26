@echo off
chcp 65001 >nul
title Easy Go
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo Python غير مثبت. ثبّته من python.org مع تفعيل Add python.exe to PATH
  pause
  exit /b 1
)
python -m pip install -q PySide6 PyMuPDF pywin32
python main.py
pause
