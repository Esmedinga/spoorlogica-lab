from contextlib import contextmanager
from .boards import BOARDS, pin_label


class Emitter:
    def __init__(self):
        self.lines: list[str] = []
        self.map: dict[str, list[list[int]]] = {}

    def __call__(self, s: str = "", indent: int = 0):
        self.lines.append("  " * indent + s)

    @contextmanager
    def region(self, nid: str):
        start = len(self.lines) + 1
        yield
        end = len(self.lines)
        if end >= start:
            self.map.setdefault(nid, []).append([start, end])


def _pin_c(board, pin):
    if pin is None:
        return "255 /* ONTBREEKT */"
    lbl = pin_label(board, pin)
    return lbl if lbl.startswith("A") else str(pin)


def render_step(e: Emitter, s: dict, ir: dict, ind: int):
    dev = ir["devices"]
    with e.region(s["id"]):
        op = s["op"]
        if op == "turnout":
            t = dev[s["target"]]
            e(f"{t['sym']}_zet(STAND_{(s.get('state') or 'recht').upper()});", ind)
        elif op == "signal":
            t = dev[s["target"]]
            e(f"{t['sym']}_zet(BEELD_{(s.get('state') or 'rood').upper()});", ind)
        elif op == "relay":
            m = dev[s["machine"]]
            e(f"digitalWrite({m['sym']}_PIN_RELAIS, {'HIGH' if s['state'] == 'rijden' else 'LOW'});  // sectie {s['state']}", ind)
        elif op == "motor_stop":
            e(f"{dev[s['machine']]['sym']}_stop();", ind)
        elif op == "motor_run":
            e(f"{dev[s['machine']]['sym']}_rij({'true' if s['dir'] == 'B' else 'false'});  // richting {s['dir']}", ind)
        elif op == "set_state":
            m = dev[s["machine"]]["sym"]
            e(f"{m}_toestand = {m}_{s['state']};", ind)
        elif op == "start_timer":
            e(f"{dev[s['machine']]['sym']}_timerStart = millis();", ind)
        elif op == "signal_apply":
            t = dev[s["target"]]["sym"]
            e(f"{t}_toon({t}_gewenst);" if s["mode"] == "gewenst" else f"{t}_toon(BEELD_ROOD);  // vergrendeld", ind)
        elif op == "interlock":
            conds = " && ".join(f"{dev[c['turnout']]['sym']}_inStand(STAND_{c['state'].upper()})" for c in s["conds"])
            e(f"if ({conds}) {{", ind)
            for t in s.get("then") or []:
                render_step(e, t, ir, ind + 1)
            e("} else {", ind)
            for t in s.get("else") or []:
                render_step(e, t, ir, ind + 1)
            e("}", ind)
        elif op == "cond":
            m = dev[s["machine"]]["sym"]
            cond = f"{m}_toestand == {m}_{s['check_state']}"
            if s.get("timer"):
                cond += f" && millis() - {m}_timerStart >= {m}_WACHT_MS"
            e(f"if ({cond}) {{", ind)
            for t in s.get("then") or []:
                render_step(e, t, ir, ind + 1)
            e("}", ind)


def generate(project: dict, ir: dict) -> dict:
    board = BOARDS[ir["board"]]
    e = Emitter()
    type_order = {"turnout": 0, "signal": 1, "detector": 2, "station": 3, "shuttle": 4}
    devs = sorted(ir["devices"].values(), key=lambda d: type_order.get(d["type"], 9))
    uses_servo = any(d["type"] == "turnout" and d["params"]["mode"] == "servo" for d in devs)
    P = lambda p: _pin_c(board, p)  # noqa: E731

    with e.region("header"):
        e("// ==========================================================")
        e(f"// Spoorbouwer sketch — project: {project.get('name', 'naamloos')}")
        e(f"// Board: {board['name']} ({board['fqbn']})")
        e("// Automatisch gegenereerd uit de tussenrepresentatie (IR).")
        e("// Niet handmatig wijzigen: de flowchart is uit dezelfde IR afgeleid.")
        e("// Interrupts zetten alleen een vlag; alle logica draait in loop().")
        e("// ==========================================================")
        if uses_servo:
            e("#include <Servo.h>")
        e("")
        e("const uint8_t STAND_RECHT = 0;")
        e("const uint8_t STAND_AFBUIGEND = 1;")
        e("const uint8_t BEELD_ROOD = 0;")
        e("const uint8_t BEELD_GROEN = 1;")
        e("const uint8_t BEELD_GEEL = 2;")
        e("")

    for d in devs:
        s, p, pins = d["sym"], d["params"], d["pins"]
        with e.region(f"dev_{d['id']}"):
            if d["type"] == "turnout":
                e(f"// --- Wissel {d['name']} ({'spoel' if p['mode'] == 'coil' else 'servo'}) ---")
                e(f"uint8_t {s}_stand = STAND_{p['initial'].upper()};")
                if p["mode"] == "coil":
                    e(f"const uint8_t {s}_PIN_RECHT = {P(pins.get('recht'))};")
                    e(f"const uint8_t {s}_PIN_AF = {P(pins.get('afbuigend'))};")
                    e(f"const unsigned long {s}_PULS_MS = {p['pulse_ms']};")
                    e(f"bool {s}_pulsActief = false;")
                    e(f"unsigned long {s}_pulsStart = 0;")
                    e(f"void {s}_zet(uint8_t stand) {{")
                    e(f"digitalWrite({s}_PIN_RECHT, LOW);  // nooit beide spoelen tegelijk", 1)
                    e(f"digitalWrite({s}_PIN_AF, LOW);", 1)
                    e(f"{s}_stand = stand;", 1)
                    e(f"digitalWrite(stand == STAND_RECHT ? {s}_PIN_RECHT : {s}_PIN_AF, HIGH);", 1)
                    e(f"{s}_pulsStart = millis();", 1)
                    e(f"{s}_pulsActief = true;", 1)
                    e("}")
                    e(f"void {s}_update() {{")
                    e(f"if ({s}_pulsActief && millis() - {s}_pulsStart >= {s}_PULS_MS) {{", 1)
                    e(f"digitalWrite({s}_PIN_RECHT, LOW);", 2)
                    e(f"digitalWrite({s}_PIN_AF, LOW);", 2)
                    e(f"{s}_pulsActief = false;", 2)
                    e("}", 1)
                    e("}")
                    e(f"bool {s}_inStand(uint8_t stand) {{ return {s}_stand == stand && !{s}_pulsActief; }}")
                else:
                    e(f"Servo {s}_servo;")
                    e(f"const uint8_t {s}_PIN_SERVO = {P(pins.get('servo'))};")
                    e(f"const uint8_t {s}_HOEK_RECHT = {p['angle_recht']};")
                    e(f"const uint8_t {s}_HOEK_AF = {p['angle_afbuigend']};")
                    e(f"const unsigned long {s}_LOOPTIJD_MS = 600;  // aanname: servo staat na 600 ms in stand")
                    e(f"unsigned long {s}_sinds = 0;")
                    e(f"void {s}_zet(uint8_t stand) {{")
                    e(f"if (stand != {s}_stand) {s}_sinds = millis();", 1)
                    e(f"{s}_stand = stand;", 1)
                    e(f"{s}_servo.write(stand == STAND_RECHT ? {s}_HOEK_RECHT : {s}_HOEK_AF);", 1)
                    e("}")
                    e(f"bool {s}_inStand(uint8_t stand) {{ return {s}_stand == stand && millis() - {s}_sinds >= {s}_LOOPTIJD_MS; }}")
            elif d["type"] == "signal":
                e(f"// --- Sein {d['name']} ({p['aspects']}-lichts) ---")
                for role in pins:
                    e(f"const uint8_t {s}_PIN_{role.upper()} = {P(pins.get(role))};")
                if p["interlock"]:
                    cond = ", ".join(f"{ir['devices'][c['turnout']]['sym']}={c['state']}" for c in p["interlock"])
                    e(f"// vergrendeld: groen/geel alleen als {cond} (en klaar met omlopen)")
                    e(f"uint8_t {s}_beeld = 255;  // nog niets getoond")
                    e(f"uint8_t {s}_gewenst = BEELD_{p['initial'].upper()};")
                    e(f"void {s}_vergrendeling();")
                    e(f"void {s}_toon(uint8_t beeld) {{")
                    e(f"if (beeld == {s}_beeld) return;", 1)
                    e(f"{s}_beeld = beeld;", 1)
                    for role in pins:
                        e(f"digitalWrite({s}_PIN_{role.upper()}, beeld == BEELD_{role.upper()} ? HIGH : LOW);", 1)
                    e("}")
                    e(f"void {s}_zet(uint8_t beeld) {{")
                    e(f"{s}_gewenst = beeld;", 1)
                    e(f"{s}_vergrendeling();", 1)
                    e("}")
                else:
                    e(f"uint8_t {s}_beeld = BEELD_{p['initial'].upper()};")
                    e(f"void {s}_zet(uint8_t beeld) {{")
                    e(f"{s}_beeld = beeld;", 1)
                    for role in pins:
                        e(f"digitalWrite({s}_PIN_{role.upper()}, beeld == BEELD_{role.upper()} ? HIGH : LOW);", 1)
                    e("}")
            elif d["type"] == "detector":
                e(f"// --- Bezetmelder {d['name']} ({'interrupt' if p['input'] == 'interrupt' else 'polling'}) ---")
                e(f"const uint8_t {s}_PIN = {P(pins.get('ingang'))};")
                e(f"const unsigned long {s}_DENDER_MS = {p['debounce_ms']};")
                e(f"bool {s}_bezet = false;")
                e(f"unsigned long {s}_sinds = 0;")
                if p["input"] == "interrupt":
                    e(f"volatile bool {s}_flank = false;  // alleen door ISR gezet")
                    e(f"bool {s}_controle = false;")
                else:
                    e(f"bool {s}_kandidaat = false;")
                e(f"bool {s}_lees() {{ return digitalRead({s}_PIN) == {'LOW' if p['active_low'] else 'HIGH'}; }}")
            elif d["type"] == "station":
                e(f"// --- Stationstop {d['name']} ---")
                if "relais" in pins:
                    e(f"const uint8_t {s}_PIN_RELAIS = {P(pins.get('relais'))};")
                e(f"const unsigned long {s}_WACHT_MS = {p['dwell_ms']};")
                e(f"enum {{ {s}_WACHT, {s}_HALT, {s}_VERTREK }};")
                e(f"uint8_t {s}_toestand = {s}_WACHT;")
                e(f"unsigned long {s}_timerStart = 0;")
            elif d["type"] == "shuttle":
                e(f"// --- Pendeltraject {d['name']} ---")
                e(f"const uint8_t {s}_PIN_PWM = {P(pins.get('pwm'))};")
                e(f"const uint8_t {s}_PIN_RICHTING = {P(pins.get('richting'))};")
                e(f"const uint8_t {s}_SNELHEID = {max(0, min(255, p['speed']))};")
                e(f"const unsigned long {s}_WACHT_MS = {p['dwell_ms']};")
                e(f"enum {{ {s}_NAAR_B, {s}_WACHT_B, {s}_NAAR_A, {s}_WACHT_A }};")
                e(f"uint8_t {s}_toestand = {s}_NAAR_B;")
                e(f"unsigned long {s}_timerStart = 0;")
                e(f"void {s}_stop() {{ analogWrite({s}_PIN_PWM, 0); }}")
                e(f"void {s}_rij(bool naarB) {{")
                e(f"analogWrite({s}_PIN_PWM, 0);  // richting alleen wisselen bij stilstand", 1)
                e(f"digitalWrite({s}_PIN_RICHTING, naarB ? HIGH : LOW);", 1)
                e(f"analogWrite({s}_PIN_PWM, {s}_SNELHEID);", 1)
                e("}")
            e("")

    ev_by_src: dict[str, dict] = {}
    for ev in ir["events"]:
        ev_by_src.setdefault(ev["source"], {})[ev["edge"]] = ev

    for ev in ir["events"]:
        with e.region(ev["id"]):
            label = {"bezet": "melder wordt bezet", "vrij": "melder wordt vrij", "timer": "wachttijd-controle",
                     "interlock": "seinvergrendeling (elke cyclus)"}[ev["edge"]]
            e(f"// Event {ev['id']}: {label}")
            e(f"void {ev['fn']}() {{")
            if not ev["steps"]:
                e("// geen acties geconfigureerd", 1)
            for st in ev["steps"]:
                render_step(e, st, ir, 1)
            e("}")
            e("")

    for d in devs:
        if d["type"] != "detector":
            continue
        s, p = d["sym"], d["params"]
        evs = ev_by_src.get(d["id"], {})
        if p["input"] == "interrupt":
            with e.region(f"isr_{d['id']}"):
                e(f"// ISR {s}: kort houden — alleen vlag zetten")
                e(f"void {s}_isr() {{ {s}_flank = true; }}")
        with e.region(f"check_{d['id']}"):
            e(f"void {s}_check() {{")
            if p["input"] == "interrupt":
                e(f"if ({s}_flank) {{", 1)
                e("noInterrupts();", 2)
                e(f"{s}_flank = false;", 2)
                e("interrupts();", 2)
                e(f"{s}_controle = true;", 2)
                e(f"{s}_sinds = millis();  // ontdendervenster herstarten", 2)
                e("}", 1)
                e(f"if (!{s}_controle || millis() - {s}_sinds < {s}_DENDER_MS) return;", 1)
                e(f"{s}_controle = false;", 1)
                e(f"bool nu = {s}_lees();", 1)
            else:
                e(f"bool nu = {s}_lees();", 1)
                e(f"if (nu != {s}_kandidaat) {{ {s}_kandidaat = nu; {s}_sinds = millis(); return; }}", 1)
                e(f"if (millis() - {s}_sinds < {s}_DENDER_MS) return;", 1)
            e(f"if (nu == {s}_bezet) return;", 1)
            e(f"{s}_bezet = nu;", 1)
            e(f"if (nu) {evs['bezet']['fn'] if 'bezet' in evs else ''}(); else {evs['vrij']['fn'] if 'vrij' in evs else ''}();", 1)
            e("}")
            e("")

    with e.region("setup"):
        e("void setup() {")
        for d in devs:
            s, p, pins = d["sym"], d["params"], d["pins"]
            with e.region(f"setup_{d['id']}"):
                if d["type"] == "turnout":
                    if p["mode"] == "coil":
                        e(f"pinMode({s}_PIN_RECHT, OUTPUT);", 1)
                        e(f"pinMode({s}_PIN_AF, OUTPUT);", 1)
                        e(f"{s}_zet({s}_stand);  // beginstand, wissels na elkaar (piekstroom)", 1)
                        e(f"delay({s}_PULS_MS);", 1)
                        e(f"{s}_update();", 1)
                    else:
                        e(f"{s}_servo.attach({s}_PIN_SERVO);", 1)
                        e(f"{s}_zet({s}_stand);", 1)
                elif d["type"] == "signal":
                    for role in pins:
                        e(f"pinMode({s}_PIN_{role.upper()}, OUTPUT);", 1)
                    e(f"{s}_vergrendeling();" if p["interlock"] else f"{s}_zet({s}_beeld);", 1)
                elif d["type"] == "detector":
                    e(f"pinMode({s}_PIN, {'INPUT_PULLUP' if p['active_low'] else 'INPUT'});", 1)
                    e(f"{s}_bezet = {s}_lees();  // begintoestand zonder event", 1)
                    if p["input"] == "interrupt":
                        e(f"attachInterrupt(digitalPinToInterrupt({s}_PIN), {s}_isr, CHANGE);", 1)
                elif d["type"] == "station":
                    if "relais" in pins:
                        e(f"pinMode({s}_PIN_RELAIS, OUTPUT);", 1)
                        e(f"digitalWrite({s}_PIN_RELAIS, LOW);  // stopsectie stroomloos", 1)
                elif d["type"] == "shuttle":
                    e(f"pinMode({s}_PIN_PWM, OUTPUT);", 1)
                    e(f"pinMode({s}_PIN_RICHTING, OUTPUT);", 1)
                    e(f"{s}_rij(true);  // start richting B", 1)
        e("}")
        e("")

    with e.region("loop"):
        e("void loop() {")
        e("// vaste volgorde: bepaalt wie 'wint' bij gelijktijdige events", 1)
        for item in ir["loop"]:
            with e.region(item["id"]):
                e(f"{item['call']}  // {item['order']}", 1)
        e("}")

    return {"code": "\n".join(e.lines) + "\n", "line_map": e.map, "line_count": len(e.lines)}
