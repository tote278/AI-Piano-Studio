import { useState, useSyncExternalStore } from 'react'
import type { PianoEngine } from './audio/PianoEngine'
import { DEFAULT_BINDINGS, KEYS, mappedMidi, NAMES } from './piano'
import type { Prefs } from './piano'
import type { Strings } from './i18n'

type Props = { engine: PianoEngine; prefs: Prefs; update: (patch: Partial<Prefs>) => void; t: Strings; panic?: () => void }
export function AudioControls({ engine, prefs, update, t, panic }: Props) {
  const state = useSyncExternalStore(engine.subscribe, engine.getSnapshot)
  const status = { idle: t.audioIdle, loading: t.audioLoading, ready: t.audioReady, suspended: t.audioSuspended, error: t.audioError }[state.status]
  return (
    <section className="panel audio-controls" aria-label={t.audio}>
      <div className="audio-state">
        <button className="outline-button" onClick={() => {
          const midis = prefs.bindings.map(letter => mappedMidi('Key' + letter, prefs.octave)).filter((m): m is number => m !== null)
          void engine.prepare(midis).catch(() => { /* engine publishes the localized error state */ })
        }}>{state.status === 'error' ? t.retryAudio : t.enableAudio}</button>
        <span role="status" data-testid="audio-status">{status}</span>
      </div>
      <label>{t.volume} <output>{Math.round(prefs.volume * 100)}%</output>
        <input aria-label={t.volume} type="range" min="0" max="100" value={Math.round(prefs.volume * 100)} onChange={e => update({ volume: +e.target.value / 100 })} />
      </label>
      <label>{t.velocity} <output>{Math.round(prefs.velocity * 100)}%</output>
        <input aria-label={t.velocity} type="range" min="5" max="100" value={Math.round(prefs.velocity * 100)} onChange={e => update({ velocity: +e.target.value / 100 })} />
      </label>
      <span className="sustain-state" data-testid="sustain" data-active={state.sustain}>{t.sustain}: {state.sustain ? t.on : t.off} · Space</span>
      <button className="outline-button" onClick={() => panic ? panic() : engine.allNotesOff()}>{t.panic}</button>
      <div className="sounding-notes" data-testid="sounding">{t.sounding}: {state.sounding.map(m => KEYS[m - 21].name).join(' · ') || '—'}</div>
    </section>
  )
}

export function MappingEditor({ prefs, update, t }: Omit<Props, 'engine'>) {
  const [message, setMessage] = useState<'duplicate' | 'invalid' | null>(null)
  return (
    <fieldset className="mapping-editor">
      <legend>{t.editMapping}</legend>
      <p>{t.mappingHelp}</p>
      <div className="mapping-grid">
        {prefs.bindings.map((letter, index) => (
          <label key={index}>{NAMES[index % 12]}{index === 12 ? ' +1' : ''}
            <input aria-label={`${t.binding} ${index + 1}`} readOnly value={letter}
              onFocus={event => event.target.select()}
              onKeyDown={event => {
                if (event.key === 'Tab' || event.key === 'Escape') return
                event.preventDefault()
                event.stopPropagation()
                if (!/^Key[A-Z]$/.test(event.code) || event.ctrlKey || event.altKey || event.metaKey || event.nativeEvent.isComposing) { setMessage('invalid'); return }
                const key = event.code.slice(3)
                if (prefs.bindings.some((value, other) => other !== index && value === key)) { setMessage('duplicate'); return }
                update({ bindings: prefs.bindings.map((value, other) => other === index ? key : value) })
                setMessage(null)
              }} />
          </label>
        ))}
      </div>
      <p role="status">{message === 'duplicate' ? t.duplicateKey : message === 'invalid' ? t.invalidKey : t.mappingSaved}</p>
      <button className="outline-button" onClick={() => { update({ bindings: [...DEFAULT_BINDINGS] }); setMessage(null) }}>{t.resetMapping}</button>
    </fieldset>
  )
}
