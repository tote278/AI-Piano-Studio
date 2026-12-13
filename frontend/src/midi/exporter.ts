import type {Recording} from './recorder'
/** SMF 0, PPQ480, fixed 120 BPM. Distinct concurrent equal-pitch sources
 * use separate melodic channels so reverse-order releases survive FIFO import. */
export function exportRecording(recording:Recording):Uint8Array {
  const vlq=(value:number)=>{const a=[value&127];while((value=Math.floor(value/128)))a.unshift((value&127)|128);return a}
  const u32=(n:number)=>[n>>>24,n>>>16&255,n>>>8&255,n&255]
  const channels=Array.from({length:16},(_,i)=>i).filter(i=>i!==9)
  const active=new Map<string,{pitch:number;channel:number}>()
  const data:number[]=[0,255,81,3,7,161,32]
  let lastTick=0
  const write=(time:number,bytes:number[])=>{const tick=Math.max(lastTick,Math.round(time*960));data.push(...vlq(tick-lastTick),...bytes);lastTick=tick}
  for(const e of recording.events){
    if(e.type==='on'&&e.source&&e.midi!==undefined){
      const channel=channels.find(c=>![...active.values()].some(n=>n.pitch===e.midi&&n.channel===c))
      if(channel===undefined)throw Error('Too many overlapping equal pitches')
      active.set(e.source,{pitch:e.midi,channel})
      write(e.time,[144+channel,e.midi,Math.max(1,Math.min(127,Math.round((e.velocity??0.8)*127)))])
    }else if(e.type==='off'&&e.source){const n=active.get(e.source);if(n){write(e.time,[128+n.channel,n.pitch,0]);active.delete(e.source)}}
    else if(e.type==='pedal')for(const c of channels)write(e.time,[176+c,64,e.down?127:0])
  }
  for(const n of active.values())write(recording.duration,[128+n.channel,n.pitch,0])
  write(recording.duration,[255,47,0])
  return new Uint8Array([77,84,104,100,0,0,0,6,0,0,0,1,1,224,77,84,114,107,...u32(data.length),...data])
}
