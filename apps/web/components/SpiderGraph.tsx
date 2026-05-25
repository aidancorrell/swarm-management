"use client";

import { useState } from "react";

/**
 * SVG radar/spider chart for an agent's ability scores.
 * No external deps — pure SVG geometry.
 */

interface SpiderGraphProps {
  /** Axis label → score (0-100) */
  abilities: Record<string, number>;
  size?: number;
  /** Tailwind-compatible hex color for the fill/stroke */
  color?: string;
  label?: string;
  /** Show a selection ring around the chart */
  selected?: boolean;
  /** Called when the user clicks the chart */
  onSelect?: () => void;
}

export function SpiderGraph({
  abilities,
  size = 160,
  color = "#6366f1",
  label,
  selected = false,
  onSelect,
}: SpiderGraphProps) {
  const [hovered, setHovered] = useState(false);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number }>({
    x: 0,
    y: 0,
  });

  // Take up to 8 axes; sort descending so highest scores are most prominent.
  const entries = Object.entries(abilities)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);
  const n = entries.length;
  if (n < 3) return null;

  const cx = size / 2;
  const cy = size / 2;
  const r = size * 0.36; // polygon radius at max score
  const labelOffset = r + 14; // label ring radius

  const angleStep = (2 * Math.PI) / n;
  const angle = (i: number) => i * angleStep - Math.PI / 2;

  const polarToXY = (dist: number, i: number): [number, number] => [
    cx + dist * Math.cos(angle(i)),
    cy + dist * Math.sin(angle(i)),
  ];

  // Concentric guide rings at 25 / 50 / 75 / 100
  const rings = [25, 50, 75, 100];
  const ringPolygon = (pct: number) =>
    entries
      .map((_, i) => polarToXY((pct / 100) * r, i).join(","))
      .join(" ");

  // Filled score polygon
  const scorePolygon = entries
    .map(([, score], i) => polarToXY((score / 100) * r, i).join(","))
    .join(" ");

  const isInteractive = !!onSelect;

  function handleMouseMove(e: React.MouseEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    setTooltipPos({
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
    });
  }

  return (
    <figure
      className="flex flex-col items-center gap-1"
      style={{ position: "relative" }}
    >
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        aria-label={label ?? "Agent ability spider chart"}
        style={{
          cursor: isInteractive ? "pointer" : "default",
          borderRadius: "50%",
          outline:
            selected
              ? `2px solid ${color}`
              : hovered && isInteractive
                ? `2px solid color-mix(in srgb, ${color} 50%, transparent)`
                : "none",
          outlineOffset: "2px",
          transition: "outline 0.15s",
        }}
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        onMouseMove={handleMouseMove}
        onClick={isInteractive ? onSelect : undefined}
      >
        {/* Guide rings */}
        {rings.map((p) => (
          <polygon
            key={p}
            points={ringPolygon(p)}
            fill="none"
            stroke="#1a2a4a"
            strokeWidth={0.75}
          />
        ))}

        {/* Axis lines */}
        {entries.map(([axisLabel], i) => {
          const [x, y] = polarToXY(r, i);
          const [lx, ly] = polarToXY(labelOffset, i);
          const anchor =
            lx < cx - 4 ? "end" : lx > cx + 4 ? "start" : "middle";
          return (
            <g key={axisLabel}>
              <line
                x1={cx}
                y1={cy}
                x2={x}
                y2={y}
                stroke="#1a2a4a"
                strokeWidth={0.75}
              />
              <text
                x={lx}
                y={ly}
                fontSize={7}
                textAnchor={anchor}
                dominantBaseline="middle"
                fill="#4a6fa5"
                fontFamily="monospace"
              >
                {axisLabel}
              </text>
            </g>
          );
        })}

        {/* Score fill */}
        <polygon
          points={scorePolygon}
          style={{ fill: color, stroke: color }}
          fillOpacity={0.18}
          strokeWidth={1.5}
          strokeLinejoin="round"
        />

        {/* Score dots */}
        {entries.map(([, score], i) => {
          const [x, y] = polarToXY((score / 100) * r, i);
          return (
            <circle key={i} cx={x} cy={y} r={2.5} style={{ fill: color }} />
          );
        })}
      </svg>

      {/* Hover tooltip */}
      {hovered && (
        <div
          style={{
            position: "absolute",
            left: tooltipPos.x + 8,
            top: tooltipPos.y + 8,
            zIndex: 50,
            pointerEvents: "none",
            background: "#0a1525",
            color: "#e2e8f0",
            border: "2px solid #4fc3f7",
            padding: "6px 8px",
            fontSize: 10,
            minWidth: 120,
            boxShadow: "3px 3px 0 #070b14",
            fontFamily: "monospace",
          }}
        >
          {entries.map(([axisLabel, score]) => (
            <div
              key={axisLabel}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                marginBottom: 3,
              }}
            >
              <span style={{ width: 60, flexShrink: 0, color: "#94a3b8" }}>
                {axisLabel}
              </span>
              <div
                style={{
                  flex: 1,
                  height: 4,
                  background: "#334155",
                  borderRadius: 2,
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${score}%`,
                    height: "100%",
                    background: color,
                    borderRadius: 2,
                  }}
                />
              </div>
              <span style={{ width: 24, textAlign: "right", color: "#f1f5f9" }}>
                {score}
              </span>
            </div>
          ))}
        </div>
      )}

      {label && (
        <figcaption className="text-[10px] font-medium text-slate-500 tracking-wide uppercase">
          {label}
        </figcaption>
      )}
    </figure>
  );
}

/**
 * Flatten all ability sub-dicts (languages, domains, task_types) into a
 * single Record<string, number> suitable for SpiderGraph.
 *
 * Picks the highest-scoring axes across all groups, up to `maxAxes`.
 */
export function flattenAbilities(
  abilities: {
    languages?: Record<string, number>;
    domains?: Record<string, number>;
    task_types?: Record<string, number>;
    [k: string]: Record<string, number> | undefined;
  },
  maxAxes = 8,
): Record<string, number> {
  const merged: Record<string, number> = {};
  for (const group of Object.values(abilities)) {
    if (!group) continue;
    for (const [k, v] of Object.entries(group)) {
      // Keep the max if the same key appears in multiple groups.
      merged[k] = Math.max(merged[k] ?? 0, v);
    }
  }
  // Return top `maxAxes` by score.
  return Object.fromEntries(
    Object.entries(merged)
      .sort((a, b) => b[1] - a[1])
      .slice(0, maxAxes),
  );
}
