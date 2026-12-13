// Bundled only into the temporary E2E directory. Never imported by the studio.
import { PianoEngine, SAMPLE_ROOTS } from '../frontend/src/audio/PianoEngine'

function rms(buffer: AudioBuffer, from: number, to: number) {
  const values = buffer.getChannelData(0)
  const start = Math.floor(from * buffer.sampleRate)
  const end = Math.floor(to * buffer.sampleRate)
  let sum = 0
  for (let i = start; i < end; i++) sum += values[i] ** 2
  return Math.sqrt(sum / (end - start))
}

export async function renderScenario(kind: string, midi = 60) {
  const context = new OfflineAudioContext(2, 44100 * 4, 44100)
  const engine = new PianoEngine({ context })
  await engine.prepare([midi, 60, 64, 67])
  await engine.noteOn(midi, kind === 'soft' ? 0.2 : 0.8, 'a', 0.05)
  if (kind === 'chord') {
    await engine.noteOn(64, 0.8, 'd', 0.05)
    await engine.noteOn(67, 0.8, 'g', 0.05)
  }
  if (kind === 'sustain' || kind === 'held-pedal') engine.setSustain(true)
  if (kind === 'held-pedal') await engine.noteOn(64, 0.8, 'd', 0.05)
  if (kind === 'shared') {
    await engine.noteOn(midi, 0.8, 'pointer', 0.05)
    engine.noteOff('a', 0.25)
  } else if (kind !== 'held' && kind !== 'mute' && kind !== 'soft') engine.noteOff('a', 0.25)
  if (kind === 'sustain' || kind === 'held-pedal') engine.setSustain(false, 1.5)
  if (kind === 'mute') engine.setVolume(0, 0.6)
  if (kind === 'retrigger') await engine.noteOn(midi, 0.8, 'a', 1.5)
  const rendered = await context.startRendering()
  const result = {
    attack: rms(rendered, 0.1, 0.2),
    middle: rms(rendered, 0.65, 0.8),
    sustained: rms(rendered, 1.25, 1.4),
    retrigger: rms(rendered, 1.6, 1.7),
    tail: rms(rendered, 1.8, 2),
    after: rms(rendered, 2.6, 2.8),
    final: rms(rendered, 3.5, 3.7),
  }
  engine.dispose()
  return result
}

export async function decodeAll() {
  const context = new OfflineAudioContext(2, 44100, 44100)
  let decodedBytes = 0
  const details: { url: string; duration: number; channels: number; sampleRate: number }[] = []
  const engine = new PianoEngine({ context, load: async (url, ctx) => {
    const response = await fetch(url)
    if (!response.ok) throw new Error(url)
    const buffer = await ctx.decodeAudioData(await response.arrayBuffer())
    decodedBytes += buffer.length * buffer.numberOfChannels * 4
    details.push({ url, duration: buffer.duration, channels: buffer.numberOfChannels, sampleRate: buffer.sampleRate })
    return buffer
  } })
  await engine.prepare(SAMPLE_ROOTS)
  const result = { count: engine.getSnapshot().cached, decodedBytes, details }
  engine.dispose()
  return result
}

export async function renderRange() {
  const measurements = []
  for (const midi of [21, 22, 60, 61, 62, 107, 108]) {
    measurements.push({ midi, ...await renderScenario('held', midi) })
  }
  return measurements
}
