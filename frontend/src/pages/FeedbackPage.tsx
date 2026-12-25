import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { api, type Feedback } from '../api/client'
import { PageHead } from '../components/PageHead'
import { ErrorState, Field, FormError, Loading, Notice } from '../components/ui'
import { copy } from '../copy'

const c = copy.feedback
type Question = keyof typeof c.questions
const QUESTIONS = Object.keys(c.questions) as Question[]

export function FeedbackPage() {
  const mine = useQuery({ queryKey: ['feedback'], queryFn: api.feedback })
  return (
    <>
      <PageHead title={c.title} width="max-w-3xl"><p>{c.lead}</p></PageHead>
      <div className="page max-w-3xl">
        {mine.error ? (
          <ErrorState error={mine.error} retry={() => void mine.refetch()} />
        ) : mine.data === undefined ? (
          <Loading rows={5} />
        ) : (
          <Form saved={mine.data} />
        )}
      </div>
    </>
  )
}

function Form({ saved }: { saved: Feedback | null }) {
  const qc = useQueryClient()
  const [v, setV] = useState<Partial<Feedback>>(saved ?? {})
  const [tried, setTried] = useState(false)
  const send = useMutation({ mutationFn: api.sendFeedback, onSuccess: (f) => qc.setQueryData(['feedback'], f) })
  const set = (patch: Partial<Feedback>) => {
    send.reset() // the thank-you note no longer describes what is on screen
    setV((old) => ({ ...old, ...patch }))
  }
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setTried(true)
    const missing = QUESTIONS.find((q) => !v[q])
    if (missing) document.querySelector<HTMLElement>(`input[name="${missing}"]`)?.focus()
    else send.mutate(v as Feedback)
  }
  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      {QUESTIONS.map((q) => {
        const missing = tried && !v[q]
        return (
          <fieldset key={q} className="panel p-5 sm:p-6" aria-describedby={missing ? `${q}-error` : undefined}>
            <legend className="float-left mb-3 w-full text-lg font-bold">{c.questions[q]}</legend>
            <div className="clear-both grid grid-cols-5 gap-2">
              {c.scale.map((label, i) => (
                <label key={label} className="flex min-h-20 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border border-[#8a9893] px-1 py-2 text-center hover:bg-bay-100 has-checked:border-bay-900 has-checked:bg-bay-900 has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-saffron">
                  <input type="radio" name={q} className="sr-only" checked={v[q] === i + 1} onChange={() => set({ [q]: i + 1 })} />
                  <span className="text-xl leading-none font-bold">{i + 1}</span>
                  <span className={i % 4 ? 'text-sm leading-tight max-sm:sr-only' : 'text-xs leading-tight sm:text-sm'}>{label}</span>
                </label>
              ))}
            </div>
            {missing && <p id={`${q}-error`} className="mt-2 font-semibold text-clay-dark">{c.missing}</p>}
          </fieldset>
        )
      })}
      <Field label={c.comment} hint={c.commentHint}>
        {(p) => <textarea {...p} className="input" rows={4} maxLength={1000} value={v.comment ?? ''} onChange={(e) => set({ comment: e.target.value })} />}
      </Field>
      <p className="text-muted">{c.privacy}</p>
      <FormError error={send.error} />
      <div role="status">{send.isSuccess && <Notice tone="bay">{c.sent}</Notice>}</div>
      <button className="btn-primary px-8 text-lg" disabled={send.isPending}>{saved ? c.update : c.submit}</button>
    </form>
  )
}
