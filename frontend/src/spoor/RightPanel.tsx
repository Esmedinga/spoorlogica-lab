import React from "react";
import { XCircle, AlertTriangle, Info, ShieldCheck } from "lucide-react";
import { BuildResult } from "./types";

interface Props {
  build: BuildResult | null;
  boardName: string;
  onPickIssue: (block: string | null | undefined, node: string | null) => void;
  onPickBlock: (id: string) => void;
}

const ICON = { error: XCircle, warning: AlertTriangle, info: Info };

function Bar({ label, used, max, pct, testid }: { label: string; used: number; max: number; pct: number; testid: string }) {
  const cls = pct > 100 ? "err" : pct > 85 ? "warn" : "ok";
  return (
    <div className="sb-mem" data-testid={testid}>
      <div className="sb-mem-row">
        <span>{label}</span>
        <span className="sb-mono">{used.toLocaleString("nl-NL")} / {max.toLocaleString("nl-NL")} B · {pct}%</span>
      </div>
      <div className="sb-mem-track"><div className={`sb-mem-fill ${cls}`} style={{ width: `${Math.min(pct, 100)}%` }} /></div>
    </div>
  );
}

export default function RightPanel({ build, boardName, onPickIssue, onPickBlock }: Props) {
  if (!build) return <div className="sb-panel sb-right"><div className="sb-muted sm p-4">Bezig met valideren…</div></div>;
  const pins = [...build.pin_map].sort((a, b) => (a.pin ?? 999) - (b.pin ?? 999));
  const order = { error: 0, warning: 1, info: 2 };
  const issues = [...build.issues].sort((a, b) => order[a.level] - order[b.level]);
  return (
    <div className="sb-panel sb-right" data-testid="right-panel">
      <section>
        <div className="sb-section-head">
          <span className="sb-eyebrow">Validatie</span>
          <span className={`sb-status ${build.ok ? "ok" : "err"}`} data-testid="validation-status">
            {build.ok ? <><ShieldCheck size={13} /> klaar voor upload</> : <><XCircle size={13} /> {build.counts.error} fout(en)</>}
          </span>
        </div>
        <div className="sb-counts sb-mono" data-testid="validation-counts">
          <span className="err">{build.counts.error} fouten</span>
          <span className="warn">{build.counts.warning} waarschuwingen</span>
          <span className="info">{build.counts.info} info</span>
        </div>
        <ul className="sb-issues" data-testid="issues-list">
          {issues.map((i, k) => {
            const Icon = ICON[i.level];
            return (
              <li key={k} className={i.level} data-testid={`issue-${i.level}-${k}`} onClick={() => onPickIssue(i.block, i.nodes[0] || null)}>
                <Icon size={13} />
                <div>
                  <div>{i.msg}</div>
                  {i.hint && <div className="sb-issue-hint">{i.hint}</div>}
                </div>
              </li>
            );
          })}
        </ul>
      </section>
      <section>
        <div className="sb-section-head">
          <span className="sb-eyebrow">Geheugen · schatting {boardName}</span>
        </div>
        <Bar label="Flash" used={build.memory.flash} max={build.memory.flash_max} pct={build.memory.flash_pct} testid="memory-flash" />
        <Bar label="SRAM" used={build.memory.sram} max={build.memory.sram_max} pct={build.memory.sram_pct} testid="memory-sram" />
        <div className="sb-muted xs">Exacte waarde volgt uit compileren.</div>
      </section>
      <section className="flex-1 min-h-0">
        <div className="sb-section-head">
          <span className="sb-eyebrow">Pin-mapping</span>
          <span className="sb-muted xs sb-mono">{pins.filter((p) => p.pin !== null).length} pinnen</span>
        </div>
        <table className="sb-pin-table" data-testid="pin-map-table">
          <thead>
            <tr><th>Pin</th><th>Blok</th><th>Rol</th></tr>
          </thead>
          <tbody>
            {pins.map((p, k) => (
              <tr key={k} className={p.status} onClick={() => onPickBlock(p.block)} data-testid={`pin-row-${p.label}-${p.role}`}>
                <td className="sb-mono">{p.label}</td>
                <td>{p.block_name}</td>
                <td className="sb-muted">{p.role}</td>
              </tr>
            ))}
            {!pins.length && <tr><td colSpan={3} className="sb-muted">Nog geen pinnen.</td></tr>}
          </tbody>
        </table>
      </section>
    </div>
  );
}
