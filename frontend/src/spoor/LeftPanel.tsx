import React, { useState } from "react";
import { FolderOpen, Plus, Trash2, Cpu } from "lucide-react";
import { Block, BlockType, Project } from "./types";
import { BLOCK_META, BLOCK_ORDER } from "./blockMeta";

interface Props {
  projects: Project[];
  currentId?: string;
  blocks: Block[];
  selected: string | null;
  onOpen: (id: string) => void;
  onCreate: (name: string, board: string, template: string) => void;
  onDelete: (id: string) => void;
  onAdd: (type: BlockType) => void;
  onSelect: (id: string) => void;
}

export default function LeftPanel({ projects, currentId, blocks, selected, onOpen, onCreate, onDelete, onAdd, onSelect }: Props) {
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("Mijn baan");
  const [board, setBoard] = useState("uno");
  const [template, setTemplate] = useState("leeg");

  return (
    <div className="sb-panel sb-left" data-testid="left-panel">
      <section>
        <div className="sb-section-head">
          <span className="sb-eyebrow">Projecten</span>
          <button className="sb-btn-ghost sm" data-testid="new-project-btn" onClick={() => setCreating((v) => !v)}>
            <Plus size={13} /> Nieuw
          </button>
        </div>
        {creating && (
          <form
            className="sb-new-form"
            data-testid="new-project-form"
            onSubmit={(e) => {
              e.preventDefault();
              onCreate(name, board, template);
              setCreating(false);
            }}
          >
            <input className="sb-input" value={name} onChange={(e) => setName(e.target.value)} data-testid="new-project-name" placeholder="Projectnaam" />
            <div className="flex gap-2">
              <select className="sb-input" value={board} onChange={(e) => setBoard(e.target.value)} data-testid="new-project-board">
                <option value="uno">Uno</option>
                <option value="mega">Mega</option>
              </select>
              <select className="sb-input" value={template} onChange={(e) => setTemplate(e.target.value)} data-testid="new-project-template">
                <option value="leeg">Leeg</option>
                <option value="voorbeeld">Voorbeeld</option>
              </select>
            </div>
            <button className="sb-btn primary sm" type="submit" data-testid="new-project-submit">Aanmaken</button>
          </form>
        )}
        <ul className="sb-project-list" data-testid="project-list">
          {projects.length === 0 && <li className="sb-muted sm">Nog geen projecten.</li>}
          {projects.map((p) => (
            <li key={p.id} className={p.id === currentId ? "active" : ""} data-testid={`project-item-${p.id}`}>
              <button className="sb-project-open" onClick={() => onOpen(p.id!)} data-testid={`project-open-${p.id}`}>
                <FolderOpen size={13} />
                <span className="truncate">{p.name}</span>
                <span className="sb-chip sb-mono">{p.board.toUpperCase()}</span>
              </button>
              <button
                className="sb-icon-btn danger"
                data-testid={`project-delete-${p.id}`}
                onClick={() => window.confirm(`Project "${p.name}" verwijderen?`) && onDelete(p.id!)}
              >
                <Trash2 size={12} />
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <div className="sb-section-head">
          <span className="sb-eyebrow">Modules · sleep naar midden</span>
        </div>
        <div className="sb-palette" data-testid="block-palette">
          {BLOCK_ORDER.map((t) => {
            const m = BLOCK_META[t];
            const Icon = m.icon;
            return (
              <div
                key={t}
                className="sb-palette-item"
                draggable
                style={{ ["--accent" as any]: m.color }}
                data-testid={`palette-${t}`}
                onDragStart={(e) => {
                  e.dataTransfer.setData("application/x-sb-type", t);
                  e.dataTransfer.effectAllowed = "copy";
                }}
              >
                <span className="sb-card-icon"><Icon size={15} /></span>
                <span className="flex-1">
                  <span className="block">{m.label}</span>
                  <span className="sb-muted xs">{m.hint}</span>
                </span>
                <button className="sb-icon-btn" title="Toevoegen" data-testid={`palette-add-${t}`} onClick={() => onAdd(t)} disabled={!currentId}>
                  <Plus size={13} />
                </button>
              </div>
            );
          })}
        </div>
      </section>

      <section className="flex-1 min-h-0">
        <div className="sb-section-head">
          <span className="sb-eyebrow">Projectstructuur</span>
        </div>
        <div className="sb-tree" data-testid="project-tree">
          {BLOCK_ORDER.map((t) => {
            const list = blocks.filter((b) => b.type === t);
            if (!list.length) return null;
            return (
              <div key={t} className="sb-tree-group">
                <div className="sb-tree-title">{BLOCK_META[t].label} <span className="sb-muted">({list.length})</span></div>
                {list.map((b) => (
                  <button key={b.id} className={`sb-tree-item sb-mono ${selected === b.id ? "active" : ""}`} onClick={() => onSelect(b.id)} data-testid={`tree-item-${b.name}`}>
                    <Cpu size={11} /> {b.name || "(naamloos)"}
                  </button>
                ))}
              </div>
            );
          })}
          {!blocks.length && <div className="sb-muted sm">Leeg.</div>}
        </div>
      </section>
    </div>
  );
}
