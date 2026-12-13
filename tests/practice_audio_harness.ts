import {PianoEngine} from '../frontend/src/audio/PianoEngine'
import {MidiTransport} from '../frontend/src/midi/transport'
import {LearningEngine} from '../frontend/src/learning/engine'
import {MidiRecorder} from '../frontend/src/midi/recorder'
import {PracticeSession} from '../frontend/src/practice/session'
import {defaultAdaptive} from '../frontend/src/practice/types'
import {parseMidi} from '../frontend/src/midi/parser'
import {smf,vlq} from './frontend/midi-fixtures'

// Render the same held manual key and clipped accompaniment through the production sampler.
// The reference explicitly schedules the expected sources on each native boundary.
async function render(reference:boolean){
  const ctx=new OfflineAudioContext(2,44100,44100),engine=new PianoEngine({context:ctx})
  const transport=new MidiTransport({now:engine.now,isRunning:()=>true,prepare:engine.prepare.bind(engine),
    refresh:engine.refresh,scheduleNote:engine.scheduleNote.bind(engine),cancelScope:engine.cancelScope.bind(engine)},
    {auto:false,lead:0})
  const learning=new LearningEngine(transport,engine),recorder=new MidiRecorder(engine)
  const session=new PracticeSession(transport,learning,engine,recorder,async()=>{})
  const song=parseMidi(smf([[0,144,60,96,...vlq(480),128,60,0],[...vlq(240),145,84,110,...vlq(240),129,84,0]]))
  song.fingerprint='b'.repeat(64)
  await engine.prepare([60,72,84])
  await engine.noteOn(72,.7,'key:KeyK')
  learning.connect();session.connect();transport.load(song,'AB.mid');await learning.configure({mode:'guided',reference:true})
  const start=(scope:string)=>engine.scheduleNote(scope,'C',60,96/127,ctx.currentTime,ctx.currentTime+.25,ctx.currentTime+.25)
  if(reference)start('one')
  else await session.begin('practice','normal',{a:0,b:.25,repeats:2},defaultAdaptive)
  let boundary=0,origin=0
  const steps=Array.from({length:29},(_,i)=>ctx.suspend((i+1)*.025).then(async()=>{
    try{
      if(reference){
        if(boundary<2 && ctx.currentTime-origin>=.25){
          engine.cancelScope(boundary===0?'one':'two');origin=ctx.currentTime
          if(++boundary===1)start('two')
        }
      }else{
        transport.pump()
        if(transport.getSnapshot().state==='preparing')await new Promise<void>(resolve=>{
          const off=transport.subscribe(()=>{if(transport.getSnapshot().state!=='preparing'){off();resolve()}})
        })
      }
      if(i===24)engine.noteOff('key:KeyK')
    }finally{await ctx.resume()}
  }))
  const [out]=await Promise.all([ctx.startRendering(),...steps])
  const pcm=out.getChannelData(0).slice()
  session.dispose();recorder.dispose();learning.dispose();transport.dispose();engine.dispose()
  return pcm
}
export async function practicePCM(){
  const actual=await render(false),expected=await render(true)
  function rms(start:number,end:number,difference=false){
    let sum=0;const a=Math.floor(start*44100),b=Math.floor(end*44100)
    for(let i=a;i<b;i++)sum+=(actual[i]-(difference?expected[i]:0))**2
    return Math.sqrt(sum/(b-a))
  }
  return {referenceDifference:rms(0,1,true),first:rms(.04,.15),second:rms(.32,.44),manualAfterLoop:rms(.55,.61)}
}
