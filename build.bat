@echo off
rem Builds everything into dist\release\
rem   ImmichCleaner-Setup-<ver>.exe     installer (per user, Start menu, uninstall in Settings > Apps)
rem   ImmichCleaner-Portable-<ver>.zip  portable: unzip anywhere, settings stay next to the exe
cd /d "%~dp0"
if not exist .venv (
  py -m venv .venv || goto :err
)
set PY=.venv\Scripts\python
%PY% -m pip install -q -r requirements.txt pyinstaller || goto :err
if not exist icon.ico %PY% tools\make_icon.py
for /f %%v in ('%PY% -c "from version import VERSION; print(VERSION)"') do set VER=%%v

echo === App
.venv\Scripts\pyinstaller --noconfirm --clean --onefile --windowed --name ImmichCleaner ^
  --icon icon.ico --add-data "index.html;." --add-data "icon.ico;." app.py || goto :err

echo === Installer
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --name ImmichCleaner-Setup-%VER% ^
  --icon icon.ico --add-data "dist\ImmichCleaner.exe;." --add-data "icon.ico;." installer.py || goto :err

echo === Portable
if exist dist\release rmdir /s /q dist\release
mkdir dist\release\portable
copy /y dist\ImmichCleaner.exe "dist\release\portable\ImmichCleaner-Portable.exe" >nul
copy /y tools\PORTABLE.txt "dist\release\portable\README.txt" >nul
powershell -NoProfile -Command "Compress-Archive -Force -Path 'dist\release\portable\*' -DestinationPath 'dist\release\ImmichCleaner-Portable-%VER%.zip'" || goto :err
rmdir /s /q dist\release\portable
move /y "dist\ImmichCleaner-Setup-%VER%.exe" dist\release\ >nul

echo.
echo Built:
dir /b dist\release
exit /b 0
:err
echo Build failed.
exit /b 1
