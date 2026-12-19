import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel
from starlette.middleware.cors import CORSMiddleware

from railcore.boards import BOARDS, public_boards
from railcore.codegen import generate
from railcore.flowchart import build_flowchart
from railcore.ir import build_ir
from railcore import toolchain as tc
from railcore.validate import validate

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

client = AsyncIOMotorClient(os.environ["MONGO_URL"], serverSelectionTimeoutMS=5000)
db = client[os.environ["DB_NAME"]]
log = logging.getLogger("spoorbouwer")

INDEXES: dict[str, list[IndexModel]] = {
    "projects": [IndexModel([("id", ASCENDING)], name="id", unique=True), IndexModel([("updated_at", DESCENDING)], name="updated_desc")],
    "runs": [IndexModel([("id", ASCENDING)], name="id", unique=True),
             IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="project_created")],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                log.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)


app = FastAPI(title="Spoorbouwer")
api = APIRouter(prefix="/api")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Block(BaseModel):
    id: str
    type: Literal["turnout", "signal", "detector", "station", "shuttle"]
    name: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class ProjectIn(BaseModel):
    name: str = "Nieuw project"
    board: Literal["uno", "mega"] = "uno"
    port: Optional[str] = None
    blocks: list[Block] = Field(default_factory=list)


class ProjectCreate(BaseModel):
    name: str = "Nieuw project"
    board: Literal["uno", "mega"] = "uno"
    template: Literal["leeg", "voorbeeld"] = "leeg"


class Project(ProjectIn):
    id: str
    created_at: str
    updated_at: str


class RunRequest(BaseModel):
    port: Optional[str] = None
    simulate: bool = False
    scenario: str = "ok"


def example_blocks() -> list[dict]:
    ids = {k: str(uuid.uuid4()) for k in ("w1", "s1", "b1", "b2", "b3", "b4", "st1", "p1")}
    return [
        {"id": ids["w1"], "type": "turnout", "name": "W1", "config": {"mode": "coil", "pin_recht": 7, "pin_afbuigend": 8, "pulse_ms": 250, "initial": "recht"}},
        {"id": ids["s1"], "type": "signal", "name": "S1", "config": {"aspects": 2, "pin_rood": 9, "pin_groen": 10, "initial": "rood"}},
        {"id": ids["b1"], "type": "detector", "name": "B1", "config": {"input": "interrupt", "pin": 2, "active_low": True, "debounce_ms": 50,
                                                                       "on_occupied": [{"target": ids["w1"], "state": "afbuigend"}],
                                                                       "on_free": [{"target": ids["w1"], "state": "recht"}]}},
        {"id": ids["b2"], "type": "detector", "name": "B2", "config": {"input": "poll", "pin": 4, "active_low": True, "debounce_ms": 50}},
        {"id": ids["b3"], "type": "detector", "name": "B3", "config": {"input": "interrupt", "pin": 3, "active_low": True, "debounce_ms": 50}},
        {"id": ids["b4"], "type": "detector", "name": "B4", "config": {"input": "poll", "pin": 12, "active_low": True, "debounce_ms": 50}},
        {"id": ids["st1"], "type": "station", "name": "Station", "config": {"detector": ids["b2"], "signal": ids["s1"], "dwell_ms": 8000, "pin_relais": 11}},
        {"id": ids["p1"], "type": "shuttle", "name": "Pendel", "config": {"pin_pwm": 5, "pin_richting": 6, "detector_a": ids["b3"], "detector_b": ids["b4"], "speed": 150, "dwell_ms": 5000}},
    ]


def build_all(project: dict) -> dict:
    ir = build_ir(project)
    issues, pin_map, mem = validate(project, ir)
    gen = generate(project, ir)
    flow = build_flowchart(ir, issues)
    counts = {lvl: sum(1 for i in issues if i["level"] == lvl) for lvl in ("error", "warning", "info")}
    return {"code": gen["code"], "line_map": gen["line_map"], "flowchart": flow, "issues": issues, "pin_map": pin_map,
            "memory": mem, "counts": counts, "ok": counts["error"] == 0,
            "loop": ir["loop"], "symbols": ir["symbols"]}


async def get_project_or_404(pid: str) -> dict:
    doc = await db.projects.find_one({"id": pid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Project niet gevonden")
    return doc


@api.get("/")
async def root():
    return {"app": "Spoorbouwer", "status": "ok"}


@api.get("/health")
async def health():
    try:
        await client.admin.command("ping")
        mongo = True
    except Exception:
        mongo = False
    return {"service": True, "mongo": mongo}


@api.get("/system/check")
async def system_check():
    return await tc.system_check((await health())["mongo"])


@api.get("/boards")
async def boards():
    return public_boards()


@api.get("/projects", response_model=list[Project])
async def list_projects():
    docs = await db.projects.find({}, {"_id": 0}).sort("updated_at", -1).to_list(500)
    return [Project(**d) for d in docs]


@api.post("/projects", response_model=Project)
async def create_project(body: ProjectCreate):
    ts = now()
    blocks = example_blocks() if body.template == "voorbeeld" else []
    p = Project(id=str(uuid.uuid4()), name=body.name.strip() or "Nieuw project", board=body.board, blocks=blocks, created_at=ts, updated_at=ts)
    await db.projects.insert_one(p.model_dump())
    return p


@api.get("/projects/{pid}", response_model=Project)
async def get_project(pid: str):
    return Project(**(await get_project_or_404(pid)))


@api.put("/projects/{pid}", response_model=Project)
async def update_project(pid: str, body: ProjectIn):
    doc = await get_project_or_404(pid)
    upd = body.model_dump()
    upd["name"] = upd["name"].strip() or "Nieuw project"
    upd["updated_at"] = now()
    await db.projects.update_one({"id": pid}, {"$set": upd})
    return Project(**{**doc, **upd})


@api.delete("/projects/{pid}")
async def delete_project(pid: str):
    await get_project_or_404(pid)
    await db.projects.delete_one({"id": pid})
    await db.runs.delete_many({"project_id": pid})
    return {"deleted": pid}


@api.post("/build")
async def build(body: ProjectIn):
    return build_all(body.model_dump())


@api.get("/toolchain")
async def toolchain():
    return await tc.toolchain_status()


@api.get("/ports")
async def ports():
    return {"ports": await tc.list_ports()}


@api.get("/scenarios")
async def scenarios():
    return [{"id": k, "label": v} for k, v in tc.SIM_SCENARIOS.items()]


async def save_run(pid: str, kind: str, req: RunRequest, result: dict) -> dict:
    run = {"id": str(uuid.uuid4()), "project_id": pid, "kind": kind, "simulated": req.simulate,
           "scenario": req.scenario if req.simulate else None, "port": req.port, "success": result["success"],
           "log": result["log"], "hints": result.get("hints", []), "size": result.get("size"), "created_at": now()}
    await db.runs.insert_one(dict(run))
    return run


def blocked(built: dict) -> dict:
    errs = [i["msg"] for i in built["issues"] if i["level"] == "error"]
    return {"success": False, "log": ["Validatie mislukt — compileren/uploaden geblokkeerd:"] + [f"  ✗ {m}" for m in errs],
            "hints": ["Los eerst alle fouten in het rechterpaneel op."], "size": None}


async def real_compile(project: dict, built: dict, board: dict) -> tuple[dict, Any]:
    cli = tc.cli_path()
    if not cli:
        st = await tc.toolchain_status()
        return {"success": False, "log": ["Arduino CLI niet gevonden op deze machine."], "hints": [st["hint"]], "size": None}, None
    sketch = tc.write_sketch(f"spoor_{project['name']}", built["code"])
    code, out = await tc.run_cmd([cli, "compile", "--fqbn", board["fqbn"], str(sketch)], 180)
    lines = [f"$ arduino-cli compile --fqbn {board['fqbn']} {sketch}"] + out.splitlines()
    res = {"success": code == 0, "log": lines, "hints": tc.hints_for(out, tc.COMPILE_HINTS) if code else [], "size": tc.parse_size(out)}
    return res, sketch


@api.post("/projects/{pid}/compile")
async def compile_project(pid: str, req: RunRequest):
    project = await get_project_or_404(pid)
    built = build_all(project)
    board = BOARDS[project["board"]]
    if not built["ok"]:
        result = blocked(built)
    elif req.simulate:
        result = tc.simulate("compile", req.scenario, board, req.port, built["memory"])
    else:
        result, _ = await real_compile(project, built, board)
    return await save_run(pid, "compile", req, result)


@api.post("/projects/{pid}/upload")
async def upload_project(pid: str, req: RunRequest):
    project = await get_project_or_404(pid)
    built = build_all(project)
    board = BOARDS[project["board"]]
    if not req.port:
        result = {"success": False, "log": ["Geen COM-poort gekozen."], "hints": ["Kies een poort in de werkbalk of ververs de poortlijst."], "size": None}
    elif not built["ok"]:
        result = blocked(built)
    elif req.simulate:
        result = tc.simulate("upload", req.scenario, board, req.port, built["memory"])
    else:
        present = await tc.list_ports()
        match = next((p for p in present if p["port"] == req.port), None)
        if not match:
            result = {"success": False, "log": [f"Poort {req.port} is niet (meer) aanwezig."], "hints": ["Kabel aangesloten? Ververs de poortlijst en kies opnieuw."], "size": None}
        elif match.get("detected_board") and match["detected_board"] != board["id"]:
            result = {"success": False, "log": [f"Op {req.port} is een {BOARDS[match['detected_board']]['name']} gedetecteerd, project staat op {board['name']}."],
                      "hints": ["Verkeerde board-keuze: pas het board in het project aan of kies de juiste poort."], "size": None}
        else:
            result, sketch = await real_compile(project, built, board)
            if result["success"]:
                cli = tc.cli_path()
                code, out = await tc.run_cmd([cli, "upload", "-p", req.port, "--fqbn", board["fqbn"], str(sketch)], 120)
                result["log"] += [f"$ arduino-cli upload -p {req.port} --fqbn {board['fqbn']}"] + out.splitlines()
                result["success"] = code == 0
                if code:
                    result["hints"] = tc.hints_for(out, tc.UPLOAD_HINTS)
                    still = await tc.list_ports()
                    if not any(p["port"] == req.port for p in still):
                        result["hints"].insert(0, "Poort is tijdens de upload verdwenen — USB-kabel los? Sluit opnieuw aan en upload nogmaals.")
                        result["port_lost"] = True
    return await save_run(pid, "upload", req, result)


@api.get("/projects/{pid}/runs")
async def list_runs(pid: str):
    return await db.runs.find({"project_id": pid}, {"_id": 0}).sort("created_at", -1).to_list(50)


app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    await ensure_indexes()


@app.on_event("shutdown")
async def shutdown():
    client.close()
