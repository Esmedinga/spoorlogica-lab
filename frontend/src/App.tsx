import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { Toaster, toast } from "sonner";
import "./App.css";
import { api } from "./spoor/api";
import { Block, BlockType, BoardInfo, BuildResult, FlowNode, Port, Project, Run, Toolchain } from "./spoor/types";
import { newBlock } from "./spoor/blockMeta";
import Toolbar from "./spoor/Toolbar";
import LeftPanel from "./spoor/LeftPanel";
import Canvas from "./spoor/Canvas";
import RightPanel from "./spoor/RightPanel";
import CodeView from "./spoor/CodeView";
import Flowchart from "./spoor/Flowchart";
import LogView from "./spoor/LogView";
import { SIM_PORT } from "./spoor/Toolbar";
import SystemCheckDialog from "./spoor/SystemCheckDialog";
import { SystemCheck } from "./spoor/types";

type Tab = "split" | "code" | "flow" | "log";
const LAST_KEY = "spoorbouwer:last-project";
const CHECK_KEY = "spoorbouwer:check-only-problems";

function errMsg(e: any): string {
  return e?.response?.data?.detail || e?.message || "Onbekende fout";
}

export default function App() {
  const [boards, setBoards] = useState<BoardInfo[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState<Project | null>(null);
  const [dirty, setDirty] = useState(false);
  const [build, setBuild] = useState<BuildResult | null>(null);
  const [selectedBlock, setSelectedBlock] = useState<string | null>(null);
  const [selectedCode, setSelectedCode] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("split");
  const [ports, setPorts] = useState<Port[]>([]);
  const [toolchain, setToolchain] = useState<Toolchain | null>(null);
  const [simulate, setSimulate] = useState(false);
  const [scenario, setScenario] = useState("ok");
  const [scenarios, setScenarios] = useState<{ id: string; label: string }[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [currentRun, setCurrentRun] = useState<Run | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const buildSeq = useRef(0);
  const [check, setCheck] = useState<SystemCheck | null>(null);
  const [checkLoading, setCheckLoading] = useState(false);
  const [showCheck, setShowCheck] = useState(false);
  const [onlyProblems, setOnlyProblems] = useState(localStorage.getItem(CHECK_KEY) === "1");

  const runCheck = useCallback(async () => {
    setCheckLoading(true);
    try {
      const c = await api.systemCheck();
      setCheck(c);
      setPorts(c.ports);
      return c;
    } catch (e) {
      const c: SystemCheck = {
        status: "error",
        ports: [],
        items: [{ id: "service", label: "Lokale service", status: "error", detail: `Service niet bereikbaar: ${errMsg(e)}`, fix: ["Start Spoorbouwer opnieuw.", "Bekijk %APPDATA%\\Spoorbouwer\\service.log."] }],
      };
      setCheck(c);
      return c;
    } finally {
      setCheckLoading(false);
    }
  }, []);

  useEffect(() => {
    const only = localStorage.getItem(CHECK_KEY) === "1";
    if (!only) setShowCheck(true);
    runCheck().then((c) => only && c.status !== "ok" && setShowCheck(true));
  }, [runCheck]);

  const refreshPorts = useCallback(() => api.ports().then(setPorts).catch(() => setPorts([])), []);

  const openProject = useCallback(async (id: string) => {
    try {
      const p = await api.getProject(id);
      setProject(p);
      setDirty(false);
      setSelectedBlock(null);
      setSelectedCode(null);
      setCurrentRun(null);
      localStorage.setItem(LAST_KEY, id);
      api.runs(id).then(setRuns);
    } catch (e) {
      toast.error(`Openen mislukt: ${errMsg(e)}`);
    }
  }, []);

  useEffect(() => {
    api.boards().then(setBoards);
    api.scenarios().then(setScenarios);
    api.toolchain().then(setToolchain).catch(() => setToolchain(null));
    refreshPorts();
    api.projects().then((list) => {
      setProjects(list);
      const last = localStorage.getItem(LAST_KEY);
      const pick = list.find((p) => p.id === last) || list[0];
      if (pick) openProject(pick.id!);
    });
  }, [openProject, refreshPorts]);

  useEffect(() => {
    const t = setInterval(() => !busy && refreshPorts(), 5000);
    return () => clearInterval(t);
  }, [busy, refreshPorts]);

  useEffect(() => {
    if (!project) return;
    const seq = ++buildSeq.current;
    const t = setTimeout(() => {
      api.build(project).then((r) => seq === buildSeq.current && setBuild(r)).catch((e) => toast.error(`Genereren mislukt: ${errMsg(e)}`));
    }, 300);
    return () => clearTimeout(t);
  }, [project]);

  const patch = (p: Partial<Project>) => {
    setProject((cur) => (cur ? { ...cur, ...p } : cur));
    setDirty(true);
  };

  const save = useCallback(async (): Promise<Project | null> => {
    if (!project) return null;
    try {
      const saved = await api.saveProject({ ...project, port: project.port === SIM_PORT ? null : project.port });
      setDirty(false);
      setProjects((list) => [saved, ...list.filter((x) => x.id !== saved.id)]);
      toast.success("Project opgeslagen");
      return saved;
    } catch (e) {
      toast.error(`Opslaan mislukt: ${errMsg(e)}`);
      return null;
    }
  }, [project]);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        if (dirty) save();
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [dirty, save]);

  const create = async (name: string, board: string, template: string) => {
    try {
      const p = await api.createProject(name, board, template);
      setProjects((l) => [p, ...l]);
      openProject(p.id!);
      toast.success(`Project "${p.name}" aangemaakt`);
    } catch (e) {
      toast.error(errMsg(e));
    }
  };

  const remove = async (id: string) => {
    try {
      await api.deleteProject(id);
    } catch (e) {
      toast.error(`Verwijderen mislukt: ${errMsg(e)}`);
      return;
    }
    setProjects((l) => l.filter((p) => p.id !== id));
    if (project?.id === id) {
      setProject(null);
      setBuild(null);
      setDirty(false);
      localStorage.removeItem(LAST_KEY);
    }
  };

  const guardedOpen = (id: string) => {
    if (id === project?.id) return;
    if (dirty && !window.confirm("Er zijn niet-opgeslagen wijzigingen. Toch een ander project openen?")) return;
    openProject(id);
  };

  const toggleSimulate = (v: boolean) => {
    setSimulate(v);
    if (!v && project?.port === SIM_PORT) setProject({ ...project, port: null });
  };

  const addBlock = (type: BlockType, index?: number) => {
    if (!project) return;
    const b = newBlock(type, project.blocks);
    const list = [...project.blocks];
    list.splice(index ?? list.length, 0, b);
    patch({ blocks: list });
    selectBlock(b.id);
  };

  const selectBlock = (id: string | null) => {
    setSelectedBlock(id);
    setSelectedCode(id ? `dev_${id}` : null);
  };

  const run = async (kind: "compile" | "upload") => {
    if (!project?.id) return;
    if (dirty && !(await save())) return;
    setBusy(kind);
    try {
      const r = await api.run(project.id, kind, { port: project.port, simulate, scenario });
      setCurrentRun(r);
      setRuns((l) => [r, ...l]);
      setTab("log");
      const label = kind === "upload" ? "Upload" : "Compileren";
      r.success ? toast.success(`${label} geslaagd${r.simulated ? " (simulatie)" : ""}`) : toast.error(`${label} mislukt — zie log`);
      if (!r.success) refreshPorts();
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const nodeByCode = useMemo(() => {
    const m: Record<string, FlowNode> = {};
    build?.flowchart.lanes.forEach((l) => l.nodes.forEach((n) => (m[n.code] = m[n.code] || n)));
    return m;
  }, [build]);

  const pickLine = (line: number) => {
    if (!build) return;
    let best: string | null = null;
    let size = Infinity;
    for (const [k, ranges] of Object.entries(build.line_map)) {
      for (const [a, b] of ranges) {
        if (line >= a && line <= b && b - a < size) {
          best = k;
          size = b - a;
        }
      }
    }
    setSelectedCode(best);
    const m = best?.match(/^(dev|setup|check|isr)_(.+)$/);
    if (m) setSelectedBlock(m[2]);
    else if (best && nodeByCode[best]?.block) setSelectedBlock(nodeByCode[best].block!);
  };

  const pickNode = (n: FlowNode) => {
    setSelectedCode(n.code);
    if (n.block) setSelectedBlock(n.block);
  };

  const pickIssue = (block: string | null | undefined, node: string | null) => {
    if (block) setSelectedBlock(block);
    if (node && build?.line_map[node]) setSelectedCode(node);
    else if (node && nodeByCode[node]) setSelectedCode(node);
    else if (node) {
      const n = build?.flowchart.lanes.flatMap((l) => l.nodes).find((x) => x.id === node);
      setSelectedCode(n ? n.code : block ? `dev_${block}` : null);
    } else if (block) setSelectedCode(`dev_${block}`);
  };

  const board = boards.find((b) => b.id === project?.board);
  const usage = useMemo(() => {
    const u: Record<number, { id: string; name: string }[]> = {};
    build?.pin_map.forEach((p) => p.pin !== null && (u[p.pin] = [...(u[p.pin] || []), { id: p.block, name: p.block_name }]));
    return u;
  }, [build]);
  const loopOrder = useMemo(() => {
    const o: Record<string, number> = {};
    (build as any)?.loop?.forEach((it: any) => (o[it.source] = o[it.source] || it.order));
    return o;
  }, [build]);

  const code = build ? <CodeView code={build.code} lineMap={build.line_map} selectedCode={selectedCode} onPickLine={pickLine} /> : null;
  const flow = build ? <Flowchart lanes={build.flowchart.lanes} selectedCode={selectedCode} selectedBlock={selectedBlock} onPick={pickNode} /> : null;

  return (
    <div className="sb-app" data-testid="app-root">
      <Toaster theme="dark" position="bottom-right" richColors />
      {showCheck && (
        <SystemCheckDialog
          check={check}
          loading={checkLoading}
          onlyProblems={onlyProblems}
          onOnlyProblems={(v) => {
            setOnlyProblems(v);
            localStorage.setItem(CHECK_KEY, v ? "1" : "0");
          }}
          onRecheck={() => {
            runCheck();
            api.toolchain().then(setToolchain);
          }}
          onClose={() => setShowCheck(false)}
        />
      )}
      <Toolbar
        project={project}
        boards={boards}
        ports={ports}
        toolchain={toolchain}
        dirty={dirty}
        busy={busy}
        simulate={simulate}
        scenario={scenario}
        scenarios={scenarios}
        ok={!!build?.ok}
        onPatch={patch}
        onRefreshPorts={() => {
          refreshPorts();
          api.toolchain().then(setToolchain);
        }}
        onSave={save}
        onCompile={() => run("compile")}
        onUpload={() => run("upload")}
        onSimulate={toggleSimulate}
        checkStatus={check?.status || null}
        onOpenCheck={() => {
          setShowCheck(true);
          runCheck();
        }}
        onScenario={setScenario}
      />
      <PanelGroup direction="vertical" className="sb-main">
        <Panel defaultSize={58} minSize={25}>
          <PanelGroup direction="horizontal">
            <Panel defaultSize={18} minSize={13}>
              <LeftPanel
                projects={projects}
                currentId={project?.id}
                blocks={project?.blocks || []}
                selected={selectedBlock}
                onOpen={guardedOpen}
                onCreate={create}
                onDelete={remove}
                onAdd={(t) => addBlock(t)}
                onSelect={selectBlock}
              />
            </Panel>
            <PanelResizeHandle className="sb-handle-v" />
            <Panel defaultSize={56} minSize={30}>
              {project ? (
                <Canvas
                  blocks={project.blocks}
                  pins={board?.pins || []}
                  usage={usage}
                  issues={build?.issues || []}
                  selected={selectedBlock}
                  loopOrder={loopOrder}
                  onSelect={selectBlock}
                  onChange={(blocks: Block[]) => patch({ blocks })}
                  onAdd={(t, i) => addBlock(t, i)}
                />
              ) : (
                <div className="sb-canvas sb-center-msg" data-testid="no-project">
                  <div className="sb-eyebrow">Geen project open</div>
                  <p className="sb-muted">Maak links een nieuw project aan (kies "Voorbeeld" voor een ingevulde baan) of open een bestaand project.</p>
                </div>
              )}
            </Panel>
            <PanelResizeHandle className="sb-handle-v" />
            <Panel defaultSize={26} minSize={16}>
              <RightPanel build={project ? build : null} boardName={board?.name || ""} onPickIssue={pickIssue} onPickBlock={selectBlock} />
            </Panel>
          </PanelGroup>
        </Panel>
        <PanelResizeHandle className="sb-handle-h" />
        <Panel defaultSize={42} minSize={12}>
          <div className="sb-bottom" data-testid="bottom-panel">
            <div className="sb-tabs" role="tablist">
              {([
                ["split", "Code + Flowchart"],
                ["code", "Code preview"],
                ["flow", "Flowchart"],
                ["log", "Compile/upload-log"],
              ] as [Tab, string][]).map(([k, l]) => (
                <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)} data-testid={`tab-${k}`}>
                  {l}
                  {k === "log" && currentRun && <span className={`sb-dot ${currentRun.success ? "ok" : "err"}`} />}
                </button>
              ))}
              <span className="flex-1" />
              {selectedCode && <span className="sb-muted xs sb-mono pr-3" data-testid="selected-code-ref">gekoppeld: {selectedCode}</span>}
            </div>
            <div className="sb-tab-body">
              {!project && <div className="sb-muted sm p-4">Geen project.</div>}
              {project && tab === "split" && (
                <PanelGroup direction="horizontal">
                  <Panel defaultSize={42} minSize={20}>{code}</Panel>
                  <PanelResizeHandle className="sb-handle-v" />
                  <Panel defaultSize={58} minSize={20}>{flow}</Panel>
                </PanelGroup>
              )}
              {project && tab === "code" && code}
              {project && tab === "flow" && flow}
              {project && tab === "log" && <LogView runs={runs} current={currentRun} onSelect={setCurrentRun} />}
            </div>
          </div>
        </Panel>
      </PanelGroup>
    </div>
  );
}
