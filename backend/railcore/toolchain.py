import asyncio
import os
import re
import shutil
import tempfile
from pathlib import Path
from .boards import BOARDS, CLONE_IDS, identify_usb

SKETCH_ROOT = Path(tempfile.gettempdir()) / "spoorbouwer_sketches"


def cli_path() -> str | None:
    env = os.environ.get("ARDUINO_CLI_PATH")
    if env and os.path.isfile(env):
        return env
    return shutil.which("arduino-cli")


async def run_cmd(args: list[str], timeout: int) -> tuple[int, str]:
    try:
        proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    except (FileNotFoundError, PermissionError) as exc:
        return 127, f"Kan {args[0]} niet starten: {exc}"
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return 124, f"Time-out na {timeout}s."
    text = "\n".join(l for l in out.decode(errors="replace").splitlines() if not l.startswith("Unable to get user home dir"))
    return proc.returncode, text


async def toolchain_status() -> dict:
    cli = cli_path()
    if not cli:
        return {"cli": False, "path": None, "version": None, "avr_core": False,
                "hint": "Arduino CLI niet gevonden. Installeer arduino-cli en zet het in PATH (of stel ARDUINO_CLI_PATH in), daarna: arduino-cli core install arduino:avr"}
    code, out = await run_cmd([cli, "version"], 15)
    code2, cores = await run_cmd([cli, "core", "list"], 30)
    avr = "arduino:avr" in cores
    return {"cli": code == 0, "path": cli, "version": out.strip() if code == 0 else None, "avr_core": avr,
            "hint": None if avr else "AVR-core ontbreekt: voer 'arduino-cli core install arduino:avr' uit."}


def _serial_ports() -> list[dict]:
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    out = []
    for p in list_ports.comports():
        vid_pid = f"{p.vid:04X}:{p.pid:04X}" if p.vid is not None and p.pid is not None else None
        out.append({"port": p.device, "description": p.description, "vid_pid": vid_pid})
    return out


async def list_ports() -> list[dict]:
    ports = _serial_ports()
    for p in ports:
        p["detected_board"] = identify_usb(p["vid_pid"]) if p["vid_pid"] else None
        p["clone"] = CLONE_IDS.get((p["vid_pid"] or "").upper())
    cli = cli_path()
    if cli:
        import json
        code, out = await run_cmd([cli, "board", "list", "--format", "json"], 20)
        if code == 0:
            try:
                data = json.loads(out)
                items = data.get("detected_ports", data) if isinstance(data, dict) else data
                for it in items:
                    addr = (it.get("port") or {}).get("address")
                    fqbn = next((b.get("fqbn") for b in it.get("matching_boards") or []), None)
                    match = next((p for p in ports if p["port"] == addr), None)
                    bid = next((k for k, v in BOARDS.items() if v["fqbn"] == fqbn), None)
                    if match and bid:
                        match["detected_board"] = bid
                    elif addr and not match:
                        ports.append({"port": addr, "description": (it.get("port") or {}).get("label"), "vid_pid": None, "detected_board": bid, "clone": None})
            except ValueError:
                pass
    return ports


def write_sketch(sym: str, code: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9_]", "_", sym) or "sketch"
    d = SKETCH_ROOT / name
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.ino").write_text(code, encoding="utf-8")
    return d


def parse_size(log: str) -> dict:
    m1 = re.search(r"Sketch uses (\d+) bytes", log)
    m2 = re.search(r"Global variables use (\d+) bytes", log)
    return {"flash": int(m1.group(1)) if m1 else None, "sram": int(m2.group(1)) if m2 else None}


COMPILE_HINTS = [
    (r"text section exceeds available space|Sketch too big", "Sketch te groot voor dit board. Verminder blokken of kies de Mega."),
    (r"Platform '?arduino:avr'? not found|platform not installed", "AVR-core ontbreekt: 'arduino-cli core install arduino:avr'."),
    (r"Servo\.h: No such file", "Servo-bibliotheek ontbreekt: 'arduino-cli lib install Servo'."),
]
UPLOAD_HINTS = [
    (r"can't open device|could not open port|Access is denied|FileNotFoundError|No such file or directory", "Poort niet te openen: verkeerde of verdwenen COM-poort, of bezet door een ander programma (Serial Monitor)."),
    (r"not in sync|stk500_recv|stk500v2_ReceiveMessage|programmer is not responding|timeout", "Board reageert niet: verkeerde board-keuze (Uno vs Mega), losse kabel, of iets op pin D0/D1."),
    (r"driver|Unknown USB", "Driverprobleem: installeer de CH340/FTDI driver voor kloon-boards."),
]


def hints_for(log: str, table) -> list[str]:
    return [h for pat, h in table if re.search(pat, log, re.IGNORECASE)]


SIM_SCENARIOS = {
    "ok": "Succes",
    "kabel_los": "USB-kabel los tijdens upload",
    "verkeerd_board": "Verkeerd board (Uno vs Mega)",
    "poort_weg": "COM-poort verdwenen",
    "toolchain": "Arduino CLI ontbreekt",
    "te_groot": "Sketch te groot",
}


def simulate(kind: str, scenario: str, board: dict, port: str | None, mem: dict) -> dict:
    tag = "[SIMULATIE]"
    log = [f"{tag} Testmodus — er wordt NIETS naar een echt board gestuurd.", f"{tag} arduino-cli compile --fqbn {board['fqbn']}"]
    if scenario == "toolchain":
        log.append(f"{tag} Kan arduino-cli niet starten: niet gevonden in PATH.")
        return {"success": False, "log": log, "hints": ["Installeer Arduino CLI en de AVR-core."], "size": None}
    flash = mem["flash"] if scenario != "te_groot" else board["flash"] + 412
    if scenario == "te_groot":
        log += [f"{tag} Sketch uses {flash} bytes (101%) of program storage space. Maximum is {board['flash']} bytes.",
                f"{tag} text section exceeds available space in board", f"{tag} Compilation error: Sketch too big"]
        return {"success": False, "log": log, "hints": hints_for("text section exceeds available space", COMPILE_HINTS), "size": {"flash": flash, "sram": mem["sram"]}}
    log += [f"{tag} Sketch uses {flash} bytes ({mem['flash_pct']}%) of program storage space. Maximum is {board['flash']} bytes.",
            f"{tag} Global variables use {mem['sram']} bytes ({mem['sram_pct']}%) of dynamic memory. Maximum is {board['sram']} bytes."]
    size = {"flash": flash, "sram": mem["sram"]}
    if kind == "compile":
        log.append(f"{tag} Compileren geslaagd.")
        return {"success": True, "log": log, "hints": [], "size": size}
    log.append(f"{tag} arduino-cli upload -p {port} --fqbn {board['fqbn']}")
    if scenario == "poort_weg":
        log.append(f"{tag} avrdude: ser_open(): can't open device \"\\\\.\\{port}\": Het systeem kan het opgegeven bestand niet vinden.")
        return {"success": False, "log": log, "hints": hints_for("can't open device", UPLOAD_HINTS), "size": size, "port_lost": True}
    if scenario == "kabel_los":
        log += [f"{tag} Writing | ################                         | 38%", f"{tag} avrdude: stk500_recv(): programmer is not responding",
                f"{tag} Poort {port} is tijdens de upload verdwenen."]
        return {"success": False, "log": log, "hints": ["USB-kabel los tijdens upload: sluit opnieuw aan, kies de poort opnieuw en upload nogmaals. Het board start met de vorige sketch of een half geschreven sketch — opnieuw uploaden herstelt dit."],
                "size": size, "port_lost": True}
    if scenario == "verkeerd_board":
        log += [f"{tag} avrdude: stk500v2_ReceiveMessage(): timeout" if board["id"] == "mega" else f"{tag} avrdude: stk500_getsync() attempt 10 of 10: not in sync: resp=0x00"]
        return {"success": False, "log": log, "hints": hints_for("not in sync", UPLOAD_HINTS), "size": size}
    log += [f"{tag} Writing | ################################################## | 100%", f"{tag} avrdude done. Thank you.", f"{tag} Upload geslaagd (gesimuleerd)."]
    return {"success": True, "log": log, "hints": [], "size": size}


DRIVER_HINTS = {
    "1A86": ("CH340/CH341 (kloon)", "Installeer de CH340-driver van WCH (wch-ic.com → CH341SER.EXE) en sluit het board opnieuw aan."),
    "0403": ("FTDI (kloon)", "Installeer de FTDI VCP-driver (ftdichip.com → Drivers → VCP)."),
    "10C4": ("CP210x (kloon)", "Installeer de Silicon Labs CP210x-driver (silabs.com → CP210x VCP)."),
    "2341": ("Arduino (origineel)", "Windows 11 heeft hiervoor een ingebouwde driver: Apparaatbeheer → apparaat → Stuurprogramma bijwerken → automatisch zoeken."),
    "2A03": ("Arduino (origineel)", "Windows 11 heeft hiervoor een ingebouwde driver: Apparaatbeheer → apparaat → Stuurprogramma bijwerken → automatisch zoeken."),
}


async def driver_problems() -> list[dict] | None:
    if os.name != "nt":
        return None
    import json
    ps = ("Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' -and $_.InstanceId -match 'VID_(2341|2A03|1A86|0403|10C4)' } "
          "| Select-Object FriendlyName,Status,InstanceId | ConvertTo-Json -Compress")
    code, out = await run_cmd(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], 20)
    if code != 0 or not out.strip():
        return []
    try:
        data = json.loads(out)
    except ValueError:
        return []
    items = data if isinstance(data, list) else [data]
    result = []
    for d in items:
        m = re.search(r"VID_([0-9A-F]{4})", d.get("InstanceId", ""), re.IGNORECASE)
        vid = m.group(1).upper() if m else ""
        kind, hint = DRIVER_HINTS.get(vid, ("USB-serieel", "Controleer het apparaat in Apparaatbeheer."))
        result.append({"name": d.get("FriendlyName") or "Onbekend apparaat", "status": d.get("Status"), "kind": kind, "hint": hint})
    return result


async def system_check(mongo_ok: bool) -> dict:
    items = []
    items.append({"id": "service", "label": "Lokale service", "status": "ok", "detail": "FastAPI-service draait op 127.0.0.1.", "fix": []})
    items.append({"id": "mongo", "label": "MongoDB", "status": "ok" if mongo_ok else "error",
                  "detail": "Database bereikbaar — projecten worden lokaal opgeslagen." if mongo_ok else "MongoDB is niet bereikbaar op mongodb://localhost:27017. Projecten kunnen niet worden geopend of opgeslagen.",
                  "fix": [] if mongo_ok else ["Installeer MongoDB Community Server (mongodb.com/try/download/community) met 'Install as a Service'.",
                                             "Of start de service: Windows-toets → 'Services' → 'MongoDB Server' → Starten.",
                                             "Klik daarna op 'Opnieuw controleren'."]})
    cli = cli_path()
    bundled = bool(os.environ.get("SPOORBOUWER_BUNDLED_CLI"))
    if not cli:
        items.append({"id": "cli", "label": "Arduino CLI", "status": "error", "detail": "arduino-cli is niet gevonden. Compileren en uploaden kan niet (Testmodus werkt wel).",
                      "fix": ["Gebruik de Spoorbouwer-installer: die levert Arduino CLI mee.",
                              "Of installeer arduino-cli zelf en zet het in PATH, of stel ARDUINO_CLI_PATH in."]})
    else:
        code, ver = await run_cmd([cli, "version"], 15)
        items.append({"id": "cli", "label": "Arduino CLI", "status": "ok" if code == 0 else "error",
                      "detail": (f"{'Meegeleverd' if bundled else 'Gevonden'}: {ver.strip()}" if code == 0 else f"arduino-cli start niet: {ver.strip()[:200]}"),
                      "fix": [] if code == 0 else ["Herinstalleer Spoorbouwer of controleer ARDUINO_CLI_PATH."]})
        if code == 0:
            _, cores = await run_cmd([cli, "core", "list"], 30)
            avr = "arduino:avr" in cores
            items.append({"id": "core", "label": "Uno/Mega-ondersteuning (arduino:avr)", "status": "ok" if avr else "error",
                          "detail": "AVR-core geïnstalleerd." if avr else "De AVR-core voor Uno/Mega ontbreekt.",
                          "fix": [] if avr else ["Eenmalig met internet: arduino-cli core install arduino:avr"]})
            _, libs = await run_cmd([cli, "lib", "list"], 30)
            servo = re.search(r"^Servo\s", libs, re.MULTILINE) is not None
            items.append({"id": "servo", "label": "Servo-bibliotheek", "status": "ok" if servo else "warning",
                          "detail": "Geïnstalleerd." if servo else "Niet geïnstalleerd — alleen nodig voor servowissels.",
                          "fix": [] if servo else ["Eenmalig met internet: arduino-cli lib install Servo"]})
    drivers = await driver_problems()
    if drivers is None:
        items.append({"id": "drivers", "label": "USB-drivers", "status": "skip", "detail": "Alleen op Windows te controleren.", "fix": []})
    elif drivers:
        items.append({"id": "drivers", "label": "USB-drivers", "status": "error",
                      "detail": "; ".join(f"{d['name']} ({d['kind']}): {d['status']}" for d in drivers),
                      "fix": sorted({d["hint"] for d in drivers})})
    else:
        items.append({"id": "drivers", "label": "USB-drivers", "status": "ok", "detail": "Geen Arduino-/USB-serieel apparaat met driverprobleem gevonden.", "fix": []})
    ports = await list_ports()
    if ports:
        desc = ", ".join(f"{p['port']}{' · ' + BOARDS[p['detected_board']]['name'] if p.get('detected_board') else ''}{' · ' + p['clone'] if p.get('clone') else ''}" for p in ports)
        items.append({"id": "ports", "label": "COM-poorten", "status": "ok", "detail": desc,
                      "fix": ["Kloon-boards worden niet automatisch als Uno/Mega herkend — controleer zelf de board-keuze."] if any(p.get("clone") for p in ports) else []})
    else:
        items.append({"id": "ports", "label": "COM-poorten", "status": "warning", "detail": "Geen COM-poort gevonden.",
                      "fix": ["Sluit het board aan met een USB-datakabel (geen laadkabel).", "Kijk in Apparaatbeheer → 'Poorten (COM & LPT)'.",
                              "Staat het board onder 'Andere apparaten' met een geel uitroepteken: installeer de driver (zie USB-drivers)."]})
    order = {"error": 0, "warning": 1}
    worst = min((order.get(i["status"], 9) for i in items), default=9)
    return {"items": items, "ports": ports, "status": "error" if worst == 0 else "warning" if worst == 1 else "ok"}
