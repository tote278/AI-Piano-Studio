import {parseMidi} from '../frontend/src/midi/parser'

// Backend uses the same SMF parser. Track names are unnecessary for asset metadata.
export function inspect(base64:string) {
  const bytes=Uint8Array.from(atob(base64),c=>c.charCodeAt(0))
  const song=parseMidi(bytes,()=>'')
  return JSON.stringify({tracks:song.tracks.length,notes:song.notes.length,duration:song.duration})
}
