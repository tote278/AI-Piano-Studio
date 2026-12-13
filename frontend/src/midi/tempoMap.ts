/** Segments are continuous at boundaries; the last event at a tick wins. */
export class TempoMap {
  private segments: {tick:number; seconds:number; microseconds:number}[] = []
  constructor(private ppq: number, events: {tick:number;microseconds:number}[]) {
    const merged = new Map([[0,500000]])
    for (const event of events) merged.set(event.tick,event.microseconds)
    let tick=0, seconds=0, tempo=500000
    for (const [next,value] of [...merged].sort((a,b)=>a[0]-b[0])) {
      seconds += (next-tick)*tempo/1e6/ppq
      this.segments.push({tick:next,seconds,microseconds:value})
      tick=next; tempo=value
    }
  }
  private segment(value: number, key: 'tick'|'seconds') {
    let lo=0,hi=this.segments.length
    while (lo+1<hi) { const mid=(lo+hi)>>1; if(this.segments[mid][key]<=value)lo=mid;else hi=mid }
    return this.segments[lo]
  }
  toSeconds(tick: number) { const s=this.segment(tick,'tick');return s.seconds+(tick-s.tick)*s.microseconds/1e6/this.ppq }
  toTick(seconds: number) { const s=this.segment(seconds,'seconds');return s.tick+(seconds-s.seconds)*1e6*this.ppq/s.microseconds }
  bpm(seconds: number) { return 60e6/this.segment(seconds,'seconds').microseconds }
}
