import {describe,expect,it} from 'vitest'
import {smf, songBytes} from './midi-fixtures'
import {parseMidi} from '../../frontend/src/midi/parser'
import {analyze,arrange,exportEdited,initialNotes,quantize,snapTick} from '../../frontend/src/arrangement/engine'
import type {EditNote} from '../../frontend/src/arrangement/engine'

const song=parseMidi(songBytes())
const base=initialNotes(song)
function note(id:string,pitch:number,tick=0,endTick=tick+120,velocity=85):EditNote {
  return {id,track:1,channel:0,pitch,tick,endTick,velocity}
}
describe('arrangement serialization',()=>{
  it('round trips timing, controllers, sysex, metadata and track order across edits',()=>{
    const s=parseMidi(smf([[0,255,81,3,7,161,32],[0,255,3,1,88,0,247,1,80,0,193,9,0,145,60,96,10,177,64,127,0,129,60,7,10,177,64,0]]))
    const src=initialNotes(s)
    const output=parseMidi(exportEdited(s,[{...src[0],pitch:62,velocity:55}],'x'))
    expect(output.tracks).toEqual(s.tracks)
    expect(output.notes[0]).toMatchObject({track:1,channel:1,pitch:62,velocity:55,endTick:10,soundEndTick:20})
    expect(output.events.filter(e=>e.track===1&&!['on','off'].includes(e.type))).toEqual(s.events.filter(e=>e.track===1&&!['on','off'].includes(e.type)))
    expect(output.events.find(e=>e.type==='off')?.data[1]).toBe(7)
    expect(src[0].pitch).toBe(60)
  })
  it('rejects edits colliding with an existing key but permits the unedited FIFO source',()=>{
    const s=parseMidi(smf([[0,144,60,100,10,60,80,10,128,60,0,10,60,0]]))
    expect(parseMidi(exportEdited(s,initialNotes(s))).notes.map(n=>n.endTick)).toEqual([20,30])
    expect(()=>exportEdited(song,[note('a',60),note('b',60,10)])).toThrow('noteConflict')
  })
  it('keeps original tempo map and content identity separate for an unchanged Advanced derivative',()=>{
    const result=arrange(song,base,{level:'advanced',simplify:false})
    expect(result.notes).toEqual(base)
    expect(parseMidi(exportEdited(song,result.notes,'parent')).tempos).toEqual(song.tempos)
    expect(exportEdited(song,result.notes,'parent')).not.toEqual(songBytes())
    expect(exportEdited(song,result.notes,'parent')).toEqual(exportEdited(song,result.notes,'parent'))
  })
})
describe('musical rules',()=>{
  const line=[note('mel1',64),note('mel2',65,480),note('grace',86,480,502,33),note('mel3',67,960), note('bass',40,480,950)]
  it('keeps a continuous melody over a weak high ornament; the intermediate version retains bass',()=>{
    expect(arrange(song,line,{level:'beginner'}).notes.map(n=>n.id)).toEqual(['mel1','mel2','mel3'])
    expect(arrange(song,line,{level:'intermediate'}).notes.map(n=>n.id)).toContain('bass')
  })
  it('folds a melody into playable pitch classes and reports missing mapped keys',()=>{
    const r=arrange(song,[note('one',88),note('two',39,480)],{level:'beginner',laptop:1,mappedPitches:[60,64]})
    expect(r.notes.map(n=>n.pitch)).toEqual([64,39])
    expect(r.warnings).toContain('mapping')
    expect(r.shifted).toContainEqual({id:'one',from:88,to:64})
  })
  it('reduces simultaneous notes and computes metrics on the real tempo map',()=>{
    const notes=[note('a',60),note('b',64),note('c',67),note('d',72),note('e',77)]
    expect(analyze(song,notes)).toMatchObject({count:5,chordSize:5,polyphony:5,pitchSpan:17})
    expect(arrange(song,notes,{level:'beginner'}).notes).toHaveLength(1)
    expect(arrange(song,notes,{level:'intermediate'}).notes.length).toBeLessThanOrEqual(3)
  })
  it('generates deterministic accompaniment only for known chords',()=>{
    const opt={level:'advanced',accompaniment:'arpeggio',harmony:'C Am',left:true,right:false} as const
    const a=arrange(song,line,opt)
    expect(a.notes.length).toBeGreaterThan(2)
    expect(a.notes).toEqual(arrange(song,line,opt).notes)
    expect(a.notes.every(n=>n.pitch>=21&&n.pitch<=108)).toBe(true)
    expect(arrange(song,line,{...opt,harmony:''}).warnings).toContain('ambiguousHarmony')
  })
})
describe('quantization',()=>{
  it('interpolates onset without changing duration; division zero is handled by disabling quantization in the UI',()=>{
    const n=note('late',65,265,370)
    const r=quantize(song,[n],new Set([n.id]),{division:8,strength:50,onset:true,duration:false})
    expect(r[0]).toMatchObject({tick:253,endTick:358})
    expect(n.tick).toBe(265)
  })
  it('uses a user-supplied wall-time BPM over tempo changes and permits duration-only quantization',()=>{
    expect(snapTick(song,751,4,120)).toBe(720)
    expect(quantize(song,[note('n',60,480,750)],new Set(['n']),{division:4,strength:100,onset:false,duration:true,bpm:120})[0]).toMatchObject({tick:480,endTick:720})
  })
})
