import { describe, expect, it, vi } from 'vitest'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { MAX_VOICES, PianoEngine, RELEASE_SECONDS, sampleFor } from '../../frontend/src/audio/PianoEngine'
import { PianoInput } from '../../frontend/src/PianoInput'
import { defaults, parsePrefs, validBindings } from '../../frontend/src/piano'

function fixture(load = vi.fn(async () => ({ duration: 10 }) as AudioBuffer), nativeHold = true) {
  const sources: { stop: ReturnType<typeof vi.fn>; playbackRate: { value: number }; onended: (() => void) | null }[] = []
  type Gain = {
    gain: {
      value: number; setValueAtTime: ReturnType<typeof vi.fn>; linearRampToValueAtTime: ReturnType<typeof vi.fn>
      cancelAndHoldAtTime?: ReturnType<typeof vi.fn>; cancelScheduledValues: ReturnType<typeof vi.fn>
      setTargetAtTime: ReturnType<typeof vi.fn>
    }
  }
  const gains: Gain[] = []
  const context = {
    state: 'running', currentTime: 0, destination: {}, baseLatency: 0.01,
    addEventListener: vi.fn(), removeEventListener: vi.fn(),
    createGain: () => {
      const gain = {
        gain: {
          value: 0, setValueAtTime: vi.fn(), linearRampToValueAtTime: vi.fn(), cancelScheduledValues: vi.fn(),
          cancelAndHoldAtTime: nativeHold ? vi.fn() : undefined, setTargetAtTime: vi.fn(),
        },
        connect: vi.fn(), disconnect: vi.fn(),
      }
      gains.push(gain)
      return gain
    },
    createBufferSource: () => {
      const source = { buffer: null, playbackRate: { value: 1 }, connect: vi.fn(), disconnect: vi.fn(), start: vi.fn(), stop: vi.fn(), onended: null }
      sources.push(source)
      return source
    },
  } as unknown as BaseAudioContext
  const engine = new PianoEngine({ context, load })
  return { engine, sources, gains, load }
}

describe('sample piano engine', () => {
  it('ships all licensed samples unchanged in the release build', () => {
    const base = 'frontend/public/samples/salamander/'
    const manifest = JSON.parse(readFileSync(base + 'manifest.json', 'utf8')) as { files: { file: string; bytes: number; sha256: string }[] }
    expect(manifest.files.filter(f => f.file.endsWith('.mp3'))).toHaveLength(30)
    for (const file of manifest.files) {
      const source = readFileSync(base + file.file)
      const built = readFileSync('dist/samples/salamander/' + file.file)
      expect(source.length).toBe(file.bytes)
      expect(createHash('sha256').update(source).digest('hex')).toBe(file.sha256)
      expect(built.equals(source)).toBe(true)
    }
    expect(readFileSync('dist/samples/salamander/ATTRIBUTION.txt', 'utf8')).toContain('Alexander Holm')
  })
  it('uses nearest minor-third samples across all 88 notes including A0/C8', () => {
    expect(sampleFor(21)).toEqual({ root: 21, rate: 1, url: '/samples/salamander/A0.mp3' })
    expect(sampleFor(108).url).toBe('/samples/salamander/C8.mp3')
    for (let m = 21; m <= 108; m++) {
      const sample = sampleFor(m)
      expect(Math.abs(sample.root - m)).toBeLessThanOrEqual(1)
      expect(sample.rate).toBeCloseTo(2 ** ((m - sample.root) / 12))
    }
  })
  it('is lazy and shares decoded samples and in-flight loads', async () => {
    const { engine, load, sources } = fixture()
    expect(load).not.toHaveBeenCalled()
    await Promise.all([engine.noteOn(60, 0.8, 'a'), engine.noteOn(61, 0.8, 'b')])
    expect(load).toHaveBeenCalledTimes(1)
    expect(sources[1].playbackRate.value).toBeCloseTo(2 ** (1 / 12))
    await engine.noteOn(60, 0.8, 'c')
    expect(load).toHaveBeenCalledTimes(1)
  })
  it('releases a note with a finite tail', async () => {
    const { engine, sources } = fixture()
    await engine.noteOn(60, 0.8, 'a')
    engine.noteOff('a', 1)
    expect(engine.getSnapshot().held).toEqual([])
    expect(sources[0].stop).toHaveBeenCalledWith(1 + RELEASE_SECONDS + 0.005)
    sources[0].onended!()
    expect(engine.getSnapshot().voices).toBe(0)
  })
  it('cuts the attack at the release gain on browsers without cancelAndHoldAtTime', async () => {
    const { engine, sources, gains } = fixture(undefined, false)
    await engine.noteOn(60, 1, 'a')
    engine.noteOff('a', 0.002)
    const param = gains[1].gain
    expect(param.cancelScheduledValues).toHaveBeenCalledWith(0.002)
    expect(param.linearRampToValueAtTime).toHaveBeenNthCalledWith(2, 0.5, 0.002)
    expect(param.setValueAtTime).toHaveBeenLastCalledWith(0.5, 0.002)
    expect(sources[0].stop).toHaveBeenCalledWith(0.002 + RELEASE_SECONDS + 0.005)
  })
  it('sustain retains released voices but pedal-up preserves held voices', async () => {
    const { engine, sources } = fixture()
    await engine.noteOn(60, 0.8, 'a')
    await engine.noteOn(64, 0.8, 'd')
    engine.setSustain(true)
    engine.noteOff('a')
    expect(sources[0].stop).not.toHaveBeenCalled()
    engine.setSustain(false, 1)
    expect(sources[0].stop).toHaveBeenCalled()
    expect(sources[1].stop).not.toHaveBeenCalled()
    expect(engine.getSnapshot().held).toEqual([64])
  })
  it('allows fast retriggers with overlapping release tails', async () => {
    const { engine, sources } = fixture()
    await engine.noteOn(60, 0.8, 'a')
    engine.noteOff('a')
    await engine.noteOn(60, 0.8, 'a')
    expect(sources).toHaveLength(2)
    expect(sources[1].stop).not.toHaveBeenCalled()
  })
  it('releasing keyboard does not cut a pointer holding the same note', async () => {
    const { engine, sources } = fixture()
    await engine.noteOn(60, 0.8, 'key:KeyA')
    await engine.noteOn(60, 0.8, 'pointer:1')
    engine.noteOff('key:KeyA')
    expect(engine.getSnapshot().held).toEqual([60])
    expect(sources[1].stop).not.toHaveBeenCalled()
  })
  it('cancels notes released before decode, even with sustain', async () => {
    let resolve!: (buffer: AudioBuffer) => void
    const { engine, sources } = fixture(vi.fn(() => new Promise<AudioBuffer>(r => { resolve = r })))
    const pending = engine.noteOn(60, 0.8, 'a')
    engine.setSustain(true)
    engine.noteOff('a')
    resolve({} as AudioBuffer)
    await pending
    expect(sources).toHaveLength(0)
    expect(engine.getSnapshot().held).toEqual([])
  })
  it('a stale async press cannot replace a newer press with the same source', async () => {
    let resolve!: (buffer: AudioBuffer) => void
    const { engine, sources } = fixture(vi.fn(() => new Promise<AudioBuffer>(r => { resolve = r })))
    const first = engine.noteOn(60, 0.8, 'a')
    engine.noteOff('a')
    const second = engine.noteOn(61, 0.8, 'a')
    resolve({} as AudioBuffer)
    await Promise.all([first, second])
    expect(sources).toHaveLength(1)
    expect(engine.getSnapshot().held).toEqual([61])
  })
  it('panic cancels pending notes and clears held/pedal state', async () => {
    let resolve!: (buffer: AudioBuffer) => void
    const { engine, sources } = fixture(vi.fn(() => new Promise<AudioBuffer>(r => { resolve = r })))
    const pending = engine.noteOn(60, 0.8, 'a')
    engine.setSustain(true)
    engine.allNotesOff()
    resolve({} as AudioBuffer)
    await pending
    expect(sources).toHaveLength(0)
    expect(engine.getSnapshot().sustain).toBe(false)
  })
  it('volume changes the shared gain while a voice is active', async () => {
    const { engine, gains } = fixture()
    await engine.noteOn(60)
    engine.setVolume(0.2)
    expect(gains[0].gain.setTargetAtTime).toHaveBeenCalledWith(0.1, 0, 0.01)
  })
  it('bounds polyphony and fades stolen voices', async () => {
    const { engine, sources } = fixture()
    for (let i = 0; i < MAX_VOICES + 12; i++) await engine.noteOn(60, 0.8, `source:${i}`)
    expect(engine.getSnapshot().voices).toBe(MAX_VOICES)
    expect(sources[0].stop).toHaveBeenCalledWith(0.02)
    engine.dispose()
    expect(engine.getSnapshot().voices).toBe(0)
    expect(engine.getSnapshot().cached).toBe(0)
  })
  it('reports a failed load, removes it from cache and retries', async () => {
    const load = vi.fn(async () => ({}) as AudioBuffer).mockRejectedValueOnce(new Error('network'))
    const { engine } = fixture(load)
    await engine.noteOn(60)
    expect(engine.getSnapshot().status).toBe('error')
    await engine.noteOn(60)
    expect(engine.getSnapshot().status).toBe('ready')
    expect(load).toHaveBeenCalledTimes(2)
  })
  it('ignores repeated note-on for an existing source and invalid notes', async () => {
    const { engine, sources } = fixture()
    await engine.noteOn(60, 0.8, 'a')
    await engine.noteOn(60, 0.8, 'a')
    await engine.noteOn(20)
    await engine.noteOn(109)
    expect(sources).toHaveLength(1)
  })
})

const key = (code: string, patch = {}) => ({ code, repeat: false, ctrlKey: false, altKey: false, metaKey: false, shiftKey: false, isComposing: false, preventDefault: vi.fn(), ...patch })
describe('input and preferences', () => {
  function setup() {
    const sink = { noteOn: vi.fn(async () => {}), noteOff: vi.fn(), setSustain: vi.fn(), allNotesOff: vi.fn() }
    const prefs = { ...defaults, bindings: [...defaults.bindings] }
    return { sink, prefs, input: new PianoInput(sink, () => prefs, vi.fn()) }
  }
  it('ignores auto-repeat and releases the original source after octave/mapping/modifier changes', () => {
    const { input, sink, prefs } = setup()
    input.keyDown(key('KeyA'))
    input.keyDown(key('KeyA', { repeat: true }))
    prefs.octave = 5
    prefs.bindings[0] = 'Z'
    input.keyUp(key('KeyA', { shiftKey: true }))
    expect(sink.noteOn).toHaveBeenCalledExactlyOnceWith(60, 0.8, 'key:KeyA')
    expect(sink.noteOff).toHaveBeenCalledExactlyOnceWith('key:KeyA')
  })
  it('blocks input fields/modifiers and prevents Space scrolling only in the piano room', () => {
    const { input, sink } = setup()
    const editing = key('Space')
    input.keyDown(editing, true)
    input.keyDown(key('KeyA'), true)
    input.keyDown(key('KeyA', { ctrlKey: true }))
    expect(sink.noteOn).not.toHaveBeenCalled()
    expect(editing.preventDefault).not.toHaveBeenCalled()
    const space = key('Space')
    input.keyDown(space)
    input.keyDown(key('Space', { repeat: true }))
    expect(space.preventDefault).toHaveBeenCalled()
    expect(sink.setSustain).toHaveBeenCalledExactlyOnceWith(true)
    input.keyUp(space)
    expect(sink.setSustain).toHaveBeenLastCalledWith(false)
  })
  it('releases pointer sources once and clears all sources on panic', () => {
    const { input, sink } = setup()
    input.pointerDown(2, 60)
    input.pointerUp(2)
    input.pointerUp(2)
    expect(sink.noteOff).toHaveBeenCalledExactlyOnceWith('pointer:2')
    input.keyDown(key('KeyA'))
    input.panic()
    input.keyUp(key('KeyA'))
    expect(sink.allNotesOff).toHaveBeenCalledOnce()
    expect(sink.noteOff).toHaveBeenCalledTimes(1)
  })
  it('migrates v0.2 preferences and validates audio values and duplicate bindings', () => {
    expect(parsePrefs('{"lang":"en","octave":6}')).toEqual({ ...defaults, lang: 'en', octave: 6 })
    expect(parsePrefs('{"volume":7,"velocity":0,"bindings":["A"]}')).toEqual(defaults)
    expect(validBindings(Array(13).fill('A'))).toBe(false)
    const prefs = { ...defaults, volume: 0.35, velocity: 0.5, bindings: ['Z', ...defaults.bindings.slice(1)] }
    expect(parsePrefs(JSON.stringify(prefs))).toEqual(prefs)
  })
})
