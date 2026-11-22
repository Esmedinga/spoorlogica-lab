import React from "react";
import { CheckCircle2, XCircle, FlaskConical } from "lucide-react";
import { Run } from "./types";

interface Props {
  runs: Run[];
  current: Run | null;
  onSelect: (r: Run) => void;
}

export default function LogView({ runs, current, onSelect }: Props) {
  return (
    <div className="sb-log-wrap" data-testid="log-panel">
      <div className="sb-log-history" data-testid="run-history">
        <div className="sb-eyebrow px-3 pt-3 pb-2">Historie</div>
        {runs.length === 0 && <div className="sb-muted sm px-3">Nog niets gecompileerd.</div>}
        {runs.map((r) => (
          <button key={r.id} className={`sb-run ${current?.id === r.id ? "active" : ""}`} onClick={() => onSelect(r)} data-testid={`run-item-${r.id}`}>
            {r.success ? <CheckCircle2 size={13} className="ok" /> : <XCircle size={13} className="err" />}
            <span className="sb-mono">{r.kind === "upload" ? "upload" : "compile"}</span>
            {r.simulated && <span className="sb-chip sim"><FlaskConical size={10} /> sim</span>}
            <span className="flex-1" />
            <span className="sb-muted xs sb-mono">{new Date(r.created_at).toLocaleTimeString("nl-NL")}</span>
          </button>
        ))}
      </div>
      <div className="sb-log" data-testid="log-output">
        {!current && <div className="sb-muted">Compileer of upload om de log hier te zien.</div>}
        {current && (
          <>
            <div className={`sb-log-result ${current.success ? "ok" : "err"}`} data-testid="log-result">
              {current.success ? "GESLAAGD" : "MISLUKT"} · {current.kind}
              {current.simulated && <span className="sb-sim-tag"> · SIMULATIE ({current.scenario}) — niets naar echt board gestuurd</span>}
              {current.size?.flash ? <span className="sb-mono"> · {current.size.flash} B flash</span> : null}
            </div>
            {current.hints.length > 0 && (
              <ul className="sb-log-hints" data-testid="log-hints">
                {current.hints.map((h, i) => <li key={i}>{h}</li>)}
              </ul>
            )}
            <pre className="sb-mono">{current.log.join("\n")}</pre>
          </>
        )}
      </div>
    </div>
  );
}
