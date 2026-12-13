import type {Practice} from '../learning/lesson'
import type {Bucket,Counts,Difficulty} from './scoring'
export type Activity='game'|'practice'
export type LoopPlan={a:number;b:number;repeats:number}
export type Adaptive={enabled:boolean;min:number;max:number}
export const defaultAdaptive:Adaptive={enabled:false,min:.25,max:1}
export type WaitStats={groups:number;completed:number;skipped:number;wrong:number;retries:number;pitches:number;responseMs:number}
export type Result={
  id:string;fingerprint:string;name:string;started:string;algorithm:'timing-1'
  activity:Activity;config:Practice;preset:Difficulty;speed:number;transpose:number
  range:[number,number]|null;iteration:number;status:'completed'|'aborted'
  duration:number;elapsed:number;counts:Counts;score:number;accuracy:number|null
  rank:string|null;meanAbsMs:number|null;wait:WaitStats|null;bins:Bucket[];weak:[number,number][]
}
export const sameConfig=(r:Result)=>JSON.stringify([r.fingerprint,r.algorithm,r.activity,r.preset,r.speed,r.transpose,
  r.config.mode,r.config.hand,r.config.track,r.config.split,r.config.reference,r.config.accompaniment,r.range])
