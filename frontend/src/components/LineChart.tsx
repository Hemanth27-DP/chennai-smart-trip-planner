import { useState } from 'react'

export type Series = { key: string; label: string; colour: string; points: { x: number; y: number }[] }
const [W, H, LEFT, RIGHT, TOP, BOTTOM] = [560, 290, 46, 14, 14, 44]

/** A small line chart. Move over it, or use the arrow keys, to read every method at one point. */
export function LineChart({ title, note, series, xLabel, yLabel, ticks, format }: {
  title: string; note?: string; series: Series[]; xLabel: string; yLabel: string; ticks: number[]; format: (n: number) => string
}) {
  const [at, setAt] = useState<number | null>(null)
  const xs = series[0].points.map((p) => p.x)
  const step = (W - LEFT - RIGHT) / (xs.length - 1) // evenly spaced, because the numbers of places are not
  const px = (i: number) => LEFT + i * step
  const [low, high] = [ticks[0], ticks.at(-1)!]
  const py = (y: number) => H - BOTTOM - ((y - low) / (high - low)) * (H - TOP - BOTTOM)
  const move = (by: number) => setAt((i) => Math.min(xs.length - 1, Math.max(0, (i ?? (by > 0 ? -1 : xs.length)) + by)))
  return (
    <figure className="min-w-0">
      <figcaption>
        <h3>{title}</h3>
        {note && <p className="text-base text-muted">{note}</p>}
      </figcaption>
      <div className="relative mt-2">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}. ${yLabel}.`} tabIndex={0} className="w-full touch-pan-y"
          onKeyDown={(e) => {
            if (e.key === 'ArrowRight') move(1)
            if (e.key === 'ArrowLeft') move(-1)
          }}
          onPointerLeave={() => setAt(null)} onBlur={() => setAt(null)}
          onPointerMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect()
            setAt(Math.min(xs.length - 1, Math.max(0, Math.round((((e.clientX - box.left) / box.width) * W - LEFT) / step))))
          }}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={LEFT} x2={W - RIGHT} y1={py(t)} y2={py(t)} className="stroke-line" />
              <text x={LEFT - 8} y={py(t) + 5} textAnchor="end" className="fill-muted text-[14px]">{format(t)}</text>
            </g>
          ))}
          {xs.map((x, i) => <text key={x} x={px(i)} y={H - BOTTOM + 20} textAnchor="middle" className="fill-muted text-[14px]">{x}</text>)}
          <text x={(W + LEFT) / 2} y={H - 4} textAnchor="middle" className="fill-muted text-[14px]">{xLabel}</text>
          {at !== null && <line x1={px(at)} x2={px(at)} y1={TOP} y2={H - BOTTOM} className="stroke-muted" />}
          {series.map((s) => (
            <g key={s.key}>
              <polyline fill="none" stroke={s.colour} strokeWidth={2} points={s.points.map((p, i) => `${px(i)},${py(p.y)}`).join(' ')} />
              {s.points.map((p, i) => <circle key={p.x} cx={px(i)} cy={py(p.y)} r={at === i ? 6 : 4} fill={s.colour} stroke="#fff" strokeWidth={2} />)}
            </g>
          ))}
        </svg>
        {at !== null && (
          <div role="status" className={`pointer-events-none absolute top-2 rounded-lg border border-line bg-white px-3 py-2 text-base shadow-lg ${at > xs.length / 2 ? 'left-12' : 'right-2'}`}>
            <p className="font-semibold">{xLabel}: {xs[at]}</p>
            {[...series].sort((a, b) => b.points[at].y - a.points[at].y).map((s) => (
              <p key={s.key} className="flex items-center gap-2 leading-snug">
                <span className="size-2.5 rounded-full" style={{ background: s.colour }} /> {s.label.split(/[:(]/)[0]} <strong className="ml-auto pl-3 tabular-nums">{s.points[at].y.toFixed(2)}</strong>
              </p>
            ))}
          </div>
        )}
      </div>
      <p className="text-base text-muted">{yLabel}</p>
    </figure>
  )
}
