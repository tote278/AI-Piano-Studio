import type {MidiEvent, MidiNote, MidiSong} from '../midi/types'
import {TempoMap} from '../midi/tempoMap'

export type EditNote = Pick<MidiNote,'id'|'track'|'channel'|'pitch'|'velocity'|'tick'|'endTick'>
export type Division = 4|8|16|32
export type Quantization = {division:Division; strength:number; onset:boolean; duration:boolean; bpm?:number}
export const byTime = (a:EditNote,b:EditNote) => a.tick-b.tick || a.track-b.track || a.channel-b.channel || a.pitch-b.pitch || a.id.localeCompare(b.id)
export function initialNotes(song:MidiSong): EditNote[] {
  return song.notes.map(({id,track,channel,pitch,velocity,tick,endTick})=>({id,track,channel,pitch,velocity,tick,endTick}))
}

function writeVlq(target:number[],value:number) {
  if(!Number.isInteger(value)||value<0||value>0x0fffffff) throw Error('limit')
  const digits=[value%128]
  for(value=Math.floor(value/128);value>0;value=Math.floor(value/128)) digits.push((value%128)|128)
  while(digits.length) target.push(digits.pop()!)
}
function pushEvent(bytes:number[],event:MidiEvent) {
  const {type,channel,data,meta}=event
  if(type==='meta'||type==='tempo') {
    bytes.push(255,meta!)
    writeVlq(bytes,data.length)
  } else if(type==='sysex') {
    bytes.push(240+channel)
    writeVlq(bytes,data.length)
  } else bytes.push(type==='channel'?meta!:(type==='cc'?176:type==='on'?144:128)+channel)
  for(const b of data) bytes.push(b)
}
function validateNotes(song:MidiSong,notes:readonly EditNote[],original:Map<string,MidiNote>) {
  if(!notes.length) throw Error('empty')
  if(notes.length>100000) throw Error('limit')
  const active=new Map<number,{end:number;changedEnd:number}>()
  const ids=new Set<string>()
  for(const n of [...notes].sort(byTime)) {
    const source=original.get(n.id)
    const same=source && n.tick===source.tick && n.endTick===source.endTick && n.pitch===source.pitch && n.track===source.track && n.channel===source.channel
    if(ids.has(n.id)||!Number.isInteger(n.pitch)||n.pitch<0||n.pitch>127||
      (!same&&(n.pitch<21||n.pitch>108))||!Number.isInteger(n.tick)||n.tick<0||
      !Number.isInteger(n.endTick)||n.endTick>(2**28-1)||n.endTick<n.tick||(!same&&n.endTick===n.tick)||
      !Number.isInteger(n.track)||n.track<0||n.track>=song.tracks.length||
      !Number.isInteger(n.channel)||n.channel<0||n.channel>15||
      !Number.isInteger(n.velocity)||n.velocity<1||n.velocity>127) throw Error('invalidNote')
    ids.add(n.id)
    const key=(n.track*16+n.channel)*128+n.pitch
    const gates=active.get(key)??{end:-1,changedEnd:-1}
    if((same?gates.changedEnd:gates.end)>n.tick) throw Error('noteConflict')
    gates.end=Math.max(gates.end,n.endTick)
    if(!same) gates.changedEnd=Math.max(gates.changedEnd,n.endTick)
    active.set(key,gates)
  }
}

/** Rewrite only note endpoints. Keep controller/meta/sysex order, raw data, PPQ and individual track tails. */
export function exportEdited(song:MidiSong,notes:readonly EditNote[],sourceFingerprint=song.fingerprint??'',variant=''):Uint8Array {
  const original=new Map(song.notes.map(n=>[n.id,n]))
  validateNotes(song,notes,original)
  const tracks=song.tracks.map(()=>[] as MidiEvent[])
  const pending=new Map<string,{notes:MidiEvent[];next:number}>()
  const ends=new Map<string,MidiEvent>()
  const starts=new Map<string,MidiEvent>()
  for(const e of song.events) {
    if(e.type==='on'||e.type==='off') {
      const key=e.track+':'+e.channel+':'+e.data[0]
      const queue=pending.get(key)
      if(e.type==='on') {
        starts.set(e.track+':'+e.order,e)
        if(queue) queue.notes.push(e)
        else pending.set(key,{notes:[e],next:0})
      } else if(queue) {
        const start=queue.notes[queue.next++]
        ends.set(start.track+':'+start.order,e)
        if(queue.next===queue.notes.length) pending.delete(key)
      }
    } else if(e.type!=='meta'||e.meta!==47) tracks[e.track].push(e)
  }
  // A derived SMF remains independently identifiable even when the playable score is identical.
  tracks[0].push({tick:0,order:-2,track:0,channel:15,type:'meta',meta:1,data:[...new TextEncoder().encode('AI Piano Studio / Arrangement / '+sourceFingerprint+(variant?' / '+variant:''))]})
  for(const n of notes) {
    const originalNote=original.get(n.id)
    const start=starts.get(n.id)
    const off=ends.get(n.id)
    const onOrder=originalNote?.tick===n.tick?start?.order??Number.MAX_SAFE_INTEGER:Number.MAX_SAFE_INTEGER
    const offOrder=off?.tick===n.endTick?off.order:-1
    tracks[n.track].push({track:n.track,channel:n.channel,tick:n.tick,type:'on',order:onOrder,data:[n.pitch,n.velocity]},
      {track:n.track,channel:n.channel,tick:n.endTick,type:'off',order:offOrder,data:[n.pitch,off?.data[1]??0]})
  }
  const bytes=[77,84,104,100,0,0,0,6,0,song.format,tracks.length>>8,tracks.length&255,song.ppq>>8,song.ppq&255]
  for(const [i,events] of tracks.entries()) {
    events.sort((a,b)=>a.tick-b.tick||a.order-b.order)
    const data:number[]=[]
    let last=0
    for(const event of events) {
      writeVlq(data,event.tick-last);pushEvent(data,event);last=event.tick
    }
    writeVlq(data,Math.max(0,song.tracks[i].endTick-last))
    data.push(255,47,0)
    bytes.push(77,84,114,107,data.length>>>24,data.length>>>16&255,data.length>>>8&255,data.length&255)
    for(const b of data) bytes.push(b)
    if(bytes.length>8*1024*1024) throw Error('limit')
  }
  return Uint8Array.from(bytes)
}

/** An explicit BPM defines an editing grid in seconds. The underlying tempo events are immutable. */
function grid(song:MidiSong,division:Division,bpm?:number) {
  const map=new TempoMap(song.ppq,song.tempos)
  const step=bpm?240/(bpm*division):song.ppq*4/division
  return {step,position:(tick:number)=>bpm?map.toSeconds(tick):tick,tick:(position:number)=>bpm?map.toTick(position):position}
}
export function snapTick(song:MidiSong,tick:number,division:Division,bpm?:number) {
  const g=grid(song,division,bpm)
  return Math.max(0,Math.round(g.tick(Math.round(g.position(tick)/g.step)*g.step)))
}
export function quantize(song:MidiSong,notes:readonly EditNote[],ids:ReadonlySet<string>,cfg:Quantization):EditNote[] {
  const g=grid(song,cfg.division,cfg.bpm)
  const mix=Math.max(0,Math.min(100,cfg.strength))/100
  const blend=(v:number,target:number)=>v+mix*(target-v)
  return notes.map(n=>{
    if(!ids.has(n.id)||!mix) return n
    const a=g.position(n.tick),length=g.position(n.endTick)-a
    const start=cfg.onset?blend(a,Math.round(a/g.step)*g.step):a
    const duration=cfg.duration?blend(length,Math.max(g.step,Math.round(length/g.step)*g.step)):length
    const tick=Math.round(g.tick(start))
    const endTick=cfg.duration?Math.max(tick+1,Math.round(g.tick(start+duration))):tick+n.endTick-n.tick
    return {...n,tick,endTick}
  })
}

export function analyze(song:MidiSong,notes:readonly EditNote[]) {
  const map=new TempoMap(song.ppq,song.tempos)
  const ordered=[...notes].sort(byTime)
  let minPitch=Infinity,maxPitch=-Infinity,octaveChanges=0,leaps=0,repeatHz=0,chordSize=0,polyphony=0,active=0,lastAttack=-1,chord=0
  const changes=new Map<number,number>()
  const previous=new Map<number,number>()
  let lastPitch:number|undefined,duration=0
  for(const n of ordered) {
    if(n.tick!==lastAttack){chord=0;lastAttack=n.tick}
    chordSize=Math.max(chordSize,++chord)
    minPitch=Math.min(minPitch,n.pitch);maxPitch=Math.max(maxPitch,n.pitch)
    if(lastPitch!==undefined){
      leaps+=Math.abs(lastPitch-n.pitch)
      if(Math.floor(lastPitch/12)!==Math.floor(n.pitch/12))octaveChanges++
    }
    const t=map.toSeconds(n.tick),old=previous.get(n.pitch)
    if(old!==undefined&&old<t) repeatHz=Math.max(repeatHz,1/(t-old))
    lastPitch=n.pitch;previous.set(n.pitch,t);duration=Math.max(duration,map.toSeconds(n.endTick))
    changes.set(n.tick,(changes.get(n.tick)??0)+1)
    changes.set(n.endTick,(changes.get(n.endTick)??0)-1)
  }
  for(const [,delta] of [...changes].sort((a,b)=>a[0]-b[0])) {active+=delta;polyphony=Math.max(polyphony,active)}
  return {count:notes.length,notesPerSecond:duration?notes.length/duration:0,polyphony,pitchSpan:notes.length?maxPitch-minPitch:0,
    minPitch:notes.length?minPitch:0,maxPitch:notes.length?maxPitch:0,chordSize,octaveChanges,meanLeap:notes.length>1?leaps/(notes.length-1):0,repeatHz}
}
