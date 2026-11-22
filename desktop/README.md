# Spoorbouwer desktop (Windows)

Offline desktop-shell rond de React-UI en de lokale FastAPI-service.

## Eenmalig installeren op de doelmachine
1. **MongoDB Community** (lokale service op `mongodb://localhost:27017`).
2. **Python 3.11+** en daarna: `pip install -r backend/requirements.txt`
3. **Arduino CLI**: download `arduino-cli.exe`, zet het in PATH (of stel `ARDUINO_CLI_PATH` in), dan:
   ```
   arduino-cli core update-index
   arduino-cli core install arduino:avr
   arduino-cli lib install Servo
   ```
4. Kloon-boards (CH340/CP210x): installeer de USB-seriële driver.

## Configuratie
`backend/.env`:
```
MONGO_URL="mongodb://localhost:27017"
DB_NAME="spoorbouwer"
CORS_ORIGINS="*"
```
`frontend/.env` vóór het bouwen:
```
REACT_APP_BACKEND_URL=http://127.0.0.1:8001
```
en voeg `"homepage": "."` toe aan `frontend/package.json` zodat de build via `file://` laadt.

## Starten / bouwen
```
cd frontend && yarn build
cd ../desktop && npm install && npm start      # ontwikkelen
npm run dist                                   # Windows-installer (NSIS)
```
