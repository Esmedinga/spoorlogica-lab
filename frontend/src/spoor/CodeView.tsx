import React, { useEffect, useMemo, useRef } from "react";

interface Props {
  code: string;
  lineMap: Record<string, number[][]>;
  selectedCode: string | null;
  onPickLine: (line: number) => void;
}

const KW = /\b(void|bool|const|uint8_t|unsigned|long|int|if|else|return|enum|volatile|true|false|HIGH|LOW|INPUT|INPUT_PULLUP|OUTPUT|CHANGE)\b/g;
const FN = /\b(digitalWrite|digitalRead|pinMode|analogWrite|millis|delay|attachInterrupt|digitalPinToInterrupt|noInterrupts|interrupts)\b/g;

function highlight(line: string): string {
  const esc = line.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const ci = esc.indexOf("//");
  const body = ci >= 0 ? esc.slice(0, ci) : esc;
  const comment = ci >= 0 ? `<span class="tk-c">${esc.slice(ci)}</span>` : "";
  const out = body
    .replace(/(#include\s*&lt;[^&]*&gt;)/g, '<span class="tk-p">$1</span>')
    .replace(KW, '<span class="tk-k">$1</span>')
    .replace(FN, '<span class="tk-f">$1</span>')
    .replace(/\b(\d+)\b/g, '<span class="tk-n">$1</span>');
  return out + comment;
}

export default function CodeView({ code, lineMap, selectedCode, onPickLine }: Props) {
  const lines = useMemo(() => code.split("\n"), [code]);
  const html = useMemo(() => lines.map(highlight), [lines]);
  const ref = useRef<HTMLDivElement>(null);
  const ranges = (selectedCode && lineMap[selectedCode]) || [];
  const hl = (n: number) => ranges.some(([a, b]) => n >= a && n <= b);

  useEffect(() => {
    if (!ranges.length || !ref.current) return;
    const el = ref.current.querySelector(`[data-line="${ranges[0][0]}"]`) as HTMLElement | null;
    el?.scrollIntoView({ block: "center", behavior: "smooth" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCode, code]);

  return (
    <div className="sb-code" ref={ref} data-testid="code-preview">
      {html.map((h, i) => (
        <div key={i} data-line={i + 1} className={`sb-code-line ${hl(i + 1) ? "hl" : ""}`} onClick={() => onPickLine(i + 1)} data-testid={`code-line-${i + 1}`}>
          <span className="sb-code-no">{i + 1}</span>
          <span className="sb-code-txt" dangerouslySetInnerHTML={{ __html: h || "&nbsp;" }} />
        </div>
      ))}
    </div>
  );
}
