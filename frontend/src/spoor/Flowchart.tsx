import React, { useEffect, useRef } from "react";
import { Lane, FlowNode } from "./types";

const LANE_W = 300;
const NODE_H = 54;
const ROW_H = 80;
const TOP = 62;
const INDENT = 22;

interface Props {
  lanes: Lane[];
  selectedCode: string | null;
  selectedBlock: string | null;
  onPick: (node: FlowNode) => void;
}

const KIND_COLOR: Record<string, string> = { loop: "var(--c-text-dim)", interrupt: "var(--c-int)", poll: "var(--c-detector)", timer: "var(--c-signal)", interlock: "var(--c-ok)" };

function geom(n: FlowNode, laneX: number) {
  const x = laneX + 20 + n.depth * INDENT;
  const w = LANE_W - 40 - n.depth * INDENT;
  const y = TOP + n.row * ROW_H;
  return { x, y, w, h: NODE_H };
}

function NodeShape({ n, g, active, related }: { n: FlowNode; g: ReturnType<typeof geom>; active: boolean; related: boolean }) {
  const cls = `fc-node fc-${n.shape} ${active ? "active" : ""} ${related ? "related" : ""} ${n.warn.includes("error") ? "w-err" : n.warn.length ? "w-warn" : ""}`;
  const { x, y, w, h } = g;
  let shape;
  if (n.shape === "decision") {
    const k = 14;
    shape = <polygon points={`${x + k},${y} ${x + w - k},${y} ${x + w},${y + h / 2} ${x + w - k},${y + h} ${x + k},${y + h} ${x},${y + h / 2}`} />;
  } else if (n.shape === "end" || n.shape === "start") {
    shape = <rect x={x} y={y} width={w} height={h} rx={h / 2} />;
  } else {
    shape = <rect x={x} y={y} width={w} height={h} rx={3} />;
  }
  const clip = (s: string, max: number) => (s.length > max ? s.slice(0, max - 1) + "…" : s);
  const max = Math.floor((w - 28) / 6.6);
  return (
    <g className={cls}>
      {shape}
      {(n.shape === "interrupt" || n.shape === "timer" || n.shape === "poll") && <rect className="fc-stripe" x={x} y={y} width={4} height={h} />}
      <text x={x + 14} y={y + 22} className="fc-label">{clip(n.label, max)}</text>
      <text x={x + 14} y={y + 40} className="fc-detail">{clip(n.detail, max + 6)}</text>
      {n.warn.length > 0 && <circle cx={x + w - 10} cy={y + 10} r={5} className={n.warn.includes("error") ? "fc-dot-err" : "fc-dot-warn"} />}
      <title>{`${n.label}\n${n.detail}`}</title>
    </g>
  );
}

export default function Flowchart({ lanes, selectedCode, selectedBlock, onPick }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const maxRow = Math.max(1, ...lanes.flatMap((l) => l.nodes.map((n) => n.row)));
  const width = lanes.length * LANE_W + 20;
  const height = TOP + (maxRow + 1) * ROW_H + 20;

  useEffect(() => {
    if (!selectedCode || !ref.current) return;
    const el = ref.current.querySelector(`[data-code="${CSS.escape(selectedCode)}"]`) as SVGGElement | null;
    el?.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
  }, [selectedCode]);

  return (
    <div className="sb-flow" ref={ref} data-testid="flowchart-preview">
      <div className="sb-flow-note">
        Afgeleid van dezelfde IR als de code · toont ontworpen logica, géén timing-simulatie · klik een node om het codeblok te zien
      </div>
      <svg width={width} height={height} className="fc-svg">
        <defs>
          <marker id="fc-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" className="fc-arrow" />
          </marker>
        </defs>
        {lanes.map((lane, li) => {
          const laneX = li * LANE_W + 10;
          const byId = Object.fromEntries(lane.nodes.map((n) => [n.id, n]));
          return (
            <g key={lane.id} data-testid={`flow-lane-${lane.id}`}>
              <rect x={laneX + 4} y={8} width={LANE_W - 8} height={height - 16} className="fc-lane" />
              <rect x={laneX + 4} y={8} width={LANE_W - 8} height={3} style={{ fill: KIND_COLOR[lane.kind] || "var(--c-text-dim)" }} />
              <text x={laneX + 18} y={34} className="fc-lane-title">{lane.title}</text>
              <text x={laneX + LANE_W - 18} y={34} textAnchor="end" className="fc-lane-kind">{lane.kind}</text>
              {lane.edges.map((e, k) => {
                const a = byId[e.from];
                const b = byId[e.to];
                if (!a || !b) return null;
                const ga = geom(a, laneX);
                const gb = geom(b, laneX);
                let d: string;
                let lx: number;
                let ly: number;
                if (e.label === "nee") {
                  const rx = laneX + LANE_W - 12;
                  d = `M${ga.x + ga.w},${ga.y + ga.h / 2} H${rx} V${gb.y + gb.h / 2} H${gb.x + gb.w}`;
                  lx = rx - 4;
                  ly = ga.y + ga.h / 2 - 5;
                } else if (b.row - a.row > 1) {
                  const lxr = laneX + 10;
                  d = `M${ga.x},${ga.y + ga.h / 2} H${lxr} V${gb.y + gb.h / 2} H${gb.x}`;
                  lx = lxr + 4;
                  ly = ga.y + ga.h / 2 - 5;
                } else {
                  const x1 = ga.x + ga.w / 2;
                  const x2 = gb.x + gb.w / 2;
                  const y1 = ga.y + ga.h;
                  const y2 = gb.y;
                  const mid = y1 + (y2 - y1) / 2;
                  d = x1 === x2 ? `M${x1},${y1} V${y2}` : `M${x1},${y1} V${mid} H${x2} V${y2}`;
                  lx = x1 + 6;
                  ly = y1 + 14;
                }
                return (
                  <g key={k}>
                    <path d={d} className={`fc-edge ${e.label === "nee" ? "no" : ""}`} markerEnd="url(#fc-arrow)" />
                    {e.label && <text x={lx} y={ly} className="fc-edge-label" textAnchor={e.label === "nee" ? "end" : "start"}>{e.label}</text>}
                  </g>
                );
              })}
              {lane.nodes.map((n) => (
                <g key={n.id} data-code={n.code} data-testid={`flow-node-${n.id}`} onClick={() => onPick(n)} style={{ cursor: "pointer" }}>
                  <NodeShape n={n} g={geom(n, laneX)} active={!!selectedCode && n.code === selectedCode} related={!!selectedBlock && n.block === selectedBlock} />
                </g>
              ))}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
