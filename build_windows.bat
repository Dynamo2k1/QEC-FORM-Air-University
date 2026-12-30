@echo off
:: ============================================================
:: build_windows.bat — Build QEC-AutoFiller-Windows.exe
:: Just double-click this on any Windows PC with Python 3
:: ============================================================

echo.
echo  =====================================================
echo   QEC Auto-Filler  ^|  Windows EXE Builder
echo  =====================================================
echo.

python --version >nul 2>&1
IF ERRORLEVEL 1 (
    echo  [ERROR] Python 3 not found.
    echo  Download: https://www.python.org/downloads/
    echo  Tick "Add Python to PATH" during install.
    pause & exit /b 1
)

echo  [1/3] Installing packages...
python -m pip install pyinstaller --quiet
IF ERRORLEVEL 1 ( echo  [ERROR] pip install failed. & pause & exit /b 1 )

echo  [2/3] Building EXE...
python -m PyInstaller --onefile --console --name "QEC-AutoFiller-Windows" QEC-FORM.py

IF ERRORLEVEL 1 ( echo  [ERROR] Build failed. & pause & exit /b 1 )

echo  [3/3] Done!
echo.
echo  =====================================================
echo   EXE ready: dist\QEC-AutoFiller-Windows.exe
echo  =====================================================
echo.
echo  Share only that .exe — users just need Chrome or Edge installed.
echo.
pause
