import {fileSource,type EditSource} from './arrangement/source'
import {useCallback, useEffect, useRef, useState} from 'react'
import {FileMusic, FolderOpen, LibraryBig} from 'lucide-react'
import {ArrangementStudio} from './arrangement/ArrangementStudio'
import type {MidiSong} from './midi/types'
import type {PianoEngine} from './audio/PianoEngine'
import type {MidiTransport} from './midi/transport'
import type {LearningEngine} from './learning/engine'
import {api, parseAsset, problem, saveArrangement} from './library/api'
import type {Play} from './library/MusicLibrary'
import type {Prefs} from './piano'

type Props={source?:EditSource; select:(s:EditSource)=>void; prefs:Prefs; engine:PianoEngine; transport:MidiTransport;
  learning:LearningEngine; full:boolean; fullscreen:()=>void; library:()=>void; exit:()=>void;
  open:(song:MidiSong,title:string,activity:Play)=>Promise<void>}
type Summary={level:'beginner'|'intermediate'|'advanced'|'edited'}
export function ArrangementWorkspace({source,select,prefs,engine,transport,learning,full,fullscreen,library,exit,open}:Props){
  const vi=prefs.lang==='vi'
  const [error,setError]=useState('')
  const input=useRef<HTMLInputElement>(null)
  const epoch=useRef(0)
  const preview=useRef<MidiSong | undefined>(undefined)
  const [original]=useState(()=>({song:transport.getSong(),state:transport.getSnapshot(),config:{...learning.getSnapshot().config}}))
  const live=useRef(true)
  const stop=useCallback(()=>{
    epoch.current++
    if(!preview.current || transport.getSong()!==preview.current)return
    preview.current=undefined
    transport.stop()
    if(original.song)transport.load(original.song,original.state.name)
    else transport.clearSong()
    void learning.configure(original.config)
    void transport.setSpeed(original.state.speed)
    void transport.setTranspose(original.state.transpose)
    if(original.song)void transport.seek(original.state.position)
  },[transport,learning,original])
  useEffect(()=>{
    live.current=true
    const hide=()=>{if(document.hidden)stop()}
    document.addEventListener('visibilitychange',hide)
    return()=>{live.current=false;document.removeEventListener('visibilitychange',hide);stop()}
  },[stop])
  async function listen(song:MidiSong,range?:{start:number;end:number}){
    const token=++epoch.current
    await engine.unlock()
    if(token!==epoch.current||!live.current)return
    // Clip the scheduled ends as well as the visible range. Native voices stop on the audio clock.
    const selected=range?{...song,duration:range.end,notes:song.notes.filter(n=>n.end>range.start&&n.start<range.end)
      .map(n=>({...n,end:Math.min(n.end,range.end),keyEnd:Math.min(n.keyEnd,range.end)}))}:song
    preview.current=selected
    transport.load(selected,source?.title??'MIDI')
    await learning.configure({mode:'auto'})
    if(token!==epoch.current)return
    await transport.setSpeed(1)
    await transport.setTranspose(0)
    if(token!==epoch.current)return
    if(range)await transport.seek(range.start)
    if(token===epoch.current)await transport.play()
  }
  async function persist(bytes:Uint8Array,title:string,parentId:string,summary?:Summary){
    if(!source || source.id!==parentId)throw Error('missing')
    if(source.register){
      const parent=await source.register()
      if(parent.id!==parentId)throw Error('invalid_midi')
    }
    const level=summary?.level
    const name=/\.midi?$/i.test(title)?title:title+".mid"
    return saveArrangement(bytes,name,parentId,!level||level==='edited'?'custom':level)
  }
  async function openResult(bytes:Uint8Array,title:string,activity:Play,parentId:string,summary?:Summary){
    await engine.unlock()
    const asset=await persist(bytes,title,parentId,summary)
    const song=await parseAsset(new Uint8Array(bytes).buffer)
    if(song.fingerprint!==asset.id)throw Error('invalid_midi')
    if(!live.current)return
    stop()
    await api('songs/'+asset.id+'/play',{method:'POST'})
    if(live.current){
      await open(song,asset.title,activity)
    }
  }
  async function loadFile(file?:File){
    if(!file)return
    const token=++epoch.current
    try{
      if(!/\.midi?$/i.test(file.name)||file.size>8*1024*1024)throw Error('invalid_midi')
      const song=await parseAsset(await file.arrayBuffer())
      if(!live.current||token!==epoch.current)return
      stop();select(fileSource(song,file,file.name));setError('')
    }catch(e){if(live.current)setError(problem(e,vi))}
  }
  return <>
    {!source&&<section className="panel arrange-empty"><FileMusic aria-hidden="true" size={32}/><h1>{vi?'Phối nhạc & chỉnh MIDI':'Arrangement Studio'}</h1>
      <p>{vi?'Chọn bản MIDI để chỉnh nốt hoặc tạo bản phối theo trình độ.':'Choose a MIDI file to edit notes or arrange it for your level.'}</p></section>}
    <div className="lib-actions arrange-source-actions">
      <button className="outline-button" onClick={()=>input.current?.click()}><FolderOpen size={16}/>{vi?'Nhập MIDI để chỉnh':'Import MIDI to edit'}</button>
      <input ref={input} hidden type="file" accept=".mid,.midi" aria-label={vi?'MIDI nguồn':'Source MIDI'} onChange={e=>{void loadFile(e.target.files?.[0]);e.target.value=''}}/>
      <button className="outline-button" onClick={library}><LibraryBig size={16}/>{vi?'Chọn từ thư viện':'Choose from library'}</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {source&&<ArrangementStudio key={source.id} source={source} vi={vi} playablePitches={prefs.bindings.map((_,i)=>(prefs.octave+1)*12+i).filter(p=>p>=21&&p<=108)}
      full={full} fullscreen={fullscreen} onExit={exit} onPreview={listen} onStop={stop}
      onSave={async(bytes,title,id,summary)=>{await persist(bytes,title,id,summary)}} onOpen={openResult}/>}
  </>
}
