import {buildSync} from 'esbuild'
import {performance} from 'node:perf_hooks'
import {writeFileSync} from 'node:fs'

const js = buildSync({
  entryPoints:['frontend/src/arrangement/viewport.ts'],bundle:true,write:false,format:'esm'
}).outputFiles[0].text
const {RollIndex}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'))
const notes=Array.from({length:6144},(_,i)=>({
  id:String(i),tick:Math.floor(i/3)*120,endTick:Math.floor(i/3)*120+120,
  pitch:[48,55,64+i%8][i%3],track:0,channel:0,velocity:85,
}))
const windows=Array.from({length:2000},(_,i)=>{
  const left=(i*413)%240000
  const low=40+i%9
  return [left,left+5300,low,low+20]
})
const start=performance.now()
const index=new RollIndex(notes)
const buildMs=performance.now()-start
const scan=(l,r,low,high)=>notes.filter(n=>n.tick<r&&n.endTick>l&&n.pitch>=low&&n.pitch<=high)
const indexed=(...args)=>index.visible(...args)
const scores=[]
for(let trial=-1;trial<7;trial++){
  for(const [method,f] of (trial%2===0?[['scan',scan],['index',indexed]]:[['index',indexed],['scan',scan]])){
    const begin=performance.now()
    let count=0
    for(const query of windows)count+=f(...query).length
    if(trial>=0)scores.push({trial,method,count,ms:performance.now()-begin})
  }
}
if(new Set(scores.map(x=>x.count)).size!==1)throw Error('visibility totals differ')
writeFileSync('tests/phase11-editor-bench.json',JSON.stringify({notes:notes.length,windows:windows.length,buildMs,scores},null,2))
