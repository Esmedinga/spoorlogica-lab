@echo off
setlocal
cd /d "%~dp0"
echo === Spoorbouwer Windows-installer bouwen ===
echo Nodig op DEZE (bouw)pc: Python 3.11+, Node.js 20 LTS en internet. De doel-pc heeft alleen MongoDB nodig.
echo.

where python >nul 2>nul || (echo [FOUT] Python niet gevonden. & pause & exit /b 1)
where node >nul 2>nul || (echo [FOUT] Node.js niet gevonden. & pause & exit /b 1)

echo [1/5] Lokale service bevriezen tot .exe (PyInstaller)...
if not exist build\venv python -m venv build\venv || (pause & exit /b 1)
call build\venv\Scripts\python -m pip install --upgrade pip >nul
call build\venv\Scripts\python -m pip install -r requirements-desktop.txt pyinstaller || (pause & exit /b 1)
if exist build\service rmdir /s /q build\service
call build\venv\Scripts\pyinstaller --noconfirm --onedir --name spoorbouwer-service ^
  --paths ..\backend ^
  --collect-submodules uvicorn --collect-submodules railcore --collect-submodules serial ^
  --hidden-import server ^
  --distpath build\dist --workpath build\pyi --specpath build\pyi ^
  ..\backend\service_main.py || (pause & exit /b 1)
xcopy /e /i /q /y build\dist\spoorbouwer-service build\service >nul

echo [2/5] Arduino CLI + Uno/Mega-core + Servo meeleveren...
if not exist build\arduino mkdir build\arduino
if not exist build\arduino\arduino-cli.exe (
  powershell -NoProfile -Command "Invoke-WebRequest -UseBasicParsing -Uri https://downloads.arduino.cc/arduino-cli/arduino-cli_latest_Windows_64bit.zip -OutFile build\arduino-cli.zip; Expand-Archive -Force build\arduino-cli.zip build\arduino" || (pause & exit /b 1)
)
set ARDUINO_DIRECTORIES_DATA=%~dp0build\arduino\data
set ARDUINO_DIRECTORIES_USER=%~dp0build\arduino\user
set ARDUINO_DIRECTORIES_DOWNLOADS=%~dp0build\arduino-downloads
set ARDUINO_UPDATER_ENABLE_NOTIFICATION=false
build\arduino\arduino-cli.exe core update-index || (pause & exit /b 1)
build\arduino\arduino-cli.exe core install arduino:avr || (pause & exit /b 1)
build\arduino\arduino-cli.exe lib update-index || (pause & exit /b 1)
build\arduino\arduino-cli.exe lib install Servo || (pause & exit /b 1)
build\arduino\arduino-cli.exe core list

echo [3/5] Frontend bouwen (lokaal, offline)...
call npm install -g yarn >nul 2>nul
pushd ..\frontend
call yarn install || (popd & pause & exit /b 1)
set REACT_APP_BACKEND_URL=http://127.0.0.1:8001
set GENERATE_SOURCEMAP=false
call yarn build || (popd & pause & exit /b 1)
popd

echo [4/5] Electron installeren...
call npm install || (pause & exit /b 1)

echo [5/5] Installer maken...
call npm run dist || (pause & exit /b 1)

echo.
echo Klaar! Installer: %~dp0dist\Spoorbouwer Setup 0.1.0.exe
pause
