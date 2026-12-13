import {afterEach,expect,it,vi} from 'vitest'
import {api,parseAsset,upload} from '../../frontend/src/library/api'
import {songBytes} from './midi-fixtures'
afterEach(()=>vi.unstubAllGlobals())
it('keeps byte identity when reopening a library MIDI',async()=>{
  const bytes=songBytes().slice().buffer
  const first=await parseAsset(bytes),second=await parseAsset(bytes)
  expect(first.fingerprint).toMatch(/^[a-f0-9]{64}$/)
  expect(second.fingerprint).toBe(first.fingerprint)
  expect(first.notes.map(n=>n.id)).toEqual(second.notes.map(n=>n.id))
})
it('forwards the current search cancellation signal and reports backend failures',async()=>{
  const fetcher=vi.fn(async()=>new Response(JSON.stringify({detail:'network'}),{status:503}))
  vi.stubGlobal('fetch',fetcher)
  const ctrl=new AbortController()
  await expect(api('search?q=study',{signal:ctrl.signal})).rejects.toThrow('network')
  expect(fetcher).toHaveBeenCalledWith('/api/library/search?q=study',expect.objectContaining({signal:ctrl.signal}))
})
it('preserves the recording bytes and explicitly marks a user-saved take',async()=>{
  const fetcher=vi.fn(async()=>new Response('{"id":"saved"}',{status:200}))
  vi.stubGlobal('fetch',fetcher)
  const file=new Blob([songBytes().slice().buffer])
  await upload(file,'My take.mid',true)
  expect(fetcher).toHaveBeenCalledWith('/api/library/import?name=My+take.mid&recording=true',
    expect.objectContaining({body:file,method:'POST',headers:{'X-Studio-Library':'1'}}))
})
