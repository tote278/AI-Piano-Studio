import { describe, expect, it } from 'vitest'
import {
  KEYS,
  defaults,
  mappedLabel,
  mappedMidi,
  octaveAnchor,
  parsePrefs,
} from '../../frontend/src/piano'
import { copy } from '../../frontend/src/i18n'

describe('keyboard view', () => {
  it('covers every MIDI number 21 through 108 exactly once', () => {
    expect(KEYS.map((k) => k.midi)).toEqual(
      Array.from({ length: 88 }, (_, i) => 21 + i),
    )
    expect([KEYS[0].name, KEYS[87].name]).toEqual(['A0', 'C8'])
  })
  it('places 52 full-width natural keys and 36 overlaid accidentals', () => {
    expect(KEYS.filter((k) => !k.black).map((k) => k.x)).toEqual(
      Array.from({ length: 52 }, (_, i) => i),
    )
    expect(KEYS.filter((k) => k.black)).toHaveLength(36)
    expect(KEYS.every((k) => k.x >= 0 && k.x + k.width <= 52)).toBe(true)
  })
  it('has reversible physical labels in each octave including the partial ends', () => {
    for (let octave = 0; octave <= 8; octave++)
      for (const key of KEYS) {
        const label = mappedLabel(key.midi, octave)
        if (label) expect(mappedMidi('Key' + label, octave)).toBe(key.midi)
      }
    expect(mappedMidi('KeyA', 0)).toBeNull()
    expect(mappedMidi('KeyS', 8)).toBeNull()
    expect(mappedMidi('Space', 4)).toBeNull()
  })
  it('anchors the two end octaves to real piano keys', () => {
    expect([0, 4, 8].map(octaveAnchor)).toEqual([21, 60, 108])
  })
})
describe('display preferences', () => {
  it('recovers defaults from invalid stored settings', () => {
    for (const raw of [
      null,
      'broken',
      'null',
      '{"zoom":9,"octave":-1,"mapping":"false"}',
    ])
      expect(parsePrefs(raw)).toEqual(defaults)
  })
  it('restores language, valid zoom, keyboard labels and debug state', () => {
    const value = {
      lang: 'en',
      notes: false,
      mapping: false,
      zoom: 2,
      debug: true,
      octave: 8,
    }
    expect(parsePrefs(JSON.stringify(value))).toEqual({ ...defaults, ...value })
  })
  it('provides both languages for every UI string', () => {
    expect(Object.keys(copy.vi).sort()).toEqual(Object.keys(copy.en).sort())
  })
})
