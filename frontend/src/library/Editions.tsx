import {useEffect, useState} from 'react'
import {Download, Heart, Music2, Play, Search} from 'lucide-react'
import {studioFetch, studioMedia} from '../studioFetch'
import type {EditSource} from '../arrangement/source'
import {api, json, parseAsset, problem, type Item} from './api'
import type {Play as PlayMode} from './MusicLibrary'
import './editions.css'

type Edition = Item & {composerDisplay?:string; difficulty:string; duration:number; licenseUrl:string}
type Props = {
  vi:boolean
  onSave:(song:Item)=>void
  onOpen:(source:EditSource,mode:PlayMode|'editor')=>Promise<void>
}
const pageSize=8
const fold=(s:string)=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim()

export function Editions({vi,onSave,onOpen}:Props){
  const t=(v:string,e:string)=>vi?v:e
  const [editions,setEditions]=useState<Edition[]>([]), [revision,retry]=useState(0)
  const [loading,setLoading]=useState(true), [error,setError]=useState(''), [busy,setBusy]=useState('')
  const [query,search]=useState(''), [composer,chooseComposer]=useState(''), [genre,chooseGenre]=useState('')
  const [level,chooseLevel]=useState(''), [page,setPage]=useState(0)
  const [mode,chooseMode]=useState<'auto'|'wait'|'falling'|'editor'>('auto')
  const levels:Record<string,string>={beginner:t('Dễ','Easy'),intermediate:t('Trung bình','Intermediate'),advanced:t('Khó','Advanced')}
  const composerName=(r:Edition)=>r.composerDisplay||r.composer||''
  useEffect(()=>{
    const ctrl=new AbortController()
    setLoading(true);setError('')
    void api<Edition[]>('editions',{signal:ctrl.signal}).then(setEditions).catch(e=>{
      if(!ctrl.signal.aborted)setError(problem(e,vi))
    }).finally(()=>{if(!ctrl.signal.aborted)setLoading(false)})
    return ()=>ctrl.abort()
  },[revision,vi])
  const composers=[...new Set(editions.map(composerName))].sort()
  const genres=[...new Set(editions.map(r=>r.genre||'').filter(Boolean))].sort()
  const matches=editions.filter(r=>(!level||level===r.difficulty)&&(!genre||genre===r.genre)&&(!composer||composer===composerName(r))&&
    fold([r.title,r.composer,composerName(r),r.genre,r.arrangement].join(' ')).includes(fold(query)))
  async function act(row:Edition,action:'save'|'favorite'|'open'){
    const register=()=>api<Item>('editions/'+row.id,{method:'POST'})
    setBusy(row.id);setError('')
    try {
      if(action==='open'){
        const response=await studioFetch('/api/library/editions/'+row.id)
        if(!response.ok)throw Error('missing')
        const song=await parseAsset(await response.arrayBuffer())
        if(song.fingerprint!==row.id)throw Error('invalid_midi')
        await onOpen({song,title:row.title,id:row.id,register},mode)
      } else {
        const saved=await register()
        onSave(action==='favorite'?await api<Item>('songs/'+saved.id,json('PATCH',{favorite:true})):saved)
      }
    } catch(e){setError(problem(e,vi))} finally{setBusy('')}
  }
  return <section className="edition-hub">
    <header className="edition-heading"><div><h2>{t('Tuyển tập piano','Piano collection')}</h2><p>Mutopia Project · {editions.length || '…'} MIDI</p></div>
      <a href="https://www.mutopiaproject.org/advsearch.html" target="_blank" rel="noreferrer">Mutopia ↗</a></header>
    <div className="edition-filters">
      <label><span>{t('Tìm bản nhạc','Find a score')}</span><span className="edition-search"><Search size={16}/><input type="search" aria-label={t('Tìm bản nhạc','Find a score')} value={query} onChange={e=>{search(e.target.value);setPage(0)}}/></span></label>
      <label>{t('Tác giả','Composer')}<select value={composer} onChange={e=>{chooseComposer(e.target.value);setPage(0)}}><option value="">{t('Mọi tác giả','All composers')}</option>{composers.map(x=><option key={x}>{x}</option>)}</select></label>
      <label>{t('Thể loại','Genre')}<select value={genre} onChange={e=>{chooseGenre(e.target.value);setPage(0)}}><option value="">{t('Mọi thể loại','All genres')}</option>{genres.map(x=><option key={x}>{x}</option>)}</select></label>
      <label>{t('Độ khó ước tính','Estimated level')}<select value={level} onChange={e=>{chooseLevel(e.target.value);setPage(0)}}><option value="">{t('Mọi độ khó','All levels')}</option>{Object.entries(levels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
    </div>
    <div className="edition-toolbar"><span role="status">{loading?t('Đang tải…','Loading…'):matches.length+' '+t('kết quả','results')}</span>
    <label>{t('Mở bằng','Open with')} <select value={mode} onChange={e=>chooseMode(e.target.value as typeof mode)}>{Object.entries({auto:t('Tự phát','Auto'),wait:t('Chờ đánh','Wait'),falling:t('Nốt rơi','Falling'),editor:'MIDI Editor'}).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label></div>
    {error&&<p role="alert">{error} <button onClick={()=>retry(r=>r+1)}>{t('Thử lại','Retry')}</button></p>}
    {!loading&&!error&&!matches.length&&<p>{t('Chưa có bài khớp bộ lọc.','No scores match these filters.')}</p>}
    <div className="edition-grid">{matches.slice(page*pageSize,(page+1)*pageSize).map(r=><article key={r.id}>
      <header><Music2 aria-hidden size={20}/><div><h3>{r.title}</h3><p>{composerName(r)} {r.arrangement&&' · '+r.arrangement}</p></div></header>
      <p>{r.genre} · {levels[r.difficulty]} · {Math.floor(r.duration/60)}:{String(Math.floor(r.duration%60)).padStart(2,'0')}</p>
      <small>{r.credit} · <a href={r.licenseUrl} target="_blank" rel="noreferrer">{r.license}</a> · <a href={r.source} target="_blank" rel="noreferrer">{t('Nguồn','Source')} ↗</a></small>
      <footer><button className="edition-play" disabled={!!busy} onClick={()=>void act(r,'open')}><Play size={14}/>{mode==='auto'?t('Nghe thử','Preview'):mode==='editor'?'Editor':t('Luyện ngay','Practice')}</button>
      <button disabled={!!busy} onClick={()=>void act(r,'save')}>{t('Lưu vào thư viện','Save to library')}</button>
      <button title={t('Lưu vào yêu thích','Save to favorites')} aria-label={t('Lưu vào yêu thích','Save to favorites')} disabled={!!busy} onClick={()=>void act(r,'favorite')}><Heart size={16}/></button>
      <a aria-label={t('Tải MIDI','Download MIDI')} title={t('Tải MIDI','Download MIDI')} download={r.title+'.mid'} href={studioMedia('/api/library/editions/'+r.id)}><Download size={16}/></a></footer>
    </article>)}</div>
    {matches.length>pageSize&&<div className="lib-pages"><button disabled={!page} onClick={()=>setPage(page-1)}>{t('Trang trước','Previous')}</button><span>{page+1} / {Math.ceil(matches.length/pageSize)}</span><button disabled={(page+1)*pageSize>=matches.length} onClick={()=>setPage(page+1)}>{t('Trang sau','Next')}</button></div>}
  </section>
}
