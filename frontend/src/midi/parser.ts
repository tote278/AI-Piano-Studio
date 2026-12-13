import { MidiError } from './types'
import type { MidiEvent, MidiNote, MidiSong } from './types'
import { TempoMap } from './tempoMap'

/** Bounded SMF 0/1 parser. Stable event order: tick, track index, within-track order. */
export function parseMidi(bytes: Uint8Array, decodeName = (data: number[]) => new TextDecoder().decode(new Uint8Array(data))): MidiSong {
  if(bytes.length>8*1024*1024)throw new MidiError('limit')
  let pos=0, bound=bytes.length, count=0
  const byte=()=>{if(pos>=bound)throw new MidiError('invalid');return bytes[pos++]}
  const num=(n:number)=>{let v=0;while(n--)v=v*256+byte();return v}
  const text=(n:number)=>{let s='';while(n--)s+=String.fromCharCode(byte());return s}
  const vlq=()=>{let v=0;for(let i=0;i<4;i++){const b=byte();v=v*128+(b&127);if(!(b&128))return v}throw new MidiError('invalid')}
  const dataByte=()=>{const b=byte();if(b>127)throw new MidiError('invalid');return b}
  if(text(4)!=='MThd')throw new MidiError('invalid')
  const length=num(4),headerEnd=pos+length
  if(length<6||headerEnd>bound)throw new MidiError('invalid')
  const format=num(2),trackCount=num(2),ppq=num(2)
  if(format!==0&&format!==1)throw new MidiError('format')
  if(ppq&0x8000)throw new MidiError('smpte')
  if(!ppq||!trackCount||(format===0&&trackCount!==1))throw new MidiError('invalid')
  if(trackCount>256)throw new MidiError('limit')
  pos=headerEnd
  const events: MidiEvent[]=[],tracks: MidiSong['tracks']=[],warnings=new Set<string>()
  while(tracks.length<trackCount){
    const chunk=text(4),size=num(4),end=pos+size
    if(end>bytes.length)throw new MidiError('invalid')
    if(chunk!=='MTrk'){pos=end;warnings.add('unknownChunk');continue}
    bound=end
    let tick=0,running=0,order=0,ended=false,name=''
    const track=tracks.length
    while(pos<end){
      tick+=vlq()
      if(tick>0x0fffffff||++count>200000)throw new MidiError('limit')
      let status=byte()
      if(status<128){if(!running)throw new MidiError('invalid');pos--;status=running}
      const event: MidiEvent={tick,track,order:order++,channel:status&15,type:'channel',data:[]}
      if(status===255){
        running=0;event.meta=byte();const size=vlq()
        if(size>end-pos)throw new MidiError('invalid')
        event.data=Array.from(bytes.subarray(pos,pos+size));pos+=size;event.type='meta'
        if(event.meta===81){if(size!==3||!event.data.some(Boolean))throw new MidiError('invalid');event.type='tempo'}
        else if(event.meta===3)name=decodeName(event.data).slice(0,256)
        if(event.meta===47){if(size!==0||pos!==end)throw new MidiError('invalid');ended=true}
      }else if(status===240||status===247){
        running=0;const size=vlq();if(size>end-pos)throw new MidiError('invalid')
        event.type='sysex';event.data=Array.from(bytes.subarray(pos,pos+size));pos+=size;warnings.add('sysex')
      }else if(status>=128&&status<240){
        running=status
        const kind=status>>4
        event.data=[dataByte()];if(kind!==12&&kind!==13)event.data.push(dataByte())
        event.type=kind===9&&event.data[1]>0?'on':kind===8||kind===9?'off':kind===11?'cc':'channel'
        // Preserve status for later phases; retain unsupported messages, never execute them.
        if(event.type==='channel') {event.meta=status;warnings.add('instrumentOrExpression')}
        if(event.type==='cc'&&event.data[0]!==64)warnings.add('controller')
      }else throw new MidiError('invalid')
      events.push(event)
    }
    if(!ended)throw new MidiError('invalid')
    tracks.push({name,endTick:tick});bound=bytes.length
  }
  if(pos<bytes.length)warnings.add('trailingBytes')
  events.sort((a,b)=>a.tick-b.tick||a.track-b.track||a.order-b.order)
  const endTick=Math.max(...tracks.map(t=>t.endTick))
  const tempos=events.filter(e=>e.type==='tempo').map(e=>({tick:e.tick,microseconds:e.data[0]*65536+e.data[1]*256+e.data[2]}))
  const map=new TempoMap(ppq,tempos),duration=map.toSeconds(endTick)
  if(duration>7200)throw new MidiError('limit')
  const notes: MidiNote[]=[],held=new Map<string,MidiNote[]>(),pedal=new Set<number>(),sustained=new Map<number,MidiNote[]>()
  const release=(n:MidiNote,tick:number)=>{n.endTick=tick;n.soundEndTick=tick;if(pedal.has(n.channel)){const a=sustained.get(n.channel)??[];a.push(n);sustained.set(n.channel,a)}}
  for(const e of events){
    const key=`${e.track}:${e.channel}:${e.data[0]}`
    if(e.type==='on'){
      const n:MidiNote={id:`${e.track}:${e.order}`,track:e.track,channel:e.channel,pitch:e.data[0],velocity:e.data[1],tick:e.tick,endTick,soundEndTick:endTick,start:0,keyEnd:0,end:0}
      notes.push(n);const a=held.get(key)??[];a.push(n);held.set(key,a)
    }else if(e.type==='off'){
      const n=held.get(key)?.shift();if(n)release(n,e.tick);else warnings.add('orphanOff')
    }else if(e.type==='cc'&&e.data[0]===64){
      if(e.data[1]>=64)pedal.add(e.channel)
      else {pedal.delete(e.channel);for(const n of sustained.get(e.channel)??[])n.soundEndTick=e.tick;sustained.delete(e.channel)}
    }
  }
  for(const a of held.values())for(const n of a){release(n,endTick);warnings.add('unclosedNote')}
  for(const a of sustained.values())for(const n of a)n.soundEndTick=endTick
  if(pedal.size)warnings.add('unclosedPedal')
  if(!notes.length)throw new MidiError('empty')
  for(const n of notes){n.start=map.toSeconds(n.tick);n.keyEnd=map.toSeconds(n.endTick);n.end=map.toSeconds(n.soundEndTick)}
  return {format,ppq,tracks,events,notes,duration,endTick,tempos,warnings:[...warnings]}
}
