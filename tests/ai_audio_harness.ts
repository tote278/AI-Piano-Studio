import { PianoEngine } from '../frontend/src/audio/PianoEngine'
import { parseMidi } from '../frontend/src/midi/parser'

export async function render(encoded: string) {
  const song = parseMidi(Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0)))
  const rate = 44100,
    frames = Math.ceil((song.duration + 0.4) * rate)
  const ctx = new OfflineAudioContext(2, frames, rate)
  const engine = new PianoEngine({ context: ctx })
  try {
    await engine.prepare(song.notes.map((n) => n.pitch))
    for (const n of song.notes)
      engine.scheduleNote(
        'ai-fixture',
        n.id,
        n.pitch,
        n.velocity / 127,
        n.start,
        n.end,
        n.keyEnd,
      )
    const audio = await ctx.startRendering()
    const pcm = new Int16Array(frames * 2)
    let squares = 0
    for (let channel = 0; channel < 2; channel++) {
      const samples = audio.getChannelData(channel)
      samples.forEach((v, i) => {
        squares += v * v
        pcm[i * 2 + channel] = Math.round(Math.max(-1, Math.min(1, v)) * 32767)
      })
    }
    const data = new Uint8Array(pcm.buffer),
      parts = []
    for (let pos = 0; pos < data.length; pos += 16384)
      parts.push(String.fromCharCode(...data.subarray(pos, pos + 16384)))
    return {
      pcm: btoa(parts.join('')),
      rms: Math.sqrt(squares / (frames * 2)),
      notes: song.notes.length,
      warnings: song.warnings,
    }
  } finally {
    engine.dispose()
  }
}
