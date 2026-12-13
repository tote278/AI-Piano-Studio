import {useState,useSyncExternalStore,type ReactNode} from 'react'
import {upload} from '../library/api'
import {exportRecording} from '../midi/exporter'
import {byMidi} from '../piano'
import {ResultPanel,pct,weakest} from './ResultPanel'
import {defaultAdaptive,type Activity,type LoopPlan} from './types'
import type {PracticeSession} from './session'
import type {Difficulty} from './scoring'

export function StrikeFeedback({session,vi,feedback}:{session:PracticeSession;vi:boolean;feedback:boolean}){
  const {live}=useSyncExternalStore(session.subscribe,session.getSnapshot)
  if(!live)return null
  const v=live.last
  return <div className="strike-feedback" data-testid="practice-live">{live.wait?
    <b>Wait · {live.wait.completed}/{live.wait.groups}</b>:<>
    <b>{vi?'Điểm':'Score'} {live.score}</b><span>Combo {live.counts.combo}</span><span>{vi?'Chính xác':'Accuracy'} {pct(live.accuracy)}</span>
    {feedback && v && <span className="verdict">{v.kind} · {byMidi(v.pitch).name} {v.error!==null && (v.error<0?(vi?'sớm':'early'):v.error>0?(vi?'muộn':'late'):'')+' '+Math.round(v.error)+' ms'}</span>}</>}</div>
}
type Props={session:PracticeSession;vi:boolean;showRoll:()=>void;feedback:boolean;toggle:()=>void}
export function PracticeControls({session:s,vi,showRoll,feedback,toggle}:Props){
  const state=useSyncExternalStore(s.subscribe,s.getSnapshot)
  const rec=useSyncExternalStore(s.recorder.subscribe,s.recorder.getSnapshot)
  const song=useSyncExternalStore(s.transport.subscribe,s.transport.getSong)
  const duration=song?.duration??0
  const l=(v:string,e:string)=>vi?v:e
  const [preset,setPreset]=useState<Difficulty>('normal'),[loop,setLoop]=useState(false),[adaptive,setAdaptive]=useState(defaultAdaptive)
  const [draft,setDraft]=useState<{key?:string;plan:LoopPlan}>({plan:{a:0,b:0,repeats:3}})
  const plan=draft.key===song?.fingerprint?draft.plan:{a:0,b:duration,repeats:3}
  const edit=(patch:Partial<LoopPlan>)=>setDraft({key:song?.fingerprint,plan:{...plan,...patch}})
  const [error,setError]=useState(false),[options,setOptions]=useState(false)
  const busy=state.preparing || state.running || state.replaying
  const invalid=loop && (plan.b-plan.a<.249999 || plan.b>duration || plan.repeats<0 || !Number.isInteger(plan.repeats))
  const safe=(fn:()=>Promise<void>)=>{setError(false);void fn().catch(()=>setError(true))}
  function start(activity:Activity,range=loop?plan:null){
    showRoll();safe(()=>s.begin(activity,preset,activity==='practice'?range:null,adaptive))
  }
  function download(){
    try{const bytes=exportRecording(s.getRecording()),url=URL.createObjectURL(new Blob([new Uint8Array(bytes)],{type:'audio/midi'}))
      const a=document.createElement('a');a.href=url;a.download='studio-take.mid';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
    catch{setError(true)}
  }
  const r=state.result,weak=r && weakest(r),sameSong=r?.fingerprint===song?.fingerprint
  const [savedTake,setSavedTake]=useState<ReturnType<typeof s.getRecording>>()
  const recording=rec.state==='recording'
  const listen=()=>safe(()=>s.replay())
  const hasNotes=!recording && s.getRecording().events.some(e=>e.type==='on')
  const button=(label:string,action:()=>void,disabled=false)=><button type="button" disabled={disabled} onClick={action}>{label}</button>
  const check=(label:string,value:boolean,change:()=>void)=><label><input type="checkbox" checked={value} onChange={change}/>{label}</label>
  const field=(label:string,control:ReactNode)=><label>{label} {control}</label>
  return <section className="practice-panel panel" aria-label={l('Hoạt động luyện đàn','Practice activities')}>
    <div className="practice-bar">
      {button(l('Bắt đầu Game','Start Game'),()=>start('game'),busy||!song||recording)}
      {button(l('Bắt đầu Practice','Start Practice'),()=>start('practice'),busy||!song||invalid||recording)}
      {button(recording?l('Kết thúc bản thu','Finish take'):l('Thu bản mới','Record take'),()=>safe(async()=>{
        if(recording)s.recorder.stop();else{await s.audio.unlock();s.dismiss();s.recorder.start()}
      }),busy)}
      {button(l('Thiết lập lượt luyện','Configure pass'),()=>setOptions(!options))}
      {state.running && <>{button(l('Kết thúc lượt','End pass'),()=>s.transport.pause())}<strong>{l('Lượt','Pass')} {state.iteration}</strong></>}
      {state.reason && <span>{state.reason==='down'?l('Giảm tốc · dưới 70%','Slower · below 70%'):l('Tăng tốc · hai lượt đạt 95%','Faster · two passes at 95%')}</span>}
      {!busy&&!r&&hasNotes&&<>{button(l('Nghe bản thu','Listen to take'),listen)}{button(l('Tải MIDI bản thu','Download take MIDI'),download)}</>}
    </div>
    {state.running && options && check(l('Phản hồi tại phím','Keyboard feedback'),feedback,toggle)}
    {!busy && hasNotes && <button disabled={savedTake===s.getRecording()} onClick={()=>safe(async()=>{
      const take=s.getRecording()
      await upload(new Blob([new Uint8Array(exportRecording(take))]),'Piano '+new Date().toISOString().replace(/[:.]/g,'-')+'.mid',true)
      setSavedTake(take)
    })}>{savedTake===s.getRecording()?l('Đã lưu bản thu','Take saved'):l('Lưu bản thu vào thư viện','Save take to library')}</button>}
    {options && <fieldset className="practice-options" disabled={busy}>
      {field(l('Mức khó','Difficulty'),<select value={preset} onChange={e=>setPreset(e.target.value as Difficulty)}>
        <option value="beginner">{l('Dễ','Beginner')}</option><option value="normal">{l('Chuẩn','Normal')}</option><option value="expert">{l('Khó','Expert')}</option></select>)}
      {!state.running && check(l('Phản hồi tại phím','Keyboard feedback'),feedback,toggle)}
      {check(l('Lặp A–B','Loop A–B'),loop,()=>setLoop(!loop))}
      {loop && <>
        {(['a','b'] as const).map(k=><div className="range-line" key={k}>
          {field(k.toUpperCase()+' · '+plan[k].toFixed(2)+' s',<input type="range" aria-label={'Loop '+k.toUpperCase()} min={0} max={duration} step=".001" value={plan[k]} onChange={e=>edit({[k]:+e.target.value})}/>)}
          {button(l('Đặt ','Set ')+k.toUpperCase()+l(' tại con trỏ',' at playhead'),()=>edit({[k]:s.transport.position()}))}</div>)}
        {field(l('Số lượt (0 = vô hạn)','Passes (0 = infinite)'),<input type="number" min={0} step={1} value={plan.repeats} onChange={e=>edit({repeats:+e.target.value})}/>)}
        {button(l('Đặt lại A–B','Reset A–B'),()=>edit({a:0,b:duration,repeats:3}))}
        {invalid&&<span role="alert">{l('B phải sau A ít nhất 0,25 giây.','B must follow A by at least 0.25 seconds.')}</span>}
        {check(l('Tốc độ thích nghi','Adaptive speed'),adaptive.enabled,()=>setAdaptive({...adaptive,enabled:!adaptive.enabled}))}
        {adaptive.enabled && <>{(['min','max'] as const).map(k=><label key={k}>{k==='min'?l('Tối thiểu %','Minimum %'):l('Tối đa %','Maximum %')}
          <input type="number" min={10} max={200} value={Math.round(adaptive[k]*100)} onChange={e=>{
          const v=Math.min(2,Math.max(.1,+e.target.value/100));setAdaptive({...adaptive,[k]:k==='min'?Math.min(v,adaptive.max):Math.max(v,adaptive.min)})}}/></label>)}
          {button(l('Đặt lại tốc độ thích nghi','Reset adaptive speed'),()=>setAdaptive(defaultAdaptive))}</>}
      </>}
    </fieldset>}
    {state.replaying && <div role="status">{l('Đang nghe bản thu','Playing recorded take')} {button(l('Trở về bài gốc','Return to original'),()=>safe(()=>s.returnFromReplay()))}</div>}
    {r&&!state.replaying&&<><ResultPanel r={r} vi={vi}/><div className="practice-bar">
      {button(l('Chơi lại lượt','Retry pass'),()=>safe(async()=>{
        await s.learning.configure(r.config);await s.transport.setTranspose(r.transpose);await s.transport.setSpeed(r.speed)
        showRoll();await s.begin(r.activity,r.preset,r.range?{a:r.range[0],b:r.range[1],repeats:plan.repeats}:null,adaptive)
      }),!sameSong||busy)}
      {button(l('Luyện đoạn yếu','Practice weak section'),()=>{if(weak){edit(weak);setLoop(true);setOptions(true)}},!sameSong||!weak)}
      {button(l('Giảm tốc độ luyện','Reduce practice speed'),()=>safe(async()=>{
        await s.learning.configure(r.config);await s.transport.setTranspose(r.transpose);await s.transport.setSpeed(Math.max(.1,r.speed-.05))
        showRoll();await s.begin('practice',r.preset,r.range?{a:r.range[0],b:r.range[1],repeats:plan.repeats}:null,adaptive)
      }),!sameSong)}
      {button(l('Nghe bản thu','Listen to take'),listen,!hasNotes)}{button(l('Tải MIDI bản thu','Download take MIDI'),download,!hasNotes)}
      {button(l('Đóng kết quả','Return to Studio'),()=>s.dismiss())}</div></>}
    {error && <p role="alert">{l('Không thể xử lý bản thu hoặc bắt đầu lượt. Kiểm tra âm thanh và đoạn A–B.','Could not process the take or start this pass. Check audio and A–B.')}</p>}
    {state.failed>0&&<p role="alert">{l('Lượt chưa lưu','Unsaved passes')} · {state.failed} {button(l('Thử lưu lại','Retry saving'),()=>void s.retrySave())}</p>}
  </section>
}
