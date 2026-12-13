import {PianoEngine} from '../frontend/src/audio/PianoEngine'
import {parseMidi} from '../frontend/src/midi/parser'
import {MidiTransport} from '../frontend/src/midi/transport'
import {smf,vlq,songBytes} from './frontend/midi-fixtures'
const rms=(data:Float32Array,from:number,to:number)=>{
  const a=Math.round(from*44100),b=Math.round(to*44100);let sum=0
  for(let i=a;i<b;i++)sum+=data[i]*data[i]
  return Math.sqrt(sum/(b-a))
}
async function render(speed:number,mode='song'){
  const ctx=new OfflineAudioContext(2,44100*7,44100),engine=new PianoEngine({context:ctx})
  let clock=0
  const adapter={now:()=>clock,isRunning:()=>true,prepare:(notes:number[])=>engine.prepare(notes),refresh:()=>engine.refresh(),
    scheduleNote:(...args:Parameters<PianoEngine['scheduleNote']>)=>engine.scheduleNote(...args),cancelScope:(s:string)=>engine.cancelScope(s)}
  const transport=new MidiTransport(adapter,{auto:false,lead:0.05})
  let bytes=songBytes()
  if(mode==='future'||mode==='mid-stop')bytes=smf([[0,144,60,100,...vlq(480),128,60,0]])
  if(mode==='pedal'||mode==='manual-pedal'||mode==='pedalManual')bytes=smf([[0,176,64,mode==='manual-pedal'?0:127,0,144,60,100,...vlq(96),128,60,0,...vlq(864),176,64,0]])
  transport.load(parseMidi(bytes),'fixture.mid');await transport.setSpeed(speed)
  if(mode==='manual'||mode==='future'||mode==='mid-stop'){await engine.prepare([60]);await engine.noteOn(60,0.8,'manual')}
  if(mode==='pedalManual'){await engine.prepare([64]);await engine.noteOn(64,0.8,'manual');engine.noteOff('manual',0.1)}
  if(mode==='manual-pedal')engine.setSustain(true)
  if(mode==='reference'){
    await engine.prepare([60,64,67])
    for(const [pitch,velocity,start,end] of [[60,100,0,0.5],[64,90,0.5,1.5],[67,80,1.5,2.5]])
      engine.scheduleNote('reference',String(pitch),pitch,velocity/127,0.05+start/speed,0.05+end/speed)
  }else if(mode!=='manual')await transport.play()
  if(mode==='future')transport.stop() // source at t>0 was scheduled? seek it into horizon first below separately
  if(mode==='cancel')transport.stop() // first note already scheduled at 50 ms; must never sound
  if(mode==='seek')await transport.seek(0.5)
  if(!['manual','future','cancel','reference','mid-stop'].includes(mode))for(clock=0;clock<6;clock+=0.025)transport.pump()
  if(mode==='mid-stop')void ctx.suspend(0.256).then(()=>{clock=ctx.currentTime;transport.stop();void ctx.resume()})
  const result=await ctx.startRendering(),data=result.getChannelData(0).slice()
  engine.dispose();transport.dispose();return data
}
export async function measureMidi(){
  const normal=await render(1),fast=await render(2),slow=await render(0.1)
  const canceled=await render(1,'cancel'),manual=await render(1,'manual'),isolated=await render(1,'future')
  const pedal=await render(1,'pedal'),manualPedal=await render(1,'manual-pedal')
  const seek=await render(1,'seek')
  const reference=await render(1,'reference'),referenceFast=await render(2,'reference'),referenceSlow=await render(0.1,'reference')
  const midStop=await render(1,'mid-stop'),pedalManual=await render(1,'pedalManual')
  const difference=(a:Float32Array,b:Float32Array,from:number,to:number)=>rms(a.map((v,i)=>v-b[i]),from,to)
  const diff=manual.map((v,i)=>v-isolated[i])
  // Speed changes event times, not sample playbackRate: the first 150 ms is identical.
  const pitchDiff=normal.map((v,i)=>i<8820?v-fast[i]:0)
  return {normal:rms(normal,0.06,0.2),fast:rms(fast,0.06,0.2),slow:rms(slow,0.06,0.2),
    speedPitchDifference:rms(pitchDiff,0.06,0.2),canceled:rms(canceled,0,6),manualStopDifference:rms(diff,0.1,4),
    pedalHeld:rms(pedal,1.2,1.4),pedalAfter:rms(pedal,3.1,3.4),manualPedalDoesNotHoldPlayback:rms(manualPedal,1.2,1.4),
    seek:rms(seek,0.07,0.2),
    timingDifference100:difference(normal,reference,0,6),timingDifference200:difference(fast,referenceFast,0,6),timingDifference10:difference(slow,referenceSlow,0,6),
    manualAfterPlaybackStop:difference(manual,midStop,0.4,4),playbackPedalDoesNotHoldManual:difference(pedal,pedalManual,1.2,1.4),
    windows:{normalSecond:rms(normal,0.56,0.65),fastSecond:rms(fast,0.31,0.4),slowBeforeSecond:rms(slow,4.9,5),slowSecond:rms(slow,5.06,5.2)}}
}

// Export the production parser for the isolated browser benchmark.
export {parseMidi}

export {learningPCM} from './learning_audio_harness'

export {practicePCM} from './practice_audio_harness'
