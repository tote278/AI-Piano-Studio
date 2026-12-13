import {expect, it} from 'vitest'
import {MidiTransport} from '../../frontend/src/midi/transport'
import {parseMidi} from '../../frontend/src/midi/parser'
import {smf} from './midi-fixtures'
import {audioFixture} from './audio-fixture'

it('never queues an onset at a blocked tick even inside the first 100 ms of lookahead', async()=>{
  const {engine,sources,context}=audioFixture()
  const t=new MidiTransport(engine,{auto:false,lead:0})
  t.load(parseMidi(smf([[48,144,60,100,48,128,60,0]])),'boundary')
  t.setPracticePolicy?.({barrier:()=>0.05, audible:()=>true, enabled:()=>true, reset:()=>{}})
  await t.play()
  expect(sources.length).toBe(0)
  context.currentTime=0.052
  t.pump()
  expect(t.getSnapshot()).toMatchObject({position:0.05,state:'waiting'})
})
