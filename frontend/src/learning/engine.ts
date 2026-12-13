import type {ManualEvent, PianoEngine} from '../audio/PianoEngine'
import type {MidiTransport, PracticePolicy, ResetReason} from '../midi/transport'
import type {MidiNote} from '../midi/types'
import {buildLesson, defaults, isLesson, lowerBound, type Group, type Practice} from './lesson'

type Snapshot = {
  config: Practice
  current?: Group
  next?: Group
  index: number
  total: number
  matched: number[]
  wrong?: number
  early?: boolean
  last?: {tick:number; pitches:number[]; result:'completed'|'skipped'}
}
type ManualSource = Pick<PianoEngine,'onManual'|'isRunning'>
export class LearningEngine implements PracticePolicy {
  private config: Practice = {...defaults}
  private lesson: ReturnType<typeof buildLesson> = {groups:[],targets:new Set()}
  getGroups=():readonly Group[]=>this.lesson.groups
  private waitObservers=new Set<(kind:'hit'|'wrong'|'retry'|'completed'|'skipped',group:Group,pitch?:number)=>void>()
  onWait(fn:(kind:'hit'|'wrong'|'retry'|'completed'|'skipped',group:Group,pitch?:number)=>void){
    this.waitObservers.add(fn);return ()=>{this.waitObservers.delete(fn)}
  }
  private report(kind:'hit'|'wrong'|'retry'|'completed'|'skipped',group:Group,pitch?:number){
    if(this.config.mode==='wait')for(const fn of this.waitObservers)fn(kind,group,pitch)
  }
  private marked: number[] = []
  groupAt(index:number): Readonly<Group> | undefined {return this.lesson.groups[index]}
  private index = 0
  private snapshot: Snapshot = {config:this.config,index:0,total:0,matched:[]}
  private listeners = new Set<()=>void>()
  private disconnect?: ()=>void
  private pending: Promise<void> = Promise.resolve()
  constructor(private transport: MidiTransport, private source: ManualSource) {}
  connect(){
    if(this.disconnect)return
    this.transport.setPracticePolicy(this)
    const manual=this.source.onManual(this.input)
    const midi=this.transport.subscribe(this.advanceGuided)
    this.disconnect=()=>{manual();midi();this.transport.setPracticePolicy(undefined)}
    this.reset(this.transport.position(),'load')
  }
  dispose(){this.disconnect?.();this.disconnect=undefined}
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn)}}
  getSnapshot=()=>this.snapshot
  settled=()=>this.pending
  private publish(patch:Partial<Snapshot>={}){
    this.snapshot={...this.snapshot,config:this.config,current:this.lesson.groups[this.index],
      next:this.lesson.groups[this.index+1],index:this.index,total:this.lesson.groups.length,...patch}
    for(const listener of this.listeners)listener()
  }
  enabled=()=>this.config.mode!=='free'
  barrier=()=>this.config.mode==='wait' ? this.lesson.groups[this.index]?.time ?? Infinity : Infinity
  audible=(n:MidiNote)=>{
    if(!isLesson(this.config.mode))return this.config.mode==='auto'
    return this.lesson.targets.has(n.id)
      ? this.config.mode!=='wait' && this.config.reference
      : this.config.accompaniment
  }
  reset=(position:number,reason:ResetReason)=>{
    if(reason==='load')this.config={...this.config,track:-1}
    if(['load','settings','transpose'].includes(reason)){
      this.lesson=isLesson(this.config.mode)
        ? buildLesson(this.transport.getSong(),this.config,this.transport.getSnapshot().transpose,this.transport.getSongId())
        : {groups:[],targets:new Set()}
    } else {
      for (const i of this.marked) this.lesson.groups[i]={...this.lesson.groups[i],status:'pending'}
    }
    this.marked=[]
    this.index=lowerBound(this.lesson.groups,position)
    this.publish({matched:[],wrong:undefined,last:undefined})
  }
  configure(patch:Partial<Practice>){
    if(Object.entries(patch).every(([k,v])=>this.config[k as keyof Practice]===v))return Promise.resolve()
    if(!isLesson(this.config.mode) && patch.mode===undefined){
      this.config={...this.config,...patch}
      this.publish()
      return Promise.resolve()
    }
    const structural = patch.mode!==undefined || patch.hand!==undefined || patch.track!==undefined || patch.split!==undefined
    return this.transport.reconfigure(()=>{this.config={...this.config,...patch};if(!structural)this.publish()},structural)
  }
  private advanceGuided=()=>{
    const {state,speed}=this.transport.getSnapshot()
    if(!['guided','falling'].includes(this.config.mode) || state!=='playing')return
    const position=this.transport.position(),groups=this.lesson.groups
    // The nearer onset owns the overlap between two 180 ms input windows.
    let index=lowerBound(groups,position)
    const past=groups[index-1], future=groups[index]
    if(past && position-past.time<=0.18*speed && (!future || position-past.time<=future.time-position))index--
    if(index>this.index){this.index=index;this.publish({matched:[],wrong:undefined})}
  }
  private input=(event:ManualEvent)=>{
    if(event.type==='reset' && isLesson(this.config.mode)){
      if(!this.source.isRunning() && ['waiting','playing','preparing'].includes(this.transport.getSnapshot().state))this.transport.pause()
      else if(event.global && this.source.isRunning())this.transport.stop()
      return
    }
    if(event.type!=='on' || event.midi===undefined || !event.source || !/^(key:Key[A-Z]|pointer:\d+)$/.test(event.source) || !this.source.isRunning())return
    const mode=this.config.mode
    if(!isLesson(mode))return
    if(mode==='wait' && this.transport.getSnapshot().state==='playing' && this.transport.position()>=this.barrier())this.transport.pump()
    this.advanceGuided()
    const {state,speed}=this.transport.getSnapshot()
    const current=this.snapshot.current
    if(!current)return
    if(mode==='wait' ? state!=='waiting' : state!=='playing')return
    if(mode!=='wait' && current.time-this.transport.position()>0.18*speed){
      this.publish({wrong:event.midi,early:true})
      return
    }
    if(!current.pitches.includes(event.midi)){this.report('wrong',current,event.midi);this.publish({wrong:event.midi,early:false});return}
    if(this.snapshot.matched.includes(event.midi)){if(this.snapshot.wrong!==undefined)this.publish({wrong:undefined});return}
    this.report('hit',current,event.midi)
    const matched=[...this.snapshot.matched,event.midi]
    if(matched.length===current.pitches.length)this.finish('completed')
    else this.publish({matched,wrong:undefined})
  }
  private finish(result:'completed'|'skipped'){
    const group=this.snapshot.current
    if(!group)return
    this.report(result,group)
    this.lesson.groups[this.index]={...group,status:result}
    this.marked.push(this.index)
    this.index++
    this.publish({matched:[],wrong:undefined,last:{tick:group.tick,pitches:group.pitches,result}})
    if(this.config.mode==='wait')this.pending=this.transport.continueWait()
  }
  skip(){if(this.transport.getSnapshot().state==='waiting')this.finish('skipped')}
  retry(){const g=this.snapshot.current;if(this.transport.getSnapshot().state==='waiting' && g){
    this.report('retry',g);this.publish({matched:[],wrong:undefined,last:undefined})
  }}
}
