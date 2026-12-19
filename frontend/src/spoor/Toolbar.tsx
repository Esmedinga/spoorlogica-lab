import React from "react";
import { RefreshCw, Save, Hammer, Upload, FlaskConical, Usb, AlertTriangle, Loader2, Stethoscope } from "lucide-react";
import { BoardInfo, Port, Project, Toolchain } from "./types";

interface Props {
  project: Project | null;
  boards: BoardInfo[];
  ports: Port[];
  toolchain: Toolchain | null;
  dirty: boolean;
  busy: string | null;
  simulate: boolean;
  scenario: string;
  scenarios: { id: string; label: string }[];
  ok: boolean;
  onPatch: (p: Partial<Project>) => void;
  onRefreshPorts: () => void;
  onSave: () => void;
  onCompile: () => void;
  onUpload: () => void;
  onSimulate: (v: boolean) => void;
  onScenario: (v: string) => void;
  checkStatus: "ok" | "warning" | "error" | null;
  onOpenCheck: () => void;
}

export const SIM_PORT = "SIM-COM9";

export default function Toolbar(p: Props) {
  const pr = p.project;
  const portList = p.simulate ? [{ port: SIM_PORT, description: "Virtuele testpoort", detected_board: pr?.board } as Port, ...p.ports] : p.ports;
  const sel = portList.find((x) => x.port === pr?.port);
  const portGone = !!pr?.port && !sel;
  const mismatch = sel?.detected_board && pr && sel.detected_board !== pr.board;
  const tcBad = !p.simulate && p.toolchain && (!p.toolchain.cli || !p.toolchain.avr_core);

  return (
    <header className="sb-toolbar" data-testid="toolbar">
      <div className="sb-brand">
        <img src={`${process.env.PUBLIC_URL}/logo192.png`} alt="" className="sb-brand-logo" />
        <span>Spoorbouwer</span>
      </div>
      <button className="sb-btn sm" onClick={p.onOpenCheck} data-testid="open-system-check-btn" title="Startcontrole">
        <Stethoscope size={13} /> <span className="sb-btn-label">Systeemcheck</span>
        {p.checkStatus && <span className={`sb-dot ${p.checkStatus === "ok" ? "ok" : p.checkStatus === "warning" ? "warn" : "err"}`} />}
      </button>
      {pr ? (
        <>
          <input className="sb-input sb-title-input" value={pr.name} onChange={(e) => p.onPatch({ name: e.target.value })} data-testid="project-name-input" />
          <div className="sb-tb-group">
            <span className="sb-tb-label">Board</span>
            <select className="sb-input sm" value={pr.board} onChange={(e) => p.onPatch({ board: e.target.value as any })} data-testid="board-select">
              {p.boards.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </div>
          <div className="sb-tb-group">
            <span className="sb-tb-label"><Usb size={12} /> Poort</span>
            <select className="sb-input sm sb-mono" value={pr.port || ""} onChange={(e) => p.onPatch({ port: e.target.value || null })} data-testid="port-select">
              <option value="">— geen —</option>
              {portGone && <option value={pr.port!}>{pr.port} (verdwenen)</option>}
              {portList.map((x) => (
                <option key={x.port} value={x.port}>
                  {x.port} {x.detected_board ? `· ${x.detected_board.toUpperCase()}` : ""} {x.clone ? `· ${x.clone}` : ""}
                </option>
              ))}
            </select>
            <button className="sb-icon-btn" onClick={p.onRefreshPorts} title="Poorten verversen" data-testid="refresh-ports-btn"><RefreshCw size={13} /></button>
          </div>
          {portGone && <span className="sb-pill err" data-testid="port-gone-warning"><AlertTriangle size={12} /> poort verdwenen</span>}
          {mismatch && <span className="sb-pill warn" data-testid="board-mismatch-warning"><AlertTriangle size={12} /> op poort: {sel!.detected_board!.toUpperCase()}</span>}
          {!p.simulate && p.ports.length === 0 && <span className="sb-pill muted" data-testid="no-ports-info">geen poorten gevonden</span>}
          <span className="flex-1" />
          <label className={`sb-sim-toggle ${p.simulate ? "on" : ""}`} data-testid="simulate-toggle">
            <input type="checkbox" checked={p.simulate} onChange={(e) => p.onSimulate(e.target.checked)} data-testid="simulate-checkbox" />
            <FlaskConical size={13} /> Testmodus
          </label>
          {p.simulate && (
            <select className="sb-input sm" value={p.scenario} onChange={(e) => p.onScenario(e.target.value)} data-testid="scenario-select">
              {p.scenarios.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
          )}
          {tcBad && <span className="sb-pill err" title={p.toolchain!.hint || ""} data-testid="toolchain-warning"><AlertTriangle size={12} /> Arduino CLI ontbreekt</span>}
          {!p.simulate && p.toolchain?.cli && p.toolchain.avr_core && <span className="sb-pill ok" data-testid="toolchain-ok">CLI ok</span>}
          <button className="sb-btn" onClick={p.onSave} disabled={!p.dirty || !!p.busy} data-testid="save-project-btn">
            <Save size={14} /> {p.dirty ? "Opslaan" : "Opgeslagen"}
          </button>
          <button className="sb-btn" onClick={p.onCompile} disabled={!!p.busy || !p.ok} data-testid="compile-btn" title={!p.ok ? "Los eerst de fouten op" : ""}>
            {p.busy === "compile" ? <Loader2 size={14} className="spin" /> : <Hammer size={14} />} Compileren
          </button>
          <button className="sb-btn primary" onClick={p.onUpload} disabled={!!p.busy || !p.ok || !pr.port} data-testid="upload-btn" title={!pr.port ? "Kies eerst een poort" : ""}>
            {p.busy === "upload" ? <Loader2 size={14} className="spin" /> : <Upload size={14} />} Uploaden
          </button>
        </>
      ) : (
        <span className="sb-muted sm">Open of maak een project in het linkerpaneel.</span>
      )}
    </header>
  );
}
