import { mappedMidi } from './piano'
import type { Prefs } from './piano'

export interface NoteSink {
  noteOn(midi: number, velocity: number, source: string): Promise<void>
  noteOff(source: string): void
  setSustain(down: boolean): void
  allNotesOff(): void
  panicManual?(): void
  getManualEpoch?(): number
}
type KeyInput = Pick<KeyboardEvent, 'code' | 'repeat' | 'ctrlKey' | 'altKey' | 'metaKey' | 'shiftKey' | 'isComposing' | 'preventDefault'>

export function isEditing(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && Boolean(target.isContentEditable || target.closest('input, textarea, select, dialog, [role="textbox"]'))
}

/** Owns physical source IDs; keyup never looks up the current octave or mapping. */
export class PianoInput {
  private keys = new Set<string>()
  private pointers = new Set<number>()
  private space = false
  private epoch = 0
  constructor(private engine: NoteSink, private prefs: () => Prefs, private select: (midi: number) => void) {}

  keyDown(event: KeyInput, editing = false) {
    this.sync()
    if (editing || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey || event.isComposing) return
    if (event.code === 'Space') {
      event.preventDefault()
      if (!event.repeat && !this.space) { this.space = true; this.engine.setSustain(true) }
      return
    }
    if (event.repeat || this.keys.has(event.code)) return
    const prefs = this.prefs()
    const midi = mappedMidi(event.code, prefs.octave, prefs.bindings)
    if (midi === null) return
    event.preventDefault()
    this.keys.add(event.code)
    this.select(midi)
    void this.engine.noteOn(midi, prefs.velocity, `key:${event.code}`)
  }

  keyUp(event: Pick<KeyInput, 'code' | 'preventDefault'>) {
    this.sync()
    if (event.code === 'Space' && this.space) {
      event.preventDefault()
      this.space = false
      this.engine.setSustain(false)
    }
    if (this.keys.delete(event.code)) this.engine.noteOff(`key:${event.code}`)
  }

  pointerDown(id: number, midi: number) {
    this.sync()
    if (this.pointers.has(id)) return
    this.pointers.add(id)
    this.select(midi)
    void this.engine.noteOn(midi, this.prefs().velocity, `pointer:${id}`)
  }
  pointerUp(id: number) {
    this.sync()
    if (this.pointers.delete(id)) this.engine.noteOff(`pointer:${id}`)
  }
  panic = () => {
    this.keys.clear()
    this.pointers.clear()
    this.space = false
    if(this.engine.panicManual)this.engine.panicManual()
    else this.engine.allNotesOff()
    this.epoch=this.engine.getManualEpoch?.()??0
  }
  private sync() {const epoch=this.engine.getManualEpoch?.()??0;if(epoch!==this.epoch){this.keys.clear();this.pointers.clear();this.space=false;this.epoch=epoch}}
}
