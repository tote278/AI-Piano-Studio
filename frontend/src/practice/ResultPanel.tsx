import {byMidi} from '../piano'
import type {Result} from './types'
export const pct=(value:number|null)=>value===null?'—':value.toFixed(1)+'%'
export function weakest(r:Result){
  const bins=r.bins.filter(b=>b.judged && b.points<100*b.judged)
  const bin=bins.sort((a,b)=>a.points/a.judged-b.points/b.judged || b.judged-a.judged)[0]
  if(!bin || r.duration<.25)return null
  const a=Math.min(bin.a,r.duration-.25)
  return {a,b:Math.min(r.duration,Math.max(a+.25,bin.b)),repeats:3}
}
export function ResultPanel({r,vi}:{r:Result;vi:boolean}){
  const l=(v:string,e:string)=>vi?v:e
  const c=r.counts,w=r.wait,hits=c.perfect+c.good+c.fair
  const hand={both:l('Hai tay','Both hands'),left:l('Tay trái','Left hand'),right:l('Tay phải','Right hand')}[r.config.hand]
  return <article className="practice-result" data-testid="practice-result">
    <header><div><small>{r.activity==='game'?'Game':'Practice'} · {r.status==='completed'?l('Hoàn thành','Completed'):l('Bỏ dở','Aborted')}</small>
      <h2>{r.name}</h2></div>{r.rank && <strong className="rank">{r.rank}</strong>}</header>
    <p>{{free:l('Tự do','Free'),auto:l('Tự phát','Auto'),guided:l('Hướng dẫn','Guided'),wait:l('Chờ đánh','Wait'),falling:l('Nốt rơi','Falling')}[r.config.mode]} · {hand} · {r.config.track<0?l('Mọi track','All tracks'):'Track '+(r.config.track+1)} · {{normal:l('Chuẩn','Normal'),beginner:l('Dễ','Beginner'),expert:l('Khó','Expert')}[r.preset]} · {Math.round(100*r.speed)}% · {r.elapsed.toFixed(1)} s
    {r.range && ' · '+r.range.map(n=>n.toFixed(2)).join('–')+' s · '+l('Lượt ','Pass ')+r.iteration}</p>
    {w?<div className="practice-metrics">
      <b>{w.completed}/{w.groups} {l('nhóm hoàn thành','groups completed')} ({pct(w.groups?100*w.completed/w.groups:null)})</b>
      <span>{w.pitches} {l('nốt đã nhận','matched pitches')}</span><span>{w.skipped} {l('nhóm bỏ qua','skipped groups')}</span>
      <span>{w.wrong} {l('lần đánh sai','wrong attempts')}</span><span>{w.retries} {l('lần thử lại','retries')}</span>
      <span>{l('Phản hồi trung bình','Mean response')} {w.completed?Math.round(w.responseMs/w.completed)+' ms':'—'}</span></div>:<>
      <div className="practice-metrics"><b>{r.score} {l('điểm','points')}</b><b>{l('Chính xác','Accuracy')} {pct(r.accuracy)}</b>
      <span>Max combo {c.maxCombo}</span><span>{c.total} {l('nốt mục tiêu','target pitches')}</span>
      <span>{l('Sai số tuyệt đối TB','Mean absolute error')} {r.meanAbsMs===null?'—':r.meanAbsMs.toFixed(1)+' ms'}</span>
      <span>{l('Sớm / muộn','Early / late')} {pct(hits?100*c.early/hits:null)} / {pct(hits?100*c.late/hits:null)}</span></div>
      <div className="practice-charts"><section><h3>{l('Phân bố kết quả','Note outcomes')}</h3>
      {(['perfect','good','fair','miss','wrong'] as const).map(k=><div className="grade-row" key={k}><span>{k}</span>
      <meter min={0} max={Math.max(1,hits+c.miss+c.wrong)} value={c[k]}/><b>{c[k]}</b></div>)}</section>
      <section><h3>{l('Độ chính xác và timing theo đoạn','Accuracy and timing by section')}</h3>
      {r.bins.filter(b=>b.judged).map((b,i)=><div className="section-row" key={i}><span>{b.a.toFixed(2)}–{b.b.toFixed(2)} s</span>
      <meter min={0} max={100} value={b.points/b.judged}/><span>{pct(b.points/b.judged)} · {b.hits?(b.signedMs/b.hits).toFixed(0)+' ms':'—'}</span></div>)}
      {r.bins.some(b=>b.hits>0) && <div className="timing-plot" aria-label={l('Sai số trung bình theo đoạn','Mean timing error by section')}>
        {r.bins.map((b,i)=>{const ms=b.hits?b.signedMs/b.hits:null
          return <div key={i} title={b.a.toFixed(2)+' s · '+(ms===null?'—':ms.toFixed(1)+' ms')}>
          {ms!==null && <i style={{bottom:ms>=0?'50%':undefined,top:ms<0?'50%':undefined,height:Math.max(2,Math.abs(ms)/240*50)+'%'}}/>}</div>})}
      </div>}</section></div>
      {r.weak.length>0 && <p>{l('Nốt sai hoặc bỏ lỡ','Wrong or missed pitches')} · {r.weak.slice(0,8).map(([p,n])=>byMidi(p).name+' × '+n).join(' · ')}</p>}
    </>}
  </article>
}
