import { GitFork, TrafficCone, Radar, TrainFront, ArrowLeftRight } from "lucide-react";
import { Block, BlockType } from "./types";

export const BLOCK_META: Record<BlockType, { label: string; prefix: string; icon: any; color: string; hint: string }> = {
  turnout: { label: "Wissel", prefix: "W", icon: GitFork, color: "var(--c-turnout)", hint: "spoel of servo" },
  signal: { label: "Sein", prefix: "S", icon: TrafficCone, color: "var(--c-signal)", hint: "2- of 3-lichts" },
  detector: { label: "Bezetmelder", prefix: "B", icon: Radar, color: "var(--c-detector)", hint: "interrupt of polling" },
  station: { label: "Stationstop", prefix: "ST", icon: TrainFront, color: "var(--c-station)", hint: "melder + sein + wachttijd" },
  shuttle: { label: "Pendeltraject", prefix: "P", icon: ArrowLeftRight, color: "var(--c-shuttle)", hint: "motor A ⇄ B" },
};

export const BLOCK_ORDER: BlockType[] = ["turnout", "signal", "detector", "station", "shuttle"];

const DEFAULTS: Record<BlockType, Record<string, any>> = {
  turnout: { mode: "coil", pin_recht: null, pin_afbuigend: null, pin_servo: null, pulse_ms: 250, angle_recht: 80, angle_afbuigend: 100, initial: "recht" },
  signal: { aspects: 2, pin_rood: null, pin_groen: null, pin_geel: null, initial: "rood", interlock: [] },
  detector: { input: "poll", pin: null, active_low: true, debounce_ms: 50, on_occupied: [], on_free: [] },
  station: { detector: null, signal: null, dwell_ms: 8000, pin_relais: null },
  shuttle: { pin_pwm: null, pin_richting: null, detector_a: null, detector_b: null, speed: 150, dwell_ms: 5000 },
};

export function newBlock(type: BlockType, existing: Block[]): Block {
  const prefix = BLOCK_META[type].prefix;
  let n = 1;
  const names = new Set(existing.map((b) => b.name.toUpperCase()));
  while (names.has(`${prefix}${n}`)) n++;
  return { id: crypto.randomUUID(), type, name: `${prefix}${n}`, config: JSON.parse(JSON.stringify(DEFAULTS[type])) };
}
