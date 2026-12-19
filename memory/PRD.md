# Spoorbouwer — Desktop Arduino Controller Builder voor Modelspoor

## Original problem statement
Lokale offline desktop-app (Electron + React/TS + FastAPI + MongoDB) om via blokken/formulieren modelspoorlogica (wissels, seinen, bezetmelders, stationstops, pendeltrajecten) op te bouwen, Arduino-sketch te genereren, te controleren via codepreview + flowchart (afgeleid van dezelfde IR), te valideren en via Arduino CLI te uploaden naar Uno/Mega. Edge cases: verkeerd board, verdwenen poort, kabel los, toolchain, dubbele pins, sketch te groot, conflicterende acties, onvolledige pendel/station, interrupt-timing, eerlijke flowchart.

## User choices
- Drag-and-drop blokken + slimme formulieren per blok
- Flowchart toont pinnummers per node
- Alleen MongoDB-opslag (geen file export)
- Echte upload via Arduino CLI + duidelijke melding als CLI/poort ontbreekt + Testmodus (gesimuleerd, gelabeld SIMULATIE)
- Windows eerst

## Architecture
- backend/railcore: boards.py (Uno/Mega profielen), ir.py (tussenrepresentatie), codegen.py (C++ + line_map), flowchart.py (lanes uit IR), validate.py (issues, pin-map, geheugenschatting), toolchain.py (arduino-cli, pyserial poorten, simulatie)
- backend/server.py: /api/boards, /projects CRUD, /build, /toolchain, /ports, /scenarios, /projects/{id}/compile|upload|runs
- frontend/src/App.tsx + src/spoor/*.tsx (TypeScript): Toolbar, LeftPanel (projecten, palette, structuur), Canvas (DnD + forms), RightPanel (validatie, geheugen, pin-map), CodeView, Flowchart (SVG), LogView
- desktop/: Electron main.js (start uvicorn, laadt build), README met installatie

## Implemented (2026-06)
- Alles uit fase 1–5 in v1-vorm; ISR's zetten alleen vlag, ontdendering + afhandeling in loop(), non-blocking spoelpulsen/timers
- Validatie: dubbele/ontbrekende/niet-bestaande pins, INT-pin, PWM-pin, servo-timer conflict, conflicten binnen/tussen events, onvolledige station/pendel, geheugen, ongeldige getallen
- Tested: iteration_1 (backend 27/28, frontend 100%); fixes daarna: getal-coercion, SIM-poort niet opslaan, unsaved-confirm, delete error toast

## Backlog
- Done: Windows-installer pipeline (desktop/build-installer.bat: PyInstaller service.exe + Electron NSIS), /api/health met MongoDB-check, single-instance, service.log
- P1: Installer op echte Windows-pc testen (drivers/toolchain)
- P1: Echte compile-grootte terugkoppelen in geheugenbalk
- P2: Seinen afhankelijk van wisselstand (voorwaarden in acties), vrije loop-volgorde over typen, unsaved-confirm bij nieuw project

## Iteration 3 (2026-12)
- Arduino CLI + arduino:avr + Servo meegeleverd in installer (build-installer.bat stap 2; Electron zet ARDUINO_CLI_PATH/ARDUINO_DIRECTORIES_* naar resources\arduino)
- Startcontrole-dialoog (/api/system/check): service, MongoDB, CLI, AVR-core, Servo, USB-drivers (Windows PnP), COM-poorten + fix-stappen; toolbar knop Systeemcheck
- Eigen app-icoon (desktop/assets/icon.ico, favicon, logo192) + offline fonts via @fontsource
- Sein-wissel vergrendeling (signal.config.interlock): S1_vergrendeling() elke loop, W_inStand() (spoel: puls klaar, servo: 600 ms), flowchart-lane, validatie
- Preview pod heeft echte arduino-cli in /root/acli (backend/.env ARDUINO_*): echte compile geverifieerd (Uno voorbeeld 2698 B)
- Tested iteration_2: backend 36/36, frontend 100%; modal/toolbar layout fixed after
