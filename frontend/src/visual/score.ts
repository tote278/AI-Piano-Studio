import { byMidi, KEYS } from '../piano'
import type { MidiNote, MidiSong } from '../midi/types'

export type Hand = 'left' | 'right'
export type View = {
  range: 'manual' | 'all' | 'song'
  follow: boolean
  grid: boolean
  height: number
  ahead: number
  hand: Hand | 'both'
  split: number
  track: number
  left: string
  right: string
}
export const defaultView: View = {
  range: 'song', follow: true, grid: true, height: 310, ahead: 3,
  hand: 'both', split: 60, track: -1, left: '#60a9ff', right: '#69dfab',
}

export function namedHand(name: string): Hand | undefined {
  const left = /\b(lh|left(?: hand)?|main gauche|mano izquierda|tay trái)\b/iu.test(name)
  const right = /\b(rh|right(?: hand)?|main droite|mano derecha|tay phải)\b/iu.test(name)
  if (left !== right) return left ? 'left' : 'right'
}

export function classifyHand(pitch: number, named: Hand | undefined, split: number): Hand {
  return named ?? (pitch < split ? 'left' : 'right')
}

// A balanced interval index per original MIDI pitch. Subtree maxima keep even
// overlapping long notes queryable after a backward or distant seek.
class Lane {
  private ends: Float64Array
  private size = 1
  constructor(readonly notes: MidiNote[]) {
    while (this.size < notes.length) this.size *= 2
    this.ends = new Float64Array(this.size * 2)
    notes.forEach((n, i) => { this.ends[this.size + i] = n.keyEnd })
    for (let i = this.size - 1; i > 0; i--) this.ends[i] = Math.max(this.ends[i * 2], this.ends[i * 2 + 1])
  }
  visit(from: number, to: number, emit: (n: MidiNote) => void) {
    const walk = (node: number, lo: number, hi: number) => {
      if (lo >= this.notes.length || this.ends[node] <= from || this.notes[lo].start > to) return
      if (hi - lo === 1) { emit(this.notes[lo]); return }
      const mid = (lo + hi) >> 1
      walk(node * 2, lo, mid)
      walk(node * 2 + 1, mid, hi)
    }
    walk(1, 0, this.size)
  }
}

export class ScoreView {
  private lanes = new Map<number, Lane>()
  private hands: (Hand | undefined)[]
  constructor(song?: MidiSong) {
    this.hands = song?.tracks.map(t => namedHand(t.name)) ?? []
    const groups = new Map<number, MidiNote[]>()
    for (const note of song?.notes ?? []) {
      if (note.channel === 9) continue
      const group = groups.get(note.pitch)
      if (group) group.push(note)
      else groups.set(note.pitch, [note])
    }
    for (const [pitch, notes] of groups) this.lanes.set(pitch, new Lane(notes))
  }
  extent(transpose: number) {
    const keys = KEYS.filter(k => this.lanes.has(k.midi - transpose))
    if (!keys.length) return [0, 52]
    return [Math.max(0, Math.floor(keys[0].x) - 1), Math.min(52, Math.ceil(keys.at(-1)!.x + 1) + 1)]
  }
  visible(from: number, to: number, transpose: number, left: number, right: number,
    view: View, emit: (n: MidiNote, pitch: number, hand: Hand) => void) {
    for (const key of KEYS) {
      if (key.x >= right || key.x + key.width <= left) continue
      this.lanes.get(key.midi - transpose)?.visit(from, to, n => {
        if (view.track >= 0 && view.track !== n.track) return
        const hand = classifyHand(n.pitch, this.hands[n.track], view.split)
        if (view.hand === 'both' || view.hand === hand) emit(n, key.midi, hand)
      })
    }
  }
}

export function barRect(pitch: number, unit: number, scroll: number, height: number,
  position: number, ahead: number, note: MidiNote) {
  const key = byMidi(pitch)
  const bottom = height - (note.start - position) * height / ahead
  const top = height - (note.keyEnd - position) * height / ahead
  return { x: key.x * unit - scroll + 1, width: Math.max(1, key.width * unit - 2), top, bottom }
}

// Stay inside a central dead band. For chords wider than the viewport, keep
// the current view if it already contains a played note.
export function followTarget(positions: number[], scroll: number, width: number, max: number) {
  if (!positions.length || max <= 0) return scroll
  const lo = Math.min(...positions), hi = Math.max(...positions), margin = width * 0.12
  if (lo >= scroll + margin && hi <= scroll + width - margin) return scroll
  if (hi - lo > width - 2 * margin && positions.some(x => x >= scroll && x <= scroll + width)) return scroll
  return Math.max(0, Math.min(max, (lo + hi - width) / 2))
}
