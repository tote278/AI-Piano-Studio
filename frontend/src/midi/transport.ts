import type {MidiSong,MidiNote} from './types'
import {TempoMap} from './tempoMap'
export interface PlaybackEngine {
  now():number;isRunning():boolean;prepare(midis:number[]):Promise<void>;refresh():void
  scheduleNote(scope:string,id:string,pitch:number,velocity:number,start:number,end:number,keyEnd:number,channel?:number):void
  cancelScope(scope:string):void
}
export type ResetReason = 'load' | 'seek' | 'stop' | 'transpose' | 'settings' | 'replay' | 'loop'
export interface PracticePolicy {
  enabled(): boolean
  barrier(): number
  audible(note: MidiNote): boolean
  reset(position: number, reason: ResetReason): void
}
export type TransportState='empty'|'ready'|'preparing'|'playing'|'waiting'|'paused'|'ended'|'error'
export type TransportSnapshot={state:TransportState;position:number;duration:number;name:string;speed:number;transpose:number;tracks:number;notes:number;skipped:number;bpm:number;warnings:number}
export class MidiTransport {
  private practice?: PracticePolicy
  private ends: number[] = []
  private pitches: number[] = []
  setPracticePolicy(policy?: PracticePolicy) { this.practice = policy }
  private cycle?: {a:number;b:number;boundary:()=>number|null}
  private commands=new Set<()=>void>()
  onEdit=(fn:()=>void)=>{this.commands.add(fn);return()=>{this.commands.delete(fn)}}
  private editing(){for(const fn of this.commands)fn()}
  setCycle(cycle?:{a:number;b:number;boundary:()=>number|null}){
    if(cycle && !(cycle.a>=0 && cycle.b-cycle.a>=0.249999 && cycle.b<=this.snapshot.duration))throw Error('Invalid loop')
    this.cycle=cycle
  }
  // Score windows and native sample scheduling use the same affine clock.
  songAt=(audio:number)=>this.basePosition+(audio-this.baseTime)*this.snapshot.speed
  audioAt=(song:number)=>this.baseTime+(song-this.basePosition)/this.snapshot.speed
  private endWindow?:()=>number
  setEndWindow(fn?:()=>number){this.endWindow=fn}
  private limit(){return Math.min(this.practice?.barrier()??Infinity,this.cycle?.b??Infinity)}
  clearSong(){
    this.stop();this.song=undefined;this.songId++;this.map=undefined;this.ends=[];this.pitches=[]
    this.publish({state:'empty',position:0,duration:0,name:'',tracks:0,notes:0,skipped:0,warnings:0},'load')
  }
  private songId = 0
  getSongId = () => this.songId
  private song?:MidiSong
  private map?:TempoMap
  private listeners=new Set<()=>void>()
  private snapshot:TransportSnapshot={state:'empty',position:0,duration:0,name:'',speed:1,transpose:0,tracks:0,notes:0,skipped:0,bpm:120,warnings:0}
  private revision=0
  private session=''
  private serial=0
  private cursor=0
  private basePosition=0
  private baseTime=0
  private lastPump=0
  private timer:ReturnType<typeof setInterval>|undefined
  private lead:number
  private horizon:number
  constructor(private engine:PlaybackEngine,private options:{auto?:boolean;lead?:number;horizon?:number}={}){
    this.lead=options.lead??0.04;this.horizon=options.horizon??0.1
  }
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn)}}
  getSnapshot=()=>this.snapshot
  getSong=()=>this.song
  private publish(patch:Partial<TransportSnapshot>={}, reset?: ResetReason){
    if (patch.position !== undefined) patch.bpm = this.map?.bpm(patch.position) ?? 120
    this.snapshot={...this.snapshot,...patch}
    if(reset) this.practice?.reset(this.snapshot.position,reset)
    this.listeners.forEach(fn=>fn())
  }
  position=()=>this.snapshot.state==='playing'?Math.min(this.limit(),this.snapshot.duration,Math.max(this.basePosition,this.basePosition+(this.engine.now()-this.baseTime)*this.snapshot.speed)):this.snapshot.position
  private cancel(){this.revision++;if(this.timer)clearInterval(this.timer);this.timer=undefined;if(this.session){const scope=this.session;this.session='';this.engine.cancelScope(scope)}}
  load(song:MidiSong,name:string){
    this.editing();this.cycle=undefined
    this.songId++
    this.cancel();this.song=song;this.map=new TempoMap(song.ppq,song.tempos)
    let latest = 0
    this.ends = song.notes.map(n => latest = Math.max(latest,n.end))
    this.pitches = [...new Set(song.notes.filter(n => n.channel !== 9).map(n => n.pitch))]
    this.publish({state:'ready',name,position:0,duration:song.duration,tracks:song.tracks.length,notes:song.notes.length,warnings:song.warnings.length},'load')
    this.countSkipped()
  }
  private playable(n:MidiNote){const p=n.pitch+this.snapshot.transpose;return n.channel!==9&&p>=21&&p<=108}
  private countSkipped(){this.publish({skipped:this.song?.notes.filter(n=>!this.playable(n)).length??0})}
  async play(){
    if (this.snapshot.state === 'waiting') return
    return this.start(true)
  }
  async continueWait(){
    if (this.snapshot.state !== 'waiting' || this.limit() <= this.snapshot.position) return
    return this.start(false)
  }
  private async start(replay: boolean){
    if(!this.song||this.snapshot.state==='playing'||this.practice?.enabled()===false)return
    if(replay && this.snapshot.position>=this.song.duration && (this.snapshot.state==='ended' || this.limit()!==this.snapshot.position))this.publish({position:0},'replay')
    this.cancel();const revision=this.revision
    this.publish({state:'preparing'})
    const transpose=this.snapshot.transpose
    try{
      await this.engine.prepare(this.pitches.map(p=>p+transpose).filter(p=>p>=21&&p<=108))
      if(revision!==this.revision)return
      if(!this.engine.isRunning())throw Error('context suspended')
      this.session=`playback:${++this.serial}`
      this.basePosition=this.snapshot.position;this.baseTime=this.engine.now()+this.lead;this.cursor=0
      this.lastPump=this.engine.now()
      this.publish({state:'playing'})
      // Boundary policy: reconstruct starts strictly before target; future queue
      // owns starts >= target, so an exact-boundary note cannot fire twice.
      // Prefix maxima let resume skip notes already silent before this position.
      let lo=0, hi=this.ends.length
      while(lo<hi){const mid=(lo+hi)>>>1;if(this.ends[mid]<=this.basePosition)lo=mid+1;else hi=mid}
      this.cursor=lo
      while(this.cursor<this.song.notes.length&&this.song.notes[this.cursor].start<this.basePosition){
        const note=this.song.notes[this.cursor++]
        if(note.end>this.basePosition)this.schedule(note,true)
      }
      this.pump()
      if(this.options.auto!==false && this.getSnapshot().state==='playing')this.timer=setInterval(this.pump,25)
    }catch{if(revision===this.revision)this.publish({state:'error'})}
  }
  private schedule(note:MidiNote,restore=false){
    const limit=this.limit()
    if(!this.playable(note) || this.practice?.audible(note)===false || this.basePosition>=limit)return
    const {speed,transpose}=this.snapshot
    const at=(time:number)=>this.baseTime+(time-this.basePosition)/speed
    const start=restore?this.baseTime:Math.max(this.engine.now(),at(note.start))
    this.engine.scheduleNote(this.session,note.id,note.pitch+transpose,note.velocity/127,start,Math.max(start,at(Math.min(limit,note.end))),Math.max(start,at(Math.min(limit,note.keyEnd))),note.channel)
  }
  pump=()=>{
    if(this.snapshot.state!=='playing'||!this.song)return
    if(!this.engine.isRunning()){this.pause();return}
    const barrier=this.limit(),cycle=this.cycle
    if(cycle && barrier===cycle.b && this.position()>=cycle.b){
      this.cancel()
      this.publish({state:'paused',position:cycle.b})
      const speed=cycle.boundary()
      if(speed===null){this.cycle=undefined;this.publish({state:'ended',position:cycle.b});return}
      this.publish({speed,position:cycle.a},'loop')
      void this.start(false)
      return
    }
    if(Number.isFinite(barrier) && this.position()>=barrier){
      this.cancel()
      this.publish({position:barrier,state:'waiting'})
      return
    }
    if(this.engine.now()-this.lastPump>this.horizon){this.pause();return}
    this.lastPump=this.engine.now()
    const position=this.position(),until=this.basePosition+(this.engine.now()+this.horizon-this.baseTime)*this.snapshot.speed
    try{
      while(this.cursor<this.song.notes.length&&this.song.notes[this.cursor].start<=until && this.song.notes[this.cursor].start<barrier){
        const n=this.song.notes[this.cursor++]
        if(n.end>=position)this.schedule(n)
      }
      this.engine.refresh()
      this.publish({position})
      if(position>=this.song.duration && this.engine.now()>=(this.endWindow?.()??-Infinity)){if(this.timer)clearInterval(this.timer);this.timer=undefined;this.publish({state:'ended'})}
    }catch{this.cancel();this.publish({state:'error',position})}
  }
  pause(){if(!this.song)return;const position=this.position();this.editing();this.cancel();this.publish({position,state:'paused'})}
  stop(){this.editing();this.cancel();this.publish({position:0,state:this.song?'ready':'empty'},'stop')}
  async seek(position:number){
    if(!this.song)return
    const resume=this.active();this.editing()
    this.cancel();this.publish({position:Math.max(0,Math.min(this.song.duration,position)),state:'paused'},'seek')
    if(resume)await this.start(false)
  }
  private active(){return ['playing','preparing','waiting'].includes(this.snapshot.state)}
  async reconfigure(update:()=>void, reset=true){
    const resume=this.active(),position=this.position()
    this.editing();this.cancel()
    update()
    const state=resume ? 'paused' : this.snapshot.state
    this.publish({position,state},reset?'settings':undefined)
    if(resume && this.practice?.enabled()!==false)await this.start(false)
  }
  private async change(patch:Partial<TransportSnapshot>){
    const position=this.position(),resume=this.active()
    this.editing();this.cancel();this.publish({...patch,position,state:this.song?'paused':'empty'},patch.transpose!==undefined?'transpose':undefined);if(patch.transpose!==undefined)this.countSkipped()
    if(resume)await this.start(false)
  }
  setSpeed(value:number){return this.change({speed:Math.max(0.1,Math.min(2,Number.isFinite(value)?value:1))})}
  setTranspose(value:number){return this.change({transpose:Math.max(-24,Math.min(24,Math.round(Number.isFinite(value)?value:0)))})}
  dispose(){this.cancel();this.listeners.clear()}
}
