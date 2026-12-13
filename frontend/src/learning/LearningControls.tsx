import {useEffect,useState,useSyncExternalStore} from 'react'
import {byMidi,mappedLabel,type Prefs} from '../piano'
import type {PianoEngine} from '../audio/PianoEngine'
import type {MidiTransport} from '../midi/transport'
import {recognizeChord} from '../midi/chords'
import {isLesson,octaveFor,suggestedOctave,type Mode,type Practice} from './lesson'
import type {LearningEngine} from './engine'

const labels={vi:{free:'Tự do',auto:'Tự phát',guided:'Hướng dẫn',wait:'Chờ đánh',falling:'Luyện nốt rơi'},
  en:{free:'Free',auto:'Auto',guided:'Guided',wait:'Wait',falling:'Falling'}}
export function LearningControls({learning,transport,engine,prefs,update,onMode}:{
  learning:LearningEngine;transport:MidiTransport;engine:PianoEngine;prefs:Prefs
  update:(p:Partial<Prefs>)=>void;onMode:(mode:Mode)=>void
}){
  const s=useSyncExternalStore(learning.subscribe,learning.getSnapshot)
  const state=useSyncExternalStore(transport.subscribe,()=>transport.getSnapshot().state)
  const song=useSyncExternalStore(transport.subscribe,transport.getSong)
  const busy=useSyncExternalStore(engine.subscribe,()=>!!(engine.getSnapshot().held.length || engine.getSnapshot().sustain))
  const [auto,setAuto]=useState(false)
  const c=s.config, active=isLesson(c.mode), vi=prefs.lang==='vi', waiting=state==='waiting'
  const text=(vn:string,en:string)=>vi?vn:en
  const pitches=s.current?.pitches ?? [], missing=pitches.filter(p=>!s.matched.includes(p))
  const octave=suggestedOctave(missing,prefs.octave)
  const [notice,setNotice]=useState<number>()
  useEffect(()=>{
    if(!auto || !active || busy || !['playing','waiting'].includes(state) || octave===prefs.octave)return
    const manual=engine.manualState()
    if(manual.pedal || manual.notes.length)return
    update({octave})
    setNotice(octave)
  },[active,auto,busy,engine,octave,prefs.octave,state,update])
  useEffect(()=>{
    if(!active)return
    const blur=()=>{if(['playing','waiting','preparing'].includes(transport.getSnapshot().state))transport.pause()}
    window.addEventListener('blur',blur)
    return ()=>window.removeEventListener('blur',blur)
  },[active,transport])
  const choose=(patch:Partial<Practice>)=>{void learning.configure(patch)}
  const hints=(pitch:number)=>{
    const label=mappedLabel(pitch,prefs.octave,prefs.bindings)
    return label || text('chuột / quãng ','mouse / octave ')+octaveFor(pitch)
  }
  return <section className="lesson-panel" aria-label={text('Luyện đàn','Practice')}>
    <div className="lesson-bar">
      <div className="lesson-modes" role="group" aria-label={text('Chế độ chơi','Play mode')}>
        {(Object.keys(labels.en) as Mode[]).map(mode=><button key={mode} data-mode={mode} aria-pressed={c.mode===mode}
          onClick={()=>{if(mode!==c.mode){choose({mode});onMode(mode)}}}>{labels[prefs.lang][mode]}</button>)}
      </div>
      <details className="lesson-options"><summary>{text('Tùy chọn luyện','Practice options')}</summary>
        <div className="lesson-fields">
          <label>{text('Tay luyện','Practice hand')}<select aria-label={text('Tay luyện','Practice hand')} value={c.hand} onChange={e=>choose({hand:e.target.value as Practice['hand']})}>
            <option value="both">{text('Cả hai tay','Both hands')}</option><option value="left">{text('Tay trái','Left hand')}</option><option value="right">{text('Tay phải','Right hand')}</option>
          </select></label>
          <label>{text('Track luyện','Practice track')}<select aria-label={text('Track luyện','Practice track')} value={c.track} onChange={e=>choose({track:+e.target.value})}>
            <option value={-1}>{text('Mọi track','All tracks')}</option>
            {song?.tracks.map((t,i)=><option key={i} value={i}>{i+1} · {t.name||'MIDI'}</option>)}
          </select></label>
          <label>{text('Ngưỡng tay phải','Right-hand threshold')} · {byMidi(c.split).name}<input type="range" min="21" max="108" value={c.split} onChange={e=>choose({split:+e.target.value})}/></label>
          <label><input type="checkbox" checked={c.accompaniment} onChange={e=>choose({accompaniment:e.target.checked})}/>{text('Phát nhạc đệm','Play accompaniment')}</label>
          <label><input type="checkbox" disabled={c.mode==='wait'} checked={c.mode!=='wait'&&c.reference} onChange={e=>choose({reference:e.target.checked})}/>{text('Tiếng mẫu phần luyện','Practice part reference')}</label>
          <label><input type="checkbox" checked={auto} onChange={e=>{setAuto(e.target.checked);setNotice(undefined)}}/>Auto Octave</label>
          <p>{text('Mở MIDI, chọn tay rồi chọn Hướng dẫn hoặc Chờ đánh. Giảm tốc độ xuống 25–50% và bấm các phím được gợi ý. Đổi quãng hoặc nhấn chuột vào nốt ngoài vùng laptop.', 'Open a MIDI file, choose a hand, then Guided or Wait. Try 25–50% speed and play the suggested keys. Switch octaves or click notes outside the laptop range.')}</p>
        </div>
      </details>
    </div>
    {active && <div className="lesson-guide" data-testid="lesson-guide">
      <div className="lesson-title"><strong>{waiting?text('Đang chờ bạn đánh','Waiting for your notes'):labels[prefs.lang][c.mode]}</strong>
        <span>{s.total ? (Math.min(s.index+1,s.total)+' / '+s.total) : song?text('Phần luyện trống','No targets in this part'):text('Mở MIDI để bắt đầu','Open MIDI to begin')}</span>
        {s.current && <span>{recognizeChord(pitches)}</span>}
      </div>
      <div className="lesson-targets" aria-live="polite">
        {pitches.map(p=><span key={p} data-target={p} data-done={s.matched.includes(p)}>
          {s.matched.includes(p)?'✓':'◇'} {byMidi(p).name} <kbd>{hints(p)}</kbd>
        </span>)}
        {s.wrong!==undefined && <b className="lesson-error">× {byMidi(s.wrong).name} · {s.early?text('Chưa tới nốt','Before the note'):text('Sai nốt','Wrong note')}</b>}
        {s.last && <small>{s.last.result==='skipped' ? text('Nhóm trước · bỏ qua','Last group · skipped'):text('Nhóm trước ✓','Last group ✓')} · {s.last.pitches.map(p=>byMidi(p).name).join(' ')}</small>}
      </div>
      <div className="lesson-extra">
        <label>{text('Quãng laptop','Laptop octave')} <select aria-label={text('Quãng laptop','Laptop octave')} value={prefs.octave} onChange={e=>{
          engine.panicManual();update({octave:+e.target.value});setNotice(undefined);e.currentTarget.blur()
        }}>{Array.from({length:9},(_,i)=><option key={i} value={i}>{i}</option>)}</select></label>
        {auto&&notice===prefs.octave && <span>Auto Octave → {notice}</span>}
        {s.next && <span>{text('Tiếp theo','Next')} · {s.next.pitches.map(p=>byMidi(p).name+' ('+hints(p)+')').join(' · ')}</span>}
        {c.mode==='wait' && <><button disabled={!waiting} onClick={()=>learning.retry()}>{text('Thử lại','Retry group')}</button>
        <button disabled={!waiting} onClick={()=>learning.skip()}>{text('Bỏ qua nốt','Skip group')}</button></>}
      </div>
    </div>}
  </section>
}
