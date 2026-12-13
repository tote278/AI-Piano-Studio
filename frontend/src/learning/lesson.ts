import type {MidiNote, MidiSong} from '../midi/types'
import {mappedLabel} from '../piano'
import {classifyHand, namedHand, type Hand} from '../visual/score'

export type Mode = 'free' | 'auto' | 'guided' | 'wait' | 'falling'
export type Practice = {
  mode: Mode
  hand: Hand | 'both'
  track: number
  split: number
  accompaniment: boolean
  reference: boolean
}
export const defaults: Practice = {mode:'auto', hand:'both', track:-1, split:60, accompaniment:true, reference:false}
export function isLesson(mode: Mode) { return mode === 'wait' || mode === 'guided' || mode === 'falling' }
export type Group = {
  id: string
  status: 'pending'|'completed'|'skipped'
  tick: number
  time: number
  pitches: number[]
  instances: {note: MidiNote; hand: Hand}[]
}
export function buildLesson(song: MidiSong | undefined, practice: Practice, transpose: number, songId = 0) {
  const groups: Group[] = []
  const targets = new Set<string>()
  const hands = song?.tracks.map(t => namedHand(t.name)) ?? []
  for (const note of song?.notes ?? []) {
    const pitch = note.pitch + transpose
    const hand = classifyHand(note.pitch, hands[note.track], practice.split)
    if (note.channel === 9 || pitch < 21 || pitch > 108 ||
        (practice.track >= 0 && note.track !== practice.track) ||
        (practice.hand !== 'both' && hand !== practice.hand)) continue
    let group = groups.at(-1)
    if (group?.tick !== note.tick) {
      group = {id:songId+':'+note.tick, status:'pending', tick:note.tick, time:note.start, pitches:[], instances:[]}
      groups.push(group)
    }
    if (!group.pitches.includes(pitch)) group.pitches.push(pitch)
    group.instances.push({note,hand})
    targets.add(note.id)
  }
  for (const group of groups) group.pitches.sort((a,b)=>a-b)
  return {groups, targets}
}
export function lowerBound(groups: readonly Group[], position: number) {
  let lo=0, hi=groups.length
  while(lo<hi) {
    const mid=(lo+hi)>>>1
    if(groups[mid].time<position) lo=mid+1
    else hi=mid
  }
  return lo
}
export const octaveFor = (pitch:number) => Math.min(8,Math.max(0,Math.floor(pitch/12)-1))
export function suggestedOctave(missing: number[], octave: number) {
  if (!missing.length || missing.some(p=>mappedLabel(p,octave))) return octave
  return octaveFor(missing[0])
}
