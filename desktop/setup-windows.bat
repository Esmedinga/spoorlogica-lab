@echo off
setlocal
cd /d "%~dp0"
echo === Spoorbouwer installatie (Windows) ===

where python >nul 2>nul || (echo [FOUT] Python niet gevonden. Installeer Python 3.11+ en vink "Add to PATH" aan. & pause & exit /b 1)
where node >nul 2>nul || (echo [FOUT] Node.js niet gevonden. Installeer Node.js 20 LTS. & pause & exit /b 1)
where arduino-cli >nul 2>nul || echo [LET OP] arduino-cli niet in PATH - compileren/uploaden werkt pas na installatie.

echo.
echo [1/5] Python-pakketten...
python -m pip install -r requirements-desktop.txt || (pause & exit /b 1)

echo [2/5] Backend-config...
if not exist "..\backend\.env" (
  > "..\backend\.env" echo MONGO_URL="mongodb://localhost:27017"
  >> "..\backend\.env" echo DB_NAME="spoorbouwer"
  >> "..\backend\.env" echo CORS_ORIGINS="*"
)

echo [3/5] Frontend bouwen...
call npm install -g yarn >nul 2>nul
pushd ..\frontend
call yarn install || (popd & pause & exit /b 1)
set REACT_APP_BACKEND_URL=http://127.0.0.1:8001
set GENERATE_SOURCEMAP=false
call yarn build || (popd & pause & exit /b 1)
popd

echo [4/5] Electron installeren...
call npm install || (pause & exit /b 1)

echo [5/5] Arduino AVR-core en Servo-bibliotheek...
where arduino-cli >nul 2>nul && (
  arduino-cli core update-index
  arduino-cli core install arduino:avr
  arduino-cli lib install Servo
)

echo.
echo Klaar. Start de app met start-spoorbouwer.bat
pause
