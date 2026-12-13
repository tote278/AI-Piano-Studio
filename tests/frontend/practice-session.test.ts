import {expect,it,vi} from 'vitest'
import {audioFixture} from './audio-fixture'
import {songBytes} from './midi-fixtures'
import {MidiTransport} from '../../frontend/src/midi/transport'
import {parseMidi} from '../../frontend/src/midi/parser'
import {MidiRecorder} from '../../frontend/src/midi/recorder'
import {LearningEngine} from '../../frontend/src/learning/engine'
import {PracticeSession} from '../../frontend/src/practice/session'
import {defaultAdaptive,sameConfig,type Result} from '../../frontend/src/practice/types'

function setup(){
  const {context,engine}=audioFixture(),transport=new MidiTransport(engine,{auto:false,lead:0,horizon:.1})
  const learning=new LearningEngine(transport,engine),recorder=new MidiRecorder(engine),rows:Result[]=[]
  const session=new PracticeSession(transport,learning,engine,recorder,async r=>{rows.push(r)})
  const song=parseMidi(songBytes());song.fingerprint='a'.repeat(64)
  learning.connect();session.connect();transport.load(song,'clock.mid')
  function advance(to:number){while(context.currentTime+.02<to){context.currentTime+=.02;transport.pump()}context.currentTime=to;transport.pump()}
  async function press(n:number){await engine.noteOn(n,.8,'pointer:'+n);engine.noteOff('pointer:'+n)}
  return {engine,context,learning,transport,recorder,session,rows,song,advance,press}
}
it.each([.1,1,2])('uses real onset milliseconds across tempo changes at %s speed',async speed=>{
  const f=setup();await f.transport.setSpeed(speed);await f.session.begin('game','normal',null,defaultAdaptive)
  await f.press(60);f.advance(.5/speed-.09);await f.press(64);f.advance(1.5/speed+.14);await f.press(67)
  f.advance(f.song.duration/speed+.01)
  expect(f.rows[0]).toMatchObject({status:'completed',score:215,counts:{total:3,perfect:1,good:1,fair:1,early:1,late:1}})
})
it('records Wait responses and retry independently of timing grades',async()=>{
  const f=setup();await f.learning.configure({mode:'wait'});await f.session.begin('practice','expert',null,defaultAdaptive)
  f.advance(3);await f.press(62);f.learning.retry();await f.press(60);await f.learning.settled()
  f.advance(3.51);f.learning.skip();await f.learning.settled();f.advance(4.55);f.learning.skip();await f.learning.settled()
  f.advance(10)
  expect(f.rows[0]).toMatchObject({status:'completed',accuracy:null,rank:null,score:0,wait:{completed:1,skipped:2,pitches:1,retries:1,wrong:1,responseMs:3000}})
})
it('separates loop scopes, clips native notes, excludes B and retains a held manual voice',async()=>{
  const f=setup(),native=vi.spyOn(f.engine,'scheduleNote')
  await f.learning.configure({mode:'guided',reference:true})
  await f.session.begin('practice','normal',{a:.25,b:1.5,repeats:2},{...defaultAdaptive,enabled:true})
  await f.engine.noteOn(72,.7,'key:KeyK')
  f.advance(1.26)
  await vi.waitFor(()=>expect(f.session.getSnapshot().iteration).toBe(2))
  expect(f.transport.getSnapshot().speed).toBe(.95)
  expect(f.engine.manualState().notes[0].midi).toBe(72)
  const first=native.mock.calls.filter(c=>c[0]===native.mock.calls[0][0])
  expect(first.map(c=>c[2])).toEqual([60,64]);expect(Math.max(...first.map(c=>c[5]))).toBe(1.25)
  f.advance(3);expect(f.rows.map(r=>r.counts.total)).toEqual([1,1])
  expect(f.rows[0].id).not.toBe(f.rows[1].id);expect(f.rows.every(r=>r.rank===null)).toBe(true)
})
it('marks seeks and imports aborted, never awards playback or repeated keydown',async()=>{
  const f=setup();await f.learning.configure({mode:'guided',reference:true})
  await f.session.begin('game','normal',null,defaultAdaptive)
  await f.engine.noteOn(60,.8,'key:KeyA');await f.engine.noteOn(60,.8,'key:KeyA')
  f.engine.setSustain(true);f.advance(.55);await f.transport.seek(.7)
  expect(f.rows[0]).toMatchObject({status:'aborted',rank:null,counts:{perfect:1,wrong:0}})
  await f.session.begin('game','normal',null,defaultAdaptive);f.transport.load(f.song,'other.mid')
  expect(f.rows[1].status).toBe('aborted');f.session.dispose();f.session.connect();f.session.dispose()
  await f.transport.play();f.advance(8);expect(f.rows).toHaveLength(2)
})

it('raises speed after two clean rounds, stops an infinite loop on manual override',async()=>{
  const f=setup();await f.transport.setSpeed(.5)
  await f.session.begin('practice','normal',{a:0,b:.25,repeats:0},{...defaultAdaptive,enabled:true})
  await f.press(60);f.advance(.51);await vi.waitFor(()=>expect(f.session.getSnapshot().iteration).toBe(2))
  expect(f.transport.getSnapshot().speed).toBe(.5)
  await f.press(60);f.advance(1.02);await vi.waitFor(()=>expect(f.session.getSnapshot().iteration).toBe(3))
  expect(f.transport.getSnapshot().speed).toBe(.55)
  await f.transport.setSpeed(.8)
  expect(f.rows.map(r=>r.status)).toEqual(['completed','completed','aborted'])
  expect(f.transport.getSnapshot().speed).toBe(.8)
})
it('restores original track, transpose, position and speed after canceled replay',async()=>{
  const f=setup();await f.learning.configure({mode:'guided',track:1});await f.transport.setSpeed(.65)
  await f.transport.setTranspose(2);await f.transport.seek(.4)
  f.recorder.start();await f.engine.noteOn(72,.4,'key:KeyK');f.context.currentTime=.2;f.engine.noteOff('key:KeyK');f.recorder.stop()
  const pending=f.session.replay()
  await f.session.returnFromReplay();await pending
  expect(f.transport.getSong()).toBe(f.song);expect(f.transport.getSnapshot()).toMatchObject({name:'clock.mid',speed:.65,transpose:2,position:.4})
  expect(f.learning.getSnapshot().config).toMatchObject({mode:'guided',track:1});expect(f.rows).toHaveLength(0)
})

it('compares only matching song, selection, algorithm, activity, range, speed and difficulty',async()=>{
  const f=setup();await f.session.begin('game','normal',null,defaultAdaptive);f.advance(5)
  const r=f.rows[0]
  expect(sameConfig({...r,id:'another',name:'renamed.mid',score:100})).toBe(sameConfig(r))
  for(const other of [{...r,fingerprint:'b'.repeat(64)},{...r,speed:.5},{...r,transpose:1},
    {...r,config:{...r.config,hand:'right' as const}},{...r,config:{...r.config,track:1}},
    {...r,preset:'expert' as const},{...r,activity:'practice' as const},{...r,range:[0,.5] as [number,number]}])
    expect(sameConfig(other)).not.toBe(sameConfig(r))
})
