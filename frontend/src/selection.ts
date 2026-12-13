export class KeySelection {
  private listeners = new Set<()=>void>()
  constructor(private midi:number) {}
  getSnapshot=()=>this.midi
  subscribe=(fn:()=>void)=>{this.listeners.add(fn);return()=>{this.listeners.delete(fn)}}
  select=(midi:number)=>{
    if(this.midi===midi)return
    this.midi=midi
    this.listeners.forEach(fn=>fn())
  }
}
