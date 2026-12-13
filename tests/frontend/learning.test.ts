import {expect, it} from 'vitest'
import {LearningEngine} from '../../frontend/src/learning/engine'
import {MidiTransport} from '../../frontend/src/midi/transport'
import {parseMidi} from '../../frontend/src/midi/parser'
import {smf, vlq} from './midi-fixtures'
import {audioFixture} from './audio-fixture'

const melody = [0,144,60,90,24,128,60,0,24,144,60,90,0,144,64,90,0,144,67,90,96,128,60,0,0,128,64,0,0,128,67,0]
const bass = [0,145,48,80,...vlq(240),129,48,0]
function setup(bytes=smf([melody,bass])) {
  const f=audioFixture()
  const transport=new MidiTransport(f.engine,{auto:false,lead:0,horizon:0.1})
  const learning=new LearningEngine(transport,f.engine)
  learning.connect()
  transport.load(parseMidi(bytes),'lesson.mid')
  const advance=(time:number)=>{while(f.context.currentTime+0.02<time){f.context.currentTime+=0.02;transport.pump()}f.context.currentTime=time;transport.pump()}
  const press=async(p:number)=>{await f.engine.noteOn(p,0.8,'pointer:'+p);f.engine.noteOff('pointer:'+p)}
  return {...f,transport,learning,advance,press}
}
it('holds the first target and accompaniment before queuing any native attack',async()=>{
  const f=setup()
  await f.learning.configure({mode:'wait',track:0})
  await f.transport.play()
  expect(f.transport.getSnapshot().state).toBe('waiting')
  expect(f.sources).toHaveLength(0)
  f.advance(8)
  expect(f.transport.position()).toBe(0)
  await f.press(61)
  expect(f.learning.getSnapshot().wrong).toBe(61)
  expect(f.transport.getSnapshot().state).toBe('waiting')
})
it.each([0.1,1,2])('blocks a nearby second group after confirmed C at speed %s', async speed=>{
  const f=setup()
  await f.learning.configure({mode:'wait',track:0})
  await f.transport.setSpeed(speed)
  await f.transport.play()
  await f.press(60)
  await f.learning.settled()
  f.advance(0.05/speed+0.01)
  expect(f.transport.position()).toBeCloseTo(0.05)
  expect(f.transport.getSnapshot().state).toBe('waiting')
  for(const p of [67,60,61]) await f.press(p)
  expect(f.learning.getSnapshot().matched).toEqual([67,60])
  await f.press(64)
  await f.learning.settled()
  expect(f.transport.getSnapshot().state).toBe('playing')
})

it('deduplicates simultaneous pitches and keeps original ownership and hand under transpose', async()=>{
  const f=setup(smf([[0,255,3,2,76,72,0,144,72,90,32,128,72,0],
    [0,145,72,80,0,145,108,90,0,153,62,90,32,129,72,0,0,129,108,0,0,137,62,0]]))
  await f.learning.configure({mode:'wait'})
  await f.transport.setTranspose(2)
  const group=f.learning.getSnapshot().current!
  expect(group.pitches).toEqual([74])
  expect(group.instances.map(i=>[i.note.pitch,i.note.track,i.note.channel,i.hand])).toEqual([[72,0,0,'left'],[72,1,1,'right']])
  await f.learning.configure({hand:'left'})
  expect(f.learning.getSnapshot().current?.instances).toHaveLength(1)
  expect(f.learning.audible(group.instances[1].note)).toBe(true)
  expect(f.learning.audible(group.instances[0].note)).toBe(false)
  await f.transport.play();await f.press(74);await f.learning.settled()
  expect(f.learning.getSnapshot().last?.result).toBe('completed')
})
it('preserves manual held before arrival and requires a fresh attack for repeated groups',async()=>{
  const f=setup()
  await f.learning.configure({mode:'wait',track:0})
  await f.engine.noteOn(60,0.8,'key:KeyA')
  await f.transport.play()
  f.engine.setSustain(true)
  await f.engine.noteOn(60,0.8,'key:KeyA')
  expect(f.transport.getSnapshot().state).toBe('waiting')
  f.engine.noteOff('key:KeyA')
  await f.engine.noteOn(60,0.8,'key:KeyA')
  await f.learning.settled();f.advance(0.07)
  await f.engine.noteOn(60,0.8,'key:KeyA')
  expect(f.learning.getSnapshot().matched).toEqual([])
  await f.press(64);f.engine.setSustain(false)
  expect(f.learning.getSnapshot().matched).toEqual([64])
  f.transport.stop()
  expect(f.engine.manualState().notes.map(n=>n.midi)).toEqual([60])
})
it('ignores non-input sources, playback gates, pedal, reset and released notes',async()=>{
  const f=setup();await f.learning.configure({mode:'wait'});await f.transport.play()
  await f.engine.noteOn(60,1,'note:60')
  f.engine.scheduleNote('other','test',60,1,0,0.5,0.25)
  f.engine.setSustain(true);f.engine.noteOff('note:60');f.engine.panicManual()
  expect(f.learning.getSnapshot().matched).toEqual([])
  expect(f.transport.getSnapshot().state).toBe('waiting')
})
it('preserves partial progress on pause/resume, speed and audio mix; retries and skips explicitly',async()=>{
  const f=setup();await f.learning.configure({mode:'wait',track:0})
  await f.transport.seek(0.05);await f.transport.play();await f.press(64)
  f.transport.pause();await f.press(67);await f.transport.play()
  await f.transport.setSpeed(2);await f.learning.configure({accompaniment:false,reference:true})
  expect(f.learning.getSnapshot().matched).toEqual([64])
  expect(f.transport.getSnapshot().state).toBe('waiting')
  f.learning.retry();expect(f.learning.getSnapshot().matched).toEqual([])
  f.learning.skip();await f.learning.settled()
  expect(f.learning.getSnapshot().last?.result).toBe('skipped')
  expect(f.transport.getSnapshot().state).toBe('playing')
})
it('rebuilds targets on seek, transpose, selection and file replacement, then stops or leaves Wait safely',async()=>{
  const f=setup();await f.learning.configure({mode:'wait',track:0});await f.transport.play()
  await f.transport.seek(0.05);await f.press(64)
  await f.transport.setTranspose(1)
  expect(f.learning.getSnapshot().current?.pitches).toEqual([61,65,68])
  expect(f.learning.getSnapshot().matched).toEqual([])
  await f.transport.seek(0);expect(f.learning.getSnapshot().current?.tick).toBe(0)
  await f.learning.configure({track:1})
  expect(f.learning.getSnapshot().current?.pitches).toEqual([49])
  f.transport.load(parseMidi(smf([[0,144,69,90,96,128,69,0]])),'new.mid')
  expect(f.transport.getSnapshot().state).toBe('ready')
  expect(f.learning.getSnapshot().config.track).toBe(-1)
  await f.transport.play()
  expect(f.learning.getSnapshot().current?.pitches).toEqual([70])
  await f.learning.configure({mode:'free'});await f.transport.play()
  expect(f.transport.getSnapshot().state).toBe('paused')
  f.transport.stop();expect(f.transport.position()).toBe(0)
})
it('uses tempo-map time for the next barrier and restores only audible crossing accompaniment after seek',async()=>{
  const f=setup(smf([[0,255,81,3,15,66,64,...vlq(480),144,67,90,96,128,67,0],
    [0,145,48,80,...vlq(960),129,48,0]]))
  await f.learning.configure({mode:'wait',track:0})
  await f.transport.seek(0.95);await f.transport.play()
  expect(f.sources).toHaveLength(1)
  f.advance(0.06);expect(f.transport.getSnapshot()).toMatchObject({state:'waiting',position:1})
  f.advance(60);await f.press(67);await f.learning.settled()
  expect(f.sources).toHaveLength(3) // original bass, manual, restored bass
  expect(f.transport.position()).toBe(1)
  f.advance(60.05);expect(f.transport.position()).toBeCloseTo(1.05)
})
it('does not miss barriers a single tick apart',async()=>{
  const f=setup(smf([[0,144,60,90,1,144,61,90,1,144,62,90,20,128,60,0,0,128,61,0,0,128,62,0]]))
  await f.learning.configure({mode:'wait'});await f.transport.play()
  for(const [i,p] of [60,61,62].entries()){
    expect(f.transport.position()).toBeCloseTo(i/960)
    await f.press(p);await f.learning.settled();f.advance(f.context.currentTime+0.03)
  }
  expect(f.transport.getSnapshot().state).toBe('ended')
  await f.transport.play();expect(f.learning.getSnapshot().current?.pitches).toEqual([60])
})
it('invalidates a pending continuation if stopped during preload',async()=>{
  const f=setup();await f.learning.configure({mode:'wait'});await f.transport.play()
  let release!:()=>void
  f.engine.prepare=()=>new Promise<void>(resolve=>{release=resolve})
  f.learning.skip();f.transport.stop();release();await f.learning.settled()
  expect(f.transport.getSnapshot().state).toBe('ready')
  expect(f.sources.length).toBe(0)
})
it('accepts a minor triad tone by tone and preserves its partial state across a manual octave switch',async()=>{
  const f=setup(smf([[0,144,48,80,0,144,63,80,0,144,67,80,96,128,48,0,0,128,63,0,0,128,67,0]]))
  await f.learning.configure({mode:'wait'});await f.transport.play()
  await f.press(63);f.engine.panicManual();await f.press(48);await f.press(67)
  expect(f.learning.getSnapshot().last?.pitches).toEqual([48,63,67])
})
it('does not duplicate subscriptions on repeated connect, and removes both on dispose',async()=>{
  const f=setup()
  const manual=f.engine.onManual, midi=f.transport.subscribe
  let audioCount=0,midiCount=0
  f.learning.dispose()
  f.engine.onManual=fn=>{audioCount++;const off=manual(fn);return()=>{audioCount--;off()}}
  f.transport.subscribe=fn=>{midiCount++;const off=midi(fn);return()=>{midiCount--;off()}}
  for(let i=0;i<15;i++){f.learning.connect();await f.learning.configure({mode:i%2?'wait':'guided'})}
  expect([audioCount,midiCount]).toEqual([1,1]);f.learning.dispose()
  expect([audioCount,midiCount]).toEqual([0,0])
})

it('records group outcomes only for this pass and resets them on replay or seek',async()=>{
  const f=setup();await f.learning.configure({mode:'wait',track:0})
  const id=f.learning.groupAt(0)?.id
  await f.transport.play();await f.press(60);await f.learning.settled()
  f.advance(.055);f.learning.skip();await f.learning.settled()
  expect([f.learning.groupAt(0)?.status,f.learning.groupAt(1)?.status]).toEqual(['completed','skipped'])
  await f.transport.seek(0)
  expect(f.learning.groupAt(0)).toMatchObject({id,status:'pending'})
})
it.each(['guided','falling'] as const)('matches manual attacks in %s, leaves missed groups, and applies the reference mix by instance',async mode=>{
  const f=setup();await f.learning.configure({mode,track:0})
  const notes=f.transport.getSong()!.notes
  expect(f.learning.audible(notes.find(n=>n.track===0)!)).toBe(false)
  expect(f.learning.audible(notes.find(n=>n.track===1)!)).toBe(true)
  await f.transport.play();await f.press(61)
  expect(f.learning.getSnapshot().wrong).toBe(61)
  await f.press(60)
  expect(f.learning.groupAt(0)?.status).toBe('completed')
  await f.learning.configure({reference:true,accompaniment:false})
  expect(f.learning.audible(notes.find(n=>n.track===0)!)).toBe(true)
  expect(f.learning.audible(notes.find(n=>n.track===1)!)).toBe(false)
  f.advance(1);expect(f.transport.getSnapshot().state).toBe('ended')
  expect(f.learning.groupAt(1)?.status).toBe('pending')
})
it('handles a manual attack at a reached native deadline before the next pump',async()=>{
  const f=setup(smf([[48,144,60,90,48,128,60,0]]));await f.learning.configure({mode:'wait'})
  await f.transport.play()
  f.context.currentTime=.051
  await f.press(60);await f.learning.settled()
  expect(f.learning.groupAt(0)?.status).toBe('completed')
})

it('resets a partial group on global panic without treating panic as a performance',async()=>{
  const f=setup();await f.learning.configure({mode:'wait',track:0});await f.transport.seek(.05)
  await f.transport.play();await f.press(64);f.engine.allNotesOff()
  expect(f.transport.getSnapshot()).toMatchObject({position:0,state:'ready'})
  expect(f.learning.getSnapshot().matched).toEqual([])
  expect(f.learning.groupAt(1)?.status).toBe('pending')
})
