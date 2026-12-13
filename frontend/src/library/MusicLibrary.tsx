import {Editions} from './Editions'
import {HubCatalog, ShareSong, levels} from './HubCatalog'
import {studioFetch, studioMedia} from '../studioFetch'
import {useEffect,useRef,useState} from 'react'
import {BookOpen,CloudDownload,FileMusic,Folder,Headphones,Search,Star} from 'lucide-react'
import {api,json,parseAsset,problem,upload,type Item,type Job,type Page} from './api'
import type {MidiSong} from '../midi/types'
import type {EditSource} from '../arrangement/source'
type Tab='mine'|'discover'|'downloads'|'editions'|'community'
export type Play='auto'|'guided'|'wait'|'falling'|'game'|'practice'
type Props={offlineOnly?:boolean;onEdit:(s:EditSource)=>void;remember:(s:EditSource)=>void;onTranscribe:(item:Item)=>void;vi:boolean;back:()=>void;fullscreen:()=>void;stopMidi:()=>void;open:(song:MidiSong,title:string,mode:Play)=>Promise<void>}
const bytes=(n:number)=>n<1048576?(n/1024).toFixed(1)+' KiB':(n/1048576).toFixed(1)+' MiB'
export function MusicLibrary({vi,back,fullscreen,stopMidi,open,onTranscribe,onEdit,remember,offlineOnly=false}:Props){
  const l=(v:string,e:string)=>vi?v:e
  const [tab,setTab]=useState<Tab>('mine'),[q,setQ]=useState(''),[page,setPage]=useState(0)
  const [view,setView]=useState('all'),[sort,setSort]=useState('added'),[version,refresh]=useState(0)
  const [difficulty,setDifficulty]=useState('')
  const [filters,setFilters]=useState({composer:'',genre:'',instrument:''})
  const [facets,setFacets]=useState<Record<string,string[][]>>({})
  const [list,setList]=useState<Page>(),[busy,setBusy]=useState(false),[action,setAction]=useState(false),[err,setErr]=useState('')
  const [selected,select]=useState<Item>(),[rename,setRename]=useState(''),[mode,setMode]=useState<Play>('auto')
  const [url,setUrl]=useState(''),[jobs,setJobs]=useState<Job[]>([]),[preview,setPreview]=useState('')
  const [usage,setUsage]=useState<{cacheBytes:number;mediaBytes:number}>()
  const [online,setOnline]=useState(navigator.onLine)
  const [force,setForce]=useState(0)
  const file=useRef<HTMLInputElement>(null),alive=useRef(true),detail=useRef<HTMLHeadingElement>(null)
  const generation=useRef(0)
  useEffect(()=>{
    alive.current=true
    const update=()=>setOnline(navigator.onLine)
    window.addEventListener('online',update);window.addEventListener('offline',update)
    return ()=>{alive.current=false;window.removeEventListener('online',update);window.removeEventListener('offline',update)}
  },[])
  useEffect(()=>{if(selected)detail.current?.focus({preventScroll:true})},[selected])
  useEffect(()=>{
    const ctrl=new AbortController()
    if(tab==='downloads'||tab==='editions'||tab==='community')return
    setBusy(true);setErr('');setList(undefined)
    const params=new URLSearchParams({q,page:String(page),...(tab==='mine'?{view,sort,difficulty}:{...filters,offline:String(!online),refresh:String(force>0)})})
    const timer=setTimeout(()=>{
      void api<Page>((tab==='mine'?'songs?':'search?')+params,{signal:ctrl.signal})
        .then(data=>{if(!ctrl.signal.aborted)setList(data)})
        .catch(e=>{if(!ctrl.signal.aborted)setErr(problem(e,vi))})
        .finally(()=>{if(!ctrl.signal.aborted)setBusy(false)})
    },250)
    return ()=>{clearTimeout(timer);ctrl.abort()}
  },[tab,q,page,view,sort,difficulty,version,filters,online,vi,force])
  useEffect(()=>{
    if(tab!=='discover')return
    const ctrl=new AbortController()
    void api<Record<string,string[][]>>('filters?offline='+!online,{signal:ctrl.signal}).then(setFacets).catch(()=>{})
    return ()=>ctrl.abort()
  },[tab,online])
  useEffect(()=>{
    if(tab!=='downloads')return
    const ctrl=new AbortController()
    let timer:ReturnType<typeof setTimeout>
    const poll=async()=>{
      try{
        const data=await api<Job[]>('downloads',{signal:ctrl.signal})
        if(ctrl.signal.aborted)return
        setJobs(data)
        setUsage(await api('providers',{signal:ctrl.signal}))
        if(!ctrl.signal.aborted && data.some(j=>['queued','downloading','validating'].includes(j.state)))timer=setTimeout(()=>void poll(),300)
      }catch(e){if(!ctrl.signal.aborted)setErr(problem(e,vi))}
    }
    void poll()
    return ()=>{ctrl.abort();clearTimeout(timer)}
  },[tab,version,vi])
  function switchTab(t:Tab){generation.current++;setTab(t);setPage(0);setQ('');select(undefined);setPreview('');setErr('');setForce(0);setAction(false)}
  function run(fn:()=>Promise<void>){
    setErr('');setAction(true)
    void fn().catch(e=>{if(alive.current)setErr(problem(e,vi))}).finally(()=>{if(alive.current)setAction(false)})
  }
  function show(s:Item){generation.current++;select(s);setRename(s.title);setPreview('');setErr('')}
  function download(asset:string){
    run(async()=>{await api('downloads',json('POST',{url:asset}));if(alive.current){switchTab('downloads');refresh(v=>v+1)}})
  }
  function saveEdit(patch:object){if(selected)run(async()=>{const row=await api<Item>('songs/'+selected.id,json('PATCH',patch));show(row);refresh(v=>v+1)})}
  const states:Record<string,string>={queued:l('Trong hàng đợi','Queued'),downloading:l('Đang tải','Downloading'),validating:l('Đang kiểm tra','Validating'),completed:l('Đã tải','Completed'),failed:l('Lỗi','Failed'),cancelled:l('Đã hủy','Cancelled')}
  const mine=tab==='mine'
  const rowKey=selected?.format?selected.id:selected?.saved
  const play=(editing=false)=>run(async()=>{
    if(!selected || !rowKey)return
    const token=++generation.current
    const res=await studioFetch('/api/library/assets/'+rowKey)
    if(!res.ok)throw Error('missing')
    const song=await parseAsset(await res.arrayBuffer())
    if(song.fingerprint!==rowKey)throw Error('invalid_midi')
    if(token!==generation.current || !alive.current)return
    const source={song,title:selected.title,id:rowKey,ai:selected.provider==='Basic Pitch'||!!selected.audioSource}
    remember(source)
    if(editing){onEdit(source);return}
    await open(song,selected.title,mode)
    await api('songs/'+rowKey+'/play',{method:'POST'})
  })
  function saved(item:Item){switchTab('mine');setView('all');setDifficulty('');show(item);refresh(v=>v+1)}
  const format=(s:Item)=>s.format?.toUpperCase()??s.formats?.join(', ')??'—'
  return <section className="music-library"><header className="library-head"><div><h1>{l('Thư viện nhạc','Music library')}</h1></div>
    <div><button onClick={fullscreen}>{l('Toàn màn hình','Fullscreen')}</button><button onClick={back}>{l('Về phòng đàn','Back to Studio')}</button></div></header>
    <nav className="library-tabs" aria-label={l('Các mục thư viện','Library sections')}>
      <button aria-pressed={mine} onClick={()=>switchTab('mine')}><Folder size={17}/>{l('Của tôi','My library')}</button>
      {!offlineOnly && <><button aria-pressed={tab==='discover'} onClick={()=>switchTab('discover')}><Search size={17}/>{l('Khám phá','Discover')}</button>
      <button aria-pressed={tab==='downloads'} onClick={()=>switchTab('downloads')}><CloudDownload size={17}/>{l('Tải xuống','Downloads')}</button></>}
      {offlineOnly&&<><button aria-pressed={tab==='editions'} onClick={()=>switchTab('editions')}>{l('Khám phá','Discover')}</button><button aria-pressed={tab==='community'} onClick={()=>switchTab('community')}>{l('Kho cộng đồng','Community')}</button></>}
    </nav>
    {err&&<p role="alert">{err}</p>}
    {tab==='editions'?<Editions vi={vi} onSave={saved} onOpen={async(source,activity)=>{
      remember(source)
      if(activity==='editor')onEdit(source)
      else await open(source.song,source.title,activity)
    }}/>:tab==='community'?<HubCatalog vi={vi} onSave={saved}/>:tab==='downloads'?<section className="lib-card">
      <form onSubmit={e=>{e.preventDefault();download(url)}}><label>{l('Liên kết MIDI / MP3 đã xác minh','Verified MIDI / MP3 URL')} <input type="url" value={url} required onChange={e=>setUrl(e.target.value)} placeholder="https://www.mutopiaproject.org/ftp/…"/></label>
      <button disabled={action}>{l('Tải từ liên kết','Download link')}</button></form>
      {jobs.length===0 && <p>{l('Hàng đợi trống.','The download queue is empty.')}</p>}
      {jobs.map(j=><article key={j.id} className="download-row"><strong>{j.asset.split('/').at(-1)}</strong><span>{states[j.state]} · {bytes(j.received)}{j.total!==null?' / '+bytes(j.total):''}</span>
        {j.state==='downloading'&&<progress aria-label={states[j.state]} value={j.total?j.received:undefined} max={j.total||undefined}/>}
        {j.error&&<span>{problem(Error(j.error),vi)}</span>}
        {['queued','downloading','validating'].includes(j.state)&&<button onClick={()=>run(async()=>{await api('downloads/'+j.id,{method:'DELETE'});refresh(v=>v+1)})}>{l('Hủy tải','Cancel download')}</button>}
        {['failed','cancelled'].includes(j.state)&&<button onClick={()=>download(j.asset)}>{l('Tải lại','Retry download')}</button>}
        {j.song&&<button onClick={()=>run(async()=>{const row=await api<Item>('songs/'+j.song);switchTab('mine');show(row)})}>{l('Xem bài đã lưu','View saved piece')}</button>}</article>)}
      {usage&&<div className="lib-storage"><span>{l('Bộ nhớ danh mục','Catalog cache')} · {bytes(usage.cacheBytes)} · {l('File đã lưu','Saved media')} · {bytes(usage.mediaBytes)}</span>
        <button onClick={()=>run(async()=>{await api('cache',{method:'DELETE'});refresh(v=>v+1)})}>{l('Xóa cache danh mục','Clear catalog cache')}</button></div>}
    </section>:<>
      <div className="lib-tools">
        <label><Search size={16}/><input aria-label={l('Tìm bản nhạc','Find music')} type="search" value={q} placeholder={l('Tên bài, tác giả, bản phối…','Title, composer, arrangement…')} onChange={e=>{setQ(e.target.value);setPage(0)}}/></label>
        {mine?<><select aria-label={l('Nhóm bài','Collection')} value={view} onChange={e=>{setView(e.target.value);setPage(0)}}>
          {Object.entries({all:l('Tất cả','All'),uploaded:l('Nhạc tải lên','Uploads'),creator:l('Nhạc AI tạo','Creator pieces'),arranged:l('Bản phối của tôi','My arrangements'),midi:'MIDI',audio:'Audio',recording:l('Bản thu','Recordings'),favorite:l('Yêu thích','Favorites'),recent:l('Gần đây','Recent')}).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
          <select aria-label={l('Độ khó','Difficulty')} value={difficulty} onChange={e=>{setDifficulty(e.target.value);setPage(0)}}><option value="">{l('Mọi độ khó','All levels')}</option>{levels(vi)}</select>
          <select aria-label={l('Sắp xếp','Sort')} value={sort} onChange={e=>{setSort(e.target.value);setPage(0)}}>
          {Object.entries({added:l('Ngày thêm','Date added'),title:l('Tên bài','Title'),composer:l('Tác giả','Composer'),recent:l('Lần chơi gần nhất','Last played'),duration:l('Thời lượng','Duration'),format:l('Định dạng','Format')}).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
          <button disabled={action} onClick={()=>file.current?.click()}>{l('Nhập từ máy','Import file')}</button>
          <input hidden type="file" ref={file} accept=".mid,.midi,.wav,.mp3" onChange={e=>{const f=e.target.files?.[0];e.target.value='';if(f)run(async()=>{const row=await upload(f,f.name);setView('all');setQ('');setPage(0);show(row);refresh(v=>v+1)})}}/>
        </>:<><span>Mutopia</span>{(['composer','instrument','genre'] as const).map((k,i)=><select key={k} aria-label={[l('Tác giả','Composer'),l('Nhạc cụ','Instrument'),l('Thể loại','Genre')][i]} value={filters[k]} onChange={e=>{setFilters({...filters,[k]:e.target.value});setPage(0)}}>
          <option value="">{[l('Mọi tác giả','All composers'),l('Mọi nhạc cụ','All instruments'),l('Mọi thể loại','All genres')][i]}</option>
          {(facets[['Composer','Instrument','Style'][i]]??[]).map(([v,n])=><option key={v} value={v}>{n}</option>)}</select>)}
          <button onClick={()=>setForce(n=>n+1)}>{l('Cập nhật từ nguồn','Refresh source')}</button></>}
      </div>
      <div className="lib-columns"><div className="lib-card"><p role="status">{busy?l('Đang tìm…','Searching…'):mine?(list?.total??0)+' '+l('bản nhạc','pieces'):
          list?.status==='online'?l('Kết nối Mutopia','Connected to Mutopia'):list?.status==='offline_cache'?l('Mất kết nối · trang đã lưu','Offline · cached page'):list?.status==='cached'?l('Trang đã lưu','Cached page'):''}</p>
        {!busy&&list?.items.length===0&&<p>{mine?l('Chưa có bản nhạc phù hợp.','No matching saved pieces.'):l('Mutopia không có kết quả phù hợp.','No matching pieces on Mutopia.')}</p>}
        {list?.items.map(s=><button className="lib-row" key={s.id} aria-pressed={selected?.id===s.id} onClick={()=>show(s)}>
          {s.format==='mp3'||s.format==='wav'?<Headphones/>:<FileMusic/>}<span><strong>{s.title}</strong><small>{[s.provider==='Studio Creator'?'AI Creator':s.provider==='Community'?l('Cộng đồng','Community'):s.provider||l('Cá nhân','Personal'),s.composer,s.instrument,s.license].filter(Boolean).join(' · ')}</small></span>
          <small>{s.favorite?'★ ':''}{s.saved?'✓ ':''}{format(s)}</small></button>)}
        <div className="lib-pages"><button disabled={page===0||busy} onClick={()=>setPage(p=>p-1)}>{l('Trang trước','Previous page')}</button><span>{page+1}</span>
        <button disabled={!list?.next||busy} onClick={()=>setPage(p=>p+1)}>{l('Trang sau','Next page')}</button></div></div>
      {selected&&<aside className="lib-card lib-detail"><BookOpen size={21}/><h2 ref={detail} tabIndex={-1}>{selected.title}</h2>
        <p>{[selected.composer,selected.arrangement,selected.genre,selected.instrument].filter(Boolean).join(' · ')}</p>
        <p>{[format(selected),selected.size!==undefined?bytes(selected.size):'',selected.duration!==undefined?selected.duration.toFixed(1)+' s':'',selected.tracks?selected.tracks+' tracks':'',selected.notes?selected.notes+' '+l('nốt','notes'):''].filter(Boolean).join(' · ')}</p>
        {selected.source&&<p><a href={selected.source} target="_blank" rel="noreferrer">{selected.provider} ↗</a> · {selected.licenseUrl?<a href={selected.licenseUrl} target="_blank" rel="noreferrer">{selected.license}</a>:selected.license} · {selected.credit}</p>}
        {!mine&&!rowKey&&(selected.asset?<button disabled={action} onClick={()=>download(selected.asset!)}>{l('Tải MIDI','Download MIDI')}</button>:<p>{l('Bản này chưa có MIDI phù hợp.','No supported MIDI for this edition.')}</p>)}
        {rowKey&&(selected.format==='midi'||!mine?<div className="lib-actions"><select aria-label={l('Mở bằng chế độ','Open mode')} value={mode} onChange={e=>setMode(e.target.value as Play)}>
          {(['auto','guided','wait','falling','game','practice'] as const).map((k,i)=><option key={k} value={k}>{[l('Tự phát','Auto'),l('Hướng dẫn','Guided'),l('Chờ đánh','Wait'),l('Nốt rơi','Falling'),'Game','Practice'][i]}</option>)}</select>
          <button disabled={action||selected.available===false} onClick={()=>play()}>{l('Mở trong Studio','Open in Studio')}</button>
          <button disabled={action||selected.available===false} onClick={()=>play(true)}>{l('Chỉnh sửa MIDI','Edit MIDI')}</button></div>:<>
          <p>{l('Audio · chưa có dữ liệu nốt MIDI','Audio · no MIDI notes')}</p>
          <button onClick={()=>onTranscribe(selected)}>{l('Chuyển thành MIDI','Transcribe to MIDI')}</button>
          {preview===rowKey?<audio key={rowKey} controls autoPlay src={studioMedia('/api/library/assets/'+rowKey)} onPlay={()=>{stopMidi();void api('songs/'+rowKey+'/play',{method:'POST'}).catch(e=>setErr(problem(e,vi)))}} onError={()=>setErr(problem(Error('invalid_audio'),vi))}/>:<button onClick={()=>{stopMidi();setPreview(rowKey)}}>{l('Nghe thử audio','Preview audio')}</button>}
        </>)}
        {mine&&selected.format==='midi'&&<div className="lib-actions"><a download={selected.title+'.mid'} href={studioMedia('/api/library/assets/'+selected.id)}>{l('Tải MIDI','Download MIDI')}</a></div>}
        {mine&&offlineOnly&&selected.format==='midi'&&<ShareSong key={selected.id} song={selected} vi={vi}/>}
        {mine&&<><div className="lib-actions"><button aria-pressed={!!selected.favorite} onClick={()=>saveEdit({favorite:!selected.favorite})}><Star size={15}/>{l('Yêu thích','Favorite')}</button>
          <button onClick={()=>{if(window.confirm(l('Xóa bản nhạc đã lưu này?','Delete this saved piece?')))run(async()=>{await api('songs/'+selected.id,{method:'DELETE'});select(undefined);refresh(n=>n+1)})}}>{l('Xóa bài','Delete piece')}</button></div>
          <form onSubmit={e=>{e.preventDefault();saveEdit({title:rename})}}><input aria-label={l('Tên hiển thị','Display name')} value={rename} required maxLength={255} onChange={e=>setRename(e.target.value)}/>
          <button disabled={!rename.trim()||rename===selected.title}>{l('Đổi tên','Rename')}</button></form></>}
      </aside>}</div></>}
  </section>
}
