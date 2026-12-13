import {lowerBound,type Group} from '../learning/lesson'

export const windows={beginner:[80,150,240],normal:[50,100,180],expert:[30,65,120]} as const
export type Difficulty=keyof typeof windows
export type Hit='perfect'|'good'|'fair'
export type Verdict=Hit|'wrong'|'miss'
export const points={perfect:100,good:75,fair:40,wrong:0,miss:0}
export function grade(error:number,preset:Difficulty):Hit|null {
  const [p,g,f]=windows[preset], ms=Math.abs(error)
  return ms<=p?'perfect':ms<=g?'good':ms<=f?'fair':null
}
export function rank(accuracy:number|null){
  if(accuracy===null)return null
  return accuracy>=95?'S':accuracy>=85?'A':accuracy>=75?'B':accuracy>=60?'C':'D'
}
export function adaptiveSpeed(speed:number,accuracy:number|null,streak:number,min:number,max:number){
  const next=accuracy!==null && accuracy>=95?streak+1:0
  const step=accuracy!==null && accuracy<70?-.05:next>=2?.05:0
  return {speed:Math.max(min,Math.min(max,Math.round((speed+step)*100)/100)),streak:step?0:next}
}
export function counters(){
  return {total:0,perfect:0,good:0,fair:0,miss:0,wrong:0,combo:0,maxCombo:0,early:0,late:0,absMs:0}
}
export type Counts=ReturnType<typeof counters>
export function metrics(s:Counts){
  const hits=s.perfect+s.good+s.fair, judged=hits+s.miss+s.wrong
  const score=100*s.perfect+75*s.good+40*s.fair
  return {score,accuracy:judged?score/judged:null,meanAbsMs:hits?s.absMs/hits:null}
}
export type Bucket={a:number;b:number;judged:number;points:number;hits:number;signedMs:number}
type Target={time:number;pitch:number;done:boolean}
export class ScoreRun {
  readonly stats=counters()
  readonly bins:Bucket[]
  readonly groupCount:number
  readonly weak=new Map<number,number>()
  private targets:Target[]=[]
  private lanes=new Map<number,Target[]>()
  private cursor=0
  last?:{kind:Verdict;pitch:number;error:number|null}
  constructor(groups:readonly Group[],readonly a:number,readonly b:number,readonly preset:Difficulty, includeEnd=false){
    this.bins=Array.from({length:8},(_,i)=>({a:a+(b-a)*i/8,b:a+(b-a)*(i+1)/8,judged:0,points:0,hits:0,signedMs:0}))
    const first=lowerBound(groups,a)
    let count=0
    for(let i=first;i<groups.length;i++){
      const g=groups[i]
      if(includeEnd?g.time>b:g.time>=b)break
      count++
      for(const pitch of g.pitches){
        const target={time:g.time,pitch,done:false}
        this.targets.push(target)
        const lane=this.lanes.get(pitch)
        if(lane)lane.push(target);else this.lanes.set(pitch,[target])
      }
    }
    this.groupCount=count
    this.stats.total=this.targets.length
  }
  metrics(){return metrics(this.stats)}
  get lastOnset(){return this.targets.at(-1)?.time}
  private judge(kind:Verdict,pitch:number,time:number,error:number|null){
    const s=this.stats
    s[kind]++
    if(error!==null){
      s.combo++;s.maxCombo=Math.max(s.maxCombo,s.combo)
      s.absMs+=Math.abs(error)
      if(error<0)s.early++
      if(error>0)s.late++
    }else{
      s.combo=0
      this.weak.set(pitch,(this.weak.get(pitch)??0)+1)
    }
    const i=Math.min(7,Math.max(0,Math.floor((time-this.a)/Math.max(.000001,this.b-this.a)*8)))
    const bin=this.bins[i]
    bin.judged++;bin.points+=points[kind]
    if(error!==null){bin.hits++;bin.signedMs+=error}
    this.last={kind,pitch,error}
  }
  expire(position:number,speed:number){
    const from=position-windows[this.preset][2]*speed/1000
    const before=this.cursor
    while(this.cursor<this.targets.length && this.targets[this.cursor].time<from-1e-9){
      const t=this.targets[this.cursor++]
      if(!t.done){t.done=true;this.judge('miss',t.pitch,t.time,null)}
    }
    return before!==this.cursor
  }
  attack(pitch:number,position:number,speed:number){
    this.expire(position,speed)
    const lane=this.lanes.get(pitch)??[],span=windows[this.preset][2]*speed/1000
    let lo=0,hi=lane.length
    while(lo<hi){const m=(lo+hi)>>>1;if(lane[m].time<position-span-1e-9)lo=m+1;else hi=m}
    let best:Target|undefined, distance=Infinity
    for(let i=lo;i<lane.length && lane[i].time<=position+span+1e-9;i++){
      const t=lane[i],d=Math.abs(position-t.time)
      if(!t.done && d<distance-1e-10){best=t;distance=d}
    }
    if(best){
      const error=Math.round((position-best.time)*1e9/speed)/1e6
      const kind=grade(error,this.preset)
      if(kind){best.done=true;this.judge(kind,pitch,best.time,error);return}
    }
    this.judge('wrong',pitch,position,null)
  }
  finish(){this.expire(Infinity,1)}
}
