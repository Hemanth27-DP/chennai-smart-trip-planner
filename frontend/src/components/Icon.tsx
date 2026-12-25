/** Line icons on a 24px grid. Decorative: the text next to each one carries the meaning. */
const PATHS = {
  train: 'M7 3h10a2 2 0 0 1 2 2v10a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V5a2 2 0 0 1 2-2ZM5 11h14M8 21l2-3M16 21l-2-3M9 14.5h.01M15 14.5h.01',
  bus: 'M6 4h12a2 2 0 0 1 2 2v11H4V6a2 2 0 0 1 2-2ZM4 12h16M7 17v3M17 17v3M8 14.5h.01M16 14.5h.01',
  flight: 'M10.5 21l1.5-6.5L5 17v-2l7-5V5a1.5 1.5 0 0 1 3 0v5l7 5v2l-7-2.5 1.5 6.5-3-1.5Z',
  hotel: 'M3 19V6M3 15h18v4M21 15v-2a3 3 0 0 0-3-3h-7v5M7 12.5a1.75 1.75 0 1 0 0-3.5 1.75 1.75 0 0 0 0 3.5Z',
  pin: 'M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21ZM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z',
  rest: 'M5 9h11v5a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4V9ZM16 10h2a2 2 0 0 1 0 5h-2M8 3v3M12 3v3M5 21h12',
  cab: 'M4 16v-3.5l2-5A2 2 0 0 1 7.9 6h8.2A2 2 0 0 1 18 7.5l2 5V16H4ZM5 12h14M6.5 16v2.5M17.5 16v2.5',
  check: 'm5 12.5 4.5 4.5L19 7.5',
  calendar: 'M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1ZM4 10h16M8 3v4M16 3v4',
  people: 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 5.3a3 3 0 0 1 0 5.4M17.5 14.3c2.1.8 3.5 3 3.5 5.7',
  rupee: 'M7 4h10M7 8.5h10M7 4h3.5a4.5 4.5 0 0 1 0 9H7l7.5 7',
  plus: 'M12 5v14M5 12h14',
  play: 'M8 5v14l11-7Z',
  sound: 'M4 9.5v5h3.5l4.5 4v-13l-4.5 4ZM15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11',
  mute: 'M4 9.5v5h3.5l4.5 4v-13l-4.5 4ZM16 9.5l5 5M21 9.5l-5 5',
  eye: 'M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12ZM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z',
  eyeOff: 'M4 4l16 16M9.9 5.8A9 9 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-3 3.700M6.300 7.5A16.5 16.5 0 0 0 2.5 12S6 18.5 12 18.5a9 9 0 0 0 4-.9M9.9 9.9a3 3 0 0 0 4.2 4.2',
  temple: 'M12 3v2M9 8l1-3h4l1 3M7 12l1.5-4h7L17 12M5 20l1.500-8h11L19 20ZM4 20h16M10.500 20v-4h3v4',
  museum: 'M4 9.500 12 4l8 5.500ZM6 10v7M10 10v7M14 10v7M18 10v7M4 20h16',
  bag: 'M5 8h14l-1 12H6ZM9 8V7a3 3 0 0 1 6 0v1',
  water: 'M3 9c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 15c2-2 4-2 6 0s4 2 6 0 4-2 6 0',
  leaf: 'M5 19C5 10 10 5 19 5c0 9-5 14-14 14ZM5 19l7-7',
  hill: 'M3 19 9.500 7l4 7 2-3L21 19Z',
  swap: 'M4 8h14l-3.5-3.5M20 16H6l3.5 3.5',
}
export type IconName = keyof typeof PATHS

/** Transport modes share their icon's name; one we have no icon for gets a pin. */
export function Icon({ name, className = 'size-5' }: { name: IconName | (string & {}); className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={`shrink-0 ${className}`} fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name as IconName] ?? PATHS.pin} />
    </svg>
  )
}
