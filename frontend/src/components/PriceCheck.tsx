import type { UseQueryResult } from '@tanstack/react-query'
import type { Quote } from '../api/client'
import { copy } from '../copy'
import { money } from '../format'
import { useSettled, workable } from '../quote'
import { Icon } from './Icon'
import { Notice, Sample } from './ui'

const c = copy.quote

/** The lowest price for the details entered so far, and whether the budget covers it. */
export function PriceCheck({ quote, budget, group, onUse, compact }: {
  quote: UseQueryResult<Quote>; budget: number; group: number; onUse: (budget: number) => void; compact?: boolean
}) {
  const typed = useSettled(budget, 400)
  const q = quote.data
  if (quote.error) return <p className="text-muted">{c.failed}</p>
  if (!q) return <p role="status" className="text-muted">{c.checking}</p>
  if (q.minimum === null)
    return <Notice tone="clay" role="status"><strong>{c.problem}.</strong> {q.problem}</Notice>
  const min = q.minimum
  const short = min - typed
  return (
    <div className={`transition-opacity ${quote.isPlaceholderData ? 'opacity-60' : ''}`}>
      <div role="status" className={compact ? 'flex flex-wrap items-center gap-x-8 gap-y-3' : 'space-y-3'}>
        <p className="leading-snug">
          <span className="text-2xl font-bold tabular-nums">{c.from(money(min))}</span>{' '}
          <span className="text-muted">{c.scope(copy.people(group), copy.form.nights(q.nights).toLowerCase())}</span> <Sample />
        </p>
        {!typed ? (
          <p className="text-muted">{c.enter}</p>
        ) : short > 0 ? (
          <div data-testid="too-low" className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl bg-clay-100 px-4 py-2">
            <p><strong className="text-clay-dark">{c.low}.</strong> {c.lowText(money(min), money(short))}</p>
            <button type="button" className="btn-quiet px-4! py-1!" onClick={() => onUse(workable(min))}>{c.use(money(workable(min)))}</button>
          </div>
        ) : (
          <p className="rounded-xl bg-bay-100 px-4 py-2"><strong className="text-bay-700">{c.ok}.</strong> {c.okText(money(-short))}</p>
        )}
      </div>
      <p className={`font-semibold ${compact ? 'sr-only' : 'mt-4'}`}>{c.modes}</p>
      <ul aria-label={c.modes} className={compact ? 'mt-2 flex flex-wrap gap-x-7 gap-y-1' : 'mt-1 divide-y divide-line border-y border-line'}>
        {q.modes.map((m) => (
          <li key={m.mode} className={`flex items-center gap-2 ${compact ? '' : 'py-2'}`}>
            <Icon name={m.mode} className="size-5 text-clay" />
            <span className={compact ? '' : 'grow'}>
              {copy.mode(m.mode)}
              {!compact && m.minimum !== null && <span className="block text-base leading-snug text-muted">{c.fare(money(m.travel / group / 2))}</span>}
            </span>
            {m.minimum === null ? (
              <span className="text-base text-muted">{c.none}</span>
            ) : (
              <span className="text-right font-semibold tabular-nums">
                {money(m.minimum)}
                {compact && <span className="ml-1.5 text-base font-normal text-muted">({c.fare(money(m.travel / group / 2))})</span>}
                {!!typed && <span className={`ml-1 text-base font-normal ${m.minimum <= typed ? 'text-bay-700' : 'text-clay-dark'} ${compact ? 'sr-only' : 'block'}`}>{m.minimum <= typed ? c.fits : c.above}</span>}
              </span>
            )}
          </li>
        ))}
      </ul>
      {!compact && <p className="mt-2 text-base text-muted">{c.covers}</p>}
    </div>
  )
}
