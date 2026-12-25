import type { PlanSummary } from '../api/client'
import { copy } from '../copy'
import { money } from '../format'
import { Est, Notice, Sample } from './ui'

export function BudgetTag({ plan }: { plan: PlanSummary }) {
  return plan.within_budget ? (
    <span className="font-semibold text-bay-700">{copy.trip.within} <span className="font-normal text-muted">({copy.trip.left(money(plan.remaining))})</span></span>
  ) : (
    <span className="font-semibold text-clay-dark">{copy.trip.over(money(-plan.remaining))}</span>
  )
}

/** How much of the budget the plan uses. The words next to it say the same thing. */
export function BudgetBar({ plan }: { plan: PlanSummary }) {
  const budget = plan.total_cost + plan.remaining
  return (
    <div aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-bay-100">
      <div className={`h-full rounded-full ${plan.within_budget ? 'bg-bay-700' : 'bg-clay'}`} style={{ width: `${Math.min(100, (plan.total_cost / budget) * 100)}%` }} />
    </div>
  )
}

/** Itemised costs, always in the same order. */
export function Costs({ plan, budget, detailed }: { plan: PlanSummary; budget?: number; detailed?: boolean }) {
  return (
    <div>
      <ul className="tabular-nums">
        {plan.costs.map((g) => (
          <li key={g.key} className="border-b border-line py-2.5">
            <div className="flex items-baseline justify-between gap-3">
              <span className="font-semibold">
                {g.label} {g.is_sample && <Sample />}
              </span>
              <span className="whitespace-nowrap text-right font-semibold">
                {money(g.amount)} {g.is_estimate && <Est />}
              </span>
            </div>
            {detailed && (g.key === 'entry' || g.key === 'out' || g.key === 'back') && g.lines.map((l, i) => (
              <div key={i} className="flex justify-between gap-3 text-base text-muted">
                <span>{l.label}</span>
                <span>{money(l.amount)}</span>
              </div>
            ))}
          </li>
        ))}
        <li className="flex items-baseline justify-between gap-3 pt-3 text-xl font-bold">
          <span>{copy.plan.total}</span>
          <span data-testid="total">{money(plan.total_cost)}</span>
        </li>
        {budget !== undefined && (
          <>
            <li className="flex justify-between gap-3">
              <span>{copy.plan.budget}</span>
              <span>{money(budget)}</span>
            </li>
            <li className={`flex justify-between gap-3 font-semibold ${plan.within_budget ? 'text-bay-700' : 'text-clay-dark'}`}>
              <span>{plan.within_budget ? copy.plan.left : copy.plan.over}</span>
              <span>{money(Math.abs(plan.remaining))}</span>
            </li>
          </>
        )}
      </ul>
      {budget !== undefined && (
        <div className="mt-3 space-y-2 text-base leading-snug text-muted">
          <p>{copy.plan.localNote} {copy.plan.localRule}</p>
          <p>{copy.plan.sampleNote} {copy.plan.foodNote}</p>
        </div>
      )}
      {budget !== undefined && !plan.within_budget && (
        <div className="mt-3">
          <Notice tone="clay">{copy.plan.overNote}</Notice>
        </div>
      )}
    </div>
  )
}
