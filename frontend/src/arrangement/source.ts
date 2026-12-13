import type {MidiSong} from '../midi/types'
import {upload,type Item} from '../library/api'
export type EditSource = {song:MidiSong; title:string; id:string; ai?:boolean; register?:()=>Promise<Item>}
export function fileSource(song:MidiSong, bytes:Blob, title:string, recording=false):EditSource {
  return {song,title,id:song.fingerprint!,register:()=>upload(bytes,/\.midi?$/i.test(title)?title:title+'.mid',recording)}
}
