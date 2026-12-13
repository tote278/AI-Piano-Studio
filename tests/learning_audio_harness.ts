import {PianoEngine} from '../frontend/src/audio/PianoEngine'
import {MidiTransport} from '../frontend/src/midi/transport'
import {LearningEngine} from '../frontend/src/learning/engine'
import {parseMidi} from '../frontend/src/midi/parser'
import {smf} from './frontend/midi-fixtures'

async function render(reference:boolean){
  const ctx=new OfflineAudioContext(2,44100*4,44100)
  const engine=new PianoEngine({context:ctx})
  // Offline suspend checkpoints freeze the native clock for JS scheduling.
  const transport=new MidiTransport({now:engine.now,isRunning:()=>true,
    prepare:engine.prepare.bind(engine),refresh:engine.refresh,scheduleNote:engine.scheduleNote.bind(engine),
    cancelScope:engine.cancelScope.bind(engine)},{auto:false,lead:0})
  const lesson=new LearningEngine(transport,{onManual:engine.onManual,isRunning:()=>true})
  const song=parseMidi(smf([
    [0,144,60,90,24,128,60,0,24,144,64,90,96,128,64,0],
    [24,145,45,80,24,129,45,0,0,145,55,80,96,129,55,0],
  ]))
  await engine.prepare([45,55,60,64])
  if(!reference){
    lesson.connect()
    transport.load(song,'pcm.mid')
    await lesson.configure({mode:'wait',track:0})
    await transport.play()
  }
  const checkpoint=(time:number,action:()=>void|Promise<void>)=>ctx.suspend(time).then(async()=>{
    try{await action()}finally{await ctx.resume()}
  })
  const steps=[
    checkpoint(1,async()=>{
      await engine.noteOn(60,0.8,'key:KeyA')
      if(reference)engine.scheduleNote('first','bass',45,80/127,ctx.currentTime+.025,ctx.currentTime+.05)
      else await lesson.settled()
    }),
    checkpoint(1.03,()=>{engine.noteOff('key:KeyA');if(!reference)transport.pump()}),
    checkpoint(1.07,()=>{if(reference)engine.cancelScope('first');else transport.pump()}),
    checkpoint(2.5,async()=>{
      if(reference)engine.scheduleNote('second','bass',55,80/127,ctx.currentTime,ctx.currentTime+.1)
      else {lesson.skip();await lesson.settled()}
    }),
    checkpoint(2.56,()=>{if(reference)engine.cancelScope('second');else transport.stop()}),
  ]
  const [pcm]=await Promise.all([ctx.startRendering(),...steps])
  const samples=pcm.getChannelData(0).slice()
  lesson.dispose();transport.dispose();engine.dispose()
  return samples
}
export async function learningPCM(){
  const actual=await render(false),expected=await render(true)
  const rms=(a:number,b:number,diff=false)=>{
    let total=0
    const start=Math.round(a*44100),end=Math.round(b*44100)
    for(let i=start;i<end;i++)total+=(actual[i]-(diff?expected[i]:0))**2
    return Math.sqrt(total/(end-start))
  }
  return {waiting:rms(0,.9),manual:rms(1.008,1.022),referenceDifference:rms(0,4,true),
    validTail:rms(1.12,1.28),quietAfterTail:rms(2,2.45),resumedBass:rms(2.51,2.55),afterStop:rms(2.8,3.8)}
}
