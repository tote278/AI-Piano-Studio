import type {ManualEvent,PianoEngine} from '../audio/PianoEngine'
export type Recording={events:ManualEvent[];duration:number}
export class MidiRecorder {
  private recording:Recording={events:[],duration:0}
  private startTime=0
  private held=new Map<string,ManualEvent>()
  private pedal=false
  private listeners=new Set<()=>void>()
  private unsubscribe:()=>void
  private snapshot={state:'idle' as 'idle'|'recording'|'ready'|'limit',duration:0,events:0}
  constructor(private engine:Pick<PianoEngine,'now'|'manualState'|'onManual'>){this.unsubscribe=engine.onManual(this.capture)}
  connect(){this.unsubscribe();this.unsubscribe=this.engine.onManual(this.capture)}
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn)}}
  getSnapshot=()=>this.snapshot
  getRecording=()=>this.recording
  private publish(){this.snapshot={...this.snapshot,duration:this.recording.duration,events:this.recording.events.length};this.listeners.forEach(fn=>fn())}
  start(){
    if(this.snapshot.state==='recording')return
    this.recording={events:[],duration:0};this.startTime=this.engine.now();this.held.clear();this.pedal=false
    this.snapshot={state:'recording',duration:0,events:0}
    const initial=this.engine.manualState()
    if(initial.pedal)this.capture({type:'pedal',time:this.startTime,down:true})
    for(const n of initial.notes)this.capture({type:'on',time:this.startTime,...n})
    this.publish()
  }
  private append(event:ManualEvent){this.recording.events.push(event)}
  private capture=(event:ManualEvent)=>{
    if(this.snapshot.state!=='recording')return
    const time=Math.max(0,event.time-this.startTime)
    if(time>7200||this.recording.events.length>100000){this.stop();this.snapshot={...this.snapshot,state:'limit'};this.publish();return}
    if(event.type==='reset'){this.close(time)}
    else if(event.type==='on'&&event.source){this.held.set(event.source,event);this.append({...event,time})}
    else if(event.type==='off'&&event.source){if(this.held.delete(event.source))this.append({...event,time})}
    else if(event.type==='pedal'){this.pedal=event.down===true;this.append({...event,time})}
    this.recording.duration=time;this.publish()
  }
  private close(time:number){
    for(const [source,e] of this.held)this.append({type:'off',source,midi:e.midi,time})
    this.held.clear()
    if(this.pedal)this.append({type:'pedal',down:false,time})
    this.pedal=false
  }
  refresh(){if(this.snapshot.state==='recording'){this.recording.duration=Math.min(7200,this.engine.now()-this.startTime);this.publish();if(this.recording.duration>=7200)this.stop()}}
  stop(){if(this.snapshot.state!=='recording')return;const time=Math.min(7200,Math.max(0,this.engine.now()-this.startTime));this.close(time);this.recording.duration=time;this.snapshot={...this.snapshot,state:'ready'};this.publish()}
  dispose(){this.stop();this.unsubscribe();this.listeners.clear()}
}
