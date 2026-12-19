from .boards import BOARDS, pin_label


def _pins_text(board, d, roles=None):
    parts = []
    for role, pin in d["pins"].items():
        if roles and role not in roles:
            continue
        parts.append(f"{role} {pin_label(board, pin)}")
    return " · ".join(parts)


def _step_label(board, s, ir):
    dev = ir["devices"]
    op = s["op"]
    if op == "turnout":
        t = dev[s["target"]]
        st = s.get("state") or "?"
        if t["params"]["mode"] == "coil":
            role = "recht" if st == "recht" else "afbuigend"
            hw = f"{pin_label(board, t['pins'].get(role))} puls {t['params']['pulse_ms']}ms"
        else:
            hw = f"servo {pin_label(board, t['pins'].get('servo'))} → {t['params']['angle_' + ('recht' if st == 'recht' else 'afbuigend')]}°"
        return f"Wissel {t['name']} → {st}", hw
    if op == "signal":
        t = dev[s["target"]]
        st = s.get("state") or "?"
        if t["params"].get("interlock") and st != "rood":
            cond = ", ".join(f"{dev[c['turnout']]['name']}={c['state']}" for c in t["params"]["interlock"])
            return f"Sein {t['name']} → {st} (gevraagd)", f"alleen als {cond}"
        return f"Sein {t['name']} → {st}", f"{pin_label(board, t['pins'].get(st))} HIGH, rest LOW"
    m = dev.get(s.get("machine"), {})
    if op == "relay":
        return f"Relais {m['name']} → {s['state']}", f"{pin_label(board, m['pins'].get('relais'))} {'HIGH' if s['state'] == 'rijden' else 'LOW'}"
    if op == "motor_stop":
        return f"Motor {m['name']} stop", f"PWM {pin_label(board, m['pins'].get('pwm'))} = 0"
    if op == "motor_run":
        return f"Motor {m['name']} → richting {s['dir']}", f"DIR {pin_label(board, m['pins'].get('richting'))} {'HIGH' if s['dir'] == 'B' else 'LOW'} · PWM {pin_label(board, m['pins'].get('pwm'))} = {m['params']['speed']}"
    if op == "set_state":
        return f"{m['name']}.toestand = {s['state']}", "geheugen"
    if op == "start_timer":
        return f"Start wachttijd {m['name']}", f"{m['params']['dwell_ms']} ms (millis)"
    if op == "signal_apply":
        t = dev[s["target"]]
        if s["mode"] == "gewenst":
            return f"Sein {t['name']} → gewenst beeld", "toont rood/groen" + ("/geel" if "geel" in t["pins"] else "")
        return f"Sein {t['name']} → ROOD (vergrendeld)", f"{pin_label(board, t['pins'].get('rood'))} HIGH, rest LOW"
    if op == "interlock":
        parts = []
        for c in s["conds"]:
            w = dev[c["turnout"]]
            hw = pin_label(board, w["pins"].get("servo")) if w["params"]["mode"] == "servo" else pin_label(board, w["pins"].get(c["state"]))
            parts.append(f"{w['name']}={c['state']} ({hw})")
        return "Wissel(s) in stand en klaar?", " & ".join(parts)
    if op == "cond":
        txt = f"{m['name']} == {s['check_state']}?"
        if s.get("timer"):
            txt = f"{m['name']} == {s['check_state']} en wachttijd voorbij?"
        return txt, "voorwaarde"
    return op, ""


def build_flowchart(ir: dict, issues: list[dict]) -> dict:
    board = BOARDS[ir["board"]]
    dev = ir["devices"]
    warn_by_node: dict[str, list[str]] = {}
    for iss in issues:
        for nid in iss.get("nodes") or []:
            warn_by_node.setdefault(nid, []).append(iss["level"])

    lanes = []
    loop_nodes = [{"id": "loop", "shape": "start", "label": "loop() — vaste volgorde", "detail": "elke cyclus van boven naar beneden", "row": 0, "depth": 0, "code": "loop"}]
    edges = []
    prev = "loop"
    for i, item in enumerate(ir["loop"]):
        d = dev[item["source"]]
        detail = _pins_text(board, d) if d["type"] in ("detector", "turnout") else d["type"]
        loop_nodes.append({"id": item["id"], "shape": "process", "label": f"{item['order']}. {item['label']}", "detail": detail,
                           "row": i + 1, "depth": 0, "code": item["id"], "block": item["source"]})
        edges.append({"from": prev, "to": item["id"]})
        prev = item["id"]
    lanes.append({"id": "lane_loop", "title": "Hoofdlus", "kind": "loop", "nodes": loop_nodes, "edges": edges})

    for ev in ir["events"]:
        d = dev[ev["source"]]
        nodes, edges, row = [], [], 0
        if ev["kind"] == "interrupt":
            nodes.append({"id": f"{ev['id']}__isr", "shape": "interrupt", "label": f"ISR {d['sym']}_isr()",
                          "detail": f"{pin_label(board, ev['pin'])} · {ev['isr'] or 'GEEN INT-PIN'} · CHANGE → vlag", "row": row, "depth": 0,
                          "code": f"isr_{d['id']}", "block": d["id"]})
            row += 1
            nodes.append({"id": f"{ev['id']}__check", "shape": "process", "label": f"loop: {d['sym']}_check()",
                          "detail": f"ontdender {ev['debounce_ms']}ms · lees {pin_label(board, ev['pin'])} ({'LOW' if ev['active_low'] else 'HIGH'} = bezet)",
                          "row": row, "depth": 0, "code": f"check_{d['id']}", "block": d["id"]})
            edges.append({"from": nodes[0]["id"], "to": nodes[1]["id"], "label": "vlag"})
        elif ev["kind"] == "poll":
            nodes.append({"id": f"{ev['id']}__check", "shape": "poll", "label": f"Polling {d['sym']}_check()",
                          "detail": f"lees {pin_label(board, ev['pin'])} elke cyclus · ontdender {ev['debounce_ms']}ms",
                          "row": row, "depth": 0, "code": f"check_{d['id']}", "block": d["id"]})
        elif ev["kind"] == "interlock":
            nodes.append({"id": f"{ev['id']}__loop", "shape": "timer", "label": f"loop: {d['sym']}_vergrendeling()",
                          "detail": f"elke cyclus · ook direct na {d['sym']}_zet()", "row": row, "depth": 0,
                          "code": ev["id"], "block": d["id"]})
        else:
            nodes.append({"id": f"{ev['id']}__timer", "shape": "timer", "label": f"Timer {d['sym']}_timerCheck()",
                          "detail": f"wachttijd {ev.get('dwell_ms', 0)} ms · elke cyclus", "row": row, "depth": 0,
                          "code": ev["id"], "block": d["id"]})
        last = nodes[-1]["id"]
        if ev["kind"] not in ("timer", "interlock"):
            row += 1
            eid = f"{ev['id']}__edge"
            nodes.append({"id": eid, "shape": "event", "label": f"Flank: {ev['edge']}", "detail": f"{ev['fn']}()", "row": row, "depth": 0,
                          "code": ev["id"], "block": d["id"]})
            edges.append({"from": last, "to": eid, "label": "gewijzigd"})
            last = eid
        end_id = f"{ev['id']}__end"
        pending: list[tuple[str, str | None]] = [(last, None)]

        def place(steps, depth):
            nonlocal row, pending
            for s in steps:
                row += 1
                label, detail = _step_label(board, s, ir)
                shape = "decision" if s["op"] in ("cond", "interlock") else "action"
                nodes.append({"id": s["id"], "shape": shape, "label": label, "detail": detail, "row": row, "depth": depth,
                              "code": s["id"], "block": s.get("target") or s.get("machine") or s.get("signal"), "warn": warn_by_node.get(s["id"], [])})
                for src, lbl in pending:
                    edges.append({"from": src, "to": s["id"], "label": lbl})
                if s["op"] in ("cond", "interlock"):
                    pending = [(s["id"], "ja")]
                    then_before = len(nodes)
                    place(s.get("then") or [], depth + 1)
                    tail = nodes[-1]["id"] if len(nodes) > then_before else None
                    if s.get("else"):
                        pending = [(s["id"], "nee")]
                        else_before = len(nodes)
                        place(s["else"], depth + 1)
                        tail2 = nodes[-1]["id"] if len(nodes) > else_before else None
                        pending = [(t_, None) for t_ in (tail, tail2) if t_]
                    else:
                        pending = ([(tail, None)] if tail else []) + [(s["id"], "nee")]
                else:
                    pending = [(s["id"], None)]

        place(ev["steps"], 0)
        row += 1
        nodes.append({"id": end_id, "shape": "end", "label": "einde → terug naar loop()" if ev["steps"] else "einde (geen acties)",
                      "detail": "", "row": row, "depth": 0, "code": ev["id"], "warn": [] if ev["steps"] else ["warning"]})
        for src, lbl in pending:
            edges.append({"from": src, "to": end_id, "label": lbl})
        title = {"bezet": f"{d['name']} bezet", "vrij": f"{d['name']} vrij", "timer": f"{d['name']} wachttijd",
                 "interlock": f"{d['name']} vergrendeling"}[ev["edge"]]
        lanes.append({"id": f"lane_{ev['id']}", "title": title, "kind": ev["kind"], "nodes": nodes, "edges": edges, "event": ev["id"]})

    for lane in lanes:
        for n in lane["nodes"]:
            n.setdefault("warn", warn_by_node.get(n["id"], []))
            if not n["warn"] and n.get("code") in warn_by_node:
                n["warn"] = warn_by_node[n["code"]]
    return {"lanes": lanes}
