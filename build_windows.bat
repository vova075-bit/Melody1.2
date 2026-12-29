@echo off
setlocal
cd /d "%~dp0"

echo =====================================
echo   Melody - сборка Windows installer
echo =====================================
echo.

where py >nul 2>nul
if errorlevel 1 (
  echo Не найден Python на компьютере, где выполняется СБОРКА.
  echo Это нужно только разработчику для создания Setup.exe.
  echo На компьютере пользователя Python не понадобится.
  pause
  exit /b 1
)

py -m pip install --upgrade pip
if errorlevel 1 goto error
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto error

py -m PyInstaller --noconfirm --clean --onefile --windowed --name Melody melody.py
if errorlevel 1 goto error

where ISCC >nul 2>nul
if errorlevel 1 (
  echo.
  echo Не найден Inno Setup Compiler (ISCC.exe).
  echo Установите Inno Setup 6 на компьютере сборки:
  echo https://jrsoftware.org/isdl.php
  echo Затем снова запустите build_windows.bat.
  pause
  exit /b 1
)

ISCC Melody.iss
if errorlevel 1 goto error

echo.
echo ГОТОВО! Установщик находится в папке Output:
echo Melody-Setup.exe
pause
exit /b 0

:error
echo.
echo При сборке произошла ошибка. Проверьте сообщения выше.
pause
exit /b 1
