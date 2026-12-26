@echo off
chcp 65001 >nul
title Easy Go - بناء البرنامج
cd /d "%~dp0"

echo ============================================================
echo   Easy Go - بناء البرنامج على جهازك
echo ============================================================
echo.
echo الخطوة 1 من 4: التحقق من Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo [خطأ] Python غير مثبت أو PATH غير مفعّل.
  echo الحل: نزّل Python من python.org وثبّته،
  echo وعلّم على خيار "Add python.exe to PATH" أثناء التثبيت، ثم أعد تشغيل هذا الملف.
  echo.
  pause
  exit /b 1
)
python --version

echo.
echo الخطوة 2 من 4: تثبيت المكتبات المطلوبة ^(قد تأخذ دقائق^)...
python -m pip install --upgrade pip
python -m pip install PySide6 PyMuPDF pywin32 pyinstaller
if errorlevel 1 (
  echo.
  echo [خطأ] فشل تثبيت المكتبات. تأكد من اتصال الإنترنت ثم أعد المحاولة.
  pause
  exit /b 1
)

echo.
echo الخطوة 3 من 4: تنزيل أداة الطباعة SumatraPDF ^(اختياري لكن موصى به^)...
powershell -Command "try { Invoke-WebRequest -Uri 'https://www.sumatrapdfreader.org/dl/rel/3.5.2/SumatraPDF-3.5.2-64.exe' -OutFile 'SumatraPDF-setup.exe'; Start-Process '.\SumatraPDF-setup.exe' -Wait } catch { Write-Host 'تعذر التنزيل التلقائي - سيعمل البرنامج بالطريقة الافتراضية لويندوز' }"

echo.
echo الخطوة 4 من 4: تجميع البرنامج EasyGo.exe ...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name EasyGo ^
  --collect-all fitz ^
  main.py

if errorlevel 1 (
  echo.
  echo [خطأ] فشل التجميع. جرّب: شغّل البرنامج مباشرة بـ:  python main.py
  pause
  exit /b 1
)

echo.
echo ============================================================
echo   تم البناء بنجاح!
echo   الملف جاهز هنا:  %~dp0dist\EasyGo.exe
echo   انسخه لأي مكان وشغّله بالضغط مرتين.
echo ============================================================
echo.
start "" "%~dp0dist"
pause
