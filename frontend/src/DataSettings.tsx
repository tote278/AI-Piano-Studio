import {studioFetch} from './studioFetch'
import {useEffect,useRef,useState} from 'react'
import type {Prefs} from './piano'

type Props={vi:boolean;prefs:Prefs}
const HEADERS={'X-Studio-Library':'1'}

export default function DataSettings({vi,prefs}:Props){
  const t=(v:string,e:string)=>vi?v:e
  const input=useRef<HTMLInputElement>(null)
  const [localServer,setLocalServer]=useState(false)
  const [pending,setPending]=useState(false),[busy,setBusy]=useState(false),[status,setStatus]=useState('')
  useEffect(()=>{
    const request=new AbortController()
    void studioFetch('/api/data/status',{signal:request.signal}).then(async r=>{
      if(r.ok){const status=await r.json();setPending(Boolean(status.pending));setLocalServer(status.profile==='server-local')}
    }).catch(()=>{})
    return ()=>request.abort()
  },[])
  async function request(path:string,init:RequestInit){
    const r=await studioFetch('/api/data/'+path,{...init,headers:HEADERS})
    if(!r.ok){
      const detail=(await r.json().catch(()=>({}))).detail
      const messages:Record<string,string>={
        backup_busy:t('Hãy chờ hoặc hủy tác vụ AI rồi thử lại.','Wait for or cancel active AI jobs and retry.'),
        backup_invalid:t('ZIP sao lưu không hợp lệ.','Invalid backup ZIP.'),
        backup_schema:t('Phiên bản sao lưu không tương thích.','Incompatible backup version.'),
        backup_checksum:t('Hash tệp hoặc dữ liệu trong ZIP không khớp.','File or data checksum mismatch.'),
        restore_pending:t('Đang có một bản chờ khôi phục.','A restore is already pending.'),
      }
      throw Error(messages[detail]??t('Không thể thực hiện. Kiểm tra dung lượng và kết nối backend.','Operation failed. Check disk space and connection.'))
    }
    return r
  }
  function run(action:()=>Promise<void>){
    setBusy(true);setStatus('')
    void action().catch(e=>setStatus(String(e.message))).finally(()=>setBusy(false))
  }
  function backup(){
    run(async()=>{
      const r=await request('backup',{method:'POST',body:JSON.stringify(prefs)})
      const url=URL.createObjectURL(await r.blob())
      const a=document.createElement('a')
      a.href=url;a.download='AI-Piano-Studio-backup.zip'
      a.click()
      window.setTimeout(()=>URL.revokeObjectURL(url),3000)
      setStatus(t('Đã tải bản sao lưu.','Backup downloaded.'))
    })
  }
  function restore(file?:File){
    if(!file||!window.confirm(t(
      'Chuẩn bị khôi phục dữ liệu từ ZIP khi mở lại Studio? Bản dữ liệu hiện tại sẽ được lưu trước khi thay thế.',
      'Stage this ZIP for the next Studio launch? Current data will be saved before replacement.'
    )))return
    run(async()=>{
      await request('restore',{method:'POST',body:file})
      setPending(true)
      setStatus(t('ZIP hợp lệ và đã sẵn sàng.','The ZIP was validated and staged.'))
    })
  }
  return <section className="data-settings">
    <p>{t('Bản sao lưu gồm cài đặt, thư viện, MIDI, lịch sử và các kết quả AI đã lưu.','Backups include settings, library, MIDI, history and saved AI results.')}</p>
    <div className="lib-actions">
      <button className="outline-button" disabled={busy} onClick={backup}>{t('Tải bản sao lưu','Download backup')}</button>
      <button className="outline-button" disabled={busy||pending} onClick={()=>input.current?.click()}>{t('Chọn ZIP khôi phục','Select restore ZIP')}</button>
      <input ref={input} hidden type="file" accept=".zip" aria-label={t('ZIP khôi phục','Restore ZIP')} onChange={e=>{restore(e.target.files?.[0]);e.target.value=''}}/>
    </div>
    {pending&&<><p>{localServer ? t('Khởi động lại server-local với cùng thư mục dữ liệu để áp dụng.','Restart server-local with the same data directory to apply.') : t('Chạy stop.cmd rồi start.cmd với cùng thư mục dữ liệu để áp dụng. Phiên hiện tại dùng dữ liệu cũ.','Run stop.cmd and then start.cmd with the same data directory to apply. The active session still uses the current data.')}</p>
      <button className="outline-button" disabled={busy} onClick={()=>run(async()=>{
        await request('restore',{method:'DELETE'});setPending(false)
      })}>{t('Hủy khôi phục đang chờ','Cancel pending restore')}</button></>}
    {status&&<p role="status">{status}</p>}
  </section>
}
