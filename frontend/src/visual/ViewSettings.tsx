import type { MidiSong } from '../midi/types'
import { byMidi, type Prefs } from '../piano'
import { defaultView, type View } from './score'

type Props = {
  prefs: Prefs
  update: (p: Partial<Prefs>) => void
  view: View
  change: (p: Partial<View>) => void
  song?: MidiSong
  falling: boolean
}
export function ViewSettings({prefs, update, view, change, song, falling}: Props) {
  const vi = prefs.lang === 'vi'
  return <details className="view-settings">
    <summary>{vi ? 'Tùy chỉnh hiển thị' : 'View settings'}</summary>
    <div className="view-fields">
      <label>{vi ? 'Vùng phím' : 'Key range'}
        <select value={view.range} onChange={e => change({range: e.target.value as View['range']})}>
          <option value="manual">{vi ? 'Zoom thủ công' : 'Manual zoom'}</option>
          <option value="all">{vi ? 'Toàn bộ 88 phím' : 'All 88 keys'}</option>
          <option value="song">{vi ? 'Căn theo bài MIDI' : 'Fit MIDI range'}</option>
        </select>
      </label>
      <label><input type="checkbox" checked={view.follow} onChange={e => change({follow: e.target.checked})}/>{vi ? 'Tự cuộn theo nốt' : 'Auto Follow'}</label>
      {falling && <>
        <label><input type="checkbox" checked={prefs.notes} onChange={e => update({notes: e.target.checked})}/>{vi ? 'Tên nốt' : 'Note names'}</label>
        <label><input type="checkbox" checked={prefs.mapping} onChange={e => update({mapping: e.target.checked})}/>{vi ? 'Nhãn phím laptop' : 'Laptop key labels'}</label>
        <label><input type="checkbox" checked={view.grid} onChange={e => change({grid: e.target.checked})}/>{vi ? 'Lưới thời gian' : 'Time grid'}</label>
        <label>{vi ? 'Chiều cao' : 'Height'} · {view.height} px<input type="range" min="160" max="640" step="10" value={view.height} onChange={e => change({height: +e.target.value})}/></label>
        <label>{vi ? 'Nhìn trước' : 'Look ahead'} · {view.ahead} s<input type="range" min="1" max="10" step="0.5" value={view.ahead} onChange={e => change({ahead: +e.target.value})}/></label>
        <label>{vi ? 'Hiện tay' : 'Show hand'}<select value={view.hand} onChange={e => change({hand: e.target.value as View['hand']})}>
          <option value="both">{vi ? 'Cả hai tay' : 'Both hands'}</option>
          <option value="left">{vi ? 'Tay trái' : 'Left hand'}</option>
          <option value="right">{vi ? 'Tay phải' : 'Right hand'}</option>
        </select></label>
        <label>Track<select value={view.track} onChange={e => change({track: +e.target.value})}>
          <option value={-1}>{vi ? 'Tất cả track' : 'All tracks'}</option>
          {song?.tracks.map((t, i) => <option key={i} value={i}>{i + 1} · {t.name || 'MIDI'}</option>)}
        </select></label>
        <label>{vi ? 'Ngưỡng tay phải' : 'Right-hand split'} · {byMidi(view.split).name}<input type="range" min="21" max="108" value={view.split} onChange={e => change({split: +e.target.value})}/></label>
        <label>{vi ? 'Màu tay trái' : 'Left color'}<input type="color" value={view.left} onChange={e => change({left: e.target.value})}/></label>
        <label>{vi ? 'Màu tay phải' : 'Right color'}<input type="color" value={view.right} onChange={e => change({right: e.target.value})}/></label>
        <p>{vi ? 'Màu tay ước lượng theo tên track hoặc ngưỡng nốt gốc. Bộ lọc chỉ đổi hình ảnh.' : 'Hand colors use track names or an estimated split on original pitches. Filters affect the view only.'}</p>
      </>}
      <button className="outline-button" onClick={() => {change(defaultView); update({notes: true, mapping: true, zoom: 1})}}>{vi ? 'Đặt lại hiển thị' : 'Reset view'}</button>
    </div>
  </details>
}
