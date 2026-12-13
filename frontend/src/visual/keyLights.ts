import type { PianoEngine } from '../audio/PianoEngine'
import type { MidiTransport } from '../midi/transport'

// Render sampling only. Both keyboards receive one immutable state per change.
export class KeyLights {
  private keys = new Uint8Array(88)
  private listeners = new Set<() => void>()
  private frame = 0
  private disconnect?: () => void
  constructor(private engine: PianoEngine, private transport: MidiTransport) {}
  getSnapshot = () => this.keys
  private sample = () => {
    this.frame = 0
    const next = this.engine.readKeys()
    if (next.some((v, i) => v !== this.keys[i])) {
      this.keys = next
      this.listeners.forEach(fn => fn())
    }
    if (this.listeners.size && this.transport.getSnapshot().state === 'playing') this.invalidate()
  }
  private invalidate = () => {
    if (!this.frame) this.frame = requestAnimationFrame(this.sample)
  }
  subscribe = (fn: () => void) => {
    this.listeners.add(fn)
    if (this.listeners.size === 1) {
      const audio = this.engine.subscribe(this.invalidate)
      const midi = this.transport.subscribe(this.invalidate)
      this.disconnect = () => { audio(); midi() }
      this.invalidate()
    }
    return () => {
      this.listeners.delete(fn)
      if (!this.listeners.size) {
        this.disconnect?.()
        cancelAnimationFrame(this.frame)
        this.frame = 0
      }
    }
  }
}
