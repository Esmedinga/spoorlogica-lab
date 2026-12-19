import React from "react";
import { Plus, X } from "lucide-react";
import { Action, Block, PinOption } from "./types";
import { Field, NumberInput, PinSelect, RefSelect, Segmented } from "./fields";

interface Props {
  block: Block;
  blocks: Block[];
  pins: PinOption[];
  usage: Record<number, { id: string; name: string }[]>;
  onChange: (cfg: Record<string, any>) => void;
}

function statesFor(target: Block | undefined): string[] {
  if (!target) return [];
  if (target.type === "turnout") return ["recht", "afbuigend"];
  return target.config.aspects === 3 ? ["rood", "groen", "geel"] : ["rood", "groen"];
}

function ActionList({ list, onChange, blocks, testid, title }: { list: Action[]; onChange: (l: Action[]) => void; blocks: Block[]; testid: string; title: string }) {
  const set = (i: number, patch: Partial<Action>) => onChange(list.map((a, j) => (j === i ? { ...a, ...patch } : a)));
  return (
    <div className="sb-actions" data-testid={testid}>
      <div className="sb-actions-head">
        <span>{title}</span>
        <button type="button" className="sb-btn-ghost sm" data-testid={`${testid}-add`} onClick={() => onChange([...list, { target: null, state: "" }])}>
          <Plus size={13} /> actie
        </button>
      </div>
      {list.length === 0 && <div className="sb-muted sm">Geen acties.</div>}
      {list.map((a, i) => {
        const target = blocks.find((b) => b.id === a.target);
        return (
          <div className="sb-action-row" key={i} data-testid={`${testid}-row-${i}`}>
            <span className="sb-mono sb-muted">{i + 1}.</span>
            <RefSelect
              value={a.target}
              blocks={blocks}
              type={["turnout", "signal"]}
              testid={`${testid}-target-${i}`}
              onChange={(v) => {
                const t = blocks.find((b) => b.id === v);
                set(i, { target: v, state: statesFor(t)[0] || "" });
              }}
            />
            <select className="sb-input" data-testid={`${testid}-state-${i}`} value={a.state} onChange={(e) => set(i, { state: e.target.value })}>
              {!statesFor(target).includes(a.state) && <option value={a.state}>{a.state || "—"}</option>}
              {statesFor(target).map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
            <button type="button" className="sb-icon-btn" data-testid={`${testid}-del-${i}`} onClick={() => onChange(list.filter((_, j) => j !== i))}>
              <X size={13} />
            </button>
          </div>
        );
      })}
    </div>
  );
}

function InterlockList({ list, onChange, blocks, testid }: { list: { turnout: string | null; state: string }[]; onChange: (l: any[]) => void; blocks: Block[]; testid: string }) {
  const set = (i: number, patch: Record<string, any>) => onChange(list.map((a, j) => (j === i ? { ...a, ...patch } : a)));
  return (
    <div className="sb-actions" data-testid={testid}>
      <div className="sb-actions-head">
        <span>Vergrendeling · groen/geel alleen als</span>
        <button type="button" className="sb-btn-ghost sm" data-testid={`${testid}-add`} onClick={() => onChange([...list, { turnout: null, state: "recht" }])}>
          <Plus size={13} /> wissel
        </button>
      </div>
      {list.length === 0 && <div className="sb-muted sm">Geen vergrendeling — sein volgt direct de opdrachten.</div>}
      {list.map((a, i) => (
        <div className="sb-action-row" key={i} data-testid={`${testid}-row-${i}`}>
          <span className="sb-mono sb-muted">{i + 1}.</span>
          <RefSelect value={a.turnout} blocks={blocks} type="turnout" testid={`${testid}-turnout-${i}`} onChange={(v) => set(i, { turnout: v })} />
          <select className="sb-input" data-testid={`${testid}-state-${i}`} value={a.state} onChange={(e) => set(i, { state: e.target.value })}>
            <option value="recht">recht</option>
            <option value="afbuigend">afbuigend</option>
          </select>
          <button type="button" className="sb-icon-btn" data-testid={`${testid}-del-${i}`} onClick={() => onChange(list.filter((_, j) => j !== i))}>
            <X size={13} />
          </button>
        </div>
      ))}
      {list.length > 0 && (
        <div className="sb-field-hint" style={{ marginTop: 6 }}>
          Wissel moet in stand liggen én klaar zijn (spoelpuls voorbij / servo 600 ms). Anders toont het sein rood en springt het vanzelf naar het gevraagde beeld zodra de stand klopt.
        </div>
      )}
    </div>
  );
}

export default function BlockForm({ block, blocks, pins, usage, onChange }: Props) {
  const c = block.config;
  const set = (patch: Record<string, any>) => onChange({ ...c, ...patch });
  const pin = (key: string, need?: "interrupt" | "pwm") => (
    <PinSelect value={c[key] ?? null} onChange={(v) => set({ [key]: v })} pins={pins} usage={usage} self={block.id} need={need} testid={`form-${block.name}-${key}`} />
  );
  const tid = (k: string) => `form-${block.name}-${k}`;

  if (block.type === "turnout")
    return (
      <div className="sb-form-grid">
        <Field label="Aandrijving">
          <Segmented value={c.mode} testid={tid("mode")} options={[{ v: "coil", l: "Spoel (2 pinnen)" }, { v: "servo", l: "Servo" }]} onChange={(v) => set({ mode: v })} />
        </Field>
        <Field label="Beginstand">
          <Segmented value={c.initial} testid={tid("initial")} options={[{ v: "recht", l: "Recht" }, { v: "afbuigend", l: "Afbuigend" }]} onChange={(v) => set({ initial: v })} />
        </Field>
        {c.mode === "coil" ? (
          <>
            <Field label="Pin spoel recht">{pin("pin_recht")}</Field>
            <Field label="Pin spoel afbuigend">{pin("pin_afbuigend")}</Field>
            <Field label="Pulsduur (ms)" hint="100–500 ms; > 1000 ms wordt geweigerd">
              <NumberInput value={c.pulse_ms} onChange={(v) => set({ pulse_ms: v })} testid={tid("pulse")} />
            </Field>
          </>
        ) : (
          <>
            <Field label="Servo-pin">{pin("pin_servo")}</Field>
            <Field label="Hoek recht (°)">
              <NumberInput value={c.angle_recht} onChange={(v) => set({ angle_recht: v })} testid={tid("angle-recht")} />
            </Field>
            <Field label="Hoek afbuigend (°)">
              <NumberInput value={c.angle_afbuigend} onChange={(v) => set({ angle_afbuigend: v })} testid={tid("angle-af")} />
            </Field>
          </>
        )}
      </div>
    );

  if (block.type === "signal")
    return (
      <div className="sb-form-stack">
      <div className="sb-form-grid">
        <Field label="Type">
          <Segmented value={String(c.aspects)} testid={tid("aspects")} options={[{ v: "2", l: "2-lichts" }, { v: "3", l: "3-lichts" }]} onChange={(v) => set({ aspects: Number(v) })} />
        </Field>
        <Field label="Beginbeeld">
          <Segmented
            value={c.initial}
            testid={tid("initial")}
            options={[{ v: "rood", l: "Rood" }, { v: "groen", l: "Groen" }, ...(c.aspects === 3 ? [{ v: "geel", l: "Geel" }] : [])]}
            onChange={(v) => set({ initial: v })}
          />
        </Field>
        <Field label="Pin rood">{pin("pin_rood")}</Field>
        <Field label="Pin groen">{pin("pin_groen")}</Field>
        {c.aspects === 3 && <Field label="Pin geel">{pin("pin_geel")}</Field>}
      </div>
      <InterlockList list={c.interlock || []} blocks={blocks} testid={tid("interlock")} onChange={(l) => set({ interlock: l })} />
      </div>
    );

  if (block.type === "detector")
    return (
      <div className="sb-form-stack">
        <div className="sb-form-grid">
          <Field label="Uitlezing" hint={c.input === "interrupt" ? "ISR zet alleen een vlag; afhandeling in loop()" : "wordt elke loop-cyclus gelezen"}>
            <Segmented value={c.input} testid={tid("input")} options={[{ v: "poll", l: "Polling" }, { v: "interrupt", l: "Interrupt" }]} onChange={(v) => set({ input: v })} />
          </Field>
          <Field label="Ingangspin">{pin("pin", c.input === "interrupt" ? "interrupt" : undefined)}</Field>
          <Field label="Actief">
            <Segmented value={c.active_low ? "low" : "high"} testid={tid("active")} options={[{ v: "low", l: "LOW = bezet (pull-up)" }, { v: "high", l: "HIGH = bezet" }]} onChange={(v) => set({ active_low: v === "low" })} />
          </Field>
          <Field label="Ontdendertijd (ms)">
            <NumberInput value={c.debounce_ms} onChange={(v) => set({ debounce_ms: v })} testid={tid("debounce")} />
          </Field>
        </div>
        <ActionList title="Bij bezet" list={c.on_occupied || []} blocks={blocks} testid={tid("on-occupied")} onChange={(l) => set({ on_occupied: l })} />
        <ActionList title="Bij vrij" list={c.on_free || []} blocks={blocks} testid={tid("on-free")} onChange={(l) => set({ on_free: l })} />
      </div>
    );

  if (block.type === "station")
    return (
      <div className="sb-form-grid">
        <Field label="Bezetmelder stopsectie">
          <RefSelect value={c.detector} blocks={blocks} type="detector" testid={tid("detector")} onChange={(v) => set({ detector: v })} />
        </Field>
        <Field label="Vertreksein">
          <RefSelect value={c.signal} blocks={blocks} type="signal" testid={tid("signal")} onChange={(v) => set({ signal: v })} />
        </Field>
        <Field label="Wachttijd (ms)">
          <NumberInput value={c.dwell_ms} onChange={(v) => set({ dwell_ms: v })} testid={tid("dwell")} />
        </Field>
        <Field label="Relais stopsectie (optioneel)" hint="HIGH = rijden, LOW = stroomloos">
          {pin("pin_relais")}
        </Field>
      </div>
    );

  return (
    <div className="sb-form-grid">
      <Field label="Motor PWM-pin">{pin("pin_pwm", "pwm")}</Field>
      <Field label="Richting-pin">{pin("pin_richting")}</Field>
      <Field label="Melder eindpunt A">
        <RefSelect value={c.detector_a} blocks={blocks} type="detector" testid={tid("detector-a")} onChange={(v) => set({ detector_a: v })} />
      </Field>
      <Field label="Melder eindpunt B">
        <RefSelect value={c.detector_b} blocks={blocks} type="detector" testid={tid("detector-b")} onChange={(v) => set({ detector_b: v })} />
      </Field>
      <Field label="Snelheid (1–255)">
        <NumberInput value={c.speed} onChange={(v) => set({ speed: v })} testid={tid("speed")} />
      </Field>
      <Field label="Wachttijd eindpunt (ms)">
        <NumberInput value={c.dwell_ms} onChange={(v) => set({ dwell_ms: v })} testid={tid("dwell")} />
      </Field>
    </div>
  );
}
