import asyncio
import os
import re
import shutil
import tempfile
from pathlib import Path
from .boards import BOARDS, CLONE_IDS, identify_usb

SKETCH_ROOT = Path(tempfile.gettempdir()) / "spoorbouwer_sketches"


def cli_path() -> str | None:
    return os.environ.get("ARDUINO_CLI_PATH") or shutil.which("arduino-cli")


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
    return proc.returncode, out.decode(errors="replace")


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
