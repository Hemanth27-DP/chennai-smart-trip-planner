import type { ReactNode } from 'react'
import { Kolam } from './Kolam'

/** The teal band at the top of every inner page. */
export function PageHead({ title, before, children, width = 'max-w-6xl', compact }: {
  title: string; before?: ReactNode; children?: ReactNode; width?: string; compact?: boolean
}) {
  return (
    <div className="relative overflow-hidden bg-bay-900 text-white">
      <Kolam size={9} className="absolute -top-24 -right-20 hidden w-96 text-bay-700 sm:block" />
      <div className={`relative mx-auto w-full px-4 sm:px-6 ${compact ? 'py-4' : 'py-8 sm:py-10'} ${width}`}>
        {before}
        <h1 className={`text-white ${compact ? 'text-3xl! sm:text-4xl!' : ''}`}>{title}</h1>
        {children && <div className={`text-lg ${compact ? 'mt-1' : 'mt-3'} text-bay-100`}>{children}</div>}
      </div>
    </div>
  )
}
