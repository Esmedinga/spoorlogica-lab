export type BlockType = "turnout" | "signal" | "detector" | "station" | "shuttle";
export type BoardId = "uno" | "mega";

export interface Action {
  target: string | null;
  state: string;
}

export interface Block {
  id: string;
  type: BlockType;
  name: string;
  config: Record<string, any>;
}

export interface Project {
  id?: string;
  name: string;
  board: BoardId;
  port: string | null;
  blocks: Block[];
  created_at?: string;
  updated_at?: string;
}

export interface PinOption {
  pin: number;
  label: string;
  tags: string[];
  interrupt: boolean;
  pwm: boolean;
}

export interface BoardInfo {
  id: BoardId;
  name: string;
  fqbn: string;
  flash: number;
  sram: number;
  pins: PinOption[];
}

export interface Issue {
  level: "error" | "warning" | "info";
  code: string;
  msg: string;
  block?: string | null;
  nodes: string[];
  hint?: string | null;
}

export interface PinMapEntry {
  pin: number | null;
  label: string;
  block: string;
  block_name: string;
  type: BlockType;
  role: string;
  status: "ok" | "warning" | "error";
}

export interface FlowNode {
  id: string;
  shape: "start" | "process" | "interrupt" | "poll" | "timer" | "event" | "decision" | "action" | "end";
  label: string;
  detail: string;
  row: number;
  depth: number;
  code: string;
  block?: string | null;
  warn: string[];
}

export interface FlowEdge {
  from: string;
  to: string;
  label?: string | null;
}

export interface Lane {
  id: string;
  title: string;
  kind: string;
  nodes: FlowNode[];
  edges: FlowEdge[];
}

export interface Memory {
  flash: number;
  sram: number;
  flash_max: number;
  sram_max: number;
  flash_pct: number;
  sram_pct: number;
}

export interface BuildResult {
  code: string;
  line_map: Record<string, number[][]>;
  flowchart: { lanes: Lane[] };
  issues: Issue[];
  pin_map: PinMapEntry[];
  memory: Memory;
  counts: { error: number; warning: number; info: number };
  ok: boolean;
}

export interface Port {
  port: string;
  description?: string;
  vid_pid?: string | null;
  detected_board?: BoardId | null;
  clone?: string | null;
}

export interface Toolchain {
  cli: boolean;
  path: string | null;
  version: string | null;
  avr_core: boolean;
  hint: string | null;
}

export interface Run {
  id: string;
  kind: "compile" | "upload";
  simulated: boolean;
  scenario: string | null;
  port: string | null;
  success: boolean;
  log: string[];
  hints: string[];
  size: { flash: number | null; sram: number | null } | null;
  created_at: string;
}

export interface CheckItem {
  id: string;
  label: string;
  status: "ok" | "warning" | "error" | "skip";
  detail: string;
  fix: string[];
}

export interface SystemCheck {
  items: CheckItem[];
  ports: Port[];
  status: "ok" | "warning" | "error";
}
