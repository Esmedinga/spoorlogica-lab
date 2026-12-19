from .boards import BOARDS, all_pins, pin_label
from .ir import walk_steps, TURNOUT_STATES

TYPE_NL = {"turnout": "Wissel", "signal": "Sein", "detector": "Bezetmelder", "station": "Stationstop", "shuttle": "Pendeltraject"}

FLASH_EST = {"base": 1100, "servo_lib": 1400, "turnout": 190, "signal": 120, "detector": 230, "interrupt": 90,
             "station": 210, "shuttle": 330, "step": 14}
SRAM_EST = {"base": 30, "servo_lib": 40, "turnout": 8, "signal": 4, "detector": 10, "station": 8, "shuttle": 8}


def estimate_memory(ir: dict) -> dict:
    board = BOARDS[ir["board"]]
    devs = list(ir["devices"].values())
    flash, sram = FLASH_EST["base"], SRAM_EST["base"]
    if any(d["type"] == "turnout" and d["params"]["mode"] == "servo" for d in devs):
        flash += FLASH_EST["servo_lib"]
        sram += SRAM_EST["servo_lib"]
    for d in devs:
        flash += FLASH_EST.get(d["type"], 0)
        sram += SRAM_EST.get(d["type"], 0)
        if d["type"] == "detector" and d["params"]["input"] == "interrupt":
            flash += FLASH_EST["interrupt"]
    for ev in ir["events"]:
        flash += FLASH_EST["step"] * sum(1 for _ in walk_steps(ev["steps"]))
    return {"flash": flash, "sram": sram, "flash_max": board["flash"], "sram_max": board["sram"],
            "flash_pct": round(flash / board["flash"] * 100, 1), "sram_pct": round(sram / board["sram"] * 100, 1),
            "estimate": True}


def validate(project: dict, ir: dict) -> tuple[list[dict], list[dict], dict]:
    issues: list[dict] = []
    board_id = project.get("board")
    if board_id not in BOARDS:
        issues.append({"level": "error", "code": "board", "msg": "Geen geldig board gekozen (Uno of Mega)."})
        board_id = "uno"
    board = BOARDS[board_id]
    blocks = project.get("blocks") or []
    by_id = {b["id"]: b for b in blocks}
    dev = ir["devices"]
    valid_pins = set(all_pins(board))

    def add(level, code, msg, block=None, nodes=None, hint=None):
        issues.append({"level": level, "code": code, "msg": msg, "block": block, "nodes": nodes or [], "hint": hint})

    def nm(bid):
        b = by_id.get(bid)
        return f"{TYPE_NL.get(b['type'], b['type'])} {b.get('name') or '?'}" if b else "?"

    for bf in ir.get("bad_fields", []):
        add("error", "bad_number", f"{nm(bf['block'])}: veld '{bf['field']}' heeft ongeldige waarde '{bf['value']}' (getal verwacht).", bf["block"])

    if not blocks:
        add("info", "empty", "Project is leeg — sleep blokken uit het linkerpaneel naar het midden.")

    names = {}
    for b in blocks:
        n = (b.get("name") or "").strip()
        if not n:
            add("warning", "name", f"{TYPE_NL.get(b['type'])} zonder naam — gebruikt automatische naam {ir['symbols'][b['id']]}.", b["id"])
        elif n.upper() in names:
            add("warning", "name_dup", f"Naam '{n}' komt dubbel voor — in code hernoemd naar {ir['symbols'][b['id']]}.", b["id"])
        names[n.upper()] = b["id"]

    pin_map: list[dict] = []
    usage: dict[int, list[dict]] = {}
    for d in dev.values():
        for role, pin in d["pins"].items():
            entry = {"pin": pin, "label": pin_label(board, pin) if pin is not None else "—", "block": d["id"],
                     "block_name": d["name"], "type": d["type"], "role": role, "status": "ok"}
            pin_map.append(entry)
            if pin is None:
                entry["status"] = "error"
                add("error", "pin_missing", f"{nm(d['id'])}: pin '{role}' is niet ingesteld.", d["id"], [f"dev_{d['id']}"])
                continue
            if pin not in valid_pins:
                entry["status"] = "error"
                other = "Mega" if board_id == "uno" else "Uno"
                add("error", "pin_range", f"{nm(d['id'])}: pin {pin} bestaat niet op {board['name']}.", d["id"], [f"dev_{d['id']}"],
                    f"Verkeerde board-keuze? Deze pin past mogelijk wel op de {other}.")
                continue
            if pin in board["serial"]:
                entry["status"] = "warning"
                add("warning", "pin_serial", f"{nm(d['id'])}: {pin_label(board, pin)} is de USB-seriële lijn (RX/TX). Upload kan mislukken zolang hier iets op is aangesloten.", d["id"], [f"dev_{d['id']}"])
            usage.setdefault(pin, []).append(entry)
    for pin, entries in usage.items():
        if len(entries) > 1:
            who = ", ".join(f"{e['block_name']} ({e['role']})" for e in entries)
            for e in entries:
                e["status"] = "error"
            add("error", "pin_dup", f"Pin {pin_label(board, pin)} dubbel gebruikt: {who}.", entries[0]["block"],
                [f"dev_{e['block']}" for e in entries])

    uses_servo = any(d["type"] == "turnout" and d["params"]["mode"] == "servo" for d in dev.values())

    for d in dev.values():
        p, bid = d["params"], d["id"]
        if d["type"] == "turnout":
            if p["mode"] == "coil":
                if p["pulse_ms"] > 1000:
                    add("error", "pulse_long", f"{nm(bid)}: spoelpuls {p['pulse_ms']} ms is te lang — risico op doorbranden.", bid, [f"dev_{bid}"], "Gebruik 100–500 ms.")
                elif p["pulse_ms"] < 30:
                    add("warning", "pulse_short", f"{nm(bid)}: spoelpuls {p['pulse_ms']} ms is mogelijk te kort om om te slaan.", bid, [f"dev_{bid}"])
            else:
                for k in ("angle_recht", "angle_afbuigend"):
                    if not 0 <= p[k] <= 180:
                        add("error", "servo_angle", f"{nm(bid)}: servohoek {p[k]}° buiten 0–180°.", bid, [f"dev_{bid}"])
        elif d["type"] == "detector":
            pin = d["pins"].get("ingang")
            if p["input"] == "interrupt" and pin is not None and pin in valid_pins and pin not in board["interrupt"]:
                ok = ", ".join(pin_label(board, x) for x in board["interrupt"])
                add("error", "int_pin", f"{nm(bid)}: {pin_label(board, pin)} ondersteunt geen hardware-interrupt op {board['name']}.", bid,
                    [f"ev_{d['sym']}_bezet__isr", f"ev_{d['sym']}_vrij__isr"], f"Gebruik {ok}, of zet de melder op polling.")
            if p["input"] == "interrupt" and p["debounce_ms"] < 5:
                add("warning", "debounce", f"{nm(bid)}: ontdendertijd {p['debounce_ms']} ms — contactdender geeft meerdere flanken per trein.", bid, [f"ev_{d['sym']}_bezet__check"])
            if p["debounce_ms"] > 2000:
                add("warning", "debounce_long", f"{nm(bid)}: ontdendertijd {p['debounce_ms']} ms vertraagt de reactie sterk.", bid)
        elif d["type"] == "shuttle":
            pwm = d["pins"].get("pwm")
            if pwm is not None and pwm in valid_pins and pwm not in board["pwm"]:
                add("error", "pwm_pin", f"{nm(bid)}: {pin_label(board, pwm)} is geen PWM-pin; snelheid kan niet geregeld worden.", bid, [f"dev_{bid}"],
                    "PWM-pinnen: " + ", ".join(pin_label(board, x) for x in board["pwm"]))
            if uses_servo and pwm in board["servo_blocks_pwm"]:
                add("error", "servo_timer", f"{nm(bid)}: Servo-bibliotheek gebruikt de timer van {pin_label(board, pwm)} — PWM werkt daar niet zodra er een servowissel is.", bid, [f"dev_{bid}"],
                    "Kies een andere PWM-pin voor de motor.")
            if p["speed"] <= 0 or p["speed"] > 255:
                add("error", "speed", f"{nm(bid)}: snelheid moet tussen 1 en 255 liggen.", bid, [f"dev_{bid}"])
            if p["dwell_ms"] <= 0:
                add("error", "dwell", f"{nm(bid)}: wachttijd aan de eindpunten ontbreekt.", bid)
            a, b_ = p["detector_a"], p["detector_b"]
            for key, val in (("eindpunt A", a), ("eindpunt B", b_)):
                if not val or val not in by_id or by_id[val]["type"] != "detector":
                    add("error", "shuttle_incomplete", f"{nm(bid)}: bezetmelder voor {key} ontbreekt — pendel is onvolledig en wordt niet gegenereerd.", bid)
            if a and a == b_:
                add("error", "shuttle_same", f"{nm(bid)}: eindpunt A en B gebruiken dezelfde melder.", bid)
        elif d["type"] == "station":
            if not p["detector"] or p["detector"] not in by_id or by_id[p["detector"]]["type"] != "detector":
                add("error", "station_incomplete", f"{nm(bid)}: bezetmelder ontbreekt — stationstop wordt niet gegenereerd.", bid)
            if not p["signal"] or p["signal"] not in by_id or by_id[p["signal"]]["type"] != "signal":
                add("error", "station_incomplete", f"{nm(bid)}: sein ontbreekt — stationstop wordt niet gegenereerd.", bid)
            elif by_id[p["signal"]].get("config", {}).get("initial", "rood") != "rood":
                add("warning", "station_signal_init", f"{nm(bid)}: sein {by_id[p['signal']].get('name')} start niet op rood; eerste trein stopt niet.", bid)
            if p["dwell_ms"] <= 0:
                add("error", "dwell", f"{nm(bid)}: wachttijd ontbreekt.", bid)

    for b in blocks:
        if b["type"] != "signal":
            continue
        seen_t: dict[str, str] = {}
        for i, e in enumerate((b.get("config") or {}).get("interlock") or []):
            tid, st = e.get("turnout"), e.get("state")
            if not tid or tid not in by_id or by_id[tid]["type"] != "turnout":
                add("error", "interlock_target", f"{nm(b['id'])}: vergrendeling {i + 1} heeft geen (bestaand) wissel.", b["id"])
                continue
            if st not in TURNOUT_STATES:
                add("error", "interlock_state", f"{nm(b['id'])}: vergrendeling op {nm(tid)} heeft geen geldige stand.", b["id"])
                continue
            if tid in seen_t and seen_t[tid] != st:
                add("error", "interlock_conflict", f"{nm(b['id'])}: vergrendeling eist {nm(tid)} zowel '{seen_t[tid]}' als '{st}' — sein kan nooit groen worden.", b["id"],
                    [f"ev_{ir['symbols'][b['id']]}_vergrendeling_c"])
            seen_t[tid] = st

    for ev in ir["events"]:
        final: dict[str, str] = {}
        for s in walk_steps(ev["steps"]):
            if s["op"] in ("turnout", "signal"):
                final[s["target"]] = s.get("state")
        for tid, st in final.items():
            d = dev.get(tid)
            if not d or d["type"] != "signal" or st == "rood":
                continue
            for c in d["params"].get("interlock") or []:
                if c["turnout"] in final and final[c["turnout"]] != c["state"]:
                    add("warning", "interlock_blocks", f"{ev['id']}: {nm(tid)} wordt op '{st}' gezet maar {nm(c['turnout'])} gaat naar '{final[c['turnout']]}' — vergrendeling houdt het sein op rood.",
                        ev["source"], [f"ev_{d['sym']}_vergrendeling_c"])

    shuttle_dets: dict[str, list[str]] = {}
    station_dets: dict[str, list[str]] = {}
    station_sigs: dict[str, str] = {}
    for d in dev.values():
        if d["type"] == "shuttle":
            for k in ("detector_a", "detector_b"):
                if d["params"][k]:
                    shuttle_dets.setdefault(d["params"][k], []).append(d["id"])
        if d["type"] == "station":
            if d["params"]["detector"]:
                station_dets.setdefault(d["params"]["detector"], []).append(d["id"])
            if d["params"]["signal"]:
                station_sigs[d["params"]["signal"]] = d["id"]
    for det, owners in shuttle_dets.items():
        if len(set(owners)) > 1:
            add("error", "det_shared", f"{nm(det)} is eindpunt van meerdere pendeltrajecten.", det)
        if det in station_dets:
            add("warning", "det_mixed", f"{nm(det)} wordt door een pendel én een stationstop gebruikt — volgorde in de event-functie bepaalt het gedrag.", det)

    for b in blocks:
        if b["type"] != "detector":
            continue
        c = b.get("config") or {}
        for key, edge in (("on_occupied", "bezet"), ("on_free", "vrij")):
            for i, a in enumerate(c.get(key) or []):
                tid = a.get("target")
                nid = f"ev_{ir['symbols'][b['id']]}_{edge}_a{i}"
                if not tid or tid not in by_id:
                    add("error", "action_target", f"{nm(b['id'])} ({edge}): actie {i + 1} heeft geen doel.", b["id"])
                    continue
                tt = by_id[tid]["type"]
                st = a.get("state")
                if tt == "turnout" and st not in TURNOUT_STATES:
                    add("error", "action_state", f"{nm(b['id'])} ({edge}): ongeldige wisselstand '{st}'.", b["id"], [nid])
                if tt == "signal":
                    asp = dev[tid]["params"]["aspects"]
                    allowed = ["rood", "groen"] + (["geel"] if asp == 3 else [])
                    if st not in allowed:
                        add("error", "action_state", f"{nm(b['id'])} ({edge}): sein {by_id[tid].get('name')} kan geen '{st}' tonen ({asp}-lichts).", b["id"], [nid])
                    if tid in station_sigs:
                        add("warning", "signal_shared", f"Conflict: {nm(tid)} wordt door {nm(station_sigs[tid])} én door {nm(b['id'])} ({edge}) aangestuurd.", b["id"], [nid],
                            "Laat één bron het sein bepalen.")

    loop_order = {item["source"]: item["order"] for item in ir["loop"]}
    target_writers: dict[str, list[tuple[str, str, str]]] = {}
    for ev in ir["events"]:
        seen: dict[str, tuple[str, str]] = {}
        coil_count = 0
        for s in walk_steps(ev["steps"]):
            if s["op"] not in ("turnout", "signal"):
                continue
            tid = s["target"]
            if s["op"] == "turnout" and dev[tid]["params"]["mode"] == "coil":
                coil_count += 1
            if tid in seen and seen[tid][0] != s.get("state"):
                add("error", "conflict_same_event", f"Conflict in {ev['id']}: {nm(tid)} krijgt '{seen[tid][0]}' én '{s.get('state')}' in hetzelfde event.", ev["source"],
                    [seen[tid][1], s["id"]], "Alleen de laatste opdracht blijft staan — verwijder één van beide.")
            elif tid in seen:
                add("warning", "dup_action", f"{ev['id']}: {nm(tid)} wordt twee keer op '{s.get('state')}' gezet.", ev["source"], [s["id"]])
            seen[tid] = (s.get("state"), s["id"])
            target_writers.setdefault(tid, []).append((ev["id"], s.get("state"), s["id"], s.get("owner", ev["source"])))
        if coil_count > 1:
            add("warning", "coil_peak", f"{ev['id']}: {coil_count} spoelwissels schakelen in dezelfde cyclus — piekstroom op de voeding.", ev["source"], [ev["id"]],
                "Gebruik een CDU of verdeel over meerdere events.")
    for tid, writes in target_writers.items():
        srcs = {w[3] for w in writes}
        states = {w[1] for w in writes}
        if len(srcs) > 1 and len(states) > 1:
            ordered = sorted(writes, key=lambda w: loop_order.get(w[3], 999))
            if all(w[3] in station_sigs.values() for w in writes) and len(srcs) == 1:
                continue
            seq = " → ".join(f"{w[0]}={w[1]}" for w in ordered)
            add("warning", "order_conflict", f"{nm(tid)} wordt door meerdere melders verschillend gezet. Als die in dezelfde loop-cyclus wijzigen wint de laatste: {seq}.",
                tid, [w[2] for w in writes], "Volgorde van blokken in het midden bepaalt de loop-volgorde.")

    for ev in ir["events"]:
        if ev["kind"] != "timer" and not ev["steps"] and ev["edge"] == "bezet":
            other = next((e for e in ir["events"] if e["source"] == ev["source"] and e["edge"] == "vrij"), None)
            if other is not None and not other["steps"]:
                add("warning", "det_unused", f"{nm(ev['source'])} heeft geen acties en wordt nergens gebruikt.", ev["source"], [f"{ev['id']}__end"])

    ints = [d for d in dev.values() if d["type"] == "detector" and d["params"]["input"] == "interrupt"]
    if ints:
        order = ", ".join(f"{loop_order[d['id']]}. {d['sym']}" for d in ints)
        add("info", "int_timing", f"Interrupts zetten alleen een vlag; afhandeling gebeurt in loop() in vaste volgorde ({order}). Reactietijd = ontdendertijd + duur van één loop-cyclus.",
            nodes=[f"loop_{d['sym']}" for d in ints])

    mem = estimate_memory(ir)
    for kind, label in (("flash", "programmageheugen"), ("sram", "werkgeheugen")):
        pct = mem[f"{kind}_pct"]
        if pct > 100:
            add("error", f"mem_{kind}", f"Sketch te groot voor {board['name']}: geschat {label} {mem[kind]} / {mem[kind + '_max']} bytes ({pct}%).",
                hint="Verminder blokken of kies de Mega." if board_id == "uno" else None)
        elif pct > 85:
            add("warning", f"mem_{kind}", f"Geschat {label} {pct}% van {board['name']} — weinig marge.")

    add("info", "flowchart_scope", "De flowchart toont de ontworpen logica uit dezelfde IR als de code — géén simulatie van echte timing, elektrische dender of gelijktijdigheid.")
    return issues, pin_map, mem
