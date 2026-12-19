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


@pytest.fixture(scope="module")
def example(s, created):
    r = s.post(f"{API}/projects", json={"name": "TEST_voorbeeld", "board": "uno", "template": "voorbeeld"})
    assert r.status_code == 200
    p = r.json()
    created.append(p["id"])
    return p


def blk(name, type_, cfg):
    return {"id": str(uuid.uuid4()), "type": type_, "name": name, "config": cfg}


def codes(build, level="error"):
    return [i["code"] for i in build["issues"] if i["level"] == level]


# Meta endpoints
class TestMeta:
    def test_root(self, s):
        assert s.get(f"{API}/").json()["status"] == "ok"

    def test_boards(self, s):
        b = s.get(f"{API}/boards").json()
        ids = {x["id"] for x in b}
        assert ids == {"uno", "mega"}
        uno = next(x for x in b if x["id"] == "uno")
        assert len(uno["pins"]) == 20

    def test_toolchain_present(self, s):
        t = s.get(f"{API}/toolchain").json()
        assert t["cli"] is True and t["avr_core"] is True and t["hint"] is None

    def test_ports_empty(self, s):
        assert s.get(f"{API}/ports").json() == {"ports": []}

    def test_scenarios(self, s):
        ids = {x["id"] for x in s.get(f"{API}/scenarios").json()}
        assert ids == {"ok", "kabel_los", "verkeerd_board", "poort_weg", "toolchain", "te_groot"}


# Project CRUD
class TestProjects:
    def test_example_template(self, s, example):
        names = [b["name"] for b in example["blocks"]]
        assert names == ["W1", "S1", "B1", "B2", "B3", "B4", "Station", "Pendel"]
        r = s.post(f"{API}/build", json=example).json()
        assert r["ok"] is True and r["counts"]["error"] == 0, r["issues"]
        assert "void setup()" in r["code"] and "void loop()" in r["code"]

    def test_crud(self, s, created):
        r = s.post(f"{API}/projects", json={"name": "TEST_leeg", "board": "mega", "template": "leeg"})
        p = r.json()
        created.append(p["id"])
        assert p["blocks"] == [] and p["board"] == "mega"
        g = s.get(f"{API}/projects/{p['id']}").json()
        assert g["name"] == "TEST_leeg"
        assert any(x["id"] == p["id"] for x in s.get(f"{API}/projects").json())
        p["name"] = "TEST_leeg2"
        p["blocks"] = [blk("W9", "turnout", {"mode": "coil", "pin_recht": 7, "pin_afbuigend": 8})]
        u = s.put(f"{API}/projects/{p['id']}", json=p)
        assert u.status_code == 200
        g = s.get(f"{API}/projects/{p['id']}").json()
        assert g["name"] == "TEST_leeg2" and len(g["blocks"]) == 1
        d = s.delete(f"{API}/projects/{p['id']}")
        assert d.status_code == 200
        assert s.get(f"{API}/projects/{p['id']}").status_code == 404

    def test_404(self, s):
        assert s.get(f"{API}/projects/nope").status_code == 404
        assert s.put(f"{API}/projects/nope", json={"name": "x"}).status_code == 404

    def test_invalid_board(self, s):
        assert s.post(f"{API}/projects", json={"name": "TEST_x", "board": "nano"}).status_code == 422


# Validation rules
class TestValidation:
    def build(self, s, blocks, board="uno"):
        r = s.post(f"{API}/build", json={"name": "TEST", "board": board, "blocks": blocks})
        assert r.status_code == 200, r.text
        return r.json()

    def test_dup_pin(self, s):
        r = self.build(s, [blk("W1", "turnout", {"mode": "coil", "pin_recht": 7, "pin_afbuigend": 8}),
                           blk("S1", "signal", {"aspects": 2, "pin_rood": 7, "pin_groen": 9})])
        assert "pin_dup" in codes(r) and any("dubbel gebruikt" in i["msg"] for i in r["issues"])

    def test_interrupt_pin(self, s):
        r = self.build(s, [blk("B1", "detector", {"input": "interrupt", "pin": 4})])
        assert "int_pin" in codes(r)

    def test_pin_range(self, s):
        r = self.build(s, [blk("B1", "detector", {"input": "poll", "pin": 30})])
        assert "pin_range" in codes(r) and any("bestaat niet" in i["msg"] for i in r["issues"])
        r2 = self.build(s, [blk("B1", "detector", {"input": "poll", "pin": 30})], board="mega")
        assert "pin_range" not in codes(r2)

    def test_station_incomplete(self, s):
        r = self.build(s, [blk("S1", "signal", {"aspects": 2, "pin_rood": 9, "pin_groen": 10}),
                           blk("ST", "station", {"detector": None, "signal": None, "dwell_ms": 1000})])
        assert "station_incomplete" in codes(r)

    def test_conflict_same_event(self, s):
        w = blk("W1", "turnout", {"mode": "coil", "pin_recht": 7, "pin_afbuigend": 8})
        d = blk("B1", "detector", {"input": "poll", "pin": 4, "on_occupied": [{"target": w["id"], "state": "recht"}, {"target": w["id"], "state": "afbuigend"}]})
        r = self.build(s, [w, d])
        assert "conflict_same_event" in codes(r)

    def test_geel_on_2_lichts(self, s):
        sg = blk("S1", "signal", {"aspects": 2, "pin_rood": 9, "pin_groen": 10})
        d = blk("B1", "detector", {"input": "poll", "pin": 4, "on_occupied": [{"target": sg["id"], "state": "geel"}]})
        r = self.build(s, [sg, d])
        assert "action_state" in codes(r)

    def test_signal_initial_geel_on_2_lichts(self, s):
        # initial 'geel' left over after switching 3 -> 2 lichts
        r = self.build(s, [blk("S1", "signal", {"aspects": 2, "pin_rood": 9, "pin_groen": 10, "initial": "geel"})])
        assert r["ok"] is False or "geel" not in r["code"], "2-lichts sein met beginbeeld geel genereert ongeldige code zonder fout"

    def test_malformed_number_no_500(self, s):
        r = s.post(f"{API}/build", json={"name": "T", "board": "uno", "blocks": [blk("W1", "turnout", {"pulse_ms": "abc"})]})
        assert r.status_code != 500


# Compile / upload
class TestRuns:
    def test_real_compile_ok(self, s, example):
        r = s.post(f"{API}/projects/{example['id']}/compile", json={"simulate": False}, timeout=200).json()
        assert r["success"] is True and any("Sketch uses" in l for l in r["log"]), r["log"][-5:]

    def test_upload_no_port(self, s, example):
        r = s.post(f"{API}/projects/{example['id']}/upload", json={"simulate": True}).json()
        assert r["success"] is False and "Geen COM-poort gekozen" in r["log"][0]

    def test_sim_ok(self, s, example):
        c = s.post(f"{API}/projects/{example['id']}/compile", json={"simulate": True, "scenario": "ok", "port": "SIM-COM9"}).json()
        assert c["success"] and c["simulated"] and all("SIMULATIE" in l for l in c["log"])
        u = s.post(f"{API}/projects/{example['id']}/upload", json={"simulate": True, "scenario": "ok", "port": "SIM-COM9"}).json()
        assert u["success"]

    @pytest.mark.parametrize("sc", ["kabel_los", "verkeerd_board", "poort_weg", "toolchain", "te_groot"])
    def test_sim_failures(self, s, example, sc):
        u = s.post(f"{API}/projects/{example['id']}/upload", json={"simulate": True, "scenario": sc, "port": "SIM-COM9"}).json()
        assert u["success"] is False and len(u["hints"]) > 0 and u["scenario"] == sc

    def test_real_upload_missing_port(self, s, example):
        u = s.post(f"{API}/projects/{example['id']}/upload", json={"simulate": False, "port": "COM3"}).json()
        assert u["success"] is False and "niet (meer) aanwezig" in u["log"][0]

    def test_blocked_on_errors(self, s, created):
        p = s.post(f"{API}/projects", json={"name": "TEST_err", "board": "uno"}).json()
        created.append(p["id"])
        p["blocks"] = [blk("B1", "detector", {"input": "interrupt", "pin": 4})]
        s.put(f"{API}/projects/{p['id']}", json=p)
        c = s.post(f"{API}/projects/{p['id']}/compile", json={"simulate": True}).json()
        assert c["success"] is False and "geblokkeerd" in c["log"][0]

    def test_runs_history(self, s, example):
        runs = s.get(f"{API}/projects/{example['id']}/runs").json()
        assert len(runs) >= 5 and all("_id" not in r for r in runs)
        assert runs[0]["created_at"] >= runs[-1]["created_at"]
