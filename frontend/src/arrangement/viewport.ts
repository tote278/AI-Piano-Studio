import type {EditNote} from './engine'

type Lane={notes:EditNote[];ends:number[]}
function firstBeyond(length:number,predicate:(i:number)=>boolean){
  let lo=0,hi=length
  while(lo<hi){
    const mid=(lo+hi)>>>1
    if(predicate(mid))hi=mid
    else lo=mid+1
  }
  return lo
}

export class RollIndex {
  private lanes=new Map<number,Lane>()
  readonly byId=new Map<string,EditNote>()
  constructor(notes:readonly EditNote[]){
    for(const n of notes){
      this.byId.set(n.id,n)
      if(n.pitch<21||n.pitch>108)continue
      const lane=this.lanes.get(n.pitch)??{notes:[],ends:[]}
      lane.notes.push(n)
      this.lanes.set(n.pitch,lane)
    }
    for(const lane of this.lanes.values()){
      lane.notes.sort((a,b)=>a.tick-b.tick)
      let max=0
      lane.ends=lane.notes.map(n=>max=Math.max(max,n.endTick))
    }
  }
  visible(left:number,right:number,low:number,high:number){
    const found:EditNote[]=[]
    for(let pitch=Math.max(21,low);pitch<=Math.min(108,high);pitch++){
      const lane=this.lanes.get(pitch)
      if(!lane)continue
      const start=firstBeyond(lane.ends.length,i=>lane.ends[i]>left)
      for(let i=start;i<lane.notes.length&&lane.notes[i].tick<right;i++){
        if(lane.notes[i].endTick>left)found.push(lane.notes[i])
      }
    }
    return found
  }
}
