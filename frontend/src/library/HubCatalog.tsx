import {useEffect, useState} from 'react'
import {studioFetch, studioMedia} from '../studioFetch'
import {json, problem, type Item} from './api'

async function community<T>(path:string, options:RequestInit={}):Promise<T> {
  const response=await studioFetch('/api/community'+path,{...options,headers:{'X-Studio-Library':'1',...options.headers}})
  if(!response.ok) throw Error((await response.json()).detail)
  return response.status===204 ? undefined as T : response.json()
}

export function ShareSong({song,vi}:{song:Item;vi:boolean}) {
  const [msg,setMsg]=useState(''), [busy,setBusy]=useState(false)
  const t=(v:string,e:string)=>vi?v:e
  return <details className="lib-card"><summary>{t('Chia sẻ vào kho cộng đồng','Share with the community')}</summary>
    <form onSubmit={async event=>{
      event.preventDefault()
      const data=new FormData(event.currentTarget)
      setBusy(true);setMsg('')
      try {await community('',json('POST',{song:song.id,rights:true,composer:data.get('composer'),genre:data.get('genre'),
        difficulty:data.get('difficulty'),license:song.license||data.get('license')}))
        setMsg(t('Đã gửi. Bài đang chờ operator duyệt.','Submitted for operator review.'))}
      catch(error){setMsg(problem(error,vi))} finally {setBusy(false)}
    }}>
      <label>{t('Tác giả','Composer')}<input name="composer" maxLength={100} required defaultValue={song.composer}/></label>
      <label>{t('Thể loại','Genre')}<input name="genre" maxLength={60} required defaultValue={song.genre}/></label>
      <label>{t('Độ khó','Difficulty')}<select name="difficulty">{levels(vi)}</select></label>
      <label>{t('Giấy phép','License')}<select name="license" disabled={!!song.license}>{(song.license?[song.license]:['CC0','CC BY 4.0','CC BY-SA 4.0']).map(k=><option key={k}>{k}</option>)}</select></label>
      <label><input required type="checkbox"/>{t('Tôi có quyền phân phối bản MIDI này theo giấy phép đã chọn.','I have the right to distribute this MIDI under the selected license.')}</label>
      <button disabled={busy}>{t('Gửi duyệt','Submit for review')}</button><p role="status">{msg}</p>
    </form></details>
}

export function levels(vi:boolean) {
  return ['beginner','intermediate','advanced'].map((v,i)=><option key={v} value={v}>{(vi?['Dễ','Trung bình','Khó']:['Easy','Intermediate','Advanced'])[i]}</option>)
}

type Shared=Item & {state:string;difficulty:string;stars:number;downloads:number}
export function HubCatalog({vi,onSave}:{vi:boolean;onSave:(song:Item)=>void}) {
  const t=(v:string,e:string)=>vi?v:e
  const [rows,setRows]=useState<Shared[]>([]),[q,search]=useState(''),[diff,filter]=useState('')
  const [mine,setMine]=useState(false),[page,setPage]=useState(0),[next,setNext]=useState(false)
  const [revision,refresh]=useState(0),[busy,setBusy]=useState(false),[working,setWorking]=useState(false),[error,setError]=useState('')
  useEffect(()=>{
    const ctrl=new AbortController()
    setBusy(true);setError('');setRows([])
    async function load() {
        const params=new URLSearchParams({q,difficulty:diff,mine:String(mine),page:String(page)})
        const data=await community<{items:Shared[];next:boolean}>('?'+params,{signal:ctrl.signal})
        if(!ctrl.signal.aborted){setRows(data.items);setNext(data.next)}
    }
    void load().catch(e=>{if(!ctrl.signal.aborted)setError(problem(e,vi))}).finally(()=>{if(!ctrl.signal.aborted)setBusy(false)})
    return ()=>ctrl.abort()
  },[q,diff,mine,page,revision,vi])
  async function act(fn:()=>Promise<void>){setWorking(true);setError('');try{await fn();refresh(n=>n+1)}catch(e){setError(problem(e,vi))}finally{setWorking(false)}}
  return <section className="lib-card"><div className="lib-tools">
    <input type="search" aria-label={t('Tìm bản nhạc','Find a score')} placeholder={t('Tên bài, tác giả, thể loại','Title, composer, genre')} value={q} onChange={e=>{search(e.target.value);setPage(0)}}/>
    <select aria-label={t('Độ khó','Difficulty')} value={diff} onChange={e=>{filter(e.target.value);setPage(0)}}><option value="">{t('Mọi độ khó','All levels')}</option>{levels(vi)}</select>
    <label><input type="checkbox" checked={mine} onChange={e=>{setMine(e.target.checked);setPage(0)}}/>{t('Bài tôi chia sẻ','My submissions')}</label>
  </div>
    {error&&<p role="alert">{error} <button onClick={()=>refresh(n=>n+1)}>{t('Thử lại','Retry')}</button></p>}
    <p role="status">{busy?t('Đang tải…','Loading…'):!rows.length&&!error?t('Chưa có bài phù hợp.','No matching pieces.') : ''}</p>
    {rows.map(r=><article key={r.id} className="lib-card"><strong>{r.title}</strong><p>{[r.composer,r.genre,r.license,r.credit].filter(Boolean).join(' · ')}</p>
      {r.source&&<a href={r.source} target="_blank" rel="noreferrer">{t('Nguồn','Source')} ↗</a>}
      <p>{r.state} · ★ {r.stars} · ↓ {r.downloads}</p>
      <div className="lib-actions">{r.state==='approved'&&<button disabled={working} onClick={()=>void act(async()=>onSave(await community<Item>('/'+r.id+'/copy',{method:'POST'})))}>{t('Lưu vào thư viện','Save to library')}</button>}
      {r.state==='approved'&&<><a download href={studioMedia('/api/community/'+r.id+'/midi')}>MIDI ↓</a>
        {(['star','report'] as const).map(k=><button key={k} disabled={working} onClick={()=>void act(async()=>{await community('/'+r.id+'/'+k,{method:'POST'})})}>{k==='star'?'★':t('Báo cáo','Report')}</button>)}</>}
      {mine&&<button disabled={working} onClick={()=>void act(async()=>{await community('/'+r.id,{method:'DELETE'})})}>{t('Hủy chia sẻ','Withdraw')}</button>}</div>
    </article>)}
    <div className="lib-pages"><button disabled={!page} onClick={()=>setPage(p=>p-1)}>←</button>{page+1}<button disabled={!next} onClick={()=>setPage(p=>p+1)}>→</button></div>
  </section>
}
