import {it,expect} from 'vitest'
import {MidiTransport} from '../../frontend/src/midi/transport'
import {parseMidi} from '../../frontend/src/midi/parser'
import {smf,vlq,songBytes} from './midi-fixtures'
function setup(bytes=songBytes()) {
  let now=0,running=true,fail=false
  const voices:{scope:string;pitch:number;start:number;end:number}[]=[]
  const engine={now:()=>now,isRunning:()=>running,prepare:async()=>{if(fail)throw Error('load')},refresh:()=>{},
    scheduleNote:(scope:string,_id:string,pitch:number,_velocity:number,start:number,end:number)=>{voices.push({scope,pitch,start,end})},
    cancelScope:(scope:string)=>{for(let i=voices.length-1;i>=0;i--)if(voices[i].scope===scope)voices.splice(i,1)},
  }
  const transport=new MidiTransport(engine,{auto:false,lead:0.05,horizon:0.1})
  transport.load(parseMidi(bytes),'known.mid')
  return {transport,voices,engine,advance:(time:number)=>{while(now+0.025<time){now+=0.025;transport.pump()}now=time;transport.pump()},jump:(time:number)=>{now=time;transport.pump()},suspend:()=>{running=false},fail:(value:boolean)=>{fail=value}}
}
it('plays from audio clock, pause preserves position, resume and stop reset',async()=>{
  const f=setup();await f.transport.play();expect(f.voices[0]).toMatchObject({pitch:60,start:0.05,end:0.55})
  f.advance(0.3);expect(f.transport.getSnapshot().position).toBeCloseTo(0.25)
  f.transport.pause();expect(f.voices).toHaveLength(0);f.advance(2)
  expect(f.transport.getSnapshot().position).toBeCloseTo(0.25)
  await f.transport.play();expect(f.voices[0].start).toBeCloseTo(2.05)
  f.transport.stop();expect(f.transport.getSnapshot()).toMatchObject({position:0,state:'ready'})
})
for(const speed of [0.1,1,2])it(`schedules tempo changes at speed ${speed} without altering pitch`,async()=>{
  const f=setup();await f.transport.setSpeed(speed);await f.transport.play()
  f.advance(0.05+0.5/speed-0.05)
  expect(f.voices.find(v=>v.pitch===64)?.start).toBeCloseTo(0.05+0.5/speed)
})
it('seeks paused silently, resumes sustained notes, excludes key-off at exact boundary',async()=>{
  const f=setup(smf([[0,176,64,127,0,144,60,80,...vlq(480),128,60,0,...vlq(480),176,64,0]]))
  await f.transport.seek(0.75);expect(f.voices).toHaveLength(0)
  await f.transport.play();expect(f.voices[0]).toMatchObject({pitch:60,start:0.05,end:0.3})
  f.transport.pause();await f.transport.seek(1);await f.transport.play()
  // Seeking to duration restarts only when explicit Play is used, as replay.
  expect(f.transport.getSnapshot().state).toBe('playing')
})
it('seek exact note boundary schedules new note once and cancels future old session',async()=>{
  const f=setup();await f.transport.play();f.advance(0.48)
  const old=f.voices.map(v=>v.scope)
  await f.transport.seek(0.5)
  expect(f.voices.some(v=>old.includes(v.scope))).toBe(false)
  expect(f.voices.filter(v=>v.pitch===64)).toHaveLength(1)
})
it('transpose while playing preserves position and invalidates old schedules',async()=>{
  const f=setup();await f.transport.play();f.advance(0.2);await f.transport.setTranspose(12)
  expect(f.voices.every(v=>v.pitch===72)).toBe(true)
  expect(f.transport.getSnapshot().position).toBeCloseTo(0.15)
})
it('speed changes during playback preserve position while scaling remaining note duration',async()=>{
  const f=setup();await f.transport.play();f.advance(0.3);await f.transport.setSpeed(2)
  expect(f.transport.getSnapshot().position).toBeCloseTo(0.25)
  expect(f.voices[0]).toMatchObject({pitch:60,start:0.35,end:0.475})
})
it('skips GM drums and out-of-range notes, never clamps pitches',async()=>{
  const f=setup(smf([[0,153,60,80,0,144,108,80,0,144,60,80,10,137,60,0,0,128,108,0,0,128,60,0]]))
  await f.transport.setTranspose(1);await f.transport.play()
  expect(f.transport.getSnapshot().skipped).toBe(2)
  expect(f.voices.map(v=>v.pitch)).toEqual([61])
})
it('replacing a song cancels playback, and ended can replay',async()=>{
  const f=setup();await f.transport.play();f.transport.load(parseMidi(songBytes()),'next.mid')
  expect(f.voices).toHaveLength(0);await f.transport.play();f.advance(5)
  expect(f.transport.getSnapshot().state).toBe('ended');await f.transport.play()
  expect(f.transport.getSnapshot().position).toBe(0)
})
it('suspend safely pauses instead of advancing beyond audio clock',async()=>{
  const f=setup();await f.transport.play();f.advance(0.2);f.suspend();f.advance(0.2)
  expect(f.transport.getSnapshot().state).toBe('paused');expect(f.voices).toHaveLength(0)
})
it('pauses safely when the scheduler misses its horizon instead of playing stale attacks',async()=>{
  const f=setup();await f.transport.play();f.jump(1)
  expect(f.transport.getSnapshot().state).toBe('paused');expect(f.voices).toHaveLength(0)
})
it('preload failure enters error and retries',async()=>{
  const f=setup();f.fail(true);await f.transport.play();expect(f.transport.getSnapshot().state).toBe('error')
  f.fail(false);await f.transport.play();expect(f.transport.getSnapshot().state).toBe('playing')
})
it('stop during pending preload prevents delayed start, rapid transpose uses latest settings',async()=>{
  const f=setup();let resolve!:()=>void
  f.engine.prepare=()=>new Promise<void>(r=>{resolve=r})
  const pending=f.transport.play();f.transport.stop();resolve();await pending
  expect(f.voices).toHaveLength(0);expect(f.transport.getSnapshot().state).toBe('ready')
  const old=f.transport.play();const oldResolve=resolve
  const change=f.transport.setTranspose(7);oldResolve();resolve();await Promise.all([old,change])
  expect(f.voices.map(v=>v.pitch)).toEqual([67])
})
