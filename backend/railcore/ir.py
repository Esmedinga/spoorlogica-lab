import re
from .boards import BOARDS

TYPE_PREFIX = {"turnout": "W", "signal": "S", "detector": "B", "station": "ST", "shuttle": "P"}
TURNOUT_STATES = ["recht", "afbuigend"]
SIGNAL_STATES = ["rood", "groen", "geel"]


def _sanitize(name: str, fallback: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]", "_", (name or "").strip()) or fallback
    if s[0].isdigit():
        s = "_" + s
    return s


def assign_symbols(blocks: list[dict]) -> dict[str, str]:
    used, out = set(), {}
    for i, b in enumerate(blocks):
        base = _sanitize(b.get("name", ""), f"{TYPE_PREFIX.get(b.get('type'), 'X')}{i + 1}")
        sym, n = base, 2
        while sym.upper() in used:
            sym, n = f"{base}_{n}", n + 1
        used.add(sym.upper())
        out[b["id"]] = sym
    return out


def _cfg(b):
    return b.get("config") or {}


def _int(c: dict, key: str, default: int, block_id: str, bad: list) -> int:
    v = c.get(key)
    if v is None or v == "":
        return default
    try:
        return int(float(v))
    except (TypeError, ValueError):
        bad.append({"block": block_id, "field": key, "value": v})
        return default


def build_ir(project: dict) -> dict:
    board = BOARDS.get(project.get("board"), BOARDS["uno"])
    blocks = project.get("blocks") or []
    by_id = {b["id"]: b for b in blocks}
    sym = assign_symbols(blocks)
    devices, machines, events, loop, bad = {}, [], [], [], []

    for b in blocks:
        c, t = _cfg(b), b.get("type")
        n = lambda key, default: _int(c, key, default, b["id"], bad)  # noqa: E731
        d = {"id": b["id"], "type": t, "name": b.get("name") or sym[b["id"]], "sym": sym[b["id"]], "pins": {}, "params": {}}
        if t == "turnout":
            mode = c.get("mode", "coil")
            d["params"] = {"mode": mode, "initial": c.get("initial", "recht"),
                           "pulse_ms": n("pulse_ms", 250), "angle_recht": n("angle_recht", 80), "angle_afbuigend": n("angle_afbuigend", 100)}
            d["pins"] = {"servo": c.get("pin_servo")} if mode == "servo" else {"recht": c.get("pin_recht"), "afbuigend": c.get("pin_afbuigend")}
        elif t == "signal":
            aspects = 3 if n("aspects", 2) == 3 else 2
            d["params"] = {"aspects": aspects, "initial": c.get("initial", "rood"), "interlock": [
                {"turnout": e.get("turnout"), "state": e.get("state")} for e in (c.get("interlock") or [])
                if e.get("turnout") in by_id and by_id[e["turnout"]].get("type") == "turnout" and e.get("state") in TURNOUT_STATES]}
            d["pins"] = {"rood": c.get("pin_rood"), "groen": c.get("pin_groen")}
            if aspects == 3:
                d["pins"]["geel"] = c.get("pin_geel")
        elif t == "detector":
            d["params"] = {"input": c.get("input", "poll"), "active_low": c.get("active_low", True) is not False,
                           "debounce_ms": n("debounce_ms", 50)}
            d["pins"] = {"ingang": c.get("pin")}
        elif t == "station":
            d["params"] = {"detector": c.get("detector"), "signal": c.get("signal"), "dwell_ms": n("dwell_ms", 0)}
            if c.get("pin_relais") is not None:
                d["pins"] = {"relais": c.get("pin_relais")}
            machines.append({"id": b["id"], "type": "station", "sym": sym[b["id"]],
                             "states": ["WACHT", "HALT", "VERTREK"], "initial": "WACHT"})
        elif t == "shuttle":
            d["params"] = {"detector_a": c.get("detector_a"), "detector_b": c.get("detector_b"),
                           "speed": n("speed", 150), "dwell_ms": n("dwell_ms", 0)}
            d["pins"] = {"pwm": c.get("pin_pwm"), "richting": c.get("pin_richting")}
            machines.append({"id": b["id"], "type": "shuttle", "sym": sym[b["id"]],
                             "states": ["NAAR_B", "WACHT_B", "NAAR_A", "WACHT_A"], "initial": "NAAR_B"})
        devices[b["id"]] = d

    def valid_ref(rid, typ):
        return rid in by_id and by_id[rid].get("type") == typ

    for b in blocks:
        if b.get("type") != "detector":
            continue
        d = devices[b["id"]]
        s, c = d["sym"], _cfg(b)
        pin = d["pins"]["ingang"]
        is_int = d["params"]["input"] == "interrupt"
        for edge, key in (("bezet", "on_occupied"), ("vrij", "on_free")):
            ev_id = f"ev_{s}_{edge}"
            steps = []
            for i, a in enumerate(c.get(key) or []):
                tid = a.get("target")
                if tid not in by_id or by_id[tid].get("type") not in ("turnout", "signal"):
                    continue
                steps.append({"id": f"{ev_id}_a{i}", "op": by_id[tid]["type"], "target": tid, "state": a.get("state")})
            for m in machines:
                p = devices[m["id"]]["params"]
                ms = m["sym"]
                if m["type"] == "station" and p["detector"] == b["id"] and valid_ref(p["signal"], "signal"):
                    if edge == "bezet":
                        steps.append({"id": f"{ev_id}_{ms}", "op": "cond", "machine": m["id"], "check_state": "WACHT",
                                      "then": [
                                          {"id": f"{ev_id}_{ms}_t", "op": "start_timer", "machine": m["id"]},
                                          {"id": f"{ev_id}_{ms}_s", "op": "set_state", "machine": m["id"], "state": "HALT"}]})
                    else:
                        then = [{"id": f"{ev_id}_{ms}_sig", "op": "signal", "target": p["signal"], "state": "rood", "owner": m["id"]}]
                        if "relais" in devices[m["id"]]["pins"]:
                            then.append({"id": f"{ev_id}_{ms}_rel", "op": "relay", "machine": m["id"], "state": "stop"})
                        then.append({"id": f"{ev_id}_{ms}_s", "op": "set_state", "machine": m["id"], "state": "WACHT"})
                        steps.append({"id": f"{ev_id}_{ms}", "op": "cond", "machine": m["id"], "check_state": "VERTREK", "then": then})
                if m["type"] == "shuttle" and edge == "bezet":
                    for end, run_state, wait_state in (("detector_b", "NAAR_B", "WACHT_B"), ("detector_a", "NAAR_A", "WACHT_A")):
                        if p[end] == b["id"]:
                            steps.append({"id": f"{ev_id}_{ms}_{end[-1]}", "op": "cond", "machine": m["id"], "check_state": run_state,
                                          "then": [
                                              {"id": f"{ev_id}_{ms}_{end[-1]}_stop", "op": "motor_stop", "machine": m["id"]},
                                              {"id": f"{ev_id}_{ms}_{end[-1]}_t", "op": "start_timer", "machine": m["id"]},
                                              {"id": f"{ev_id}_{ms}_{end[-1]}_s", "op": "set_state", "machine": m["id"], "state": wait_state}]})
            events.append({"id": ev_id, "source": b["id"], "kind": "interrupt" if is_int else "poll", "edge": edge,
                           "fn": ev_id, "pin": pin, "isr": board["interrupt"].get(pin) if is_int else None,
                           "debounce_ms": d["params"]["debounce_ms"], "active_low": d["params"]["active_low"], "steps": steps})
        loop.append({"id": f"loop_{s}", "source": b["id"], "call": f"{s}_check();", "label": f"{s}_check()"})

    for m in machines:
        ms, p = m["sym"], devices[m["id"]]["params"]
        ev_id = f"ev_{ms}_timer"
        if m["type"] == "station":
            if not valid_ref(p["detector"], "detector") or not valid_ref(p["signal"], "signal"):
                continue
            then = [{"id": f"{ev_id}_sig", "op": "signal", "target": p["signal"], "state": "groen", "owner": m["id"]}]
            if "relais" in devices[m["id"]]["pins"]:
                then.append({"id": f"{ev_id}_rel", "op": "relay", "machine": m["id"], "state": "rijden"})
            then.append({"id": f"{ev_id}_s", "op": "set_state", "machine": m["id"], "state": "VERTREK"})
            steps = [{"id": f"{ev_id}_c", "op": "cond", "machine": m["id"], "check_state": "HALT", "timer": True, "then": then}]
        else:
            if not valid_ref(p["detector_a"], "detector") or not valid_ref(p["detector_b"], "detector"):
                continue
            steps = []
            for wait_state, direction, next_state in (("WACHT_B", "A", "NAAR_A"), ("WACHT_A", "B", "NAAR_B")):
                steps.append({"id": f"{ev_id}_{wait_state}", "op": "cond", "machine": m["id"], "check_state": wait_state, "timer": True,
                              "then": [
                                  {"id": f"{ev_id}_{wait_state}_run", "op": "motor_run", "machine": m["id"], "dir": direction},
                                  {"id": f"{ev_id}_{wait_state}_s", "op": "set_state", "machine": m["id"], "state": next_state}]})
        events.append({"id": ev_id, "source": m["id"], "kind": "timer", "edge": "timer", "fn": f"{ms}_timerCheck",
                       "pin": None, "isr": None, "dwell_ms": p["dwell_ms"], "steps": steps})
        loop.append({"id": f"loop_{ms}", "source": m["id"], "call": f"{ms}_timerCheck();", "label": f"{ms}_timerCheck()"})

    for d in devices.values():
        if d["type"] == "turnout" and d["params"]["mode"] == "coil":
            loop.append({"id": f"loop_{d['sym']}", "source": d["id"], "call": f"{d['sym']}_update();", "label": f"{d['sym']}_update() · spoelpuls uit"})

    for d in devices.values():
        if d["type"] != "signal" or not d["params"]["interlock"]:
            continue
        s_ = d["sym"]
        ev_id = f"ev_{s_}_vergrendeling"
        events.append({"id": ev_id, "source": d["id"], "kind": "interlock", "edge": "interlock", "fn": f"{s_}_vergrendeling",
                       "pin": None, "isr": None, "steps": [
                           {"id": f"{ev_id}_c", "op": "interlock", "signal": d["id"], "conds": d["params"]["interlock"],
                            "then": [{"id": f"{ev_id}_ok", "op": "signal_apply", "target": d["id"], "mode": "gewenst"}],
                            "else": [{"id": f"{ev_id}_rood", "op": "signal_apply", "target": d["id"], "mode": "rood"}]}]})
        loop.append({"id": f"loop_{s_}", "source": d["id"], "call": f"{s_}_vergrendeling();", "label": f"{s_}_vergrendeling()"})

    for i, item in enumerate(loop):
        item["order"] = i + 1
    return {"board": board["id"], "devices": devices, "machines": machines, "events": events, "loop": loop, "symbols": sym, "bad_fields": bad}


def walk_steps(steps):
    for s in steps:
        yield s
        yield from walk_steps(s.get("then") or [])
        yield from walk_steps(s.get("else") or [])
