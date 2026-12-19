import React from "react";
import { CheckCircle2, XCircle, AlertTriangle, MinusCircle, RefreshCw, Loader2 } from "lucide-react";
import { SystemCheck } from "./types";

interface Props {
  check: SystemCheck | null;
  loading: boolean;
  onlyProblems: boolean;
  onOnlyProblems: (v: boolean) => void;
  onRecheck: () => void;
  onClose: () => void;
}

const ICON = { ok: CheckCircle2, error: XCircle, warning: AlertTriangle, skip: MinusCircle };
const SUMMARY = {
  ok: "Alles in orde — klaar om te bouwen en te uploaden.",
  warning: "Bruikbaar, maar let op de waarschuwingen.",
  error: "Er zijn problemen. Testmodus en ontwerpen werken, uploaden mogelijk niet.",
};

export default function SystemCheckDialog({ check, loading, onlyProblems, onOnlyProblems, onRecheck, onClose }: Props) {
  return (
    <div className="sb-modal-backdrop" data-testid="system-check-dialog">
      <div className="sb-modal">
        <div className="sb-modal-head">
          <img src={`${process.env.PUBLIC_URL}/logo192.png`} alt="" className="sb-modal-logo" />
          <div>
            <div className="sb-eyebrow">Startcontrole</div>
            <div className="sb-modal-title">Is deze pc klaar voor Spoorbouwer?</div>
          </div>
        </div>
        {check && (
          <div className={`sb-check-summary ${check.status}`} data-testid="system-check-summary">
            {SUMMARY[check.status]}
          </div>
        )}
        <ul className="sb-check-list" data-testid="system-check-list">
          {loading && !check && (
            <li className="sb-muted"><Loader2 size={14} className="spin" /> Controleren…</li>
          )}
          {check?.items.map((it) => {
            const Icon = ICON[it.status];
            return (
              <li key={it.id} className={it.status} data-testid={`check-item-${it.id}`}>
                <Icon size={16} className="sb-check-icon" />
                <div className="flex-1">
                  <div className="sb-check-label">
                    {it.label}
                    <span className="sb-check-status" data-testid={`check-status-${it.id}`}>{{ ok: "OK", error: "PROBLEEM", warning: "LET OP", skip: "N.V.T." }[it.status]}</span>
                  </div>
                  <div className="sb-check-detail">{it.detail}</div>
                  {it.fix.length > 0 && (
                    <ol className="sb-check-fix" data-testid={`check-fix-${it.id}`}>
                      {it.fix.map((f, k) => <li key={k}>{f}</li>)}
                    </ol>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
        <div className="sb-modal-foot">
          <label className="sb-muted sm sb-check-opt">
            <input type="checkbox" checked={onlyProblems} onChange={(e) => onOnlyProblems(e.target.checked)} data-testid="system-check-only-problems" />
            Bij opstarten alleen tonen als er iets mis is
          </label>
          <span className="flex-1" />
          <button className="sb-btn" onClick={onRecheck} disabled={loading} data-testid="system-check-recheck">
            {loading ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />} Opnieuw controleren
          </button>
          <button className="sb-btn primary" onClick={onClose} data-testid="system-check-close">Aan de slag</button>
        </div>
      </div>
    </div>
  );
}
