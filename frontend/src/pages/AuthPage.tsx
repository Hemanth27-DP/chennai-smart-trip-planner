import { useMutation } from '@tanstack/react-query'
import { type FormEvent, useEffect, useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { api, ApiError, type CodeSent, type Credentials } from '../api/client'
import { signIn, useSession } from '../auth'
import { PasswordInput } from '../components/PasswordInput'
import { Field, FormError, Notice } from '../components/ui'
import { copy } from '../copy'

const c = copy.auth
const fields = (e: FormEvent<HTMLFormElement>) => {
  e.preventDefault()
  return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
}

export function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const signup = mode === 'signup'
  const { state } = useLocation()
  const session = useSession()
  const [step, setStep] = useState<{ who: Credentials; sent: CodeSent } | null>(null)
  const submit = useMutation({
    mutationFn: async (f: Record<string, string>) => {
      const who = { email: f.email, password: f.password }
      if (signup) return setStep({ who, sent: await api.signup({ ...who, name: f.name }) })
      try {
        const r = await api.login(who)
        signIn(r.access_token, r.user.name)
      } catch (e) {
        // Right password, but the email was never confirmed: carry on where signing up stopped.
        if (!(e instanceof ApiError && e.status === 403)) throw e
        setStep({ who, sent: await api.resend(who) })
      }
    },
  })
  if (session) return <Navigate to={state?.from ?? '/trips'} replace />
  return (
    <div className="mx-auto grid w-full max-w-6xl md:grid-cols-2 md:py-12 md:px-6">
      <img src="/hero-small.webp" alt="" className="hidden size-full max-h-[40rem] rounded-l-2xl object-cover object-right md:block" />
      <div className="bg-white px-4 py-10 sm:px-10 md:rounded-r-2xl md:border md:border-l-0 md:border-line lg:px-14">
        {step ? <CodeStep who={step.who} first={step.sent} back={() => setStep(null)} /> : (
          <>
            <h1 className="text-4xl!">{signup ? c.signupTitle : c.loginTitle}</h1>
            {signup && <p className="mt-3 text-muted">{c.signupLead}</p>}
            <form onSubmit={(e) => submit.mutate(fields(e))} className="mt-6 space-y-5">
              <FormError error={submit.error} />
              {signup && (
                <Field label={c.name}>{(p) => <input {...p} name="name" className="input" autoComplete="name" required maxLength={80} />}</Field>
              )}
              <Field label={c.email}>{(p) => <input {...p} name="email" type="email" className="input" autoComplete="email" required />}</Field>
              <Field label={c.password} hint={signup ? c.passwordHint : undefined}>
                {(p) => (
                  <PasswordInput {...p} name="password" required minLength={signup ? 8 : undefined} autoComplete={signup ? 'new-password' : 'current-password'} />
                )}
              </Field>
              <button className="btn-primary w-full" disabled={submit.isPending}>{signup ? c.signup : c.login}</button>
            </form>
            <p className="mt-5">
              {signup ? c.toLogin : c.toSignup}{' '}
              <Link className="link" to={signup ? '/login' : '/signup'} state={state}>{signup ? c.login : c.signup}</Link>
            </p>
          </>
        )}
      </div>
    </div>
  )
}

const WAIT = 30 // seconds the server makes people wait between codes

function CodeStep({ who, first, back }: { who: Credentials; first: CodeSent; back: () => void }) {
  const [sent, setSent] = useState(first)
  const [wait, setWait] = useState(WAIT)
  useEffect(() => {
    if (!wait) return
    const timer = setTimeout(() => setWait(wait - 1), 1000)
    return () => clearTimeout(timer)
  }, [wait])
  const verify = useMutation({
    mutationFn: (code: string) => api.verify({ ...who, code }),
    onSuccess: (r) => signIn(r.access_token, r.user.name),
  })
  const resend = useMutation({
    mutationFn: () => api.resend(who),
    onSuccess: (s) => {
      setSent(s)
      setWait(WAIT)
      verify.reset()
    },
  })
  return (
    <>
      <h1 className="text-4xl!">{c.codeTitle}</h1>
      <div className="mt-3" role="status">
        {sent.sent ? <p>{c.codeSent(who.email)}</p> : (
          <Notice>
            <p>{c.codeShown(who.email)}</p>
            <p data-testid="code" className="mt-1 text-3xl font-bold tracking-[0.2em] tabular-nums">{sent.code}</p>
          </Notice>
        )}
        {resend.isSuccess && <p className="mt-2 font-semibold text-bay-700">{c.resent}</p>}
      </div>
      <form onSubmit={(e) => verify.mutate(fields(e).code)} className="mt-6 space-y-5">
        <FormError error={verify.error ?? resend.error} />
        <Field label={c.code}>
          {(p) => (
            <input {...p} name="code" className="input text-2xl tracking-[0.3em] tabular-nums" inputMode="numeric" autoComplete="one-time-code"
              pattern="[0-9]{6}" maxLength={6} required autoFocus />
          )}
        </Field>
        <button className="btn-primary w-full" disabled={verify.isPending}>{c.confirm}</button>
      </form>
      <div className="mt-4 flex flex-wrap gap-x-6">
        <button type="button" className="btn-text" disabled={wait > 0 || resend.isPending} onClick={() => resend.mutate()}>
          {wait ? c.resendIn(wait) : c.resend}
        </button>
        <button type="button" className="btn-text" onClick={back}>{c.otherEmail}</button>
      </div>
    </>
  )
}
