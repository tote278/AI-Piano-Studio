import {useMemo,useRef,useState} from 'react'
import type {KeyboardEvent} from 'react'
import {TempoMap} from '../midi/tempoMap'
import {parseMidi} from '../midi/parser'
import type {MidiSong} from '../midi/types'
import type {Play} from '../library/MusicLibrary'
import {problem} from '../library/api'
import {analyze,arrange,exportEdited,initialNotes,quantize,snapTick} from './engine'
import type {ArrangementOptions,ArrangementResult,Division,EditNote} from './engine'
import {ArrangementRoll,type RollPoint} from './ArrangementRoll'
import './arrangement.css'

type Level=ArrangementOptions['level']
type Summary={level:Level|'edited';before:number;after:number;added:number;removed:number;changed:number;octaveShifted:number}
type Props={
  vi:boolean;source:{song:MidiSong;title:string;id:string;ai?:boolean};playablePitches:number[]
  full:boolean;fullscreen:()=>void;onExit:()=>void
  onPreview:(song:MidiSong,range?:{start:number;end:number})=>Promise<void>|void;onStop:()=>void
  onSave:(bytes:Uint8Array,title:string,id:string,summary:Summary)=>Promise<void>
  onOpen:(bytes:Uint8Array,title:string,mode:Play,id:string,summary:Summary)=>Promise<void>
}
type Frame={notes:EditNote[]; level:Summary['level']; shifted:ArrangementResult['shifted']; warnings:ArrangementResult['warnings']}
type History={past:Frame[];now:Frame;future:Frame[]}
const emptyFrame=(song:MidiSong):Frame=>({notes:initialNotes(song),level:'edited',shifted:[],warnings:[]})
const modes:Play[]=['auto','guided','wait','falling','game','practice']
const clamp=(n:number,a:number,b:number)=>Math.max(a,Math.min(b,n))

export function ArrangementStudio({vi,source,playablePitches,full,fullscreen,onExit,onPreview,onStop,onSave,onOpen}:Props){
  const t=(v:string,e:string)=>vi?v:e
  const {song}=source
  const [history,setHistory]=useState<History>(()=>({past:[],now:emptyFrame(song),future:[]}))
  const [options,setOptions]=useState<ArrangementOptions>({level:'beginner',accompaniment:'off',density:2,velocity:60})
  const [selected,setSelected]=useState(new Set<string>())
  const [cursor,setCursor]=useState<RollPoint>({tick:0,pitch:60})
  const [zoom,setZoom]=useState(82),[drawing,setDrawing]=useState(false)
  const [grid,setGrid]=useState<0|Division>(16),[strength,setStrength]=useState(100)
  const [onset,setOnset]=useState(true),[duration,setDuration]=useState(false)
  const [bpm,setBpm]=useState<number|undefined>(),[mode,setMode]=useState<Play>('auto')
  const [title,setTitle]=useState(source.title.replace(/\.midi?$/i,'')+t(' - Bản phối',' - Arrangement'))
  const [velocity,setVelocity]=useState(80)
  const [busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('')
  const id=useRef(0),clipboard=useRef<EditNote[]>([])
  const original=useMemo(()=>initialNotes(song),[song])
  const frame=history.now,notes=frame.notes
  const before=useMemo(()=>analyze(song,original),[song,original])
  const after=useMemo(()=>analyze(song,notes),[song,notes])
  const picked=notes.filter(n=>selected.has(n.id))
  const change=(patch:Partial<ArrangementOptions>)=>setOptions(o=>({...o,...patch}))
  const snap=(tick:number)=>grid?snapTick(song,tick,grid,bpm):Math.max(0,Math.round(tick))
  function commit(next:Frame){
    onStop();setMessage('');setError('')
    setHistory(h=>({past:[...h.past.slice(-39),h.now],now:next,future:[]}))
  }
  function undo(redo=false){
    onStop();setSelected(new Set());setMessage('');setError('')
    setHistory(h=>redo?(h.future.length?{past:[...h.past,h.now],now:h.future[0],future:h.future.slice(1)}:h)
      :(h.past.length?{past:h.past.slice(0,-1),now:h.past[h.past.length-1],future:[h.now,...h.future]}:h))
  }
  function amend(next:EditNote[]){
    commit({...frame,notes:next,level:'edited'})
  }
  function add(p:RollPoint){
    const tick=snap(p.tick),base=picked[0]??notes.find(n=>n.channel!==9),nid='edit-'+(++id.current)
    const length=Math.max(1,Math.round(song.ppq*4/(grid||16)))
    amend([...notes,{id:nid,tick,endTick:tick+length,pitch:p.pitch,velocity,track:base?.track??0,channel:base?.channel??0}])
    setSelected(new Set([nid]));setCursor(p)
  }
  function drag(ids:ReadonlySet<string>,ticks:number,pitches:number,resize:boolean){
    const group=notes.filter(n=>ids.has(n.id))
    if(!group.length||(!ticks&&!pitches))return
    const dt=resize?ticks:Math.max(ticks,-Math.min(...group.map(n=>n.tick)))
    const dp=clamp(pitches,21-Math.min(...group.map(n=>n.pitch)),108-Math.max(...group.map(n=>n.pitch)))
    amend(notes.map(n=>ids.has(n.id)?{...n,tick:n.tick+(resize?0:dt),pitch:n.pitch+(resize?0:dp),
      endTick:resize?Math.max(n.tick+1,n.endTick+dt):n.endTick+dt}:n))
  }
  function remove(){
    if(!picked.length)return
    amend(notes.filter(n=>!selected.has(n.id)));setSelected(new Set())
  }
  function copyNotes(){clipboard.current=[...picked];if(picked.length)setMessage(t('Đã sao chép nốt.','Notes copied.'))}
  function pasteNotes(){
    if(!clipboard.current.length)return
    const offset=snap(cursor.tick)-Math.min(...clipboard.current.map(n=>n.tick))
    const copies=clipboard.current.map(n=>({...n,id:'edit-'+(++id.current),tick:n.tick+offset,endTick:n.endTick+offset}))
    amend([...notes,...copies]);setSelected(new Set(copies.map(n=>n.id)))
  }
  function keyboard(e:KeyboardEvent){
    if(e.ctrlKey||e.metaKey){
      const key=e.key.toLowerCase()
      if(!['z','y','c','v','a'].includes(key))return
      e.preventDefault()
      if(key==='z')undo(e.shiftKey)
      if(key==='y')undo(true)
      if(key==='c')copyNotes()
      if(key==='v')pasteNotes()
      if(key==='a')setSelected(new Set(notes.filter(n=>n.pitch>=21&&n.pitch<=108).map(n=>n.id)))
    }else if(e.key==='Delete'||e.key==='Backspace'){e.preventDefault();remove()}
    else if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
      e.preventDefault()
      const step=Math.max(1,Math.round(song.ppq*4/(grid||128)))
      drag(selected,e.key==='ArrowLeft'?-step:e.key==='ArrowRight'?step:0,e.key==='ArrowUp'?1:e.key==='ArrowDown'?-1:0,e.shiftKey)
    }
  }
  function output(){
    const bytes=exportEdited(song,notes,source.id,frame.level)
    return {bytes,midi:parseMidi(bytes)}
  }
  function perform(task:()=>Promise<void>|void){
    setBusy(true);setError('');setMessage('')
    void Promise.resolve().then(task).catch(e=>setError(problem(e,vi))).finally(()=>setBusy(false))
  }
  function summary():Summary{
    const old=new Map(original.map(n=>[n.id,n])),present=new Set(notes.map(n=>n.id))
    return {level:frame.level,before:original.length,after:notes.length,octaveShifted:frame.shifted.length,
      added:notes.filter(n=>!old.has(n.id)).length,removed:original.filter(n=>!present.has(n.id)).length,
      changed:notes.filter(n=>{const p=old.get(n.id);return p&&(p.pitch!==n.pitch||p.tick!==n.tick||p.endTick!==n.endTick||p.velocity!==n.velocity)}).length}
  }
  function play(selectedOnly=false){
    const {midi}=output()
    if(!selectedOnly)return onPreview(midi)
    const map=new TempoMap(midi.ppq,midi.tempos)
    return onPreview(midi,{start:map.toSeconds(Math.min(...picked.map(n=>n.tick))),end:map.toSeconds(Math.max(...picked.map(n=>n.endTick)))})
  }
  function exportFile(){
    const {bytes}=output(),url=URL.createObjectURL(new Blob([new Uint8Array(bytes)],{type:'audio/midi'}))
    const a=document.createElement('a');a.href=url;a.download=title.trim().replace(/\.midi?$/i,'')+'.mid';a.click()
    window.setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  const warnings:Record<ArrangementResult['warnings'][number],string>={
    mapping:t('Có nốt nằm ngoài phím laptop đang dùng.','Some notes fall outside the current laptop mapping.'),
    conflict:t('Một số nốt giữ nguyên cao độ để tránh chồng nốt.','Some pitches were retained to avoid overlapping notes.'),
    ambiguousHarmony:t('Hợp âm còn mơ hồ. Nhập hợp âm để thêm phần đệm.','Harmony is ambiguous. Enter chords to add accompaniment.'),
    tempo:t('Đặt BPM chỉnh sửa để tạo phần đệm cho MIDI này.','Set an editing BPM to generate accompaniment for this MIDI.'),
  }
  const actionsDisabled=!notes.length||busy
  return <section className="arr-studio">
    <header className="library-head"><div><h1>{t('Phối nhạc & chỉnh MIDI','Arrangement Studio')}</h1>
      <p data-testid="arrangement-title">{source.title}</p></div><div><button onClick={fullscreen}>{full?t('Thoát toàn màn hình','Exit fullscreen'):t('Toàn màn hình','Fullscreen')}</button> <button onClick={onExit}>{t('Về phòng đàn','Back to Studio')}</button></div></header>
    {source.ai&&<p className="arr-hint">{t('120 BPM có thể chỉ là tempo mã hóa của MIDI AI. Đặt BPM chỉnh sửa để căn lưới theo ý bạn.','120 BPM may be an encoding tempo in this AI MIDI. Set an editing BPM to choose your own grid.')}</p>}
    <div className="arr-layout">
      <section className="panel arr-edit">
        <div className="arr-tools" role="group" aria-label={t('Công cụ chỉnh nốt','Note editing tools')}>
          <button aria-pressed={drawing} onClick={()=>setDrawing(!drawing)}>{t('Vẽ nốt','Draw notes')}</button>
          <button onClick={()=>add(cursor)}>{t('Thêm nốt','Add note')}</button>
          <button disabled={!picked.length} onClick={remove}>{t('Xóa nốt','Delete notes')}</button>
          <button disabled={!picked.length} onClick={copyNotes}>{t('Sao chép','Copy')}</button>
          <button onClick={pasteNotes}>{t('Dán','Paste')}</button>
          <button disabled={!history.past.length} onClick={()=>undo()}>{t('Hoàn tác','Undo')}</button>
          <button disabled={!history.future.length} onClick={()=>undo(true)}>{t('Làm lại','Redo')}</button>
          <label>{t('Thu phóng','Zoom')}<input type="range" min="32" max="210" value={zoom} onChange={e=>setZoom(+e.target.value)}/></label>
        </div>
        <ArrangementRoll vi={vi} ppq={song.ppq} notes={notes} selected={selected} cursor={cursor} zoom={zoom} endTick={song.endTick}
          drawing={drawing} onSelect={setSelected} onCursor={setCursor} snap={snap} onAdd={add} onDrag={drag} onKey={keyboard}/>
        <div className="arr-tools">
          <output data-testid="arrangement-count">{notes.length} {t('nốt','notes')} · {picked.length} {t('đã chọn','selected')}</output>
          <label>Velocity <input type="number" min="1" max="127" value={picked.length===1?picked[0].velocity:velocity}
            onChange={e=>{const v=clamp(+e.target.value,1,127);setVelocity(v);if(picked.length)amend(notes.map(n=>selected.has(n.id)?{...n,velocity:v}:n))}}/></label>
          <button disabled={busy} onClick={()=>perform(()=>onPreview(song))}>{t('A · Nghe gốc','A · Original')}</button>
          <button disabled={actionsDisabled} onClick={()=>perform(()=>play())}>{t('B · Nghe bản mới','B · Edited')}</button>
          <button disabled={actionsDisabled||!picked.length} onClick={()=>perform(()=>play(true))}>{t('Phát đoạn chọn','Play selection')}</button>
          <button onClick={onStop}>{t('Dừng','Stop')}</button>
        </div>
      </section>
      <aside className="panel arr-inspect">
        <h2>{t('Tạo bản phối','Arrange')}</h2>
        <label>{t('Mức độ','Difficulty')}<select aria-label={t("Mức độ","Difficulty")} value={options.level} onChange={e=>{const level=e.target.value as Level;change({level,simplify:level!=='advanced'})}}>
          <option value="beginner">{t('Mới bắt đầu','Beginner')}</option><option value="intermediate">{t('Trung cấp','Intermediate')}</option><option value="advanced">{t('Nâng cao','Advanced')}</option>
        </select></label>
        <label className="arr-check"><input type="checkbox" checked={options.simplify??options.level!=='advanced'} onChange={e=>change({simplify:e.target.checked})}/>{t('Giản lược','Simplify')}</label>
        <label>{t('Track giai điệu','Melody track')}<select value={options.melodyTrack??-1} onChange={e=>change({melodyTrack:+e.target.value})}>
          <option value={-1}>{t('Tự chọn','Auto')}</option>{song.tracks.map((track,i)=><option key={i} value={i}>{track.name||'Track '+(i+1)}</option>)}
        </select></label>
        <div className="arr-fields"><label>{t('Pitch thấp','Low pitch')}<input type="number" min="21" max="108" value={options.low??21} onChange={e=>change({low:clamp(+e.target.value,21,108)})}/></label>
          <label>{t('Pitch cao','High pitch')}<input type="number" min="21" max="108" value={options.high??108} onChange={e=>change({high:clamp(+e.target.value,21,108)})}/></label></div>
        <label>{t('Bàn phím laptop','Laptop mapping')}<select value={options.laptop||0} onChange={e=>change({laptop:e.target.value==='0'?false:+e.target.value as 1|2})}>
          <option value="0">{t('Tắt','Off')}</option><option value="1">{t('Một octave','One octave')}</option><option value="2">{t('Hai octave','Two octaves')}</option>
        </select></label>
        <label>{t('Phần đệm','Accompaniment')}<select value={options.accompaniment} onChange={e=>change({accompaniment:e.target.value as ArrangementOptions['accompaniment']})}>
          <option value="off">{t('Tắt','Off')}</option><option value="bass">Bass</option><option value="block">Block chord</option><option value="broken">Broken chord</option><option value="arpeggio">Arpeggio</option><option value="ballad">Ballad</option>
        </select></label>
        {options.accompaniment!=='off'&&<>
          <label>{t('Hợp âm theo ô nhịp','Chords by measure')}<input placeholder="C Am F G" value={options.harmony??''} onChange={e=>change({harmony:e.target.value})}/></label>
          <div className="arr-fields"><label>{t('Mật độ đệm','Density')}<input type="number" min="1" max="3" value={options.density} onChange={e=>change({density:clamp(+e.target.value,1,3) as 1|2|3})}/></label>
          <label>Velocity<input type="number" min="1" max="127" value={options.velocity} onChange={e=>change({velocity:clamp(+e.target.value,1,127)})}/></label>
          <label>Octave<input type="number" min="2" max="6" value={options.octave??3} onChange={e=>change({octave:clamp(+e.target.value,2,6)})}/></label></div>
        </>}
        <div className="arr-fields"><label className="arr-check"><input type="checkbox" checked={options.left!==false} onChange={e=>change({left:e.target.checked})}/>{t('Tay trái','Left hand')}</label>
          <label className="arr-check"><input type="checkbox" checked={options.right!==false} onChange={e=>change({right:e.target.checked})}/>{t('Tay phải','Right hand')}</label></div>
        <div className="arr-tools"><button disabled={busy} onClick={()=>perform(()=>{
          const needsTempo=source.ai&&!bpm&&options.accompaniment!==undefined&&options.accompaniment!=='off'
          const r=arrange(song,original,{...options,accompaniment:needsTempo?'off':options.accompaniment,mappedPitches:playablePitches,bpm})
          if(needsTempo)r.warnings.push('tempo')
          commit({...r,level:options.level});setSelected(new Set())
        })}>{t('Tạo bản phối','Create arrangement')}</button>
          <button onClick={()=>{commit(emptyFrame(song));setSelected(new Set())}}>{t('Khôi phục bản gốc','Restore original')}</button></div>
        <h2>Quantize</h2>
        <label>{t('Lưới và snap','Grid and snap')}<select value={grid} onChange={e=>setGrid(+e.target.value as 0|Division)}>
          <option value="0">{t('Tắt','Off')}</option>{[4,8,16,32].map(n=><option key={n} value={n}>1/{n}</option>)}
        </select></label>
        <label>{t('BPM chỉnh sửa','Editing BPM')}<input type="number" min="20" max="300" placeholder={t('Tempo MIDI','MIDI tempo')} value={bpm??''} onChange={e=>setBpm(e.target.value?clamp(+e.target.value,20,300):undefined)}/></label>
        <label>{t('Tác động','Strength')} {strength}%<input type="range" min="0" max="100" value={strength} onChange={e=>setStrength(+e.target.value)}/></label>
        <div className="arr-fields"><label className="arr-check"><input type="checkbox" checked={onset} onChange={e=>setOnset(e.target.checked)}/>Onset</label>
          <label className="arr-check"><input type="checkbox" checked={duration} onChange={e=>setDuration(e.target.checked)}/>{t('Trường độ','Duration')}</label></div>
        <button disabled={!grid||(!onset&&!duration)||!notes.length||!strength} onClick={()=>{if(grid)amend(quantize(song,notes,selected.size?selected:new Set(notes.map(n=>n.id)),{division:grid,strength,onset,duration,bpm}))}}>{t('Áp dụng quantize','Apply quantization')}</button>
      </aside>
    </div>
    <section className="panel arr-finish">
      <h2>{t('So sánh bản gốc và bản mới','Original and edited score')}</h2>
      <div className="arr-stats">{[
        [t('Số nốt','Notes'),before.count,after.count],[t('Đồng thời tối đa','Peak polyphony'),before.polyphony,after.polyphony],
        [t('Cao độ MIDI','MIDI pitch'),before.minPitch+'–'+before.maxPitch,after.minPitch+'–'+after.maxPitch],
        [t('Nốt/giây','Notes/sec'),before.notesPerSecond.toFixed(1),after.notesPerSecond.toFixed(1)],
        [t('Hợp âm lớn nhất','Largest chord'),before.chordSize,after.chordSize],[t('Lần đổi octave','Octave changes'),before.octaveChanges,after.octaveChanges],
        [t('Bước cao độ trung bình','Mean pitch step'),before.meanLeap.toFixed(1),after.meanLeap.toFixed(1)],
        [t('Lặp nhanh nhất (Hz)','Fastest repeat (Hz)'),before.repeatHz.toFixed(1),after.repeatHz.toFixed(1)],
      ].map(([label,a,b])=><div key={label}><small>{label}</small><strong>{a} → {b}</strong></div>)}</div>
      {frame.shifted.length>0&&<details><summary>{frame.shifted.length} {t('nốt chuyển octave','octave-shifted notes')}</summary>
        <p>{frame.shifted.map(n=>n.from+' → '+n.to).join(' · ')}</p></details>}
      {frame.warnings.map(w=><p key={w} className="arr-hint">{warnings[w]}</p>)}
      <p className="arr-hint">{t('Sự kiện pedal CC64 gốc được giữ. Trình chỉnh sửa hiện thao tác trên nốt.','Original CC64 pedal events are preserved. The editor operates on notes.')}</p>
      <div className="arr-tools"><label>{t('Tên bản mới','New title')}<input maxLength={240} value={title} onChange={e=>setTitle(e.target.value)}/></label>
        <button disabled={actionsDisabled||!title.trim()} onClick={()=>perform(async()=>{await onSave(output().bytes,title.trim(),source.id,summary());setMessage(t('Đã lưu bản MIDI mới.','New MIDI saved.'))})}>{t('Lưu vào thư viện','Save to library')}</button>
        <button disabled={actionsDisabled} onClick={()=>perform(exportFile)}>{t('Xuất MIDI','Export MIDI')}</button>
        <select aria-label={t('Chế độ Studio','Studio mode')} value={mode} onChange={e=>setMode(e.target.value as Play)}>{modes.map((m,i)=><option key={m} value={m}>{[t('Tự phát','Auto'),t('Hướng dẫn','Guided'),t('Chờ đánh','Wait'),t('Nốt rơi','Falling'),'Game','Practice'][i]}</option>)}</select>
        <button disabled={actionsDisabled||!title.trim()} onClick={()=>perform(()=>onOpen(output().bytes,title.trim(),mode,source.id,summary()))}>{t('Mở trong Studio','Open in Studio')}</button>
        <button disabled={actionsDisabled||!title.trim()} onClick={()=>perform(()=>onOpen(output().bytes,title.trim(),'wait',source.id,summary()))}>{t('Học ngay','Learn now')}</button>
      </div>
      {error&&<p role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
    </section>
  </section>
}
