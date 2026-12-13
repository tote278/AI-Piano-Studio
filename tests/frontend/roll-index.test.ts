import {describe,expect,it} from 'vitest'
import type {EditNote} from '../../frontend/src/arrangement/engine'
import {RollIndex} from '../../frontend/src/arrangement/viewport'

const n=(id:string,tick:number,endTick:number,pitch:number):EditNote=>({id,tick,endTick,pitch,track:0,channel:0,velocity:80})
describe('editor viewport index',()=>{
  it('finds long overlapping notes after seeking forward, with exact boundaries',()=>{
    const index=new RollIndex([n('b',70,90,60),n('long',0,100,60),n('ended',0,70,60),n('different pitch',75,80,64)])
    expect(index.visible(70,88,60,60).map(note=>note.id)).toEqual(['long','b'])
    expect(index.visible(90,100,60,60).map(note=>note.id)).toEqual(['long'])
    expect(index.visible(100,110,60,60)).toEqual([])
  })
  it('matches brute-force viewport results for 6,144 unsorted notes',()=>{
    const notes=Array.from({length:6144},(_,i)=>n(String(i),i*120,i*120+125+i%9,40+i%29)).reverse()
    const ix=new RollIndex(notes)
    for(const left of [0,120,3600,9000,90000,240000,736800]){
      const right=left+480
      const actual=ix.visible(left,right,45,65).map(n=>n.id).sort()
      const expected=notes.filter(n=>n.tick<right&&n.endTick>left&&n.pitch>=45&&n.pitch<=65).map(n=>n.id).sort()
      expect(actual).toEqual(expected)
    }
  })
})
