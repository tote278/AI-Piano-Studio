import { describe, expect, it } from 'vitest'
import { parseMidi } from '../../frontend/src/midi/parser'
import type { MidiNote, MidiSong } from '../../frontend/src/midi/types'
import { byMidi } from '../../frontend/src/piano'
import { barRect, defaultView, followTarget, namedHand, ScoreView, type View } from '../../frontend/src/visual/score'
import { audioFixture } from './audio-fixture'
import { smf } from './midi-fixtures'

function note(pitch: number, start: number, keyEnd: number, track = 0, channel = 0): MidiNote {
  return {id: String(start), pitch, start, keyEnd, end: keyEnd + 1, track, channel,
    tick: 0, endTick: 0, soundEndTick: 0, velocity: 100}
}
function query(notes: MidiNote[], from: number, to: number, transpose = 0, patch: Partial<View> = {}) {
  const song = {notes, tracks: [{name: 'RH'}, {name: 'Piano'}]} as MidiSong
  const result: string[] = []
  new ScoreView(song).visible(from, to, transpose, 0, 52, {...defaultView, ...patch},
    (n, p, hand) => result.push([p, n.start, hand].join('/')))
  return result
}
describe('falling score and physical key state', () => {
  it.each([21, 22, 60, 61, 108])('centers the bar over MIDI %d with fractional scroll and zoom', pitch => {
    const n = note(pitch, 2, 2.75)
    const r = barRect(pitch, 37.25, 101.5, 400, 1, 4, n)
    const k = byMidi(pitch)
    expect(r.x + r.width / 2).toBeCloseTo((k.x + k.width / 2) * 37.25 - 101.5)
    expect(r.bottom - r.top).toBe(75)
    expect(barRect(pitch, 37.25, 0, 400, n.start, 4, n).bottom).toBe(400)
    expect(barRect(pitch, 37.25, 0, 400, n.keyEnd, 4, n).top).toBe(400)
  })
  it('queries overlaps after backward seek and omits pedal tails, drums and skipped pitches', () => {
    const notes = [note(60, 0, 20), note(10, 0, 20), note(67, 0, 20, 0, 9), note(60, 1, 2), note(60, 4, 6)]
    expect(query(notes, 9, 10)).toEqual(['60/0/right'])
    expect(query(notes, 2, 4)).toEqual(['60/0/right','60/4/right'])
  })
  it('clips pitch columns, fits transposed bounds and uses both keyboard endpoints', () => {
    const score = new ScoreView({notes:[note(20, 0, 3), note(107, 0, 3)], tracks:[]} as unknown as MidiSong)
    expect(score.extent(1)).toEqual([0, 52])
    const hit: number[] = []
    score.visible(0, 2, 1, 51, 52, defaultView, (_,p) => hit.push(p))
    expect(hit).toEqual([108])
  })
  it('prioritizes explicit hand names, falls back to original pitch and filters tracks visually', () => {
    expect(namedHand('Piano - Left Hand')).toBe('left')
    expect(namedHand('Left and Right')).toBeUndefined()
    const notes = [note(46,0,1), note(50,0,1,1), note(73,0,1,1)]
    expect(query(notes,0,1,12,{hand:'left'})).toEqual(['62/0/left'])
    expect(query(notes,0,1,0,{track:1, split:80})).toEqual(['50/0/left','73/0/left'])
  })
  it('projects durations in song seconds across a tempo change', () => {
    const track = [0,144,60,90,0x83,0x60,255,81,3,15,66,64,0x83,0x60,128,60,0]
    const song = parseMidi(smf([track], 0, 480))
    const r = barRect(60, 44, 0, 300, 0, 3, song.notes[0])
    expect(r.bottom - r.top).toBe(150)
  })
  it('follows a distant attack, ignores small movements and avoids wide-chord ping-pong', () => {
    expect(followTarget([350,450], 200, 500, 1500)).toBe(200)
    expect(followTarget([1400], 200, 500, 1500)).toBe(1150)
    expect(followTarget([300,1500], 200, 500, 1500)).toBe(200)
  })
  it('samples scheduled gates on the audio clock, including combined ownership, sustain and cancellation', async () => {
    const {engine, context} = audioFixture()
    await engine.prepare([60])
    await engine.noteOn(60,0.8,'a')
    engine.scheduleNote('song','one',60,1,1,3,2)
    expect(engine.readKeys()[39]).toBe(1)
    context.currentTime = 1
    expect(engine.readKeys()[39]).toBe(3)
    context.currentTime = 2
    expect(engine.readKeys()[39]).toBe(5)
    context.currentTime = 3
    expect(engine.readKeys()[39]).toBe(1)
    engine.scheduleNote('song','two',60,1,3,4,4)
    engine.cancelScope('song')
    expect(engine.readKeys()[39]).toBe(1)
    engine.setSustain(true)
    engine.noteOff('a')
    expect(engine.readKeys()[39]).toBe(4)
    engine.setSustain(false)
    expect(engine.readKeys()[39]).toBe(0)
  })
})
