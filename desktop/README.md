# Spoorbouwer op Windows 11

## Route A — Installer (aanbevolen)
De installer bevat de app én de lokale service (Python zit erin). Op de pc waar je Spoorbouwer gebruikt heb je alleen nodig:
1. **MongoDB Community Server** — kies *Install as a Service*.
2. **Arduino CLI** — `arduino-cli.exe` in PATH, daarna eenmalig:
   ```
   arduino-cli core update-index
   arduino-cli core install arduino:avr
   arduino-cli lib install Servo
   ```
3. Kloon-board (CH340/CP210x)? De USB-driver.

### Installer bouwen (eenmalig, op een Windows-pc)
Op de bouw-pc zijn Python 3.11+ en Node.js 20 LTS nodig (mag dezelfde pc zijn; daarna mogen ze weer weg).
1. Haal de code op via *Save to GitHub* → download/clone naar bv. `C:\Spoorbouwer`.
2. Dubbelklik `desktop\build-installer.bat`.
3. Resultaat: `desktop\dist\Spoorbouwer Setup 0.1.0.exe` — dubbelklik om te installeren. Er komt een snelkoppeling op het bureaublad en in het Startmenu.

Windows SmartScreen kan waarschuwen omdat de installer niet digitaal ondertekend is: kies *Meer info → Toch uitvoeren*.

### Bij het starten
- De app start de ingebouwde service en controleert of MongoDB bereikbaar is; zo niet, krijg je een melding met downloadlink.
- Logbestand van de service: `%APPDATA%\Spoorbouwer\service.log`.
- Projecten staan in MongoDB, database `spoorbouwer`.
- Andere MongoDB of arduino-cli locatie? Stel de omgevingsvariabelen `SPOORBOUWER_MONGO_URL` of `ARDUINO_CLI_PATH` in.

## Route B — Zonder installer (ontwikkelen)
Python en Node.js op de pc, dan `desktop\setup-windows.bat` en starten met `desktop\start-spoorbouwer.bat`.

## Controle in de app
- Rechtsboven **CLI ok** = arduino-cli gevonden.
- Board aansluiten → verversen naast *Poort* → `COMx` kiezen.
- Sluit Arduino IDE / Serial Monitor tijdens uploaden.
