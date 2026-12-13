import {describe,it,expect} from 'vitest'
import {compose,interpret,styles,type Settings} from '../../frontend/src/arrangement/compose'
import {parseMidi} from '../../frontend/src/midi/parser'

const base:Settings={style:'Classical',minor:false,tonic:0,bpm:90,seconds:22,level:'intermediate',hand:'both',density:2,seed:17}
describe('procedural piano creator',()=>{
  it.each(styles)('%s exports reproducible, playable MIDI',style=>{
    const o={...base,style}, bytes=compose(o), song=parseMidi(bytes)
    expect(bytes).toEqual(compose(o));expect(bytes).not.toEqual(compose({...o,seed:18}))
    expect(song.notes.length).toBeGreaterThan(15);expect(song.duration).toBeCloseTo(22,1)
    expect(new Set(song.notes.map(n=>n.track)).size).toBe(2)
  })
  it('interprets a Vietnamese brief and respects the hand',()=>{
    const o=interpret('Piano nhẹ nhàng, buồn, tempo 70 BPM, dễ chơi.',base)
    expect(o).toMatchObject({bpm:70,minor:true,level:'beginner',style:'Ballad'})
    for(const [hand,track] of [['left',1],['right',0]] as const){
      expect(parseMidi(compose({...o,hand})).notes.every(n=>n.track===track)).toBe(true)
    }
  })
})
