import {studioFetch} from '../studioFetch'
export type Settings = {
  inferOnsets: boolean
  melodia: boolean
  energyTolerance: number
  release: "original" | "activation"
  onset: number
  frame: number
  minimumMs: number
  low: number | null
  high: number | null
}
export const defaults: Settings = {
  inferOnsets: true, melodia: true, energyTolerance: 11, release: "original",
  onset: 0.5,
  frame: 0.3,
  minimumMs: 127.7,
  low: null,
  high: null,
}
export const presets: Settings[] = [
  defaults,
  { ...defaults, onset: 0.65, frame: 0.45, minimumMs: 160 },
  { ...defaults, onset: 0.35, frame: 0.2, minimumMs: 85 },
  {...defaults,onset:.7,frame:.4,minimumMs:200,inferOnsets:false,energyTolerance:3,release:"activation"},
]
type Model = {
  pipeline: string
  postprocess: string
  id: string
  runtime: string
  provider: string
  bytes: number
  wheelBytes: number
}
export type Status = {
  ready: boolean
  setupSupported?: boolean
  installing: boolean
  error: string
  model: Model
}
export type Result = {
  removedCount?: number
  count: number
  duration: number
  pitches: number[]
  workerSeconds: number
  warnings: string[]
  events: [number, number, number, number][]
}
export type Job = {
  id: string
  source: string
  title: string
  created: number
  settings: Settings
  model: Model
  state: string
  done: number | null
  total: number | null
  summary: Result | null
  output: string | null
  error: string | null
  cached?: boolean
}
export const terminal = (state: string) =>
  ['completed', 'cancelled', 'failed'].includes(state)
export async function ai<T>(
  path: string,
  method = 'GET',
  body?: unknown,
): Promise<T> {
  const res = await studioFetch('/api/ai/' + path, {
    method,
    headers: { 'X-Studio-Library': '1', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) {
    const issue = await res.json()
    throw Error(issue.detail ?? String(res.status))
  }
  return res.status === 204 ? (undefined as T) : res.json()
}
