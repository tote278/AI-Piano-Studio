import {recognizeChord} from '../midi/chords'
import {TempoMap} from '../midi/tempoMap'
import type {MidiSong} from '../midi/types'
import {DEFAULT_BINDINGS} from '../piano'
import {byTime, type EditNote} from './score'

export {analyze,exportEdited,initialNotes,quantize,snapTick} from './score'
export type {EditNote,Division,Quantization} from './score'

export type ArrangementOptions={
  level:'beginner'|'intermediate'|'advanced';simplify?:boolean;
  melodyTrack?:number;low?:number;high?:number;laptop?:false|1|2;mappedPitches?:number[];
  accompaniment?:'off'|'bass'|'block'|'broken'|'arpeggio'|'ballad';
  harmony?:string;velocity?:number;density?:1|2|3;octave?:number;left?:boolean;right?:boolean;bpm?:number
}
export type ArrangementWarning='mapping'|'ambiguousHarmony'|'conflict'|'tempo'
export type ArrangementResult={notes:EditNote[];shifted:{id:string;from:number;to:number}[];warnings:ArrangementWarning[]}

function onsetGroups(notes:readonly EditNote[],map:TempoMap) {
  const groups:EditNote[][]=[]
  let at=-1
  for(const n of [...notes].sort(byTime)){
    const t=map.toSeconds(n.tick)
    if(!groups.length||t-at>.035){groups.push([]);at=t}
    groups[groups.length-1].push(n)
  }
  return groups
}

/** A strong sustained line near the previous melody pitch outranks an isolated high ornament. */
function melodyLine(song:MidiSong,notes:readonly EditNote[],options:ArrangementOptions,map:TempoMap) {
  const named=song.tracks.flatMap((t,i)=>/\b(melody|melodie|melodia|lead|vocal|cantus|giai điệu)\b/iu.test(t.name)?[i]:[])
  const eligible=notes.filter(n=>n.channel!==9&&n.pitch>=Math.max(21,options.low??21)&&n.pitch<=Math.min(108,options.high??108))
  const track=options.melodyTrack!==undefined&&options.melodyTrack>=0?options.melodyTrack:
    named.length===1&&eligible.some(n=>n.track===named[0])?named[0]:undefined
  const groups=onsetGroups(eligible.filter(n=>track===undefined||n.track===track),map)
  const melody:EditNote[]=[]
  const gap=options.level==='beginner'?.145:options.level==='intermediate'?.085:0
  for(const group of groups){
    const previous=melody.at(-1)
    const bass=group.reduce((min,n)=>Math.min(min,n.pitch),127)
    let best:EditNote|undefined,highScore=-Infinity
    for(const n of group){
      const length=map.toSeconds(n.endTick)-map.toSeconds(n.tick)
      const target=previous&&map.toSeconds(n.tick)-map.toSeconds(previous.endTick)<1.2?previous.pitch:68
      const score=Math.min(length,.65)*16+n.velocity*.095-Math.abs(n.pitch-target)*.68+
        (n.pitch-bass>=5?4:0)+Math.min(85,n.pitch)*.055
      if(score>highScore){best=n;highScore=score}
    }
    if(!best)continue
    if(previous){
      if(map.toSeconds(best.tick)-map.toSeconds(previous.tick)<gap)continue
      if(track===undefined&&best.tick<previous.endTick&&best.pitch<previous.pitch-9)continue
    }
    melody.push(best)
  }
  return melody
}

function simplifyParts(song:MidiSong,source:readonly EditNote[],o:ArrangementOptions,map:TempoMap) {
  if(o.simplify===false) {
    if(o.left!==false&&o.right!==false)return [...source]
    return source.filter(n=>(n.pitch<60?o.left:o.right)!==false)
  }
  const melody=melodyLine(song,source,o,map)
  const ids=new Set(melody.map(n=>n.id))
  const groups=onsetGroups(source.filter(n=>n.channel!==9&&n.pitch>=21&&n.pitch<=108),map)
  const cap=o.level==='beginner'?1:o.level==='intermediate'?3:7
  const notes:EditNote[]=[]
  let lastGroup=-1
  for(const group of groups){
    const lead=group.find(n=>ids.has(n.id))
    const t=map.toSeconds(group[0].tick)
    if(!lead&&t-lastGroup<(o.level==='intermediate'?.12:o.level==='beginner'?.18:.06))continue
    const playable=group.filter(n=>!ids.has(n.id)).sort((a,b)=>a.pitch-b.pitch)
    const selected:EditNote[]=[]
    if(lead&&o.right!==false)selected.push(lead)
    if(o.left!==false&&cap>1&&o.accompaniment!==undefined&&o.accompaniment!=='off'){
      // Generated accompaniment replaces the reduced bass/inner voices.
    } else if(o.left!==false&&cap>1){
      const bass=playable.find(n=>!lead||n.pitch<lead.pitch)
      if(bass)selected.push(bass)
      const inner=playable.filter(n=>n!==bass&&(!lead||n.pitch<lead.pitch)).sort((a,b)=>b.velocity-a.velocity)
      selected.push(...inner.slice(0,Math.max(0,cap-selected.length)))
    }
    if(selected.length){notes.push(...selected);lastGroup=t}
  }
  return limitPolyphony(notes,cap)
}

/** Make room for an arriving attack by releasing an older voice at that tick. */
function limitPolyphony(notes:EditNote[],cap:number) {
  const result:EditNote[]=[]
  let held:number[]=[]
  for(const n of [...notes].sort(byTime)){
    held=held.filter(i=>result[i].endTick>n.tick)
    if(held.length>=cap){
      const i=held.shift()!
      if(result[i].tick===n.tick)continue
      result[i]={...result[i],endTick:n.tick}
    }
    held.push(result.length)
    result.push(n)
  }
  return result
}

const pitchClasses:Record<string,number>={C:0,D:2,E:4,F:5,G:7,A:9,B:11}
function chord(name:string) {
  const match=/^([A-G])([#b♯♭]?)(m?)(?:\/([A-G])([#b♯♭]?))?$/.exec(name)
  if(!match)return null
  const pc=(letter:string,accidental:string)=>((pitchClasses[letter]+(/[#♯]/.test(accidental)?1:/[b♭]/.test(accidental)?-1:0))%12+12)%12
  return {root:pc(match[1],match[2]),third:match[3]?3:4,bass:pc(match[4]??match[1],match[4]?match[5]:match[2])}
}

function accompaniment(song:MidiSong,source:readonly EditNote[],o:ArrangementOptions,map:TempoMap,warnings:Set<ArrangementWarning>) {
  if(!o.accompaniment||o.accompaniment==='off'||o.left===false||!source.length)return []
  if(!song.tempos.length&&!o.bpm){warnings.add('tempo');return []}
  const ceiling=source.reduce((end,n)=>Math.max(n.endTick,end),0)
  const beatAt=(tick:number)=>o.bpm?map.toTick(map.toSeconds(tick)+60/o.bpm):tick+song.ppq
  const spans:{tick:number;end:number;chord:NonNullable<ReturnType<typeof chord>>}[]=[]
  if(o.harmony?.trim()){
    const harmony=o.harmony.trim().split(/[ ,|]+/).map(chord)
    if(harmony.some(c=>!c)){warnings.add('ambiguousHarmony');return []}
    const signatures=song.events.filter(e=>e.type==='meta'&&e.meta===88&&e.data.length>=2&&e.data[0]>0&&e.data[1]<=7)
    let meterIndex=0,meter=4
    for(let tick=0,i=0;tick<ceiling;i++){
      while(meterIndex<signatures.length&&signatures[meterIndex].tick<=tick){
        const [num,den]=signatures[meterIndex++].data;meter=num*4/(2**den)
      }
      const barEnd=o.bpm?map.toTick(map.toSeconds(tick)+meter*60/o.bpm):tick+meter*song.ppq
      const end=Math.min(ceiling,signatures[meterIndex]?.tick??Infinity,Math.max(tick+1,Math.round(barEnd)))
      spans.push({tick,end,chord:harmony[i%harmony.length]!});tick=end
      if(spans.length>30000)throw Error('limit')
    }
  } else {
    const groups=onsetGroups(source.filter(n=>n.channel!==9),map)
    for(let i=0;i<groups.length;i++){
      const g=groups[i],name=recognizeChord([...new Set(g.map(n=>n.pitch))])
      if(!name){warnings.add('ambiguousHarmony');continue}
      const voicing=chord(name)
      if(voicing)spans.push({tick:g[0].tick,end:Math.min(groups[i+1]?.[0].tick??Infinity,g.reduce((e,n)=>Math.max(e,n.endTick),0)),chord:voicing})
    }
  }
  const used=new Set(song.events.filter(e=>e.type!=='meta'&&e.type!=='tempo'&&e.type!=='sysex').map(e=>e.channel))
  for(const n of source)used.add(n.channel)
  const channel=Array.from({length:16},(_,i)=>i).find(i=>i!==9&&!used.has(i))
  if(channel===undefined){warnings.add('conflict');return []}
  const track=source.find(n=>n.channel!==9)?.track??0
  const base=12*(1+Math.max(1,Math.min(6,o.octave??3)))
  const velocity=Math.max(1,Math.min(127,Math.round(o.velocity??67)))
  const density=o.density??2,notes:EditNote[]=[]
  const occupiedIds=new Set(source.map(n=>n.id))
  let serial=0
  for(const span of spans){
    const c=span.chord,tones=[base+c.root,base+c.root+c.third,base+c.root+7]
    for(let tick=span.tick,step=0;tick<span.end;step++){
      const beats=o.accompaniment==='arpeggio'?1/density:o.accompaniment==='broken'?2/density:4/density
      const next=Math.max(tick+1,Math.round(o.bpm?map.toTick(map.toSeconds(tick)+beats*60/o.bpm):tick+(beatAt(tick)-tick)*beats))
      const endTick=Math.min(span.end,next)
      let pitches:number[]
      switch(o.accompaniment){
        case 'bass': pitches=[base+c.bass];break
        case 'block': pitches=tones.slice(0,density);break
        case 'broken': pitches=[tones[[0,2,1,2][step%4]]];break
        case 'arpeggio': pitches=[tones[step%3]+(step%6>=3?12:0)];break
        default: pitches=step%2===0?[base+c.bass-12]:tones.slice(1)
      }
      for(const pitch of pitches.filter(p=>p>=21&&p<=108)){
        let id:string
        do {id='accompaniment-'+serial++}while(occupiedIds.has(id))
        notes.push({id,tick,endTick,track,channel,pitch,velocity})
        if(notes.length>60000)throw Error('limit')
      }
      tick=next
    }
  }
  return notes
}

function fold(notes:EditNote[],options:ArrangementOptions,result:ArrangementResult,warnings:Set<ArrangementWarning>) {
  const mapped=options.mappedPitches??DEFAULT_BINDINGS.map((_,i)=>60+i)
  const anchor=Math.min(...mapped)
  const candidates=[...new Set(options.laptop===2?[...mapped,...mapped.map(p=>p+12)]:mapped)]
      .filter(p=>Number.isInteger(p)&&p>=21&&p<=108&&p<anchor+12*(options.laptop||1)).sort((a,b)=>a-b)
  // Reserve original intervals too, so a folded earlier attack cannot obstruct a later unchanged note.
  const reservations=new Map<number,{starts:number[];maxEnds:number[]}>()
  for(const n of notes){
    const key=n.channel*128+n.pitch
    const list=reservations.get(key)??{starts:[],maxEnds:[]}
    list.starts.push(n.tick);list.maxEnds.push(Math.max(n.endTick,list.maxEnds.at(-1)??0))
    reservations.set(key,list)
  }
  function reserved(n:EditNote,pitch:number){
    const r=reservations.get(n.channel*128+pitch)
    if(!r||pitch===n.pitch)return false
    let a=0,b=r.starts.length
    while(a<b){const mid=(a+b)>>>1;if(r.starts[mid]<n.endTick)a=mid+1;else b=mid}
    return a>0&&r.maxEnds[a-1]>n.tick
  }
  const busy=new Map<number,number>()
  let previous:number|undefined
  return notes.map(n=>{
    const choices=candidates.filter(p=>p%12===n.pitch%12)
    if(!choices.length){warnings.add('mapping');return n}
    choices.sort((a,b)=>Math.abs(a-(previous??n.pitch))-Math.abs(b-(previous??n.pitch))||Math.abs(a-n.pitch)-Math.abs(b-n.pitch))
    const pitch=choices.find(p=>(busy.get(n.channel*128+p)??0)<=n.tick&&!reserved(n,p))
    if(pitch===undefined){warnings.add('conflict');return n}
    previous=pitch;busy.set(n.channel*128+pitch,n.endTick)
    if(pitch===n.pitch)return n
    result.shifted.push({id:n.id,from:n.pitch,to:pitch})
    return {...n,pitch}
  })
}
export function arrange(song:MidiSong,source:readonly EditNote[],options:ArrangementOptions):ArrangementResult {
  const result:ArrangementResult={notes:[],warnings:[],shifted:[]}
  const warnings=new Set<ArrangementWarning>(),map=new TempoMap(song.ppq,song.tempos)
  const o={simplify:options.level!=='advanced',...options}
  const parts=simplifyParts(song,source,o,map)
  const accompanimentNotes=accompaniment(song,source,o,map,warnings)
  const notes=[...parts,...accompanimentNotes].sort(byTime)
  result.notes=o.laptop?fold(notes,o,result,warnings):notes
  if(!o.laptop&&o.level==='beginner'&&o.simplify!==false){
    // Keep a one-octave hand position around each phrase when large leaps are avoidable.
    let prev:number|undefined
    result.notes=result.notes.map(n=>{
      if(prev===undefined){prev=n.pitch;return n}
      let pitch=n.pitch
      while(pitch-prev>12&&pitch-12>=21)pitch-=12
      while(prev-pitch>12&&pitch+12<=108)pitch+=12
      prev=pitch
      if(pitch===n.pitch)return n
      result.shifted.push({id:n.id,from:n.pitch,to:pitch})
      return {...n,pitch}
    })
  }
  result.warnings=[...warnings]
  return result
}
