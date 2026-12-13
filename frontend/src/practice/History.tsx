import {studioFetch} from '../studioFetch'
import {formatVietnameseDateTime} from '../dateTime'
import {useEffect,useState} from 'react'
import {pct,ResultPanel} from './ResultPanel'
import {sameConfig,type Result} from './types'

function timeLabel(iso: string, vi: boolean) {
  const time = new Date(iso)
  return vi ? formatVietnameseDateTime(time) : time.toLocaleString('en-GB')
}

function day(iso:string){
  const d=new Date(iso)
  return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
export function History({vi,settled}:{vi:boolean;settled:()=>Promise<unknown>}){
  const l=(v:string,e:string)=>vi?v:e
  const [rows,setRows]=useState<Result[]>([]),[date,setDate]=useState(''),[song,setSong]=useState('')
  const [id,select]=useState(''),[revision,reload]=useState(0),[error,setError]=useState(false),[pending,setPending]=useState(true)
  useEffect(()=>{
    const ctrl=new AbortController()
    async function load(){
      setPending(true);setError(false)
      await settled()
      const collected:Result[]=[]
      for(let offset=0;;offset+=100){
        const response=await studioFetch('/api/sessions?limit=100&offset='+offset,{signal:ctrl.signal})
        if(!response.ok)throw Error()
        const chunk:Result[]=await response.json()
        collected.push(...chunk)
        if(chunk.length<100)break
      }
      setRows(collected);setPending(false)
    }
    void load().catch(()=>{if(!ctrl.signal.aborted){setError(true);setPending(false)}})
    return ()=>ctrl.abort()
  },[revision,settled])
  const visible=rows.filter(r=>(!date||day(r.started)===date)&&(!song||song===r.fingerprint))
  const selected=visible.find(r=>r.id===id)??visible[0]
  const comparable=selected?rows.filter(r=>r.status==='completed'&&r.accuracy!==null&&sameConfig(r)===sameConfig(selected)).reverse():[]
  async function remove(r:Result){
    if(!window.confirm(l('Xóa lượt luyện này?','Delete this practice pass?')))return
    try{const res=await studioFetch('/api/sessions/'+r.id,{method:'DELETE',headers:{'X-Studio-Library':'1'}});if(!res.ok)throw Error()
      setRows(old=>old.filter(x=>x.id!==r.id))}
    catch{setError(true)}
  }
  return <section className="history practice-panel panel"><h1>{l('Lịch sử luyện đàn','Practice history')}</h1>
    <div className="practice-options"><label>{l('Ngày luyện','Practice date')} <input type="date" aria-label={l('Ngày luyện','Practice date')} value={date} onChange={e=>setDate(e.target.value)}/></label>
    <label>{l('Bản nhạc','Song')} <select aria-label={l('Bản nhạc','Song')} value={song} onChange={e=>setSong(e.target.value)}><option value="">{l('Tất cả','All')}</option>
    {[...new Map(rows.map(r=>[r.fingerprint,r.name])).entries()].map(([key,name])=><option key={key} value={key}>{name}</option>)}</select></label>
    <button onClick={()=>reload(v=>v+1)}>{l('Tải lại lịch sử','Refresh history')}</button></div>
    {error?<p role="alert">{l('Không đọc được lịch sử cục bộ.','Could not access local history.')}</p>:pending?<p>{l('Đang tải…','Loading…')}</p>:!visible.length?<p>{l('Chưa có lượt luyện phù hợp.','No matching passes yet.')}</p>:<>
      <div className="history-list">{visible.map(r=><button key={r.id} aria-pressed={selected?.id===r.id} onClick={()=>select(r.id)}>
      <time dateTime={r.started}>{timeLabel(r.started, vi)}</time> · {r.name} · {r.activity} · {r.config.mode} · {pct(r.accuracy)}
      {r.status==='aborted'?' · '+l('Bỏ dở','Aborted'):''}</button>)}</div>
      <ResultPanel r={selected} vi={vi}/>
      {!!comparable.length&&<p>{l('Tốt nhất cùng cấu hình','Best with matching settings')} · <b>{pct(comparable.reduce((best,r)=>Math.max(best,r.accuracy!),0))}</b></p>}
      {comparable.length>1&&<section><h3>{l('Tiến bộ cùng cấu hình','Progress with matching settings')}</h3><div className="history-progress">
        {comparable.map(r=><label key={r.id}>{vi ? timeLabel(r.started, vi) : day(r.started)} <meter min={0} max={100} value={r.accuracy!}/> {pct(r.accuracy)}</label>)}</div></section>}
      <button onClick={()=>void remove(selected)}>{l('Xóa lượt này','Delete this pass')}</button>
    </>}
  </section>
}
