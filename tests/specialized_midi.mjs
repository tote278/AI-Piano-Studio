// Decode performance and CC64 with the same tempo map and parser as Studio.
import { buildSync } from 'esbuild'
import { readFileSync } from 'node:fs'
const bundle = buildSync({
  stdin: {contents: "export {parseMidi} from './frontend/src/midi/parser';export {TempoMap} from './frontend/src/midi/tempoMap'",resolveDir:process.cwd()},
  bundle:true,format:'esm',write:false
})
const {parseMidi,TempoMap} = await import('data:text/javascript;base64,'+Buffer.from(bundle.outputFiles[0].text).toString('base64'))
const song=parseMidi(new Uint8Array(readFileSync(process.argv[2])))
const limit=Number(process.argv[3] || song.duration)
const clock=new TempoMap(song.ppq,song.tempos)
const notes=song.notes.filter(n=>n.start<limit).map(n=>[n.start,Math.min(limit,n.keyEnd),n.pitch,n.velocity,'key',Math.min(limit,n.end)])
const edges=[];let held=false
for(const e of song.events){
  const time=clock.toSeconds(e.tick)
  if(time>=limit) break
  if(e.type!=='cc'||e.data[0]!==64) continue
  const down=e.data[1]>=64
  if(down!==held)edges.push([time,down]);held=down
}
console.log(JSON.stringify({notes,edges,warnings:song.warnings,duration:song.duration}))
