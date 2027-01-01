import data from '../benchmark.json'
import { LineChart, type Series } from '../components/LineChart'
import { PageHead } from '../components/PageHead'
import { copy } from '../copy'

const c = copy.method
/** Fixed colours, checked for colour-blind readers. */
const COLOURS = { genetic: '#007c9e', paper: '#17302f', annealing: '#ad451c', greedy: '#b8860b', random: '#8b6fb0' }

function lines(sweep: 'days' | 'places', value: 'fitness_mean' | 'cpu_seconds_mean' | 'longest_ride_mean'): Series[] {
  return Object.entries(COLOURS).map(([key, colour]) => ({
    key, colour, label: c.methods[key],
    points: data.rows.filter((r) => r.sweep === sweep && r.scheduler === key).map((r) => ({ x: r[sweep], y: r[value] })),
  }))
}

function List({ title, points }: { title: string; points: string[] }) {
  return (
    <section className="mb-10">
      <h2>{title}</h2>
      <ul className="mt-3 list-disc space-y-2 pl-5 marker:text-clay">{points.map((p) => <li key={p}>{p}</li>)}</ul>
    </section>
  )
}

export function Method() {
  const score = (n: number) => n.toFixed(1)
  const ride = (who: string) => data.rows.find((r) => r.sweep === 'days' && r.days === 3 && r.scheduler === who)!.longest_ride_mean
  return (
    <>
      <PageHead title={c.title}><p>{c.lead}</p></PageHead>
      <div className="page">
        <div className="max-w-3xl">
          {c.sections.map(([title, points]) => <List key={title} title={title} points={points} />)}
        </div>
        <section className="mb-12" aria-labelledby="results">
          <h2 id="results">{c.resultsTitle}</h2>
          <p className="mt-3 max-w-3xl">{c.results(data.runs)}</p>
          <ul className="mt-6 flex flex-wrap gap-x-7 gap-y-1 font-semibold">
            {Object.entries(COLOURS).map(([k, colour]) => (
              <li key={k} className="flex items-center gap-2"><span className="size-3 rounded-full" style={{ background: colour }} /> {c.methods[k]}</li>
            ))}
          </ul>
          <div className="mt-6 grid gap-x-12 gap-y-10 rounded-2xl border border-line bg-white p-4 sm:p-7 lg:grid-cols-2">
            <LineChart title={c.byDays} note={c.byDaysNote} series={lines('days', 'fitness_mean')} xLabel={c.axisDays} yLabel={c.axisScore} ticks={[1.5, 2, 2.5, 3, 3.5, 4]} format={score} />
            <LineChart title={c.byPlaces} note={c.byPlacesNote} series={lines('places', 'fitness_mean')} xLabel={c.axisPlaces} yLabel={c.axisScore} ticks={[1.5, 2, 2.5, 3, 3.5, 4]} format={score} />
            <LineChart title={c.byRide} note={c.byDaysNote} series={lines('days', 'longest_ride_mean')} xLabel={c.axisDays} yLabel={c.axisRide} ticks={[0, 50, 100, 150, 200]} format={(n) => String(n)} />
            <LineChart title={c.byTime} note={c.byDaysNote} series={lines('days', 'cpu_seconds_mean')} xLabel={c.axisDays} yLabel={c.axisTime} ticks={[0, 0.1, 0.2, 0.3, 0.4]} format={score} />
            <div className="lg:col-span-2">
              <ul className="list-disc space-y-3 pl-5 marker:text-clay">{c.findings(data.wins, data.draws, { ours: ride('genetic'), paper: ride('paper') }).map((f) => <li key={f}>{f}</li>)}</ul>
              <details className="mt-5">
                <summary className="link min-h-11 cursor-pointer">{c.table}</summary>
                <table className="mt-2 w-full text-left text-base tabular-nums">
                  <thead><tr><th scope="col" className="border-b-2 border-bay-700 py-1">{c.axisDays}</th>{Object.keys(COLOURS).map((k) => <th key={k} scope="col" className="border-b-2 border-bay-700 py-1 pl-3">{c.methods[k].split(/[:(]/)[0]}</th>)}</tr></thead>
                  <tbody>
                    {lines('days', 'fitness_mean')[0].points.map((p, i) => (
                      <tr key={p.x} className="border-b border-line">
                        <th scope="row" className="py-1">{p.x}</th>
                        {lines('days', 'fitness_mean').map((s) => <td key={s.key} className="py-1 pl-3">{s.points[i].y.toFixed(2)}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </details>
            </div>
          </div>
        </section>
        <div className="max-w-3xl">
          <List title={c.limits[0]} points={c.limits[1]} />
          <h2>{c.researchTitle}</h2>
          <p className="mt-3">{c.research}</p>
        </div>
      </div>
    </>
  )
}
