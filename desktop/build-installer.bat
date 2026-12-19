@echo off
setlocal
cd /d "%~dp0"
echo === Spoorbouwer Windows-installer bouwen ===
echo Nodig op DEZE (bouw)pc: Python 3.11+, Node.js 20 LTS. De doel-pc heeft alleen MongoDB en Arduino CLI nodig.
echo.

where python >nul 2>nul || (echo [FOUT] Python niet gevonden. & pause & exit /b 1)
where node >nul 2>nul || (echo [FOUT] Node.js niet gevonden. & pause & exit /b 1)

echo [1/4] Lokale service bevriezen tot .exe (PyInstaller)...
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

echo [2/4] Frontend bouwen (lokaal, offline)...
call npm install -g yarn >nul 2>nul
pushd ..\frontend
call yarn install || (popd & pause & exit /b 1)
set REACT_APP_BACKEND_URL=http://127.0.0.1:8001
set GENERATE_SOURCEMAP=false
call yarn build || (popd & pause & exit /b 1)
popd

echo [3/4] Electron installeren...
call npm install || (pause & exit /b 1)

echo [4/4] Installer maken...
call npm run dist || (pause & exit /b 1)

echo.
echo Klaar! Installer: %~dp0dist\Spoorbouwer Setup 0.1.0.exe
pause
