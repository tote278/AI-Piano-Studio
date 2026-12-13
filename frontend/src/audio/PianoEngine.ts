/** React-independent sampler. All times use the supplied Web Audio clock. */
export const SAMPLE_ROOTS = Array.from({ length: 30 }, (_, i) => 21 + i * 3)
export const MAX_VOICES = 64
export const RELEASE_SECONDS = 0.85
const ATTACK = 0.004
const clamp = (v: number) => Number.isFinite(v) ? Math.min(1, Math.max(0, v)) : 0
export function sampleFor(midi: number) {
  const root = SAMPLE_ROOTS.reduce((a, b) => Math.abs(b - midi) < Math.abs(a - midi) ? b : a)
  const name = ['C', '', '', 'Ds', '', '', 'Fs', '', '', 'A'][root % 12]
  return { root, rate: 2 ** ((midi - root) / 12), url: `/samples/salamander/${name}${Math.floor(root / 12) - 1}.mp3` }
}
export type AudioStatus = 'idle' | 'loading' | 'ready' | 'suspended' | 'error'
export type AudioSnapshot = {
  status: AudioStatus
  held: number[]
  sounding: number[]
  sustain: boolean
  voices: number
  cached: number
  baseLatency: number | null
  manualActive: number[]
  playbackActive: number[]
}
export type ManualEvent = {type:'on'|'off'|'pedal'|'reset';time:number;source?:string;midi?:number;velocity?:number;down?:boolean;global?:boolean}
type Press = { midi: number; velocity: number; voice?: Voice }
type Voice = {
  midi: number
  source: AudioBufferSourceNode
  gain: GainNode
  held: boolean
  releasing: boolean
  start: number
  level: number
  release?: { at: number; level: number; duration: number }
  scope?: string
  id?: string
  channel?: number
  end?: number
  keyEnd?: number
}
type Options = {
  context?: BaseAudioContext
  load?: (url: string, context: BaseAudioContext) => Promise<AudioBuffer>
}

export class PianoEngine {
  private context?: BaseAudioContext
  private master?: GainNode
  private volume = 0.7
  private pedal = false
  private presses = new Map<string, Press>()
  private voices = new Set<Voice>()
  // A physical key can outlast its sample buffer. Retain its scheduled MIDI
  // boundaries independently of voice stealing, natural sample end and tails.
  private gates = new Set<{ scope: string; channel: number; midi: number; start: number; keyEnd: number; end: number }>()
  private retiring = new Set<Voice>()
  private buffers = new Map<number, AudioBuffer>()
  private loading = new Map<number, Promise<AudioBuffer>>()
  private listeners = new Set<() => void>()
  private failed = false
  private generation = 0
  private manualEpoch=0
  private manualListeners=new Set<(event:ManualEvent)=>void>()
  private snapshot: AudioSnapshot = { status: 'idle', held: [], sounding: [], sustain: false, voices: 0, cached: 0, baseLatency: null, manualActive:[], playbackActive:[] }

  constructor(private options: Options = {}) { this.context = options.context }

  subscribe = (listener: () => void) => {
    this.listeners.add(listener)
    return () => { this.listeners.delete(listener) }
  }
  getSnapshot = () => this.snapshot
  now = () => this.context?.currentTime ?? 0
  contextState = () => this.context?.state ?? "uninitialized"
  isRunning = () => this.context?.state === 'running'
  getManualEpoch = () => this.manualEpoch
  manualState = () => ({ notes:[...this.presses].map(([source,p])=>({source,midi:p.midi,velocity:p.velocity})), pedal:this.pedal })
  onManual = (listener:(event:ManualEvent)=>void) => {this.manualListeners.add(listener);return ()=>{this.manualListeners.delete(listener)}}
  private emitManual(event:Omit<ManualEvent,'time'>) { const value={...event,time:this.now()};this.manualListeners.forEach(fn=>fn(value)) }
  refresh = () => {
    const now = this.now()
    for (const gate of this.gates) if (gate.end <= now) this.gates.delete(gate)
    this.publish()
  }

  private publish() {
    const ctx = this.context
    const latency = ctx && 'baseLatency' in ctx ? ctx.baseLatency : null
    const audible=[...this.voices].filter(v=>v.start<=this.now())
    this.snapshot = {
      status: this.failed ? 'error' : this.loading.size ? 'loading' : !this.master ? 'idle' : ctx?.state === 'suspended' ? 'suspended' : 'ready',
      held: [...new Set([...this.presses.values()].map(p => p.midi))],
      sounding: [...new Set(audible.map(v => v.midi))],
      manualActive:[...new Set(audible.filter(v=>!v.scope&&!v.releasing).map(v=>v.midi))],
      playbackActive:[...new Set(audible.filter(v=>v.scope&&this.now()<(v.end??0)).map(v=>v.midi))],
      sustain: this.pedal, voices: this.voices.size, cached: this.buffers.size,
      baseLatency: typeof latency === 'number' && Number.isFinite(latency) ? latency : null,
    }
    this.listeners.forEach(fn => fn())
  }

  private ensureContext() {
    if (!this.context) this.context = new AudioContext({ latencyHint: 'interactive' })
    if (!this.master) {
      this.master = this.context.createGain()
      this.master.gain.value = this.volume * 0.5 // Headroom for chords.
      this.master.connect(this.context.destination)
      this.context.addEventListener('statechange', this.stateChanged)
    }
    return this.context
  }
  private stateChanged = () => {
    if (this.context?.state !== 'running') this.allNotesOff()
    this.publish()
  }

  /** Call directly from a user gesture. No context or samples are created at import. */
  async unlock(): Promise<void> {
    try {
      const ctx = this.ensureContext()
      this.failed = false
      if (!('startRendering' in ctx) && ctx.state !== 'running') await (ctx as AudioContext).resume()
      this.publish()
    } catch (error) {
      this.failed = true
      this.publish()
      throw error
    }
  }

  private buffer(midi: number): Promise<AudioBuffer> {
    const sample = sampleFor(midi)
    const cached = this.buffers.get(sample.root)
    if (cached) return Promise.resolve(cached)
    const pending = this.loading.get(sample.root)
    if (pending) return pending
    const ctx = this.ensureContext()
    const generation = this.generation
    const loader = this.options.load ?? (async (url: string, context: BaseAudioContext) => {
      const response = await fetch(url, { signal: AbortSignal.timeout(15000) })
      if (!response.ok) throw new Error(`Sample HTTP ${response.status}`)
      return context.decodeAudioData(await response.arrayBuffer())
    })
    const promise = loader(sample.url, ctx).then(buffer => {
      if (generation === this.generation) this.buffers.set(sample.root, buffer)
      return buffer
    }).catch(error => {
      if (generation === this.generation) this.failed = true
      throw error
    }).finally(() => {
      if (generation === this.generation) {
        this.loading.delete(sample.root)
        this.publish()
      }
    })
    this.loading.set(sample.root, promise)
    this.publish()
    return promise
  }

  /** Optional warm-up after a gesture; never invoked at studio startup. */
  async prepare(midis: number[]): Promise<void> {
    const generation = this.generation
    await this.unlock()
    if (generation !== this.generation) return
    await Promise.all(midis.map(midi => this.buffer(midi)))
  }

  /** sourceId identifies a physical key, pointer, or a future playback event. */
  async noteOn(midi: number, velocity = 0.8, sourceId = `note:${midi}`, when?: number): Promise<void> {
    if (!Number.isInteger(midi) || midi < 21 || midi > 108 || this.presses.has(sourceId)) return
    const press: Press = { midi, velocity }
    this.presses.set(sourceId, press)
    this.ensureContext()
    this.emitManual({type:'on',source:sourceId,midi,velocity})
    this.publish()
    try {
      // Resume is invoked before the first await, while the gesture is active.
      const resume = this.unlock()
      const [buffer] = await Promise.all([this.buffer(midi), resume])
      if (this.presses.get(sourceId) !== press) return // released, reset or replaced while loading
      const ctx = this.ensureContext()
      while ([...this.voices].filter(v=>!v.scope).length >= MAX_VOICES) {
        const manual=[...this.voices].filter(v=>!v.scope)
        const oldest = manual.find(v => !v.held) ?? manual[0]
        this.release(oldest, ctx.currentTime, 0.015)
        this.voices.delete(oldest)
        this.retiring.add(oldest)
        // Bound even the short stealing tails under pathological input rates.
        if (this.retiring.size > 8) this.remove(this.retiring.values().next().value!)
      }
      const start = Math.max(when ?? ctx.currentTime, ctx.currentTime)
      const source = ctx.createBufferSource()
      const gain = ctx.createGain()
      source.buffer = buffer
      source.playbackRate.value = sampleFor(midi).rate
      const level = clamp(velocity) ** 1.5
      gain.gain.setValueAtTime(0, start)
      gain.gain.linearRampToValueAtTime(level, start + ATTACK)
      source.connect(gain)
      gain.connect(this.master!)
      const voice: Voice = { midi, source, gain, held: true, releasing: false, start, level }
      press.voice = voice
      this.voices.add(voice)
      source.onended = () => { this.remove(voice); this.publish() }
      source.start(start)
      this.publish()
    } catch {
      if (this.presses.get(sourceId) === press) this.presses.delete(sourceId)
      this.publish()
    }
  }

  noteOff(sourceId: string, when = this.context?.currentTime ?? 0) {
    const press = this.presses.get(sourceId)
    this.presses.delete(sourceId) // also cancels pending playback, even with pedal down
    if(press)this.emitManual({type:'off',source:sourceId,midi:press.midi})
    if (press?.voice) {
      press.voice.held = false
      if (!this.pedal) this.release(press.voice, when)
    }
    this.publish()
  }

  setSustain(down: boolean, when = this.context?.currentTime ?? 0) {
    if(this.pedal!==down)this.emitManual({type:'pedal',down})
    this.pedal = down
    if (!down) for (const voice of this.voices) if (!voice.scope&&!voice.held) this.release(voice, when)
    this.publish()
  }

  setVolume(volume: number, when = this.context?.currentTime ?? 0) {
    this.volume = clamp(volume)
    if (this.master) this.master.gain.setTargetAtTime(this.volume * 0.5, when, 0.01)
  }

  private release(voice: Voice, when: number, duration = RELEASE_SECONDS) {
    if (voice.releasing && duration === RELEASE_SECONDS) return
    const time = Math.max(when, this.context?.currentTime ?? 0)
    const param = voice.gain.gain
    const previous = voice.release && voice.release.at <= time ? voice.release : undefined
    const attack = Math.min(ATTACK, Math.max(0, (voice.end ?? Infinity) - voice.start))
    const level = previous
      ? previous.level * clamp(1 - (time - previous.at) / previous.duration)
      : voice.level * (attack ? clamp((time - voice.start) / attack) : Number(time >= voice.start))
    if (typeof param.cancelAndHoldAtTime === 'function') {
      param.cancelAndHoldAtTime(time)
    } else {
      param.cancelScheduledValues(time)
      const rampStart = previous?.at ?? voice.start
      const rampEnd = rampStart + (previous?.duration ?? attack)
      // Restore the portion of the attack or release ramp up to the cut.
      if (time > rampStart && time <= rampEnd) param.linearRampToValueAtTime(level, time)
    }
    // Explicitly anchor a constant segment: otherwise a future ramp can start
    // at the end of attack instead of the pedal-up/note-off time.
    param.setValueAtTime(level, time)
    param.linearRampToValueAtTime(0, time + duration)
    voice.source.stop(time + duration + 0.005)
    voice.releasing = true
    voice.release = { at: time, level, duration }
  }

  private remove(voice: Voice) {
    voice.source.onended = null
    voice.source.stop()
    voice.source.disconnect()
    voice.gain.disconnect()
    this.voices.delete(voice)
    this.retiring.delete(voice)
  }

  /** Predecoded playback only. The entire lifetime is scheduled as one immutable
   * voice: no early mutation of manual held/pedal state by future events. */
  scheduleNote(scope:string, id:string, midi:number, velocity:number, start:number, end:number, keyEnd=end, channel=0) {
    const ctx=this.ensureContext(),buffer=this.buffers.get(sampleFor(midi).root)
    if(!buffer||midi<21||midi>108)throw new Error('Sample not prepared')
    const source=ctx.createBufferSource(),gain=ctx.createGain(),level=clamp(velocity)**1.5
    source.buffer=buffer;source.playbackRate.value=sampleFor(midi).rate
    gain.gain.setValueAtTime(0,start);gain.gain.linearRampToValueAtTime(level,start+Math.min(ATTACK,Math.max(0,end-start)))
    gain.gain.setValueAtTime(level,end);gain.gain.linearRampToValueAtTime(0,end+RELEASE_SECONDS)
    source.connect(gain);gain.connect(this.master!)
    const voice:Voice={scope,id,channel,midi,source,gain,held:false,releasing:true,start,level,end,keyEnd,release:{at:end,level,duration:RELEASE_SECONDS}}
    // Playback never steals a manual voice. Bound playback independently.
    const playback=[...this.voices].filter(v=>v.scope)
    if(playback.length>=MAX_VOICES)this.remove(playback[0])
    this.gates.add({ scope, channel, midi, start, keyEnd, end })
    this.voices.add(voice)
    source.onended=()=>{this.remove(voice);this.publish()}
    source.start(start);source.stop(end+RELEASE_SECONDS+0.005)
    this.publish()
  }
  readKeys() {
    const keys = new Uint8Array(88)
    const now = this.now()
    for (const p of this.presses.values()) keys[p.midi - 21] |= 1
    for (const v of this.voices) {
      if (!v.scope && !v.held && !v.releasing && v.start <= now) keys[v.midi - 21] |= 4
    }
    for (const gate of this.gates) {
      if (now >= gate.start && now < gate.end) keys[gate.midi - 21] |= now < gate.keyEnd ? 2 : 4
    }
    return keys
  }

  cancelScope(scope:string, channel?:number) {
    for (const gate of this.gates) {
      if (gate.scope === scope && (channel === undefined || gate.channel === channel)) this.gates.delete(gate)
    }
    for(const v of [...this.voices,...this.retiring])if(v.scope===scope&&(channel===undefined||v.channel===channel)){
      if(v.start>this.now())this.remove(v)
      else {this.release(v,this.now(),0.015);v.end=this.now()}
    }
    this.publish()
  }
  panicManual(global=false) {
    this.manualEpoch++
    this.emitManual({type:'reset',global})
    this.presses.clear();this.pedal=false
    for(const v of [...this.voices,...this.retiring])if(!v.scope)this.release(v,this.now(),0.015)
    this.publish()
  }

  allNotesOff() {
    this.gates.clear()
    this.panicManual(true)
    for (const voice of [...this.voices, ...this.retiring]) this.release(voice, this.context?.currentTime ?? 0, 0.015)
    for (const voice of [...this.voices]) if(voice.scope) {if(voice.start>this.now())this.remove(voice);else voice.end=this.now()}
    this.publish()
  }

  dispose() {
    this.gates.clear()
    this.generation++
    this.presses.clear()
    this.pedal = false
    for (const voice of [...this.voices, ...this.retiring]) this.remove(voice)
    this.context?.removeEventListener('statechange', this.stateChanged)
    this.master?.disconnect()
    if (this.context && !this.options.context) void (this.context as AudioContext).close()
    this.context = this.options.context
    this.master = undefined
    this.loading.clear()
    this.buffers.clear()
    this.failed = false
    this.publish()
  }
}
