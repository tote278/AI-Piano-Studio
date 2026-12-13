import {vi} from 'vitest'
import {PianoEngine} from '../../frontend/src/audio/PianoEngine'
export function audioFixture() {
  const sources: {start:ReturnType<typeof vi.fn>;stop:ReturnType<typeof vi.fn>;playbackRate:{value:number};onended:(()=>void)|null}[]=[]
  const context={state:'running',currentTime:0,destination:{},addEventListener:vi.fn(),removeEventListener:vi.fn(),
    createGain:()=>({gain:{value:0,setValueAtTime:vi.fn(),linearRampToValueAtTime:vi.fn(),cancelAndHoldAtTime:vi.fn(),setTargetAtTime:vi.fn()},connect:vi.fn(),disconnect:vi.fn()}),
    createBufferSource:()=>{const s={buffer:null,playbackRate:{value:1},start:vi.fn(),stop:vi.fn(),connect:vi.fn(),disconnect:vi.fn(),onended:null};sources.push(s);return s},
  }
  const engine=new PianoEngine({context:context as unknown as BaseAudioContext,load:async()=>({duration:10}) as AudioBuffer})
  return {context,engine,sources}
}
