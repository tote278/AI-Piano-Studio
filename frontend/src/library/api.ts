import {studioFetch} from '../studioFetch'
import {parseMidi} from '../midi/parser'
export type Item={id:string;title:string;composer?:string;source?:string;asset?:string;credit?:string;license?:string;licenseUrl?:string;
  provider?:string;arrangement?:string;genre?:string;instrument?:string;saved?:string;formats?:string[];
  parentId?:string;parentTitle?:string;parentProvider?:string;rootId?:string;level?:ArrangementLevel;originalNotes?:number;
  audioSource?:string;model?:string;format?:'midi'|'mp3'|'wav';size?:number;duration?:number;tracks?:number;notes?:number;favorite?:boolean;played?:string;available?:boolean}
export type ArrangementLevel='beginner'|'intermediate'|'advanced'|'custom'
export type Job={id:string;asset:string;received:number;total:number|null;state:string;error?:string;song?:string}
export type Page={items:Item[];next:boolean;status?:string;total?:number;error?:string}
export async function api<T>(path:string,options:RequestInit={}):Promise<T>{
  const res=await studioFetch('/api/library/'+path,{...options,headers:{'X-Studio-Library':'1',...options.headers}})
  if(!res.ok){const msg=await res.json().catch(()=>({}));throw Error(typeof msg.detail==='string'?msg.detail:'HTTP '+res.status)}
  return res.status===204?undefined as T:res.json()
}
export const json=(method:string,body:unknown)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
export function upload(file:Blob,name:string,recording=false){
  return api<Item>('import?'+new URLSearchParams({name,recording:String(recording)}),{method:'POST',body:file})
}
export function saveArrangement(bytes:Uint8Array,name:string,parentId:string,level:ArrangementLevel){
  const query=new URLSearchParams({name,level})
  return api<Item>('arrangements/'+encodeURIComponent(parentId)+'?'+query,{
    method:'POST',body:new Blob([new Uint8Array(bytes)],{type:'audio/midi'}),
  })
}
export async function parseAsset(bytes:ArrayBuffer){
  const song=parseMidi(new Uint8Array(bytes))
  const hash=await crypto.subtle.digest('SHA-256',bytes)
  song.fingerprint=Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')
  return song
}
export function problem(err:unknown,vi:boolean){
  const code=err instanceof Error?err.message:String(err)
  const messages:Record<string,[string,string]>={
    arrangement_conflict:['Tệp MIDI này đã thuộc một bài khác. Hãy lưu một bản phối riêng.','These MIDI bytes already belong to another song. Save a distinct arrangement.'],
    unsupported_url:['Hỗ trợ MIDI Mutopia và URL MP3 trong manifest Salamander. Với nguồn khác, hãy nhập file trên máy. YouTube và Spotify chưa hỗ trợ.','Use a Mutopia MIDI link, a verified Salamander MP3 URL or a local file. YouTube and Spotify are unsupported.'],
    license:['Thiếu giấy phép phù hợp hoặc thiếu MIDI đã xác minh.','A supported license and verified MIDI are required.'],
    metadata:['Không đọc được metadata của bản phối.','Could not read arrangement metadata.'],
    network:['Không kết nối được tới nguồn.','The provider is unreachable.'],no_cache:['Đang ngoại tuyến. Chưa lưu trang này.','Offline. This page has not been cached.'],
    timeout:['Nguồn phản hồi quá chậm.','The provider timed out.'],invalid_midi:['File MIDI lỗi hoặc không tương thích.','Invalid or unsupported MIDI.'],
    invalid_audio:['File âm thanh lỗi hoặc không tương thích.','Invalid or unsupported audio.'],format:['Chọn MIDI, MP3 hoặc WAV PCM.','Choose MIDI, MP3 or PCM WAV.'],
    size:['File vượt giới hạn dung lượng.','The file exceeds the size limit.'],disk_full:['Không đủ dung lượng ổ đĩa.','Not enough disk space.'],
    quota_storage:['Đã dùng hết dung lượng tài khoản. Hãy giải phóng dung lượng hoặc liên hệ quản trị viên.','Your account is out of storage. Free up space or contact an administrator.'],
    queue_full:['Hàng đợi đang đầy. Hãy chờ một tác vụ hoàn thành.','The queue is full. Wait for a job to finish.'],
    rate_limited:['Thao tác quá thường xuyên. Hãy thử lại sau.','Too many requests. Try again shortly.'],
    worker_exit:['Tác vụ AI đã dừng trước khi hoàn thành.','The AI worker exited before it finished.'],
    noteConflict:['Hai nốt cùng cao độ trên cùng track và kênh đang chồng nhau. Hãy đổi thời điểm hoặc trường độ.','Notes of the same pitch overlap on this track and channel. Adjust their timing or duration.'],
    invalidNote:['Nốt có cao độ, thời điểm hoặc velocity ngoài phạm vi.','A note has an invalid pitch, time or velocity.'],
    empty:['Bản MIDI cần có ít nhất một nốt.','The MIDI needs at least one note.'],
    storage:['Không thể ghi dữ liệu trên máy.','Local storage failed.'],missing:['Không tìm thấy file đã lưu.','Saved file unavailable.'],
  }
  return messages[code]?.[vi?0:1]??((vi?'Không thể thực hiện · ':'Request failed · ')+code)
}
