/** The app's mark: a map pin holding a temple tower, the sun and the sea. public/favicon.svg is the same drawing. */
export function Logo({ className = 'size-10' }: { className?: string }) {
  return <img src="/favicon.svg" alt="" width={40} height={40} className={`shrink-0 ${className}`} />
}
