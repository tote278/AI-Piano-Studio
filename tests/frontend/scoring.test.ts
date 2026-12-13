import {expect,it} from 'vitest'
import {grade,rank,ScoreRun,adaptiveSpeed} from '../../frontend/src/practice/scoring'
import type {Group} from '../../frontend/src/learning/lesson'

const group=(time:number,pitches:number[]):Group=>({time,pitches,tick:time*960,id:String(time),instances:[],status:'pending'})
it.each([[0,'perfect'],[50,'perfect'],[50.01,'good'],[100,'good'],[100.01,'fair'],[180,'fair'],[180.01,null]] as const)('grades %s real milliseconds', (ms,want)=>{
  expect(grade(ms,'normal')).toBe(want);expect(grade(-ms,'normal')).toBe(want)
})
it('assigns one pitch to the nearest unresolved onset, with earlier onset winning ties',()=>{
  const run=new ScoreRun([group(1,[60,64]),group(1.1,[60])],0,2,'normal')
  run.attack(60,1.05,1);run.attack(60,1.1,1);run.attack(60,1.11,1);run.finish()
  expect(run.stats).toMatchObject({perfect:2,wrong:1,miss:1,maxCombo:2,combo:0,total:3})
  expect(run.metrics().accuracy).toBe(50)
})
it.each([[95,'S'],[85,'A'],[75,'B'],[60,'C'],[59.99,'D'],[null,null]] as const)('ranks %s', (v,want)=>expect(rank(v)).toBe(want))
it('adapts only from completed rounds and respects limits',()=>{
  expect(adaptiveSpeed(.5,96,1,.25,1).speed).toBe(.55)
  expect(adaptiveSpeed(.25,60,0,.25,1).speed).toBe(.25)
})
