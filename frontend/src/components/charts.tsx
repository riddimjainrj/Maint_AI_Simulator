// Small dependency-free SVG charts for the EDA page.
// Colours follow one rule each: two categorical series (no failure / failure), one
// sequential hue for single-series bars, and a blue-grey-red diverging scale for
// correlations. Every mark has a native SVG <title> tooltip.

import { COLORS } from './chartColors'

const fmt = (value: number, digits = 1) =>
  Math.abs(value) >= 1000 ? value.toFixed(0) : value.toFixed(digits)

const tickLabel = (t: number) => (Number.isInteger(t) ? t.toFixed(0) : t.toFixed(1))

function niceTicks(min: number, max: number, count = 4): number[] {
  if (max <= min) return [min]
  const raw = (max - min) / count
  const magnitude = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw
  const ticks: number[] = []
  for (let t = Math.ceil(min / step) * step; t <= max + 1e-9; t += step) ticks.push(t)
  return ticks
}

export function Legend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <div className="flex flex-wrap gap-4 text-xs text-slate-600">
      {items.map((item) => (
        <span key={item.label} className="flex items-center gap-1.5">
          <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: item.color }} />
          {item.label}
        </span>
      ))}
    </div>
  )
}

/**
 * Histogram of one feature for both classes, each normalised to the share of its own
 * class (failures are ~3% of rows, so raw counts would hide them). Drawn as two
 * frequency polygons on one shared axis.
 */
export function ClassHistogram({
  edges,
  countsA,
  countsB,
  unit,
}: {
  edges: number[]
  countsA: number[]
  countsB: number[]
  unit: string
}) {
  const width = 320
  const height = 160
  const pad = { left: 36, right: 8, top: 8, bottom: 28 }
  const totalA = countsA.reduce((a, b) => a + b, 0) || 1
  const totalB = countsB.reduce((a, b) => a + b, 0) || 1
  const shareA = countsA.map((c) => (100 * c) / totalA)
  const shareB = countsB.map((c) => (100 * c) / totalB)
  const yMax = Math.max(...shareA, ...shareB, 1)
  const xMin = edges[0]
  const xMax = edges[edges.length - 1]
  const x = (v: number) => pad.left + ((v - xMin) / (xMax - xMin || 1)) * (width - pad.left - pad.right)
  const y = (v: number) => height - pad.bottom - (v / yMax) * (height - pad.top - pad.bottom)
  const mids = edges.slice(0, -1).map((e, i) => (e + edges[i + 1]) / 2)
  const path = (shares: number[]) =>
    shares.map((s, i) => `${i === 0 ? 'M' : 'L'}${x(mids[i]).toFixed(1)},${y(s).toFixed(1)}`).join('')
  const binWidth = x(edges[1]) - x(edges[0])

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img">
      {niceTicks(0, yMax).map((t) => (
        <g key={t}>
          <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={COLORS.grid} />
          <text x={pad.left - 4} y={y(t) + 3} textAnchor="end" fontSize={9} fill={COLORS.muted}>
            {tickLabel(t)}%
          </text>
        </g>
      ))}
      {niceTicks(xMin, xMax).map((t) => (
        <text key={t} x={x(t)} y={height - pad.bottom + 12} textAnchor="middle" fontSize={9} fill={COLORS.muted}>
          {tickLabel(t)}
        </text>
      ))}
      <text x={width - pad.right} y={height - 4} textAnchor="end" fontSize={9} fill={COLORS.muted}>
        {unit}
      </text>
      <path d={path(shareA)} fill="none" stroke={COLORS.noFailure} strokeWidth={2} />
      <path d={path(shareB)} fill="none" stroke={COLORS.failure} strokeWidth={2} />
      {mids.map((m, i) => (
        <rect
          key={m}
          x={x(edges[i])}
          y={pad.top}
          width={binWidth}
          height={height - pad.top - pad.bottom}
          fill="transparent"
          className="hover:fill-slate-500/10"
        >
          <title>
            {`${fmt(edges[i])}–${fmt(edges[i + 1])} ${unit}\nNo failure: ${countsA[i]} rows (${fmt(shareA[i])}%)\nFailure: ${countsB[i]} rows (${fmt(shareB[i])}%)`}
          </title>
        </rect>
      ))}
    </svg>
  )
}

interface Box {
  q1: number
  median: number
  q3: number
  whisker_low: number
  whisker_high: number
  outlier_count: number
  count: number
  mean: number
}

/** Horizontal Tukey box plots, one row per class, on a shared axis. */
export function BoxPlots({ rows, unit }: { rows: { label: string; color: string; box: Box }[]; unit: string }) {
  const width = 320
  const rowHeight = 30
  const pad = { left: 70, right: 10, top: 6, bottom: 20 }
  const height = pad.top + rows.length * rowHeight + pad.bottom
  const lo = Math.min(...rows.map((r) => r.box.whisker_low))
  const hi = Math.max(...rows.map((r) => r.box.whisker_high))
  const x = (v: number) => pad.left + ((v - lo) / (hi - lo || 1)) * (width - pad.left - pad.right)

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img">
      {niceTicks(lo, hi).map((t) => (
        <g key={t}>
          <line x1={x(t)} x2={x(t)} y1={pad.top} y2={height - pad.bottom} stroke={COLORS.grid} />
          <text x={x(t)} y={height - 6} textAnchor="middle" fontSize={9} fill={COLORS.muted}>
            {tickLabel(t)}
          </text>
        </g>
      ))}
      {rows.map((row, i) => {
        const cy = pad.top + i * rowHeight + rowHeight / 2
        const b = row.box
        return (
          <g key={row.label}>
            <text x={pad.left - 6} y={cy + 3} textAnchor="end" fontSize={10} fill={COLORS.text}>
              {row.label}
            </text>
            <line x1={x(b.whisker_low)} x2={x(b.whisker_high)} y1={cy} y2={cy} stroke={row.color} strokeWidth={1.5} />
            <rect
              x={x(b.q1)}
              y={cy - 8}
              width={Math.max(x(b.q3) - x(b.q1), 1)}
              height={16}
              rx={3}
              fill={row.color}
              fillOpacity={0.25}
              stroke={row.color}
              strokeWidth={1.5}
            >
              <title>
                {`${row.label} (n=${b.count})\nmedian ${fmt(b.median)} ${unit}, mean ${fmt(b.mean)}\nIQR ${fmt(b.q1)}–${fmt(b.q3)}\nwhiskers ${fmt(b.whisker_low)}–${fmt(b.whisker_high)}\n${b.outlier_count} outlier(s)`}
              </title>
            </rect>
            <line x1={x(b.median)} x2={x(b.median)} y1={cy - 8} y2={cy + 8} stroke={row.color} strokeWidth={2} />
          </g>
        )
      })}
    </svg>
  )
}

/** Diverging blue (−1) → grey (0) → red (+1). */
function divergingColor(value: number): string {
  const neutral = [239, 239, 239]
  const pole = value >= 0 ? [236, 70, 71] : [37, 125, 224]
  const t = Math.min(Math.abs(value), 1)
  const c = neutral.map((n, i) => Math.round(n + (pole[i] - n) * t))
  return `rgb(${c[0]},${c[1]},${c[2]})`
}

export function CorrelationHeatmap({
  columns,
  labels,
  matrix,
}: {
  columns: string[]
  labels: Record<string, string>
  matrix: number[][]
}) {
  const cell = 40
  const left = 130
  const top = 8
  const bottom = 90
  const n = columns.length
  const width = left + n * cell + 8
  const height = top + n * cell + bottom
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full max-w-3xl" role="img">
      {matrix.map((row, i) =>
        row.map((value, j) => (
          <g key={`${i}-${j}`}>
            <rect
              x={left + j * cell + 1}
              y={top + i * cell + 1}
              width={cell - 2}
              height={cell - 2}
              rx={3}
              fill={divergingColor(value)}
            >
              <title>{`${labels[columns[i]] ?? columns[i]} × ${labels[columns[j]] ?? columns[j]}: ${value.toFixed(3)}`}</title>
            </rect>
            <text
              x={left + j * cell + cell / 2}
              y={top + i * cell + cell / 2 + 3}
              textAnchor="middle"
              fontSize={9}
              fill={Math.abs(value) > 0.6 ? '#ffffff' : COLORS.text}
              pointerEvents="none"
            >
              {value.toFixed(2)}
            </text>
          </g>
        )),
      )}
      {columns.map((c, i) => (
        <g key={c}>
          <text x={left - 6} y={top + i * cell + cell / 2 + 3} textAnchor="end" fontSize={10} fill={COLORS.text}>
            {labels[c] ?? c}
          </text>
          <text
            transform={`translate(${left + i * cell + cell / 2},${top + n * cell + 6}) rotate(-45)`}
            textAnchor="end"
            fontSize={10}
            fill={COLORS.text}
          >
            {labels[c] ?? c}
          </text>
        </g>
      ))}
    </svg>
  )
}

/** Single-series horizontal bars with direct value labels. */
export function HorizontalBars({
  items,
  format,
}: {
  items: { label: string; value: number; tooltip: string }[]
  format: (v: number) => string
}) {
  const max = Math.max(...items.map((i) => i.value), 1e-9)
  return (
    <div className="space-y-1.5">
      {items.map((item) => (
        <div key={item.label} className="grid grid-cols-[10rem_1fr_4.5rem] items-center gap-2 text-sm" title={item.tooltip}>
          <span className="truncate text-slate-700">{item.label}</span>
          <div className="h-4 rounded bg-slate-100">
            <div
              className="h-4 rounded"
              style={{ width: `${(100 * item.value) / max}%`, background: COLORS.bar }}
            />
          </div>
          <span className="text-right tabular-nums text-slate-700">{format(item.value)}</span>
        </div>
      ))}
    </div>
  )
}
