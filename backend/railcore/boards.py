BOARDS = {
    "uno": {
        "id": "uno",
        "name": "Arduino Uno",
        "fqbn": "arduino:avr:uno",
        "digital": list(range(0, 14)),
        "analog": {f"A{i}": 14 + i for i in range(6)},
        "interrupt": {2: "INT0", 3: "INT1"},
        "pwm": [3, 5, 6, 9, 10, 11],
        "serial": [0, 1],
        "servo_blocks_pwm": [9, 10],
        "flash": 32256,
        "sram": 2048,
        "usb_ids": ["2341:0043", "2341:0001", "2341:0243", "2A03:0043"],
    },
    "mega": {
        "id": "mega",
        "name": "Arduino Mega 2560",
        "fqbn": "arduino:avr:mega",
        "digital": list(range(0, 54)),
        "analog": {f"A{i}": 54 + i for i in range(16)},
        "interrupt": {2: "INT4", 3: "INT5", 18: "INT3", 19: "INT2", 20: "INT1", 21: "INT0"},
        "pwm": list(range(2, 14)) + [44, 45, 46],
        "serial": [0, 1],
        "servo_blocks_pwm": [44, 45, 46],
        "flash": 253952,
        "sram": 8192,
        "usb_ids": ["2341:0042", "2341:0010", "2341:0242", "2A03:0042", "2A03:0010"],
    },
}

CLONE_IDS = {"1A86:7523": "CH340 (kloon)", "0403:6001": "FTDI (kloon)", "10C4:EA60": "CP210x (kloon)"}


def all_pins(board: dict) -> list[int]:
    return board["digital"] + list(board["analog"].values())


def pin_label(board: dict, pin) -> str:
    if pin is None:
        return "—"
    for name, num in board["analog"].items():
        if num == pin:
            return f"{name}"
    return f"D{pin}"


def pin_options(board: dict) -> list[dict]:
    out = []
    for p in all_pins(board):
        tags = []
        if p in board["interrupt"]:
            tags.append(board["interrupt"][p])
        if p in board["pwm"]:
            tags.append("PWM")
        if p in board["serial"]:
            tags.append("Serial")
        out.append({"pin": p, "label": pin_label(board, p), "tags": tags,
                    "interrupt": p in board["interrupt"], "pwm": p in board["pwm"]})
    return out


def public_boards() -> list[dict]:
    return [{"id": b["id"], "name": b["name"], "fqbn": b["fqbn"], "flash": b["flash"], "sram": b["sram"],
             "pins": pin_options(b)} for b in BOARDS.values()]


def identify_usb(vid_pid: str) -> str | None:
    key = (vid_pid or "").upper()
    for bid, b in BOARDS.items():
        if key in b["usb_ids"]:
            return bid
    return None
