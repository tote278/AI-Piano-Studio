import {useRef,useState,useSyncExternalStore,useEffect,useCallback} from 'react'
import type {Language} from '../piano'
import type {PianoEngine} from '../audio/PianoEngine'
import type {MidiTransport} from './transport'
import type {MidiRecorder} from './recorder'
import {exportRecording} from './exporter'
import {parseAsset} from '../library/api'
import {MidiError} from './types'
import {recognizeChord} from './chords'
import {midiCopy} from './strings'

const time=(seconds:number)=>`${Math.floor(seconds/60)}:${(seconds%60).toFixed(1).padStart(4,'0')}`
export function MidiControls({engine,transport,recorder,lang,free,remember,editTake}:{remember:(song:Awaited<ReturnType<typeof parseAsset>>,file:File)=>void;editTake:(song:Awaited<ReturnType<typeof parseAsset>>,bytes:Blob,title:string)=>void;free:boolean;engine:PianoEngine;transport:MidiTransport;recorder:MidiRecorder;lang:Language}){
  const t=midiCopy[lang],s=useSyncExternalStore(transport.subscribe,transport.getSnapshot),r=useSyncExternalStore(recorder.subscribe,recorder.getSnapshot)
  const audio=useSyncExternalStore(engine.subscribe,engine.getSnapshot)
  const file=useRef<HTMLInputElement>(null),revision=useRef(0)
  const invalidate=useCallback(()=>{revision.current++},[])
  const [error,setError]=useState<keyof typeof t.errors|null>(null)
  useEffect(()=>{const timer=setInterval(()=>recorder.refresh(),100);return()=>clearInterval(timer)},[recorder])
  useEffect(()=>{
    const hidden=()=>{if(document.hidden&&['playing','preparing','waiting'].includes(transport.getSnapshot().state))transport.pause()}
    document.addEventListener('visibilitychange',hidden)
    return()=>{document.removeEventListener('visibilitychange',hidden);invalidate()}
  },[transport,invalidate])
  const canPause=s.state==='playing'||s.state==='waiting'
  const busy=s.state==='preparing',loaded=s.state!=='empty'
  const chord=recognizeChord([...audio.manualActive,...audio.playbackActive])
  return <section className="panel midi-panel" aria-label="MIDI">
    <div className="midi-heading">
      <button className="outline-button" onClick={()=>file.current?.click()}>{t.open}</button>
      <input ref={file} type="file" accept=".mid,.midi" aria-label={t.open} className="midi-file" onChange={async e=>{
        const selected=e.target.files?.[0],request=++revision.current;e.target.value=''
        if(!selected)return
        try{
          if(!/\.midi?$/i.test(selected.name)){setError('extension');return}
          if(selected.size>8*1024*1024)throw new MidiError('limit')
          const bytes=await selected.arrayBuffer()
          const song=await parseAsset(bytes)
          if(request!==revision.current)return
          remember(song,selected);transport.load(song,selected.name);setError(null)
        }catch(e){if(request===revision.current)setError(e instanceof MidiError?e.code:'invalid')}
      }}/>
      <strong data-testid="midi-name">{s.name||t.empty}</strong>
      <span data-testid="midi-state" data-state={s.state} role="status">{t.states[s.state]}</span>
      <output data-testid="midi-time">{time(s.position)} / {time(s.duration)}</output>
    </div>
    {error&&<p role="alert" data-testid="midi-error">{t.errors[error]}</p>}
    <input aria-label={t.seek} type="range" min="0" max={s.duration||1} step="0.01" value={s.position} disabled={!loaded} onChange={e=>void transport.seek(+e.target.value)}/>
    <div className="midi-actions">
      <button className="outline-button" aria-label={canPause?t.pause:s.state==='paused'?t.resume:t.play} disabled={free||!loaded||busy} onClick={()=>canPause?transport.pause():void transport.play()}>{canPause?t.pause:s.state==='paused'?t.resume:t.play}</button>
      <button className="outline-button" aria-label={t.stop} disabled={!loaded} onClick={()=>transport.stop()}>{t.stop}</button>
      <label>{t.speed} <output>{Math.round(s.speed*100)}%</output><input aria-label={t.speed} type="range" min="10" max="200" value={Math.round(s.speed*100)} onChange={e=>void transport.setSpeed(+e.target.value/100)}/></label>
      <button className="outline-button" onClick={()=>void transport.setSpeed(1)}>100%</button>
      <label>{t.transpose}<input aria-label={t.transpose} type="number" min="-24" max="24" value={s.transpose} onChange={e=>void transport.setTranspose(+e.target.value)}/></label>
      <button className="outline-button" onClick={()=>void transport.setTranspose(0)}>0 st</button>
    </div>
    <p data-testid="midi-info">{s.tracks} {t.tracks} · {s.notes} {t.notes} · {s.bpm.toFixed(1)} BPM · {s.skipped} {t.skipped} · {s.warnings} {t.warnings}</p>
    <p className="chord-readout">{t.chord}: <strong data-testid="chord">{chord||t.noChord}</strong></p>
    <div className="midi-record">
      <button className="outline-button" onClick={()=>{if(r.state==='recording')recorder.stop();else void engine.unlock().then(()=>recorder.start()).catch(()=>setError('audio'))}}>{r.state==='recording'?t.stopRecord:t.record}</button>
      <span role="status" data-testid="record-state">{r.state==='recording'?t.recording:r.state==='ready'?t.readyRecord:r.state==='limit'?t.limit:t.idle} · {time(r.duration)}</span>
      <button className="outline-button" disabled={r.state==='recording'||!recorder.getRecording().events.some(e=>e.type==='on')} onClick={()=>{
        try{
          const bytes=exportRecording(recorder.getRecording()),url=URL.createObjectURL(new Blob([bytes as BlobPart],{type:'audio/midi'}))
          const a=document.createElement('a');a.href=url;a.download='piano-recording.mid';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
        }catch{setError('audio')}
      }}>{t.export}</button>
      {r.state!=='recording'&&recorder.getRecording().events.some(e=>e.type==='on')&&<button className="outline-button" onClick={async()=>{
        try{
          const bytes=new Uint8Array(exportRecording(recorder.getRecording()))
          editTake(await parseAsset(bytes.buffer),new Blob([bytes],{type:'audio/midi'}),'piano-recording.mid')
        }catch{setError('audio')}
      }}>{lang==='vi'?'Chỉnh bản thu':'Edit recording'}</button>}
    </div>
    <p className="midi-policy">{t.recordInfo}. {t.policy}</p>
  </section>
}
