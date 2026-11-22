import React from "react";
import { Block, BlockType, PinOption } from "./types";

export function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  return (
    <label className="sb-field">
      <span className="sb-field-label">{label}</span>
      {children}
      {hint && <span className="sb-field-hint">{hint}</span>}
    </label>
  );
}

interface PinSelectProps {
  value: number | null;
  onChange: (v: number | null) => void;
  pins: PinOption[];
  usage: Record<number, { id: string; name: string }[]>;
  self: string;
  need?: "interrupt" | "pwm";
  testid: string;
}

export function PinSelect({ value, onChange, pins, usage, self, need, testid }: PinSelectProps) {
  const known = value === null || pins.some((p) => p.pin === value);
  return (
    <select
      className="sb-input sb-mono"
      data-testid={testid}
      value={value === null ? "" : String(value)}
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
    >
      <option value="">— kies pin —</option>
      {!known && <option value={String(value)}>D{value} (bestaat niet op dit board!)</option>}
      {pins.map((p) => {
        const others = (usage[p.pin] || []).filter((u) => u.id !== self).map((u) => u.name);
        const unfit = (need === "interrupt" && !p.interrupt) || (need === "pwm" && !p.pwm);
        const tags = p.tags.length ? ` [${p.tags.join(",")}]` : "";
        return (
          <option key={p.pin} value={p.pin} disabled={false}>
            {p.label}
            {tags}
            {others.length ? ` · in gebruik: ${others.join(", ")}` : ""}
            {unfit ? (need === "interrupt" ? " · geen INT" : " · geen PWM") : ""}
          </option>
        );
      })}
    </select>
  );
}

export function RefSelect({ value, onChange, blocks, type, testid }: { value: string | null; onChange: (v: string | null) => void; blocks: Block[]; type: BlockType | BlockType[]; testid: string }) {
  const types = Array.isArray(type) ? type : [type];
  const opts = blocks.filter((b) => types.includes(b.type));
  const missing = value && !blocks.some((b) => b.id === value);
  return (
    <select className="sb-input" data-testid={testid} value={value || ""} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">— kies —</option>
      {missing && <option value={value}>(verwijderd blok)</option>}
      {opts.map((b) => (
        <option key={b.id} value={b.id}>
          {b.name || "(naamloos)"}
        </option>
      ))}
    </select>
  );
}

export function Segmented({ value, options, onChange, testid }: { value: string; options: { v: string; l: string }[]; onChange: (v: string) => void; testid: string }) {
  return (
    <div className="sb-seg" data-testid={testid}>
      {options.map((o) => (
        <button key={o.v} type="button" data-testid={`${testid}-${o.v}`} className={value === o.v ? "on" : ""} onClick={() => onChange(o.v)}>
          {o.l}
        </button>
      ))}
    </div>
  );
}

export function NumberInput({ value, onChange, testid, min, max }: { value: number; onChange: (v: number) => void; testid: string; min?: number; max?: number }) {
  return (
    <input
      type="number"
      className="sb-input sb-mono"
      data-testid={testid}
      value={Number.isFinite(value) ? value : ""}
      min={min}
      max={max}
      onChange={(e) => onChange(e.target.value === "" ? 0 : Number(e.target.value))}
    />
  );
}
