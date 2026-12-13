import { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { CSSProperties, KeyboardEvent, ReactNode } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  KeyboardMusic,
  Minus,
  Plus,
} from 'lucide-react'
import {
  byMidi,
  KEYS,
  mappedLabel,
  octaveAnchor,
  ZOOMS,
} from './piano'
import type { Prefs } from './piano'
import type { Strings } from './i18n'
import { PianoEngine } from './audio/PianoEngine'
import { PianoInput, isEditing } from './PianoInput'

import { FallingNotes } from './visual/FallingNotes'
import { ViewSettings } from './visual/ViewSettings'
import { ScoreView, defaultView, followTarget, type View } from './visual/score'
import type { KeyLights } from './visual/keyLights'
import type { MidiTransport } from './midi/transport'

import type { LearningEngine } from './learning/engine'
import type { KeySelection } from './selection'

type Props = {
  feedback: ReactNode
  learning: LearningEngine
  transport: MidiTransport
  lights: KeyLights
  falling: boolean
  prefs: Prefs
  t: Strings
  selection: KeySelection
  update: (p: Partial<Prefs>) => void
  blocked: boolean
  engine: PianoEngine
}
export function Keyboard({
  prefs,
  t,
  selection, learning, feedback,
  update,
  blocked, transport, lights, falling,
  engine,
}: Props) {
  const selected=useSyncExternalStore(selection.subscribe,selection.getSnapshot)
  const select=selection.select
  const guide=useSyncExternalStore(learning.subscribe,learning.getSnapshot)
  const [anchor,setAnchor]=useState(prefs.octave)
  const scroller = useRef<HTMLDivElement>(null)
  const current = useRef(prefs)
  current.current = prefs
  const [input] = useState(() => new PianoInput(engine, () => current.current, select))
  const soundingIds = useSyncExternalStore(engine.subscribe, () => engine.getSnapshot().sounding.join(','))
  const keys = useSyncExternalStore(lights.subscribe, lights.getSnapshot)
  const song = useSyncExternalStore(transport.subscribe, transport.getSong)
  const transpose = useSyncExternalStore(transport.subscribe, () => transport.getSnapshot().transpose)
  const score = useMemo(() => new ScoreView(song), [song])
  const [settings, setSettings] = useState(defaultView)
  const songId = transport.getSongId()
  const [trackSong, setTrackSong] = useState(songId)
  const track = trackSong === songId ? settings.track : -1
  const view = useMemo(() => ({...settings, track}), [settings, track])
  const change = (patch: Partial<View>) => {
    setTrackSong(songId)
    setSettings(v => ({...v, track, ...patch}))
  }
  const sounding = new Set(soundingIds.split(',').map(Number))
  const [width, setWidth] = useState(0)
  const [lo, hi] = useMemo(() => score.extent(transpose), [score, transpose])
  const fit = view.range === 'song' && !!song
  const unit = width && view.range === 'all' ? width / 52 :
    width && fit ? Math.min(64, width / (hi - lo)) : 44 * prefs.zoom
  const holdUntil = useRef(0)
  const pointer = useRef(false)
  const deferFollow = () => {
    holdUntil.current = performance.now() + 1800
    const el = scroller.current
    if (el) el.scrollTo({left: el.scrollLeft, behavior: 'instant'})
  }
  const center = (midi: number) => {
    const el = scroller.current
    if (el) el.scrollLeft = (byMidi(midi).x + 0.5) * unit - el.clientWidth / 2
  }
  useLayoutEffect(() => {
    const el = scroller.current
    if (!el) return
    const measure = () => setWidth(el.clientWidth)
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    measure()
    return () => observer.disconnect()
  }, [])
  useLayoutEffect(() => {
    const el = scroller.current
    if (!el) return
    const midpoint = fit ? (lo + hi) / 2 : byMidi(octaveAnchor(anchor)).x + 3
    el.scrollLeft = midpoint * unit - el.clientWidth / 2
  }, [fit, lo, hi, anchor, unit, width, song])
  useEffect(() => {
    if (!view.follow || view.range !== 'manual') return
    const el = scroller.current
    if (!el) return
    let lastMove = -Infinity
    let direction = 0
    let outsideSince = 0
    const follow = () => {
      const now = performance.now()
      if (pointer.current || now < holdUntil.current || now - lastMove < 700) return
      const flags = lights.getSnapshot()
      if (flags.some(k => !!(k & 1))) return
      const positions = KEYS.filter(k => flags[k.midi - 21] & 2).map(k => (k.x + k.width / 2) * unit)
      const target = followTarget(positions, el.scrollLeft, el.clientWidth, el.scrollWidth - el.clientWidth)
      const delta = target - el.scrollLeft
      const side = Math.abs(delta) <= 2 ? 0 : Math.sign(delta)
      if (side !== direction) { direction = side; outsideSince = now }
      if (side && (lastMove === -Infinity || now - outsideSince >= 450)) {
        lastMove = now
        el.scrollTo({left: target, behavior: 'smooth'})
      }
    }
    // Recheck sustained long holds when the manual override expires.
    const unsubscribe = transport.subscribe(follow)
    return unsubscribe
  }, [lights, transport, unit, view.follow, view.range])
  useEffect(() => {
    const release = () => { if (pointer.current) deferFollow(); pointer.current = false }
    window.addEventListener('pointerup', release)
    window.addEventListener('pointercancel', release)
    window.addEventListener('blur', release)
    return () => {
      window.removeEventListener('pointerup', release)
      window.removeEventListener('pointercancel', release)
      window.removeEventListener('blur', release)
    }
  }, [])

  useEffect(() => {
    input.panic()
    if (blocked) return
    const down = (event: globalThis.KeyboardEvent) => {
      if (!event.isTrusted) return
      if (event.code === 'Space' && event.target instanceof HTMLElement && event.target.closest('button:not([data-midi])') && !engine.manualState().notes.length) return
      input.keyDown(event, isEditing(event.target))
    }
    const up = (event: globalThis.KeyboardEvent) => input.keyUp(event)
    const pointerUp = (event: PointerEvent) => input.pointerUp(event.pointerId)
    const hidden = () => { if (document.hidden) input.panic() }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    window.addEventListener('pointerup', pointerUp)
    window.addEventListener('pointercancel', pointerUp)
    window.addEventListener('blur', input.panic)
    document.addEventListener('visibilitychange', hidden)
    return () => {
      input.panic()
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
      window.removeEventListener('pointerup', pointerUp)
      window.removeEventListener('pointercancel', pointerUp)
      window.removeEventListener('blur', input.panic)
      document.removeEventListener('visibilitychange', hidden)
    }
  }, [input, blocked, engine])

  useEffect(() => { input.panic() }, [input, prefs.bindings])

  function navigate(event: KeyboardEvent) {
    if (blocked || isEditing(event.target)) return
    const target = {
      ArrowLeft: Math.max(21, selected - 1),
      ArrowRight: Math.min(108, selected + 1),
      Home: 21,
      End: 108,
    }[event.key]
    if (target === undefined) return
    event.preventDefault()
    deferFollow()
    select(target)
    center(target)
    scroller.current
      ?.querySelector<HTMLButtonElement>(`[data-midi="${target}"]`)
      ?.focus({ preventScroll: true })
  }
  const smaller = [...ZOOMS].reverse().find(z => z < unit / 44 - 0.001)
  const larger = ZOOMS.find(z => z > unit / 44 + 0.001)
  const chooseOctave = (octave: number) => {
    input.panic()
    setAnchor(octave)
    deferFollow()
    change({range: 'manual'})
    update({ octave })
    select(octaveAnchor(octave))
  }

  return (
    <section className="panel keyboard-panel" aria-labelledby="keyboard-title">
      <div className="panel-head">
        <h2 id="keyboard-title">
          <KeyboardMusic size={19} />
          {t.keyboard}
        </h2>
        <div className="key-tools">
        <ViewSettings {...{view, change, prefs, update, song, falling}} />
        <div className="zoom">
          <button
            aria-label={t.smaller}
            disabled={!smaller}
            onClick={() => { if (smaller) {change({range: 'manual'}); update({zoom: smaller})} }}
          >
            <Minus size={15} />
          </button>
          <output>{Math.round(unit / 44 * 100)}%</output>
          <button
            disabled={!larger}
            aria-label={t.bigger}
            onClick={() => { if (larger) {change({range: 'manual'}); update({zoom: larger})} }}
          >
            <Plus size={15} />
          </button>
        </div>
      </div>
      </div>
      <div className="octaves">
        <span>{t.octave}</span>
        <div role="group" aria-label={t.jump}>
          {Array.from({ length: 9 }, (_, octave) => (
            <button
              key={octave}
              aria-pressed={octave === prefs.octave}
              onClick={() => chooseOctave(octave)}
            >
              {octave === 0 ? 'A0' : `C${octave}`}
            </button>
          ))}
        </div>
      </div>
      {falling && <FallingNotes {...{transport, score, view, unit, scroller}} names={prefs.notes} label={prefs.lang === 'vi' ? 'Nốt rơi' : 'Falling notes'} />}
      {feedback}
      <div onWheel={deferFollow} onPointerDownCapture={() => {pointer.current = true; deferFollow()}}
        className="keys-scroll"
        ref={scroller}
        role="group"
        aria-label={t.keyboard}
        onKeyDown={navigate}
      >
        <div
          className="keybed"
          style={{ width: 52 * unit, '--unit': unit + 'px' } as CSSProperties}
        >
          {KEYS.map((k) => {
            const label = mappedLabel(k.midi, prefs.octave, prefs.bindings)
            const badge = guide.wrong===k.midi ? '×' : guide.matched.includes(k.midi) ? '✓' : guide.current?.pitches.includes(k.midi) ? '◇' : ''
            return (
              <button
                key={k.midi}
                data-midi={k.midi}
                data-guide={badge || undefined}
                aria-label={k.name}
                aria-pressed={selected === k.midi}
                tabIndex={selected === k.midi ? 0 : -1}
                className={`key ${k.black ? 'black' : 'white'} ${(keys[k.midi - 21] & 1) ? 'held' : ''} ${(keys[k.midi - 21] & 2) ? 'playback' : ''} ${(keys[k.midi - 21] & 4) ? 'sustained' : ''} ${sounding.has(k.midi) ? 'sounding' : ''} ${selected === k.midi ? 'chosen' : ''}`}
                style={{ left: k.x * unit, width: k.width * unit }}
                onPointerDown={(event) => {
                  if (!event.isTrusted || blocked || event.button !== 0) return
                  event.preventDefault()
                  event.currentTarget.focus({ preventScroll: true })
                  event.currentTarget.setPointerCapture(event.pointerId)
                  input.pointerDown(event.pointerId, k.midi)
                }}
                onLostPointerCapture={(event) => input.pointerUp(event.pointerId)}
                onClick={() => { if (!blocked) select(k.midi) }}
              >
                {badge && <i className="guide-badge" aria-hidden="true">{badge}</i>}
                {prefs.mapping && label && <kbd>{label}</kbd>}
                {prefs.notes && <span>{k.name}</span>}
              </button>
            )
          })}
        </div>
      </div>
      <div className="key-foot">
        <span>
          <i className="dot violet" />
          {t.visualOnly}
        </span>
        <div>
          <button
            aria-label={prefs.lang === 'vi' ? 'Cuộn trái' : 'Scroll left'}
            onClick={() => { deferFollow(); scroller.current?.scrollBy({ left: -unit * 7 }) }}
          >
            <ChevronLeft size={15} />
          </button>
          <button
            aria-label={prefs.lang === 'vi' ? 'Cuộn phải' : 'Scroll right'}
            onClick={() => { deferFollow(); scroller.current?.scrollBy({ left: unit * 7 }) }}
          >
            <ChevronRight size={15} />
          </button>
        </div>
      </div>
    </section>
  )
}
