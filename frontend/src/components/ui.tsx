import { type ReactNode, useEffect, useId, useRef } from 'react'
import type { Photo } from '../api/client'
import { copy } from '../copy'

export function Tag({ tone = 'sand', children }: { tone?: 'sand' | 'bay' | 'clay' | 'saffron'; children: ReactNode }) {
  const tones = {
    sand: 'bg-[#f1ebdd] text-[#4d5a52]',
    bay: 'bg-bay-100 text-bay-900',
    clay: 'bg-clay-100 text-clay-dark',
    saffron: 'bg-saffron-100 text-[#6b4405]',
  }
  return <span className={`inline-block whitespace-nowrap rounded px-2 py-0.5 text-sm font-semibold ${tones[tone]}`}>{children}</span>
}

export const Sample = () => <Tag>{copy.tags.sample}</Tag>
export const Est = () => <span className="text-sm text-muted">{copy.tags.est}</span>

/** Who took a photo, where it is from and its licence. Free licences require all three. */
export function Credit({ photo: p }: { photo: Pick<Photo, 'author' | 'author_url' | 'source' | 'licence' | 'licence_url'> }) {
  const out = { className: 'underline underline-offset-2', target: '_blank', rel: 'noreferrer' }
  return (
    <p className="text-sm text-muted">
      {copy.credits.by(p.author)}, {p.author_url ? <a {...out} href={p.author_url}>{p.source}</a> : p.source}
      {p.licence && <>, {p.licence_url ? <a {...out} href={p.licence_url}>{p.licence}</a> : p.licence}</>}
    </p>
  )
}

export function Notice({ tone = 'saffron', children, role }: { tone?: 'saffron' | 'clay' | 'bay'; children: ReactNode; role?: string }) {
  const tones = { saffron: 'bg-saffron-100', clay: 'bg-clay-100', bay: 'bg-bay-100' }
  return (
    <div role={role} className={`rounded-xl px-4 py-3 ${tones[tone]}`}>
      {children}
    </div>
  )
}

export function Loading({ label = copy.loading, rows = 3 }: { label?: string; rows?: number }) {
  return (
    <div role="status" className="space-y-4">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-20 animate-pulse rounded-lg bg-[#efe8d9]" style={{ animationDelay: `${i * 120}ms` }} />
      ))}
    </div>
  )
}

export function ErrorState({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div role="alert" className="panel p-6">
      <h2>{copy.errors.title}</h2>
      <p className="mt-2">{error.message}</p>
      {retry && (
        <button type="button" className="btn-quiet mt-4" onClick={retry}>
          {copy.retry}
        </button>
      )}
    </div>
  )
}

export function FormError({ error }: { error: Error | null }) {
  return error ? (
    <Notice tone="clay" role="alert">
      {error.message}
    </Notice>
  ) : null
}

export function Field({ label, hint, error, children }: {
  label: string
  hint?: string
  error?: string
  children: (props: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }) => ReactNode
}) {
  const id = useId()
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ')
  return (
    <div>
      <label htmlFor={id} className="mb-1 block font-semibold">
        {label}
      </label>
      {children({ id, 'aria-describedby': described || undefined, 'aria-invalid': error ? true : undefined })}
      {hint && <p id={`${id}-hint`} className="mt-1 text-base text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="mt-1 font-semibold text-clay-dark">{error}</p>}
    </div>
  )
}

/** Native dialog: the browser traps focus, closes on Escape and returns focus afterwards. */
export function Dialog({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const el = ref.current!
    if (!el.open) el.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = ''
    }
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby={id}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current?.close()}
      className={`max-h-[90dvh] w-[calc(100vw-2rem)] rounded-2xl bg-sand p-0 text-ink ${wide ? 'max-w-3xl' : 'max-w-xl'}`}
    >
      <div className="p-5 sm:p-7">
        <div className="mb-4 flex items-start justify-between gap-4">
          <h2 id={id}>{title}</h2>
          <button type="button" className="btn-text shrink-0" onClick={() => ref.current?.close()}>
            {copy.close}
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
