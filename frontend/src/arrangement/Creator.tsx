import {useState} from 'react'
import {api, parseAsset, problem, type Item} from '../library/api'
import type {EditSource} from './source'
import {compose, interpret, styles, type Settings} from './compose'
import './creator.css'

const defaults:Settings={style:'Ballad',minor:true,tonic:0,bpm:70,seconds:32,level:'beginner',hand:'both',density:2,seed:17}
type Draft={source:EditSource; blob:Blob; name:string}
export function Creator({vi,authenticated,play,edit}:{vi:boolean;authenticated:boolean;play:(s:EditSource,mode:'auto'|'wait')=>Promise<void>;edit:(s:EditSource)=>void}){
  const t=(v:string,e:string)=>vi?v:e
  const [config,set]=useState(defaults),[description,describe]=useState(''),[draft,setDraft]=useState<Draft>()
  const [message,setMessage]=useState(''),[busy,setBusy]=useState(false)
  function field<K extends keyof Settings>(key:K,value:Settings[K]){set(old=>({...old,[key]:value}))}
  async function generate(variant=false){
    const o=interpret(description,config)
    if(variant)o.seed=(o.seed+1)>>>0
    setBusy(true);setMessage('');set(o)
    try {
      const bytes=new Uint8Array(compose(o)), song=await parseAsset(bytes.buffer)
      const name=o.style+' · '+o.seed+'.mid', blob=new Blob([bytes],{type:'audio/midi'})
      const register=()=>api<Item>('import?'+new URLSearchParams({name,creator:'true',difficulty:o.level}),{method:'POST',body:blob})
      setDraft({source:{song,title:name.replace(/\.mid$/,''),id:song.fingerprint!,register},blob,name})
    }catch(e){setMessage(problem(e,vi))}finally{setBusy(false)}
  }
  async function act(fn:()=>Promise<void>){setBusy(true);try{await fn()}catch(e){setMessage(problem(e,vi))}finally{setBusy(false)}}
  return <section className="creator"><header><h1>AI Creator</h1><p>{t('Sáng tác MIDI theo quy tắc hòa âm và mô-típ.','Compose MIDI with harmonic rules and melodic motifs.')}</p></header>
    <form onSubmit={e=>{e.preventDefault();void generate()}}><label>{t('Mô tả','Description')}<textarea value={description} maxLength={320} onChange={e=>describe(e.target.value)} placeholder={t('Piano nhẹ nhàng, buồn, tempo 70 BPM, dễ chơi','Gentle, sad piano, 70 BPM, easy')}/></label>
    <div className="creator-fields"><label>{t('Phong cách','Style')}<select value={config.style} onChange={e=>field('style',e.target.value as Settings['style'])}>{styles.map(x=><option key={x}>{x}</option>)}</select></label>
    <label>{t('Chủ âm','Tonic')}<select value={config.tonic} onChange={e=>field('tonic',Number(e.target.value))}>{['C','D♭','D','E♭','E','F','F♯','G','A♭','A','B♭','B'].map((v,i)=><option key={v} value={i}>{v}</option>)}</select></label>
    <label>{t('Điệu thức','Mode')}<select value={Number(config.minor)} onChange={e=>field('minor',e.target.value==='1')}><option value="0">{t('Trưởng','Major')}</option><option value="1">{t('Thứ','Minor')}</option></select></label>
    <label>Tempo (BPM)<input required type="number" min={40} max={200} value={config.bpm} onChange={e=>field('bpm',Number(e.target.value))}/></label>
    <label>{t('Thời lượng (giây)','Duration (seconds)')}<input required type="number" min={8} max={180} value={config.seconds} onChange={e=>field('seconds',Number(e.target.value))}/></label>
    <label>{t('Độ khó','Difficulty')}<select value={config.level} onChange={e=>field('level',e.target.value as Settings['level'])}>{['beginner','intermediate','advanced'].map((k,i)=><option key={k} value={k}>{(vi?['Dễ','Trung bình','Khó']:['Easy','Intermediate','Advanced'])[i]}</option>)}</select></label>
    <label>{t('Tay đàn','Hands')}<select value={config.hand} onChange={e=>field('hand',e.target.value as Settings['hand'])}>{['both','left','right'].map((k,i)=><option key={k} value={k}>{(vi?['Hai tay','Tay trái','Tay phải']:['Both','Left','Right'])[i]}</option>)}</select></label>
    <label>{t('Mức đệm','Accompaniment')}<select value={config.density} onChange={e=>field('density',Number(e.target.value))}>{[1,2,3].map(x=><option key={x}>{x}</option>)}</select></label>
    <label>Seed<input required type="number" min={0} max={4294967295} value={config.seed} onChange={e=>field('seed',Number(e.target.value))}/></label></div>
    <button className="primary-button" disabled={busy}>{t('Sáng tác','Compose')}</button></form>
    {draft&&<section className="lib-card"><h2>{draft.source.title}</h2><p>{draft.source.song.notes.length} {t('nốt','notes')} · {draft.source.song.duration.toFixed(1)} s</p>
    <div className="lib-actions"><button disabled={busy} onClick={()=>void act(()=>play(draft.source,'auto'))}>{t('Nghe trong Studio','Play in Studio')}</button>
    <button disabled={busy} onClick={()=>void act(()=>play(draft.source,'wait'))}>{t('Luyện chờ đánh','Wait practice')}</button>
    <button disabled={busy} onClick={()=>edit(draft.source)}>{t('Chỉnh MIDI','Edit MIDI')}</button>
    <button disabled={busy} onClick={()=>void generate(true)}>{t('Tạo biến thể','Create variation')}</button>
    {authenticated&&<button disabled={busy} onClick={()=>void act(async()=>{await draft.source.register!();setMessage(t('Đã lưu vào thư viện.','Saved to library.'))})}>{t('Lưu vào thư viện','Save to library')}</button>}
    <button onClick={()=>{const href=URL.createObjectURL(draft.blob),a=document.createElement('a');a.href=href;a.download=draft.name;a.click();setTimeout(()=>URL.revokeObjectURL(href),1000)}}>{t('Xuất MIDI','Export MIDI')}</button></div></section>}
    <p role="status">{message}</p></section>
}
