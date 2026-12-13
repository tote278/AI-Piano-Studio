import type {MidiSong} from '../midi/types'
import {exportEdited, type EditNote} from './score'

export const styles = ['Classical','Ballad','Pop','Chill','Cinematic'] as const
type Style=typeof styles[number]
export type Settings={style:Style; minor:boolean; tonic:number; bpm:number; seconds:number; level:'beginner'|'intermediate'|'advanced'; hand:'both'|'left'|'right'; density:number; seed:number}
const progressions:Record<Style,number[]>={Classical:[0,3,1,4],Ballad:[0,5,3,4],Pop:[0,4,5,3],Chill:[1,4,0,5],Cinematic:[0,5,2,4]}

export function compose(o:Settings) {
  if(!Number.isFinite(o.bpm)||o.bpm<40||o.bpm>200||!Number.isInteger(o.seconds)||o.seconds<8||o.seconds>180||
    !Number.isInteger(o.tonic)||o.tonic<0||o.tonic>11||!Number.isInteger(o.seed)||!Number.isInteger(o.density)||o.density<1||o.density>3) throw Error('invalid_request')
  let seed=o.seed>>>0
  function pick(n:number){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return Math.floor(seed/4294967296*n)}
  const ppq=480, end=Math.round(o.seconds*o.bpm*ppq/60), bar=ppq*4, bars=Math.ceil(end/bar)
  const micro=Math.round(60000000/o.bpm)
  const blank:MidiSong={format:1,ppq,tracks:[{name:'Melody',endTick:end},{name:'Bass',endTick:end}],events:[
    {type:'tempo',meta:81,tick:0,order:0,track:0,channel:0,data:[micro>>16,micro>>8&255,micro&255]}
  ],notes:[],endTick:end,duration:o.seconds,tempos:[{tick:0,microseconds:micro}],warnings:[]}
  const scale=o.minor?[0,2,3,5,7,8,10]:[0,2,4,5,7,9,11]
  const note=(degree:number,base:number)=>base+o.tonic+scale[degree%7]+12*Math.floor(degree/7)
  const motif=[0,2,1,4].map((v,i)=>i===0?0:(v+pick(3))%6)
  const notes:EditNote[]=[]
  function add(track:number,tick:number,length:number,pitch:number,velocity:number){
    if(tick<end)notes.push({id:String(notes.length),track,channel:track,tick,endTick:Math.min(end,tick+length),pitch,velocity})
  }
  for(let b=0;b<bars;b++){
    const last=b===bars-1, chord=last?0:b===bars-2?4:progressions[o.style][b%4]
    const beats=o.level==='beginner'?2:o.level==='advanced'&&b%2?8:4
    for(let j=0;j<beats&&o.hand!=='left';j++){
      const tick=b*bar+j*bar/beats
      const degree=last?0:chord+(j===0?0:motif[(j+(b%4===2?1:0))%4])
      add(0,tick,last?bar:Math.round(bar/beats*.87),note(degree,60),last?72:69+pick(18))
      if(last)break
    }
    if(o.hand==='right')continue
    const steps=last?1:o.density===1?1:o.density===2?2:4
    for(let j=0;j<steps;j++){
      const bass=chord+(j%2?4:0)
      add(1,b*bar+j*bar/steps,Math.round(bar/steps*.92),note(bass,36),54+pick(9))
      if(o.density===3&&o.level!=='beginner'&&j%2===0)add(1,b*bar+j*bar/steps,ppq/2,note(chord+2,48),55)
    }
  }
  return exportEdited(blank,notes,'procedural',String(o.seed))
}

export function interpret(text:string, current:Settings):Settings{
  const s=text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  const bpm=s.match(/(?:tempo\s*|bpm\s*)(\d{2,3})|(?:\b(\d{2,3})\s*bpm)/)
  const style=styles.find(x=>s.includes(x.toLowerCase()))
  return {...current,bpm:bpm?Math.min(200,Math.max(40,Number(bpm[1]||bpm[2]))):current.bpm,
    minor:/buon|sad|minor|giong thu/.test(s)?true:/vui|happy|major|truong/.test(s)?false:current.minor,
    style:style??(/nhe nhang|gentle/.test(s)?'Ballad':current.style),
    level:/de choi|easy|beginner/.test(s)?'beginner':current.level}
}
