import { it, expect } from 'vitest'
import {audioFixture} from './audio-fixture'
import { PianoInput } from '../../frontend/src/PianoInput'
import { defaults } from '../../frontend/src/piano'

it('cancels a future playback voice while preserving manual same pitch and pedal',async()=>{
  const {engine,context,sources}=audioFixture()
  await engine.prepare([60]);await engine.noteOn(60,0.8,'key:KeyA')
  engine.setSustain(true)
  engine.scheduleNote('session:1','n',60,0.7,1,2,1.5)
  engine.cancelScope('session:1')
  context.currentTime=1.2;engine.refresh()
  expect(engine.getSnapshot().manualActive).toEqual([60])
  expect(engine.getSnapshot().playbackActive).toEqual([])
  expect(sources[1].stop).toHaveBeenLastCalledWith()
  expect(sources[0].stop).not.toHaveBeenCalled()
  engine.noteOff('key:KeyA');expect(sources[0].stop).not.toHaveBeenCalled()
  engine.setSustain(false);expect(sources[0].stop).toHaveBeenCalled()
})
it('manual pedal and panic cannot retain or cancel playback and musical active excludes release tails',async()=>{
  const {engine,context}=audioFixture();await engine.prepare([60,64])
  engine.scheduleNote('s','n',64,0.8,0,1,0.3)
  await engine.noteOn(60,0.8,'a');engine.setSustain(true);engine.noteOff('a')
  context.currentTime=0.5;engine.refresh()
  expect(engine.getSnapshot().manualActive).toEqual([60]);expect(engine.getSnapshot().playbackActive).toEqual([64])
  engine.panicManual();expect(engine.getSnapshot().playbackActive).toEqual([64])
  context.currentTime=1.1;engine.refresh()
  expect(engine.getSnapshot().playbackActive).toEqual([])
  expect(engine.getSnapshot().sounding).toContain(64)
})
it('reconciles input when panic happens while Space and keys remain physically held',async()=>{
  const {engine}=audioFixture();await engine.prepare([60])
  const input=new PianoInput(engine,()=>defaults,()=>{})
  const event=(code:string)=>({code,repeat:false,ctrlKey:false,altKey:false,metaKey:false,shiftKey:false,isComposing:false,preventDefault:()=>{}})
  input.keyDown(event('Space'));input.keyDown(event('KeyA'));engine.allNotesOff()
  input.keyDown(event('Space'));input.keyDown(event('KeyA'));await Promise.resolve();await Promise.resolve()
  expect(engine.getSnapshot().sustain).toBe(true)
  expect(engine.getSnapshot().held).toContain(60)
})
it('manual note allocation at playback voice limit preserves playback ownership',async()=>{
  const {engine}=audioFixture();await engine.prepare([60])
  for(let i=0;i<64;i++)engine.scheduleNote('song',String(i),60,0.1,0,2)
  await engine.noteOn(60,0.8,'key:KeyA')
  engine.panicManual()
  expect(engine.getSnapshot().voices).toBe(65)
})
it('retains channel ownership within a playback session',async()=>{
  const {engine}=audioFixture();await engine.prepare([60,64])
  engine.scheduleNote('song','track0:note0',60,0.8,0,2,1,0)
  engine.scheduleNote('song','track1:note0',64,0.8,0,2,1,1)
  engine.cancelScope('song',0)
  expect(engine.getSnapshot().playbackActive).toEqual([64])
})
