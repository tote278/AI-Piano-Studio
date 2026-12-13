export type MidiEvent = {
  tick: number; track: number; order: number; type: 'on'|'off'|'cc'|'tempo'|'meta'|'channel'|'sysex'
  channel: number; data: number[]; meta?: number
}
export type MidiNote = {
  id: string; track: number; channel: number; pitch: number; velocity: number
  tick: number; endTick: number; soundEndTick: number
  start: number; keyEnd: number; end: number
}
export type MidiSong = {
  fingerprint?: string
  format: number; ppq: number; tracks: {name: string; endTick: number}[]
  events: MidiEvent[]; notes: MidiNote[]; duration: number; endTick: number
  tempos: {tick:number; microseconds:number}[]; warnings: string[]
}
export type MidiErrorCode = 'invalid'|'format'|'smpte'|'limit'|'empty'
export class MidiError extends Error {
  constructor(public code: MidiErrorCode) { super(code) }
}
