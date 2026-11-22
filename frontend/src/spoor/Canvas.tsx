import React, { useState } from "react";
import { ChevronDown, ChevronRight, GripVertical, Trash2, AlertTriangle, XCircle, Copy } from "lucide-react";
import { Block, BlockType, Issue, PinOption } from "./types";
import { BLOCK_META } from "./blockMeta";
import BlockForm from "./BlockForm";

interface Props {
  blocks: Block[];
  pins: PinOption[];
  usage: Record<number, { id: string; name: string }[]>;
  issues: Issue[];
  selected: string | null;
  loopOrder: Record<string, number>;
  onSelect: (id: string | null) => void;
  onChange: (blocks: Block[]) => void;
  onAdd: (type: BlockType, index: number) => void;
}

export default function Canvas({ blocks, pins, usage, issues, selected, loopOrder, onSelect, onChange, onAdd }: Props) {
  const [dropAt, setDropAt] = useState<number | null>(null);

  const handleDrop = (e: React.DragEvent, index: number) => {
    e.preventDefault();
    e.stopPropagation();
    const type = e.dataTransfer.getData("application/x-sb-type") as BlockType;
    const moveId = e.dataTransfer.getData("application/x-sb-move");
    setDropAt(null);
    if (type) return onAdd(type, index);
    if (moveId) {
      const from = blocks.findIndex((b) => b.id === moveId);
      if (from < 0) return;
      const list = [...blocks];
      const [item] = list.splice(from, 1);
      list.splice(from < index ? index - 1 : index, 0, item);
      onChange(list);
    }
  };

  const over = (e: React.DragEvent, i: number) => {
    e.preventDefault();
    e.stopPropagation();
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    setDropAt(e.clientY < r.top + r.height / 2 ? i : i + 1);
  };

  const update = (id: string, patch: Partial<Block>) => onChange(blocks.map((b) => (b.id === id ? { ...b, ...patch } : b)));
  const remove = (id: string) => {
    onChange(blocks.filter((b) => b.id !== id));
    if (selected === id) onSelect(null);
  };
  const duplicate = (b: Block) => {
    const i = blocks.findIndex((x) => x.id === b.id);
    const copy: Block = { ...b, id: crypto.randomUUID(), name: `${b.name}_kopie`, config: JSON.parse(JSON.stringify(b.config)) };
    const list = [...blocks];
    list.splice(i + 1, 0, copy);
    onChange(list);
  };

  return (
    <div
      className="sb-canvas"
      data-testid="block-canvas"
      onDragOver={(e) => {
        e.preventDefault();
        if (!blocks.length) setDropAt(0);
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target) setDropAt(null);
      }}
      onDrop={(e) => handleDrop(e, dropAt ?? blocks.length)}
    >
      <div className="sb-canvas-head">
        <div>
          <div className="sb-eyebrow">Logica-opbouw</div>
          <div className="sb-canvas-title">Blokken <span className="sb-muted">· volgorde bepaalt loop()-volgorde (melders → stations/pendels → spoelpulsen)</span></div>
        </div>
        <span className="sb-muted sm">Sleep blokken uit het linkerpaneel hierheen · sleep ⠿ om te herordenen</span>
      </div>
      {blocks.length === 0 && (
        <div className={`sb-empty-drop ${dropAt === 0 ? "active" : ""}`} data-testid="canvas-empty-dropzone">
          Sleep hier een wissel, sein, bezetmelder, stationstop of pendeltraject naartoe.
        </div>
      )}
      {blocks.map((b, i) => {
        const meta = BLOCK_META[b.type];
        const Icon = meta.icon;
        const mine = issues.filter((x) => x.block === b.id);
        const errs = mine.filter((x) => x.level === "error").length;
        const warns = mine.filter((x) => x.level === "warning").length;
        const open = selected === b.id;
        return (
          <React.Fragment key={b.id}>
            {dropAt === i && <div className="sb-drop-line" />}
            <div
              className={`sb-card ${open ? "open" : ""} ${errs ? "has-error" : warns ? "has-warn" : ""}`}
              style={{ ["--accent" as any]: meta.color }}
              data-testid={`block-card-${b.name}`}
              onDragOver={(e) => over(e, i)}
              onDrop={(e) => handleDrop(e, dropAt ?? i)}
            >
              <div className="sb-card-head" onClick={() => onSelect(open ? null : b.id)} data-testid={`block-card-toggle-${b.name}`}>
                <span
                  className="sb-grip"
                  draggable
                  data-testid={`block-grip-${b.name}`}
                  onDragStart={(e) => {
                    e.dataTransfer.setData("application/x-sb-move", b.id);
                    e.dataTransfer.effectAllowed = "move";
                  }}
                  onClick={(e) => e.stopPropagation()}
                >
                  <GripVertical size={15} />
                </span>
                {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                <span className="sb-card-icon"><Icon size={15} /></span>
                <span className="sb-card-type">{meta.label}</span>
                <input
                  className="sb-card-name sb-mono"
                  value={b.name}
                  data-testid={`block-name-input-${i}`}
                  onClick={(e) => e.stopPropagation()}
                  onChange={(e) => update(b.id, { name: e.target.value })}
                />
                {loopOrder[b.id] && <span className="sb-chip sb-mono" title="positie in loop()">#{loopOrder[b.id]}</span>}
                <span className="flex-1" />
                {errs > 0 && <span className="sb-badge err" data-testid={`block-errors-${b.name}`}><XCircle size={12} /> {errs}</span>}
                {warns > 0 && <span className="sb-badge warn" data-testid={`block-warnings-${b.name}`}><AlertTriangle size={12} /> {warns}</span>}
                <button className="sb-icon-btn" title="Dupliceren" data-testid={`block-duplicate-${b.name}`} onClick={(e) => { e.stopPropagation(); duplicate(b); }}>
                  <Copy size={13} />
                </button>
                <button className="sb-icon-btn danger" title="Verwijderen" data-testid={`block-delete-${b.name}`} onClick={(e) => { e.stopPropagation(); remove(b.id); }}>
                  <Trash2 size={13} />
                </button>
              </div>
              {open && (
                <div className="sb-card-body" data-testid={`block-form-${b.name}`}>
                  <BlockForm block={b} blocks={blocks} pins={pins} usage={usage} onChange={(cfg) => update(b.id, { config: cfg })} />
                  {mine.length > 0 && (
                    <ul className="sb-card-issues">
                      {mine.map((x, k) => (
                        <li key={k} className={x.level}>{x.msg}{x.hint ? <em> — {x.hint}</em> : null}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          </React.Fragment>
        );
      })}
      {blocks.length > 0 && dropAt === blocks.length && <div className="sb-drop-line" />}
      {blocks.length > 0 && <div className="sb-canvas-tail" onDragOver={(e) => { e.preventDefault(); setDropAt(blocks.length); }} />}
    </div>
  );
}
