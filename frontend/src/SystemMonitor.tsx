import {studioFetch} from './studioFetch'
import {useEffect,useState} from 'react'
import type {PianoEngine} from './audio/PianoEngine'

type Stats={
  version:string
  profile?:string
  os?:string
  environment?:string
  python?:string
  containerLimits?:{memoryBytes:number|null;cpu:number|null}|null
  backend:{workingSetBytes:number|null}
  sqlite:{ok:boolean;schema:number|null}
  ai:{ready:boolean;installing:boolean;model:string;runtime:string;device:string;queued:number;active:number;workerWorkingSetBytes:(number|null)[]}
  storage:{libraryBytes:number|null;catalogBytes:number|null}
}

export default function SystemMonitor({engine,vi}:{engine:PianoEngine;vi:boolean}){
  const text=(a:string,b:string)=>vi?a:b
  const [reading,read]=useState<{data:Stats|null;ms:number;viewport:string;audio:string}>()
  const [notice,setNotice]=useState('')
  useEffect(()=>{
    let stopped=false,request:AbortController|undefined,timer:ReturnType<typeof setTimeout>|undefined
    async function update(){
      if(document.hidden||stopped)return
      request?.abort()
      const sample=request=new AbortController()
      const timeout=setTimeout(()=>sample.abort(),4000),start=performance.now()
      let data:Stats|null=null
      try{
        const res=await studioFetch('/api/system',{signal:sample.signal,cache:'no-store'})
        if(res.ok)data=await res.json()
      }catch{
        // A missing endpoint or network failure has its own status.
      }finally{clearTimeout(timeout)}
      if(stopped||sample!==request||document.hidden)return
      read({data,ms:performance.now()-start,viewport:innerWidth+' × '+innerHeight,audio:engine.contextState()})
      timer=setTimeout(()=>void update(),5000)
    }
    const visibility=()=>{clearTimeout(timer);if(document.hidden){request?.abort();request=undefined}else void update()}
    document.addEventListener('visibilitychange',visibility)
    void update()
    return()=>{stopped=true;clearTimeout(timer);request?.abort();document.removeEventListener('visibilitychange',visibility)}
  },[engine])
  const d=reading?.data
  const size=(n:number|null|undefined)=>typeof n==='number'? (n/1048576).toFixed(1)+' MiB':'—'
  const lines=[
    [text('Phiên bản','Version'),d?.version??'—'],
    [text('Backend','Backend'),!reading?'…':d?text('Đã kết nối','Connected')+' · '+reading.ms.toFixed(1)+' ms':text('Không kết nối','Unavailable')],
    [text('Hồ sơ triển khai','Deployment profile'),d?.profile??'—'],
    [text('Hệ điều hành','Operating system'),d?.os ? d.os+' · '+d.environment : '—'],
    ['Python',d?.python??'—'],
    ...(d?.containerLimits ? [
      [text('RAM tối đa của container','Container memory limit'),size(d.containerLimits.memoryBytes)],
      [text('CPU tối đa của container','Container CPU limit'),d.containerLimits.cpu?.toString()??'—'],
    ] : []),
    ['SQLite',d?(d.sqlite.ok?'OK · v'+d.sqlite.schema:text('Lỗi','Unavailable')):'—'],
    [text('RAM backend','Backend RAM'),size(d?.backend.workingSetBytes)],
    ['Basic Pitch',d?(d.ai.installing?text('Đang cài','Installing'):d.ai.ready?text('Sẵn sàng','Ready'):text('Chưa cài','Unavailable')):'—'],
    [text('Model và thiết bị','Model and device'),d?d.ai.model+' · '+d.ai.device+' · '+d.ai.runtime:'—'],
    [text('AI đang chạy / chờ','AI active / queued'),d?d.ai.active+' / '+d.ai.queued:'—'],
    [text('RAM worker','Worker RAM'),d?.ai.workerWorkingSetBytes.map(size).join(', ')||'—'],
    [text('Media thư viện','Library media'),size(d?.storage.libraryBytes)],
    [text('Cache danh mục','Catalog cache'),size(d?.storage.catalogBytes)],
    ['AudioContext',reading?.audio??'—'],
    ['Viewport',reading?.viewport??'—'],
  ]
  return <section className="system-monitor" aria-label={text('Chẩn đoán hệ thống','System diagnostics')}>
    <dl>{lines.map(([key,value])=><div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
    <button className="outline-button" disabled={!reading} onClick={()=>{
      void navigator.clipboard.writeText(lines.map(([key,value])=>key+' · '+value).join('\n'))
        .then(()=>setNotice(text('Đã sao chép báo cáo.','Report copied.')))
        .catch(()=>setNotice(text('Không thể dùng clipboard.','Clipboard unavailable.')))
    }}>{text('Sao chép báo cáo','Copy report')}</button>
    {notice&&<p role="status">{notice}</p>}
  </section>
}
