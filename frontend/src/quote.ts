import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { api, type QuoteIn } from './api/client'

/** The value once it has stopped changing for a moment. */
export function useSettled<T>(value: T, ms = 350): T {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return settled
}

/** The lowest price of a trip, looked up again whenever its details change. */
export function useQuote(trip: QuoteIn) {
  const key = useSettled(JSON.stringify(trip), 150)
  return useQuery({
    queryKey: ['quote', key],
    queryFn: () => api.quote(JSON.parse(key) as QuoteIn),
    placeholderData: keepPreviousData,
    staleTime: 300_000,
  })
}

/** A round amount a little above the minimum, so there is something left for sights. */
export const workable = (minimum: number) => Math.ceil((minimum * 1.2) / 500) * 500
