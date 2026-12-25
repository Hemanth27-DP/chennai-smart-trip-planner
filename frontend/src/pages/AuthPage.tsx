import { useMutation } from '@tanstack/react-query'
import { type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { api } from '../api/client'
import { signIn, useSession } from '../auth'
import { Field, FormError } from '../components/ui'
import { copy } from '../copy'

export function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const c = copy.auth
  const signup = mode === 'signup'
  const { state } = useLocation()
  const session = useSession()
  const submit = useMutation({
    mutationFn: (f: Record<string, string>) =>
      signup
        ? api.signup({ name: f.name, email: f.email, password: f.password })
        : api.login({ email: f.email, password: f.password }),
    onSuccess: (r) => signIn(r.access_token, r.user.name),
  })
  if (session) return <Navigate to={state?.from ?? '/trips'} replace />

  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    submit.mutate(Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>)
  }
  return (
    <div className="mx-auto grid w-full max-w-6xl md:grid-cols-2 md:py-12 md:px-6">
      <img src="/hero-small.webp" alt="" className="hidden size-full max-h-[40rem] rounded-l-2xl object-cover object-right md:block" />
      <div className="bg-white px-4 py-10 sm:px-10 md:rounded-r-2xl md:border md:border-l-0 md:border-line lg:px-14">
        <h1 className="text-4xl!">{signup ? c.signupTitle : c.loginTitle}</h1>
        {signup && <p className="mt-3 text-muted">{c.signupLead}</p>}
        <form onSubmit={onSubmit} className="mt-6 space-y-5">
          <FormError error={submit.error} />
          {signup && (
            <Field label={c.name}>{(p) => <input {...p} name="name" className="input" autoComplete="name" required maxLength={80} />}</Field>
          )}
          <Field label={c.email}>{(p) => <input {...p} name="email" type="email" className="input" autoComplete="email" required />}</Field>
          <Field label={c.password} hint={signup ? c.passwordHint : undefined}>
            {(p) => (
              <input {...p} name="password" type="password" className="input" required minLength={signup ? 8 : undefined}
                autoComplete={signup ? 'new-password' : 'current-password'} />
            )}
          </Field>
          <button className="btn-primary w-full" disabled={submit.isPending}>{signup ? c.signup : c.login}</button>
        </form>
        <p className="mt-5">
          {signup ? c.toLogin : c.toSignup}{' '}
          <Link className="link" to={signup ? '/login' : '/signup'} state={state}>{signup ? c.login : c.signup}</Link>
        </p>
      </div>
    </div>
  )
}
