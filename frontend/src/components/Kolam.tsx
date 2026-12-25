/** A pulli kolam: one looping line drawn around a diamond of dots, as on Tamil doorsteps. */
const H = 10 // half the distance between dots
const SIDES = [[0, -1], [1, 0], [0, 1], [-1, 0]] as const // N E S W

function paths(size: number) {
  const r = (size - 1) / 2
  const has = (x: number, y: number) => Math.abs(x) + Math.abs(y) <= r
  const dots: [number, number][] = []
  let d = ''
  for (let y = -r; y <= r; y++)
    for (let x = -r; x <= r; x++) {
      if (!has(x, y)) continue
      const [cx, cy] = [x * 2 * H, y * 2 * H]
      dots.push([cx, cy])
      const open = [0, 1, 2, 3].filter((s) => has(x + SIDES[s][0], y + SIDES[s][1]))
      open.forEach((s, i) => {
        const e = open[(i + 1) % open.length]
        const turn = (e - s + 4) % 4 || 4 // quarter turns walked around the dot
        const reach = [0, 0, 11, 17, 31][turn]
        const [sx, sy] = SIDES[s]
        const [ex, ey] = SIDES[e]
        const from = [cx + sx * H, cy + sy * H]
        const to = [cx + ex * H, cy + ey * H]
        // Leave the crossing at 45 degrees towards the next side clockwise; arrive the same way.
        const c1 = [from[0] + (-sx - sy) * reach * 0.707, from[1] + (-sy + sx) * reach * 0.707]
        const c2 = [to[0] + (-ex + ey) * reach * 0.707, to[1] + (-ey - ex) * reach * 0.707]
        d += turn === 1 ? `M${from}L${to}` : `M${from}C${c1} ${c2} ${to}`
      })
    }
  return { d, dots, box: r * 2 * H + H * 2 }
}

export function Kolam({ size = 7, className }: { size?: number; className?: string }) {
  const { d, dots, box } = paths(size)
  return (
    <svg viewBox={`${-box} ${-box} ${box * 2} ${box * 2}`} className={className} aria-hidden="true">
      <path className="kolam-line" pathLength={1} d={d} fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" />
      {dots.map(([x, y]) => (
        <circle key={`${x},${y}`} cx={x} cy={y} r={1.5} className="fill-white" />
      ))}
    </svg>
  )
}
