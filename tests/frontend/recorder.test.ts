import {it,expect} from 'vitest'
import {MidiRecorder} from '../../frontend/src/midi/recorder'
import {exportRecording} from '../../frontend/src/midi/exporter'
import {parseMidi} from '../../frontend/src/midi/parser'
import {audioFixture} from './audio-fixture'

it('records only manual notes/CC64 and exports pitch velocity pedal timing and duration round-trip',async()=>{
  const {engine,context}=audioFixture();await engine.prepare([60,64])
  const recorder=new MidiRecorder(engine);recorder.start()
  await engine.noteOn(60,100/127,'key:KeyA');engine.scheduleNote('play','n',64,0.8,0,1)
  context.currentTime=0.25;engine.setSustain(true);engine.noteOff('key:KeyA')
  context.currentTime=0.75;engine.setSustain(false);context.currentTime=1;recorder.stop()
  const s=parseMidi(exportRecording(recorder.getRecording()))
  expect(s.notes).toHaveLength(1);expect(s.notes[0]).toMatchObject({pitch:60,velocity:100,tick:0,endTick:240,soundEndTick:720})
  expect(s.duration).toBe(1)
})
it('captures initially held notes/pedal and closes both at stop without interrupting actual manual audio',async()=>{
  const {engine,context,sources}=audioFixture();await engine.noteOn(60,0.8,'a');engine.setSustain(true)
  context.currentTime=2;const recorder=new MidiRecorder(engine);recorder.start()
  context.currentTime=3;recorder.stop()
  const s=parseMidi(exportRecording(recorder.getRecording()))
  expect(s.notes[0]).toMatchObject({tick:0,endTick:960,soundEndTick:960})
  expect(engine.getSnapshot().held).toEqual([60]);expect(sources[0].stop).not.toHaveBeenCalled()
  expect(engine.getSnapshot().sustain).toBe(true)
})
it('round trips independent keyboard/pointer same pitch even with reverse order release',async()=>{
  const {engine,context}=audioFixture();const r=new MidiRecorder(engine);r.start()
  await engine.noteOn(60,0.8,'key');context.currentTime=0.1;await engine.noteOn(60,0.5,'pointer')
  context.currentTime=0.2;engine.noteOff('pointer');context.currentTime=0.5;engine.noteOff('key');r.stop()
  const s=parseMidi(exportRecording(r.getRecording()))
  expect(s.notes.map(n=>[n.tick,n.endTick])).toEqual([[0,480],[96,192]])
})
it('manual panic/blur closes notes and pedal while playback events are excluded',async()=>{
  const {engine,context}=audioFixture();const r=new MidiRecorder(engine);r.start()
  await engine.noteOn(60,0.8,'a');engine.setSustain(true);context.currentTime=0.3;engine.panicManual()
  context.currentTime=0.7;r.stop();const s=parseMidi(exportRecording(r.getRecording()))
  expect(s.notes[0].end).toBeCloseTo(0.3)
  expect(s.events.filter(e=>e.type==='cc'&&e.data[1]===0).length).toBeGreaterThan(0)
})
it('quantizes note timing within half a tick at 480 PPQ /120 BPM',async()=>{
  const {engine,context}=audioFixture();const r=new MidiRecorder(engine);r.start()
  context.currentTime=0.12345;await engine.noteOn(64,0.7,'x');context.currentTime=0.76543;engine.noteOff('x');r.stop()
  const n=parseMidi(exportRecording(r.getRecording())).notes[0]
  expect(Math.abs(n.start-0.12345)).toBeLessThanOrEqual(1/1920)
  expect(Math.abs(n.keyEnd-0.76543)).toBeLessThanOrEqual(1/1920)
})
