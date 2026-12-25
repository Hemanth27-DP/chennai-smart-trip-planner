import { type InputHTMLAttributes, useState } from 'react'
import { copy } from '../copy'
import { Icon } from './Icon'

/** A password box with an eye button that shows what was typed. */
export function PasswordInput(props: InputHTMLAttributes<HTMLInputElement>) {
  const [shown, setShown] = useState(false)
  return (
    <div className="relative">
      <input {...props} type={shown ? 'text' : 'password'} className="input pr-14" autoCapitalize="none" spellCheck={false} />
      <button type="button" aria-pressed={shown} aria-label={copy.auth.show} title={shown ? copy.auth.hide : copy.auth.show}
        className="absolute inset-y-0 right-0 grid w-13 place-items-center rounded-lg text-bay-700 hover:text-bay-900" onClick={() => setShown(!shown)}>
        <Icon name={shown ? 'eyeOff' : 'eye'} className="size-6" />
      </button>
    </div>
  )
}
