import { describe, it, expect } from 'vitest'
import { parseMidi } from '../../frontend/src/midi/parser'
import { TempoMap } from '../../frontend/src/midi/tempoMap'
import { recognizeChord } from '../../frontend/src/midi/chords'
import { smf, vlq, songBytes } from './midi-fixtures'

describe('SMF parser and tempo map', () => {
  it('reads format 0 notes, raw ticks and velocity-zero note-off with default tempo', () => {
    const s = parseMidi(smf([[0,144,60,100,...vlq(480),60,0]]))
    expect(s.format).toBe(0); expect(s.ppq).toBe(480)
    expect(s.notes[0]).toMatchObject({ pitch:60, velocity:100, tick:0, endTick:480, track:0, channel:0 })
    expect(s.notes[0].end).toBe(0.5)
  })
  it('merges format 1 tempo changes and retains track/channel metadata', () => {
    const s = parseMidi(songBytes())
    expect(s.tracks).toHaveLength(2); expect(s.notes).toHaveLength(3)
    expect(s.notes.map(n => [n.start,n.keyEnd])).toEqual([[0,0.5],[0.5,1.5],[1.5,2.5]])
    expect(s.duration).toBe(3.5)
    expect(s.notes[0].track).toBe(1)
  })
  it('round trips ticks at and either side of every tempo boundary', () => {
    const m = new TempoMap(480,[{ tick:0, microseconds:500000 },{ tick:480,microseconds:1000000 },{ tick:960,microseconds:250000 }])
    expect([0,480,960,1440].map(t => m.toSeconds(t))).toEqual([0,0.5,1.5,1.75])
    for (const t of [0,479,480,481,959,960,961,10000]) expect(m.toTick(m.toSeconds(t))).toBeCloseTo(t,7)
  })
  it('pairs overlapping same-pitch notes FIFO within track/channel', () => {
    const s = parseMidi(smf([[0,144,60,100,10,60,80,10,128,60,0,10,60,0]]))
    expect(s.notes.map(n=>[n.tick,n.endTick,n.velocity])).toEqual([[0,20,100],[10,30,80]])
    expect(new Set(s.notes.map(n=>n.id)).size).toBe(2)
  })
  it('merges CC64 by channel across tracks with tick/track/order tie breaking', () => {
    const s = parseMidi(smf([[0,176,64,127,100,64,0],[0,144,60,90,50,128,60,0,0,145,64,80,10,129,64,0]]))
    expect(s.notes.map(n=>[n.channel,n.endTick,n.soundEndTick])).toEqual([[0,50,100],[1,60,60]])
  })
  it('retains names, time signatures, program and unsupported events as metadata with warnings', () => {
    const s = parseMidi(smf([[0,255,3,1,88,0,255,88,4,4,2,24,8,0,192,10,0,224,0,64,0,144,60,70,10,128,60,0]]))
    expect(s.tracks[0].name).toBe('X')
    expect(s.events.some(e=>e.type==='meta' && e.meta===88)).toBe(true)
    expect(s.warnings.length).toBeGreaterThan(0)
  })
  it('closes unterminated notes and pedal at song end, warns orphan offs', () => {
    const s = parseMidi(smf([[0,128,62,0,0,176,64,127,0,144,60,80,100,192,0]]))
    expect(s.notes[0].soundEndTick).toBe(100)
    expect(s.warnings.length).toBeGreaterThan(0)
  })
  for (const [name,bytes,code] of [
    ['empty bytes',new Uint8Array(),'invalid'],
    ['no notes',smf([[]]),'empty'],
    ['format 2',smf([[]],2),'format'],
    ['SMPTE',smf([[]],0,0xe728),'smpte'],
    ['zero PPQ',smf([[]],0,0),'invalid'],
    ['truncated',smf([[0,144,60,80]]).slice(0,-2),'invalid'],
    ['invalid running status',smf([[0,60,80]]),'invalid'],
    ['long VLQ',smf([[128,128,128,128,0]]),'invalid'],
    ['bad data byte',smf([[0,144,60,200]]),'invalid'],
    ['tempo zero',smf([[0,255,81,3,0,0,0]]),'invalid'],
    ['resource size',new Uint8Array(8*1024*1024+1),'limit'],
  ] as const) it(`rejects ${name} with a typed error`, () => {
    try { parseMidi(bytes); expect.fail('accepted invalid MIDI') } catch(e) { expect(e).toMatchObject({code}) }
  })
})
describe('musical chord recognition', () => {
  for (const [notes,name] of [[[60,64,67],'C'],[[57,60,64],'Am'],[[52,55,60],'C/E'],[[60,67],null],[[48,60,64,67,72],'C'],[[60,61,64,67],null]] as const)
    it(`recognizes ${notes.join(',')} as ${name}`,()=>expect(recognizeChord([...notes])).toBe(name))
})
