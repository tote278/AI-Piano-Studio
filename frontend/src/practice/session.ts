import {studioFetch} from '../studioFetch'
import type {PianoEngine,ManualEvent} from '../audio/PianoEngine'
import type {LearningEngine} from '../learning/engine'
import {isLesson,type Group,type Practice} from '../learning/lesson'
import type {MidiTransport} from '../midi/transport'
import type {MidiSong} from '../midi/types'
import type {MidiRecorder,Recording} from '../midi/recorder'
import {exportRecording} from '../midi/exporter'
import {parseMidi} from '../midi/parser'
import {adaptiveSpeed,ScoreRun,windows,rank,type Difficulty,type Counts,type Verdict} from './scoring'
import {defaultAdaptive,type Adaptive,type Activity,type LoopPlan,type Result,type WaitStats} from './types'

type Live={counts:Counts;accuracy:number|null;score:number;last?:{kind:Verdict;pitch:number;error:number|null};wait:WaitStats|null}
type Snapshot={running:boolean;preparing:boolean;replaying:boolean;result?:Result;live?:Live;iteration:number;reason?:'up'|'down';failed:number}
type Pass={id:string;started:string;from:number;activity:Activity;config:Practice;speed:number;transpose:number;
  score:ScoreRun;wait:WaitStats|null;waitStart?:number;seen:Set<string>;song:MidiSong;name:string;iteration:number;loop:LoopPlan|null}
type Save=(result:Result)=>Promise<void>
export async function saveSession(result:Result){
  const res=await studioFetch('/api/sessions',{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Library':'1'},body:JSON.stringify(result),keepalive:true})
  if(!res.ok)throw Error('History '+res.status)
}
export class PracticeSession {
  private state:Snapshot={running:false,preparing:false,replaying:false,iteration:0,failed:0}
  private listeners=new Set<()=>void>()
  private disconnect?:()=>void
  private pass?:Pass
  private plan:LoopPlan|null=null
  private adapt:Adaptive=defaultAdaptive
  private streak=0
  private next?:{iteration:number;preset:Difficulty}
  private generation=0
  private ownEdit=false
  private internal<T>(operation:()=>T):T{
    this.ownEdit=true
    try{return operation()}finally{this.ownEdit=false}
  }
  private ownsRecording=false
  private recording?:Recording
  private returning?:{song?:MidiSong;name:string;config:Practice;speed:number;transpose:number;position:number}
  private writes=new Set<Promise<void>>()
  settled=()=>Promise.all([...this.writes])
  private failed=new Map<string,Result>()
  constructor(readonly transport:MidiTransport,readonly learning:LearningEngine,readonly audio:PianoEngine,
    readonly recorder:MidiRecorder,private save:Save=saveSession){}
  getSnapshot=()=>this.state
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn)}}
  private publish(change:Partial<Snapshot>){this.state={...this.state,...change};this.listeners.forEach(fn=>fn())}
  connect(){
    if(this.disconnect)return
    const subs=[this.audio.onManual(this.attack),this.transport.subscribe(this.tick),
      this.transport.onEdit(()=>{if(!this.ownEdit)this.abort()}),this.learning.onWait(this.waitAction)]
    this.disconnect=()=>subs.forEach(off=>off())
  }
  dispose(){this.abort();this.disconnect?.();this.disconnect=undefined}
  private store(result:Result){
    const write=this.save(result).catch(()=>{this.failed.set(result.id,result);this.publish({failed:this.failed.size})})
    this.writes.add(write)
    void write.finally(()=>this.writes.delete(write))
  }
  async retrySave(){for(const [id,r] of this.failed){try{await this.save(r);this.failed.delete(id)}catch{break}}
    this.publish({failed:this.failed.size})}
  dismiss(){this.publish({result:undefined,live:undefined})}
  private newPass(activity:Activity,preset:Difficulty,i:number){
    const song=this.transport.getSong()!,t=this.transport.getSnapshot(),config={...this.learning.getSnapshot().config}
    const a=this.plan?.a??0,b=this.plan?.b??song.duration,groups=this.learning.getGroups()
    const score=new ScoreRun(groups,a,b,preset,!this.plan)
    const wait=config.mode==='wait'?{groups:score.groupCount,
      completed:0,skipped:0,wrong:0,retries:0,pitches:0,responseMs:0}:null
    this.pass={id:crypto.randomUUID(),started:new Date().toISOString(),from:this.audio.now(),activity,config,
      score,wait,seen:new Set(),song,name:t.name,speed:t.speed,transpose:t.transpose,iteration:i,loop:this.plan}
    this.ownsRecording=this.recorder.getSnapshot().state!=='recording'
    if(this.ownsRecording)this.recorder.start()
    this.publish({running:true,result:undefined,iteration:i})
    this.live()
  }
  async begin(activity:Activity,preset:Difficulty,plan:LoopPlan|null,adaptive:Adaptive){
    const song=this.transport.getSong()
    if(!song?.fingerprint || this.state.preparing || this.returning)return
    if(plan && !(plan.a>=0 && plan.b-plan.a>=.249999 && plan.b<=song.duration && Number.isInteger(plan.repeats) && plan.repeats>=0))throw Error('range')
    this.transport.stop()
    const generation=this.generation
    this.publish({preparing:true,reason:undefined})
    try{
      await this.audio.unlock()
      if(this.generation!==generation || this.transport.getSong()!==song)return
      const mode=this.learning.getSnapshot().config.mode
      if(activity==='game')await this.internal(()=>this.learning.configure({mode:'falling'}))
      else if(!isLesson(mode))await this.internal(()=>this.learning.configure({mode:'guided'}))
      if(this.generation!==generation)return
      this.plan=activity==='practice' && plan?{...plan}:null
      this.adapt={...adaptive};this.streak=0
      if(this.plan && adaptive.enabled){
        const speed=this.transport.getSnapshot().speed
        if(speed<adaptive.min || speed>adaptive.max)await this.internal(()=>this.transport.setSpeed(Math.max(adaptive.min,Math.min(adaptive.max,speed))))
      }
      if(this.generation!==generation)return
      await this.internal(()=>this.transport.seek(this.plan?.a??0))
      if(this.generation!==generation || this.transport.getSong()!==song)return
      this.newPass(activity,preset,1)
      if(this.plan)this.transport.setCycle({...this.plan,boundary:this.boundary})
      else this.transport.setEndWindow(()=>{
        const p=this.pass
        return p && !p.wait && p.score.lastOnset!==undefined ? this.transport.audioAt(p.score.lastOnset)+windows[preset][2]/1000 : -Infinity
      })
      await this.transport.play()
    }finally{this.publish({preparing:false})}
  }
  private live(){
    const p=this.pass
    if(p)this.publish({live:{counts:{...p.score.stats},...p.score.metrics(),last:p.score.last,wait:p.wait?{...p.wait}:null}})
  }
  private attack=(e:ManualEvent)=>{
    const p=this.pass
    if(!p || p.wait || e.type!=='on' || e.midi===undefined || !/^(key:Key[A-Z]|pointer:\d+)$/.test(e.source??'') ||
       this.transport.getSnapshot().state!=='playing' || !this.audio.isRunning())return
    const position=this.transport.songAt(e.time)
    if(p.loop && position>=p.loop.b)return
    p.score.attack(e.midi,position,p.speed);this.live()
  }
  private waitAction=(kind:'hit'|'wrong'|'retry'|'completed'|'skipped',group:Group,pitch?:number)=>{
    const p=this.pass,w=p?.wait
    if(!p || !w)return
    if(kind==='wrong')w.wrong++
    if(kind==='retry')w.retries++
    if(kind==='hit'){p.seen.add(group.id+'/'+pitch);w.pitches=p.seen.size}
    if(kind==='skipped')w.skipped++
    if(kind==='completed'){w.completed++;w.responseMs+=1000*Math.max(0,this.audio.now()-(p.waitStart??this.audio.now()))}
    if(kind==='completed'||kind==='skipped')p.waitStart=undefined
    this.live()
  }
  private tick=()=>{
    const {state}=this.transport.getSnapshot()
    if(this.returning){if(state==='ended'||state==='error')void this.returnFromReplay();return}
    if(this.next && state==='error'){this.abort();return}
    if(this.next && state==='playing'){
      const round=this.next;this.next=undefined;this.newPass('practice',round.preset,round.iteration)
    }
    const p=this.pass
    if(!p)return
    if(state==='waiting' && p.wait && p.waitStart===undefined)p.waitStart=this.audio.now()
    if(state==='playing' && !p.wait && p.score.expire(this.transport.songAt(this.audio.now()),p.speed))this.live()
    if(state==='ended')this.finish('completed')
    if(state==='error')this.abort()
  }
  private finish(status:'completed'|'aborted'){
    const p=this.pass
    if(!p)return
    this.pass=undefined
    if(status==='completed' && !p.wait)p.score.finish()
    if(this.ownsRecording)this.recorder.stop()
    this.ownsRecording=false
    const rec=this.recorder.getRecording()
    this.recording={duration:rec.duration,events:rec.events.slice()}
    const {score,accuracy,meanAbsMs}=p.score.metrics()
    const result:Result={id:p.id,started:p.started,algorithm:'timing-1',fingerprint:p.song.fingerprint!,name:p.name,
      config:p.config,activity:p.activity,preset:p.score.preset,speed:p.speed,transpose:p.transpose,
      status,range:p.loop?[p.loop.a,p.loop.b]:null,iteration:p.iteration,duration:p.song.duration,
      elapsed:Math.max(0,this.audio.now()-p.from),counts:{...p.score.stats},score,accuracy:p.wait?null:accuracy,
      rank:!p.wait && !p.loop && status==='completed' && p.activity==='game'?rank(accuracy):null,
      meanAbsMs,wait:p.wait,bins:p.wait?[]:p.score.bins,weak:[...p.score.weak].sort((a,b)=>b[1]-a[1])}
    this.transport.setEndWindow()
    this.publish({running:false,live:undefined,result})
    this.store(result)
    return result
  }
  private boundary=()=>{
    const result=this.finish('completed'),plan=this.plan
    if(!result || !plan || (plan.repeats && result.iteration>=plan.repeats))return null
    let speed=result.speed
    if(this.adapt.enabled && !result.wait && result.counts.total){
      const next=adaptiveSpeed(speed,result.accuracy,this.streak,this.adapt.min,this.adapt.max)
      this.streak=next.streak
      if(next.speed!==speed)this.publish({reason:next.speed>speed?'up':'down'})
      speed=next.speed
    }
    this.next={iteration:result.iteration+1,preset:result.preset}
    return speed
  }
  abort=()=>{
    this.generation++
    if(!this.pass && !this.next)return
    this.next=undefined;this.transport.setCycle();this.finish('aborted')
  }
  getRecording(){return this.state.result && this.recording?this.recording:this.recorder.getRecording()}
  async replay(){
    if(this.returning || this.pass || this.state.preparing)return
    const rec=this.getRecording()
    if(!rec.events.some(e=>e.type==='on') || this.recorder.getSnapshot().state==='recording')return
    const song=parseMidi(exportRecording(rec)),t=this.transport.getSnapshot()
    const original=this.returning={song:this.transport.getSong(),name:t.name,config:{...this.learning.getSnapshot().config},speed:t.speed,
      transpose:t.transpose,position:this.transport.position()}
    this.publish({replaying:true})
    this.transport.stop()
    await this.learning.configure({mode:'auto'})
    if(this.returning!==original)return
    this.transport.load(song,'Replay.mid')
    await this.transport.setSpeed(1)
    if(this.returning!==original)return
    await this.transport.setTranspose(0)
    if(this.returning)await this.transport.play()
  }
  async returnFromReplay(){
    const orig=this.returning
    if(!orig)return
    this.returning=undefined;this.transport.stop()
    if(orig.song)this.transport.load(orig.song,orig.name)
    else this.transport.clearSong()
    await this.transport.setSpeed(orig.speed);await this.transport.setTranspose(orig.transpose)
    await this.learning.configure(orig.config);await this.transport.seek(orig.position)
    this.publish({replaying:false})
  }
}
