import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def created():
    ids = []
    yield ids
    for pid in ids:
        requests.delete(f"{API}/projects/{pid}")


def new_example(s, created, name="TEST_vb_iter2"):
    r = s.post(f"{API}/projects", json={"name": name, "board": "uno", "template": "voorbeeld"})
    assert r.status_code == 200
    p = r.json()
    created.append(p["id"])
    return p


def by_name(p, n):
    return next(b for b in p["blocks"] if b["name"] == n)


def build(s, p):
    r = s.post(f"{API}/build", json={k: p[k] for k in ("name", "board", "port", "blocks")})
    assert r.status_code == 200
    return r.json()


def msgs(b, level):
    return [i["msg"] for i in b["issues"] if i["level"] == level]


# Health + system check
class TestSystemCheck:
    def test_health(self, s):
        assert s.get(f"{API}/health").json() == {"service": True, "mongo": True}

    def test_system_check(self, s):
        d = s.get(f"{API}/system/check", timeout=90).json()
        st = {i["id"]: i["status"] for i in d["items"]}
        assert st == {"service": "ok", "mongo": "ok", "cli": "ok", "core": "ok", "servo": "ok", "drivers": "skip", "ports": "warning"}
        assert d["status"] == "warning" and d["ports"] == []
        ports = next(i for i in d["items"] if i["id"] == "ports")
        assert len(ports["fix"]) == 3


# Interlock codegen/flowchart
class TestInterlock:
    def test_interlock_codegen_flow(self, s, created):
        p = new_example(s, created)
        w1, s1 = by_name(p, "W1"), by_name(p, "S1")
        s1["config"]["interlock"] = [{"turnout": w1["id"], "state": "recht"}]
        b = build(s, p)
        code = b["code"]
        assert "void S1_vergrendeling() {" in code
        assert "W1_inStand(STAND_RECHT)" in code and "S1_toon(BEELD_ROOD)" in code
        loop = code[code.index("void loop()"):]
        assert "S1_vergrendeling();" in loop
        assert any(l["call"] == "S1_vergrendeling();" for l in b["loop"])
        assert "ev_S1_vergrendeling_c" in b["line_map"]
        assert b["ok"], msgs(b, "error")
        fc = b["flowchart"]
        flat = str(fc)
        assert "S1 vergrendeling" in flat and "ev_S1_vergrendeling_ok" in flat and "ev_S1_vergrendeling_rood" in flat
        assert "W1=recht (D7)" in flat

    def test_interlock_real_compile(self, s, created):
        p = new_example(s, created, "TEST_vb_interlock_compile")
        w1, s1 = by_name(p, "W1"), by_name(p, "S1")
        s1["config"]["interlock"] = [{"turnout": w1["id"], "state": "recht"}]
        r = s.put(f"{API}/projects/{p['id']}", json=p)
        assert r.status_code == 200
        g = s.get(f"{API}/projects/{p['id']}").json()
        assert by_name(g, "S1")["config"]["interlock"][0]["state"] == "recht"
        c = s.post(f"{API}/projects/{p['id']}/compile", json={"simulate": False}, timeout=200).json()
        assert c["success"] is True, c["log"][-10:]
        assert any("Sketch uses" in l for l in c["log"])

    def test_servo_interlock_real_compile(self, s, created):
        p = new_example(s, created, "TEST_vb_servo_il")
        w1, s1 = by_name(p, "W1"), by_name(p, "S1")
        w1["config"] = {"mode": "servo", "pin_servo": 7, "initial": "recht", "angle_recht": 80, "angle_afbuigend": 100}
        s1["config"]["aspects"] = 3
        s1["config"]["pin_geel"] = 13
        s1["config"]["interlock"] = [{"turnout": w1["id"], "state": "afbuigend"}]
        s.put(f"{API}/projects/{p['id']}", json=p)
        c = s.post(f"{API}/projects/{p['id']}/compile", json={"simulate": False}, timeout=200).json()
        assert c["success"] is True, c["log"][-15:]

    def test_validation_missing_turnout(self, s, created):
        p = new_example(s, created, "TEST_vb_val1")
        by_name(p, "S1")["config"]["interlock"] = [{"turnout": None, "state": "recht"}]
        b = build(s, p)
        assert any("vergrendeling 1 heeft geen (bestaand) wissel" in m for m in msgs(b, "error"))

    def test_validation_conflict(self, s, created):
        p = new_example(s, created, "TEST_vb_val2")
        w1 = by_name(p, "W1")
        by_name(p, "S1")["config"]["interlock"] = [{"turnout": w1["id"], "state": "recht"}, {"turnout": w1["id"], "state": "afbuigend"}]
        b = build(s, p)
        assert any("sein kan nooit groen worden" in m for m in msgs(b, "error"))

    def test_validation_blocks_warning(self, s, created):
        p = new_example(s, created, "TEST_vb_val3")
        w1, s1, b2 = by_name(p, "W1"), by_name(p, "S1"), by_name(p, "B4")
        s1["config"]["interlock"] = [{"turnout": w1["id"], "state": "recht"}]
        b2["config"]["on_occupied"] = [{"target": w1["id"], "state": "afbuigend"}, {"target": s1["id"], "state": "groen"}]
        b = build(s, p)
        assert any("vergrendeling houdt het sein op rood" in m for m in msgs(b, "warning")), msgs(b, "warning")
