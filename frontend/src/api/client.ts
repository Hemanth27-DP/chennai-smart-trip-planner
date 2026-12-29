import type { components } from './schema'
import { getToken } from '../auth'
import { copy } from '../copy'

type S = components['schemas']
export type Meta = S['MetaOut']
export type City = S['CityOut']
export type Place = S['PlaceOut']
export type Photo = S['PhotoOut']
export type TripIn = S['TripIn']
export type Trip = S['TripOut']
export type TripDetail = S['TripDetail']
export type Feasibility = S['FeasibilityOut']
export type PlanSummary = S['PlanSummary']
export type Plan = S['PlanOut']
export type Item = S['ItemOut']
export type CostGroup = S['CostGroup']
export type Alternatives = S['AlternativesOut']
export type TransportChoice = S['TransportChoice']
export type Transport = S['TransportOut']
export type Booking = S['BookingOut']
export type BookingStep = S['BookingStepOut']
export type Reminder = S['ReminderOut']
export type Guide = S['GuideOut']
export type Feedback = S['FeedbackIn']
export type Token = S['TokenOut']
export type CodeSent = S['CodeSentOut']
export type Clip = S['ClipOut']
export type Hotel = S['HotelOut']
export type HotelTier = S['HotelTierOut']
export type HotelChoice = S['HotelChoice']
export type ModeChoice = S['ModeChoice']
export type AddChoice = S['AddChoice']
export type QuoteIn = S['QuoteIn']
export type Quote = S['QuoteOut']
export type Credentials = { email: string; password: string }
export type Today = S['TodayOut']
export type ReplanIn = S['ReplanIn']
export type Replan = S['ReplanOut']
export type Traveller = S['Traveller']
export type Direction = 'outbound' | 'return'

export const API_BASE: string = import.meta.env.VITE_API_BASE ?? ''
export const mediaUrl = (url: string) => (url.startsWith('http') ? url : API_BASE + url)

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const token = getToken()
  let res: Response
  try {
    res = await fetch(`${API_BASE}/api${path}`, {
      method,
      headers: {
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
        ...(token && { Authorization: `Bearer ${token}` }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, copy.errors.offline)
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, message(res.status, data))
  return data as T
}

function message(status: number, data: { detail?: unknown } | null): string {
  if (typeof data?.detail === 'string' && status < 500) return data.detail
  if (Array.isArray(data?.detail)) {
    const first = (data.detail as { msg?: string }[])[0]?.msg
    if (first) return first.replace(/^Value error, /, '')
  }
  return copy.errors.server
}

const get = <T>(path: string) => request<T>('GET', path)
const post = <T>(path: string, body?: unknown) => request<T>('POST', path, body)

export const api = {
  signup: (b: { name: string; email: string; password: string }) => post<CodeSent>('/auth/signup', b),
  verify: (b: Credentials & { code: string }) => post<Token>('/auth/verify', b),
  resend: (b: Credentials) => post<CodeSent>('/auth/resend', b),
  login: (b: Credentials) => post<Token>('/auth/login', b),
  meta: () => get<Meta>('/meta'),
  places: (city: string) => get<Place[]>(`/places?city=${encodeURIComponent(city)}`),
  quote: (b: QuoteIn) => post<Quote>('/quote', b),
  trips: () => get<Trip[]>('/trips'),
  trip: (id: number) => get<TripDetail>(`/trips/${id}`),
  createTrip: (b: TripIn) => post<TripDetail>('/trips', b),
  updateTrip: (id: number, b: TripIn) => request<TripDetail>('PUT', `/trips/${id}`, b),
  generate: (id: number) => post<TripDetail>(`/trips/${id}/plans`),
  plan: (id: number) => get<Plan>(`/plans/${id}`),
  alternatives: (plan: number, item: number) => get<Alternatives>(`/plans/${plan}/items/${item}/alternatives`),
  swap: (plan: number, item: number, poi_id: number) => post<Plan>(`/plans/${plan}/items/${item}/swap`, { poi_id }),
  rest: (plan: number, item: number) => post<Plan>(`/plans/${plan}/items/${item}/rest`),
  transport: (plan: number, direction: Direction) =>
    get<TransportChoice[]>(`/plans/${plan}/transport?direction=${direction}`),
  swapTransport: (plan: number, direction: Direction, option_id: number) =>
    post<Plan>(`/plans/${plan}/transport`, { direction, option_id }),
  addChoices: (plan: number) => get<AddChoice[]>(`/plans/${plan}/places`),
  addPlace: (plan: number, poi_id: number) => post<Plan>(`/plans/${plan}/places`, { poi_id }),
  modes: (plan: number) => get<ModeChoice[]>(`/plans/${plan}/modes`),
  changeMode: (plan: number, mode: string) => post<Plan>(`/plans/${plan}/mode`, { mode }),
  hotels: (plan: number) => get<HotelChoice[]>(`/plans/${plan}/hotels`),
  changeHotel: (plan: number, hotel_id: number) => post<Plan>(`/plans/${plan}/hotel`, { hotel_id }),
  today: (plan: number, at?: string) => get<Today>(`/plans/${plan}/today${at ? `?at=${encodeURIComponent(at)}` : ''}`),
  replan: (plan: number, b: ReplanIn) => post<Replan>(`/plans/${plan}/replan`, b),
  confirm: (plan: number) => post<Booking>(`/plans/${plan}/confirm`),
  reopen: (trip: number) => post<Trip>(`/trips/${trip}/reopen`),
  booking: (trip: number) => get<Booking>(`/trips/${trip}/booking`),
  tick: (step: number, done: boolean) => request<BookingStep>('PATCH', `/booking-steps/${step}`, { done }),
  reminders: () => get<Reminder[]>('/reminders'),
  dismiss: (id: number) => post<void>(`/reminders/${id}/dismiss`),
  feedback: () => get<Feedback | null>('/feedback'),
  sendFeedback: (b: Feedback) => request<Feedback>('PUT', '/feedback', b),
  guide: (poi: number) => get<Guide>(`/places/${poi}/guide`),
}
