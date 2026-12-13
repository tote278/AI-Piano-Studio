export const NAMES = [
  'C',
  'C♯',
  'D',
  'D♯',
  'E',
  'F',
  'F♯',
  'G',
  'G♯',
  'A',
  'A♯',
  'B',
]
export type PianoKey = {
  midi: number
  name: string
  black: boolean
  octave: number
  x: number
  width: number
}

function makeKeys(): PianoKey[] {
  let whiteCount = 0
  return Array.from({ length: 88 }, (_, index) => {
    const midi = index + 21
    const pitch = NAMES[midi % 12]
    const octave = Math.floor(midi / 12) - 1
    const black = pitch.includes('♯')
    const x = black ? whiteCount - 0.31 : whiteCount++
    return {
      midi,
      name: pitch + octave,
      octave,
      black,
      x,
      width: black ? 0.62 : 1,
    }
  })
}

export const KEYS = makeKeys()
export const byMidi = (midi: number) => KEYS[midi - 21]
export const DEFAULT_BINDINGS = [
  'A',
  'W',
  'S',
  'E',
  'D',
  'F',
  'T',
  'G',
  'Y',
  'H',
  'U',
  'J',
  'K',
]
export const mappedLabel = (midi: number, octave: number, bindings = DEFAULT_BINDINGS) =>
  bindings[midi - (octave + 1) * 12] ?? ''
export const mappedMidi = (code: string, octave: number, bindings = DEFAULT_BINDINGS) => {
  const index = bindings.findIndex((letter) => code === 'Key' + letter)
  const midi = (octave + 1) * 12 + index
  return index >= 0 && midi >= 21 && midi <= 108 ? midi : null
}
export const ZOOMS = [0.75, 1, 1.25, 1.5, 2] as const
export type Language = 'vi' | 'en'
export type Prefs = {
  lang: Language
  notes: boolean
  mapping: boolean
  debug: boolean
  zoom: number
  octave: number
  bindings: string[]
  volume: number
  velocity: number
}
export const defaults: Prefs = {
  lang: 'vi',
  notes: true,
  mapping: true,
  debug: false,
  zoom: 1,
  octave: 4,
  bindings: DEFAULT_BINDINGS,
  volume: 0.7,
  velocity: 0.8,
}
export const PREF_KEY = 'ai-piano-studio.view.v1'

export function validBindings(value: unknown): value is string[] {
  return Array.isArray(value) && value.length === 13 &&
    value.every(key => typeof key === 'string' && /^[A-Z]$/.test(key)) &&
    new Set(value).size === 13
}

export function parsePrefs(raw: string | null): Prefs {
  try {
    const v = JSON.parse(raw || '{}')
    return {
      lang: v.lang === 'en' ? 'en' : 'vi',
      notes: typeof v.notes === 'boolean' ? v.notes : defaults.notes,
      mapping: typeof v.mapping === 'boolean' ? v.mapping : defaults.mapping,
      debug: v.debug === true,
      bindings: validBindings(v.bindings) ? v.bindings : [...DEFAULT_BINDINGS],
      volume: typeof v.volume === 'number' && v.volume >= 0 && v.volume <= 1 ? v.volume : defaults.volume,
      velocity: typeof v.velocity === 'number' && v.velocity >= 0.05 && v.velocity <= 1 ? v.velocity : defaults.velocity,
      zoom: ZOOMS.some((z) => z === v.zoom) ? v.zoom : defaults.zoom,
      octave:
        Number.isInteger(v.octave) && v.octave >= 0 && v.octave <= 8
          ? v.octave
          : defaults.octave,
    }
  } catch {
    return { ...defaults }
  }
}
export function octaveAnchor(octave: number): number {
  return Math.max(21, Math.min(108, (octave + 1) * 12))
}
