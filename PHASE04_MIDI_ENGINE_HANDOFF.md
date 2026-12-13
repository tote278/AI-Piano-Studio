# AI Piano Studio — Bàn giao Phase 04: MIDI Engine

Ngày: **29/11/2026**, Asia/Saigon. Root: **`C:/work/AI-Piano-Studio`**. Phiên bản đầu **0.3.0**, bàn giao **0.4.0**. Dừng tại Phase 04 để Technical Lead review và người dùng nghiệm thu; không triển khai Phase 05–12.

## 1. Trạng thái và bằng chứng

Đã triển khai import MIDI, transport, ownership, chord, recording/export và UI VI/EN. Baseline trước sửa đạt **44/44**. Gate trước nâng version đạt **95/95: 75 frontend + 3 backend + 17 browser**, không FAIL/SKIP. Log bản phát hành cuối: [tests/phase04-release-final.log](tests/phase04-release-final.log). PCM mới: [tests/phase04-midi-audio.json](tests/phase04-midi-audio.json) và [tests/phase04-piano-regression-audio.json](tests/phase04-piano-regression-audio.json).

Cổng **8765 ban đầu do studio người dùng sử dụng**; không dừng/khởi động lại tiến trình đó. Cuối phiên, cổng đã được giải phóng; sau khi kiểm tra lại cổng trống, đã gọi đúng `cmd.exe /c .\start.cmd` và chạy smoke thành công trên bản0.4.0. Server do nhiệm vụ mở đã được dừng sau kiểm tra, không dừng server người dùng. Bằng chứng: [tests/phase04-launcher-smoke.json](tests/phase04-launcher-smoke.json), [ảnh smoke](tests/phase04-launcher-smoke.png). Bộ17 E2E riêng vẫn dùng dist/FastAPI trên cổng0, DB/browser tạm. Nghe trên loa laptop/độ trễ acoustic còn UNKNOWN.

Không có Git repository khi kiểm tra lại. Đã sao lưu trước sửa, không chạm backup Phase03 cũ; không cài/nâng dependency, chuyển framework/Tone.js, đổi sample hoặc schema SQLite. Version đồng bộ package.json, package-lock.json (root + package root), FastAPI app metadata và footer. Đã kiểm chứng frontend0.4.0 qua server test và server do start.cmd khởi động mới; GET health không có trường version.

## 2. Kiến trúc thực tế

```mermaid
flowchart LR
    File[File .mid / .midi local] --> Parser[parseMidi: raw ticks/events]
    Parser --> Tempo[TempoMap tick ↔ seconds]
    Parser --> Model[MidiSong / MidiNote effective ends]
    Tempo --> Model
    Model --> Transport[MidiTransport audio clock + look-ahead]
    Transport --> Preload[Sample preload theo pitch]
    Preload --> Cache[30 Salamander MP3 local cache]
    Transport --> Scope[Playback session / note ID / channel]
    Scope --> Sampler[PianoEngine scheduled voices]
    Manual[Keyboard / pointer / Space] --> Input[PianoInput manual sources]
    Input --> Sampler
    Input --> Bus[Manual event bus]
    Bus --> Recorder[MidiRecorder]
    Recorder --> Export[SMF0 export → browser download]
    Sampler --> Audio[Web Audio → destination]
    Sampler --> Musical[manualActive + playbackActive]
    Musical --> Chord[recognizeChord]
    Transport --> UI[React snapshots / timeline]
    Chord --> UI
    Export --> File
```

MIDI/audio/recorder logic độc lập React; MidiControls chỉ điều khiển và render snapshot. MidiSong nằm trong transport, không trong state cập nhật liên tục. Buffer nằm trong engine. Backend vẫn chỉ health/static và DB schema1. Không cần upload/CDN/API online.

### File mới và sửa

| Nhóm | File |
|---|---|
| MIDI core mới | frontend/src/midi/types.ts, parser.ts, tempoMap.ts, transport.ts, recorder.ts, exporter.ts, chords.ts |
| UI/i18n mới | frontend/src/midi/MidiControls.tsx, strings.ts |
| Runtime sửa | frontend/src/audio/PianoEngine.ts, PianoInput.ts, Keyboard.tsx, AudioControls.tsx, App.tsx, i18n.ts, studio.css |
| Test mới | tests/frontend/midi-fixtures.ts, midi.test.ts, transport.test.ts, ownership.test.ts, audio-fixture.ts, recorder.test.ts; tests/midi_audio_harness.ts |
| Kiểm tra sửa | scripts/browser_test.py; tsconfig.json thêm harness MIDI vào typecheck |
| Version sửa | package.json/package-lock.json, backend/studio/app.py, App footer; dist build lại |
| Docs sửa | README, ARCHITECTURE, PROGRESS, ROADMAP, CHANGELOG, TEST_REPORT; master handoff0.3 thêm banner historical; handoff này |

Giữ nguyên requirements/vendor/sample bytes/license/mapping/preferences key v1. THIRD_PARTY_NOTICES không cần thêm dependency mới. Parser viết tại dự án, không copy implementation hoặc dùng thư viện/online parser.

## 3. Public API và data model

| Module | API / model |
|---|---|
| types.ts | MidiError với code invalid/format/smpte/limit/empty; MidiEvent; MidiNote; MidiSong. |
| parser.ts | `parseMidi(bytes:Uint8Array):MidiSong`, throw typed error khi không đọc được. |
| tempoMap.ts | `new TempoMap(ppq,tempos)`; toSeconds(tick), toTick(seconds), bpm(seconds). |
| transport.ts | `new MidiTransport(engine,{auto?,lead?,horizon?})`; load(song,name), play(), pause(), stop(), seek(seconds), setSpeed(value), setTranspose(semitones), pump(), position(), getSong(), subscribe/getSnapshot, dispose(). |
| recorder.ts | `new MidiRecorder(engine)`; start(), stop(), refresh(), getRecording(), subscribe/getSnapshot, connect()/dispose() quản lý listener kể cả React StrictMode. |
| exporter.ts | `exportRecording(recording):Uint8Array`; browser Blob/download trong UI, không endpoint backend. |
| chords.ts | `recognizeChord(midiNotes:number[]):string|null`. |
| PianoEngine mở rộng | now(), isRunning(), refresh(), scheduleNote(scope,id,midi,velocity,start,end,keyEnd?,channel?), cancelScope(scope,channel?), panicManual(), getManualEpoch(), manualState(), onManual(listener). API manual0.3 vẫn có. |

MidiEvent chứa raw `tick, track, order, type, channel, data, meta?`. Type gồm on/off/cc/tempo/meta/channel/sysex; note-on velocity0 normalize thành off. Program/expression giữ status tại meta và raw data để phase sau tham khảo. Meta track name/time signature/key signature/lyrics vẫn còn event data; tên track decode thành string để dùng sau.

MidiNote có `id, track, channel, pitch, velocity, tick, endTick, soundEndTick, start, keyEnd, end`. tick/endTick là nhấn/nhả gốc, soundEndTick là hết sustain, thời gian seconds tương ứng; không cộng sampler release tail vào musical duration. ID theo track/order, không dùng pitch làm ID. MidiSong giữ tracks (name/endTick), events, notes, ppq, format, tempos, endTick/duration, warnings. Channel trong code0–15; GM drum channel10 hiển thị tương ứng index9.

Transport snapshot: state empty/ready/preparing/playing/paused/ended/error, position/duration/name, speed/transpose, tracks/notes/skipped/bpm/warnings. Audio snapshot thêm manualActive và playbackActive (musical); held và sounding của Phase03 vẫn còn. Recorder snapshot: idle/recording/ready/limit, duration/events; recording giữ ManualEvent[] và duration ngoài React state.

## 4. Parser và chính sách MIDI

- Chấp nhận `.mid`/`.midi`, SMF format0 (1track) và1, PPQ>0; default tempo500.000µs/qn =120BPM. Header/chunk length/data byte/VLQ/EOT đều được kiểm tra biên. Unknown chunk được skip theo length và cảnh báo.
- Giới hạn: **8 MiB, 256 track, 200.000 event, thời lượng2giờ**, tick tích lũy≤0x0fffffff. Truncated/malformed/tempo0/PPQ0/running status không hợp lệ bị reject; format2/SMPTE/không có nốt có code riêng. UI map lỗi VI/EN, parse xong mới thay song nên import lỗi không làm mất bài cũ.
- Đọc nhiều track/channel, note-on/off, velocity0, running status, VLQ. Thứ tự gộp **tick → track index → order trong track**. Đây cũng là tie-break cho tempo/CC64 cùng tick; tempo cuối tick thắng. TempoMap liên tục tại boundary và dùng binary search segments.
- Ghép on/off **FIFO trong từng track/channel/pitch**; nốt cùng pitch thuộc track/channel khác độc lập. Orphan off cảnh báo; on chưa off được đóng tại cuối bài và cảnh báo, pedal chưa up được đóng tại cuối bài. Có fixture đối chiếu literal tick để kiểm chứng.
- CC64 được gộp **theo channel trên mọi track** theo thứ tự trên. Note key-off dưới pedal có soundEnd tại pedal-up kế tiếp hoặc cuối bài; không cần mutate pedal tương lai trong audio engine. Raw CC64 vẫn được giữ.
- SysEx, program/instrument, pitch bend/expression, controller ngoài64 không được thực thi; raw metadata giữ lại và có warning count. Các track melodic đều dùng piano, không giả lập General MIDI instruments. Không hỗ trợ format2, SMPTE, RMI/XMF/UMP hay stream MIDI hardware.
- Bỏ channel index9 (GM percussion10). Bỏ note ngoài21–108 sau transpose, không clamp; đếm skipped trên tổng note instance bị bỏ. Raw song không bị sửa khi transpose/speed.

Tài liệu chuẩn đã tham khảo về byte layout/tempo: [MIDI Association — Standard MIDI Files](https://midi.org/standard-midi-files), [bản mô tả SMF có nguồn International MIDI Association, lưu tại CMU](https://www.cs.cmu.edu/~music/cmp/archives/cmsip/readings/Standard-MIDI-file-format-updated.pdf). Implementation/fixture tự viết; không phụ thuộc mạng khi import.

## 5. Source ownership, scheduler và cancellation

Manual keyboard dùng sourceId key:event.code, pointer dùng pointer:pointerId, cùng pedal manual. Voice playback có **scope=session, id=note instance, channel**; không có press trong manual registry và không phát ManualEvent. Pedal playback đã được chuẩn hóa theo channel thành effective note end, nên Space không kéo dài playback và CC64 không kéo dài manual. cancelScope có thể lọc riêng channel; transport thao tác toàn session.

Trước khi play: prepare toàn bộ tập pitch playable của bài sau transpose, cache sample gần nhất hiện có. Không nhất thiết tải30 sample. Khi đang preload, stop/change/seek/load tăng revision; promise cũ hoàn tất chỉ cache buffer, không được khởi động playback. Retry lỗi preload bằng Play. Manual note-on pending vẫn dùng object identity cancellation của Phase03.

Scheduler có **interval25ms, horizon100ms, lead40ms**; dùng AudioContext.currentTime duy nhất. Không tạo timer cho từng event, không dùng Date.now/rAF để tính audio time. Mỗi lần pump schedule những nốt bắt đầu tới horizon. `scheduleNote` tạo source và gain với toàn bộ vòng đời start → effective end → release850ms theo audio clock. Không gọi noteOff/setSustain manual với event tương lai. UI musical active tính thời điểm thực, không sáng trước onset; amber playback khác cyan held.

Stop/pause/seek/speed/transpose/thay bài cancel session cũ. Future source bị stop/disconnect trước start; voice đã bắt đầu fade15ms và musical end chấm ngay; tail fade hợp lệ không được coi là stale attack. Token ngăn preload cũ phát muộn. Budget tách **64 manual + tối đa8 retiring** và **64 playback**: phân bổ nguồn này không lấy voice nguồn kia. Khi playback dày vượt budget, voice cũ nhất bị thu hồi; chưa stress/chứng minh không click ở tải cực đoan.

Engine không running → allNotesOff, recorder reset; transport pump chuyển paused. Document hidden hoặc pump gap>100ms → pause/cancel, giữ vị trí audio-clock để tiếp tục có chủ đích. Đây là lựa chọn an toàn khi scheduler không theo kịp, có thể khiến MIDI pause nếu máy tải nặng; chưa benchmark mọi laptop. Blur/modal/octave/mapping/unmount Keyboard dùng panicManual, không stop playback hay cắt tiếng bài. Nút Dừng mọi nốt gọi transport.stop và allNotesOff. Epoch đồng bộ PianoInput keys/Space sau panic ngoài input.

## 6. Transport và seek semantics

- Play Ready→Preparing→Playing; Ended/position tới duration→Play lại từ0. Pause giữ musical position, Stop về0. Seek khi pause không phát âm cho tới Play; seek khi playing/preparing tạo session mới và resume.
- Position seconds theo bài gốc, không wallclock phát thực; speed0.1–2 scale thời gian `realDelta=songDelta/speed`. BPM hiển thị theo tempo map gốc; hiệu quả speed là hệ số thêm. Speed không đổi playbackRate; transpose chỉ đổi MIDI pitch và sample gần nhất. Transpose UI giới hạn−24…+24.
- Restore những note có **start < target < effectiveEnd**, không chỉ những phím còn held; vì vậy seek vào sustain vẫn phát nốt. Queue chứa **start >= target**. End đúng boundary không restore, start đúng boundary chỉ queue một lần.
- Note restore đánh sample từ đầu ở baseTime mới; keyEnd/effectiveEnd còn lại được quy đổi theo speed. Không phục hồi waveform/envelope phase, pedal resonance hoặc tiếng nhạc đã trôi qua. Đổi speed/transpose cũng re-prime nốt đang active và có thể nghe attack mới. Đây là giới hạn được phép trong yêu cầu.
- Timer chỉ bơm queue; khi bài kết thúc tự nhiên, để release tail kết thúc. Play lần sau/Stop sẽ cancel session. Thao tác nhanh/pending load/transpose được kiểm tra bằng clock inject và promise có kiểm soát.

## 7. Chord recognition và UI

Phân tích **manualActive + playbackActive**, không lấy selected và không lấy sounding chứa release tails. Dùng pitch class và bass thấp nhất. Đúng3 pitch class mới thử major intervals0/4/7 hoặc minor0/3/7; root duy nhất thì trả tên, bass khác root thì slash. Lặp nốt nhiều octave được gộp. C–E–G→C; A–C–E→Am; E–G–C với E bass→C/E; C–G hoặc tập không rõ→null. Sustained note còn active tới pedal-up; sampler tail sau đó không giữ chord cũ. Chưa có7th/extended/chord history/analysis từng tay.

UI giữ layout/style,88 phím, zoom/scroll/fullscreen/VI/EN/settings. Timeline cũ được thay bằng MidiControls: file name/state/time/progress, Play/Pause/Resume/Stop, speed/reset, transpose/reset, track/note/BPM/skipped/warning count, chord, recorder/export. Chưa load song thì transport disabled có ý nghĩa; test cũ kiểm tra trạng thái empty vẫn được giữ, E2E mới xác minh bật sau import (không xóa test cũ để tăng PASS).

Không bắt piano khi target input/textarea/select/dialog/contenteditable. Space trên button không phải phím đàn và chưa giữ note để browser kích hoạt control; khi đang giữ note, Space là pedal. Chỉnh slider không cắt manual voice. DOM synthetic keydown/pointerdown không tạo manual play/record; trusted Playwright key/mouse và người dùng thật vẫn hoạt động. Không có score/bài hát giả trong studio. Fixture chỉ ở tests.

## 8. Recorder/export

Recorder nghe **onManual**: note-on/off, source/pitch/velocity, pedal/reset, timestamp tương đối từ monotonic audio clock. Playback scheduler không emit bus nên không thể tự ghi lại bài, MIDI pedal hoặc preview chọn nốt. Keyboard/pointer accepted gestures emit riêng. On/off khi sample chưa decode vẫn là thao tác manual được ghi; audio pending vẫn có thể bị hủy để không phát muộn.

Start capture notes đang held và pedal tại t0, không capture nốt đã thả nhưng còn sustain trước khi bắt đầu. Stop ghi đóng tất cả note còn mở và pedal-up tại thời điểm stop, thêm EOT khi export; **không** gọi engine.noteOff hoặc cắt âm thật. Manual panic/blur/reset đóng các nốt và pedal trong recording; pointercancel emit off. Clock không tiến trong AudioContext suspend, nên bản ghi không chèn khoảng tường-thời-gian khi audio bị suspend. Giới hạn100.000 manual event/2giờ; recording quá dài được dừng an toàn.

Exporter tự viết **SMF0, PPQ480, tempo120BPM**, nearest tick → sai số≤0,5tick=~0,521ms. Để FIFO import không đổi vòng đời khi hai nguồn cùng pitch nhả ngược thứ tự, note-on được cấp melodic channel rảnh cho pitch đó (0–15 trừ9), tối đa15 cùng pitch. CC64 broadcast15 melodic channel. Không giữ danh tính source key/pointer trong file SMF, nhưng pitch/velocity/timing/pedal/duration và note instance vẫn round-trip. Blob tải file piano-recording.mid trong browser; URL object được revoke sau khi bắt đầu download.

## 9. Acceptance và evidence

| Hạng mục | PASS/FAIL/UNKNOWN | Evidence |
|---|---|---|
| SMF0/1 PPQ, multi-track/channel, tempo/default/running/VLQ/velocity0 | PASS | tests/frontend/midi.test.ts, fixture literal songBytes/smf; red→green logs. |
| Tick↔seconds tại tempo boundary | PASS | TempoMap test với tick0/480/960/1440 và round-trip sai số1e-7 tick. |
| FIFO overlap + CC64 cross-track/channel + deterministic order | PASS | midi.test.ts, literal note endTick/soundEndTick. |
| Malformed/empty/format2/SMPTE/resource limit/error UI | PASS phạm vi test | Typed error cases + UI bad.mid giữ known.mid; giới hạn có trong parser. Chưa fuzz toàn bộ SMF corpus ngoài fixture. |
| Source manual/playback/channel độc lập | PASS | ownership.test.ts, transport.test.ts; PCM manualStopDifference/manualAfterPlaybackStop=0. |
| Cancel future/pending/seek/speed/transpose/thay bài | PASS | controlled preload/session tests; canceled PCM=0; UI flow. |
| Context suspend/stall/hidden an toàn | PASS trong mô phỏng | fake clock/engine state tests; code hidden listener; không đo sleep thực Windows dài hạn. |
| Play/pause/resume/stop/end/seek/speed10–200/transpose | PASS | transport14 cases; real UI lifecycle; timing PCM reference10/100/200%. |
| Seek giữa held/sustain và exact boundary | PASS | transport restore/end test + MIDI PCM seek>0; giới hạn reattack được công bố. |
| Chord major/minor/inversion/slash/ambiguous/octave | PASS | midi.test.ts literal sets + UI chord C và musical snapshot không tính release. |
| Recorder chỉ manual, CC64, initial/stop/overlap/panic/quantization | PASS | recorder5 cases, sample engine real ownership bus và browser Record→Export→Reimport. |
| Offlinelocalhost-only/VIEN/fullscreen/narrow1366/360 | PASS trong E2E | browser test route chặn external, UI flow/fullscreen/360px, cũ vẫn chạy. |
| Piano Phase03 regression & sample integrity | PASS | 27 test cũ +14 browser cũ giữ lại; decode30 MP3 thật và PCM cũ. |
| Build/ESLint/Ruff/tsc/mypy/frontend/backend/browser | PASS | gate trước version và tests/phase04-release-final.log. |
| start.cmd smoke lần này | PASS | Khi8765 được giải phóng đã gọi launcher nguyên bản; health200, footer0.4.0, MIDI/chord/PCM, Stop giữ manual, record/export/reimport đạt. JSON/ảnh smoke lưu riêng; launcher bytes khớp backup. |
| Nghe loa, route thiết bị, độ trễ nhấn→loa | UNKNOWN | Chưa nghe/đo acoustic/loopback; Analyser/Offline PCM là tín hiệu số. |

Không có FAIL chưa xử lý trong release gate cuối. “PASS phạm vi test” không khẳng định mọi file bất kỳ ngoài format/giới hạn đều đã được thử. Người dùng cần thử file MIDI cá nhân trước nghiệm thu cuối.

## 10. Test, TDD và số đo

Môi trường: Windows11 x64 build26200; Python3.12.4 (.venv), Node24.18.0/npm11.16.0, Playwright1.62.0, Edge158.0.4370.45. Không đổi dependency. Baseline thực chạy scripts/check.py và log tests/phase04-baseline.log: frontend27/backend3/browser14 =44.

Nhóm TDD có log riêng tests/phase04-parser-red.log→parser-green.log, ownership-red→ownership-green, transport-red→transport-green, recorder-red→unit-check, ui-red→ui-green; thêm stall-red, allocation-red→allocation-green, channel-red→channel-green và synthetic-red. Một số test characterization bổ sung đạt ngay để chứng minh hành vi đã có; không gọi chúng là lỗi mới đã sửa. Log PowerShell redirect ban đầu có thể là UTF-16 và chứa NativeCommandError cho unittest stderr; summary/exitcode là căn cứ, các log sau bàn giao được chuẩn hóa UTF-8.

| Nhóm cuối | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| health.test.ts | 2 | 0 | 0 |
| piano.test.ts | 7 | 0 | 0 |
| audio.test.ts | 18 | 0 | 0 |
| midi.test.ts | 24 | 0 | 0 |
| ownership.test.ts | 5 | 0 | 0 |
| transport.test.ts | 14 | 0 | 0 |
| recorder.test.ts | 5 | 0 | 0 |
| **Frontend** | **75** | **0** | **0** |
| Backend unittest | 3 | 0 | 0 |
| Browser E2E | 17 | 0 | 0 |
| **Tổng case thực chạy** | **95** | **0** | **0** |

Browser17 bao gồm14 cũ và3 mới: UI import/transport/record/export/reimport; production parser+transport PCM; synthetic DOM không ghi. Một case audio có nhiều scenario/assert, không đếm chúng thành test riêng. Backend là integration TestClient+SQLite thực; frontend engine/transport unit dùng clock/AudioContext fake để kiểm soát thời gian, không đủ chứng minh audio nếu đứng riêng. Hai harness/audio probe bổ sung sample/engine/HTTP/browser thật.

MIDI PCM: OfflineAudioContext stereo44,1kHz, render7s, fixture có note C4 t0–0,5s/E4 0,5–1,5/G4 1,5–2,5 với tempo change; production transport được bơm bằng clock inject, production engine schedule thật. Reference được schedule từ thời điểm biết trước độc lập. Runtime E2E đồng thời dùng AnalyserNode trên AudioContext thật.

| Đại lượng | Kết quả / tiêu chí |
|---|---|
| File MIDI tạo PCM attack0,06–0,20s | RMS≈0,02170906 ở10/100/200%; >1e-5. |
| Timing so reference100%/10% | RMS difference0 trên0–6s. |
| Timing200% | RMS difference cỡ1,3–1,6e-10; ngưỡng<1e-8 cho sai sốfloat/scheduling. |
| Speed giữ pitch | RMS waveform difference0 ở attack chung0,06–0,20s; cùng playbackRate chỉ timestamp thay. |
| Cancel trước onset | RMS toàn0–6s=0, không dựa vào voice count. |
| Stop cùng C4 playback/manual | Difference với baseline manual=0; stop runtime offline tại0,256s, đo0,4–4s để bỏ fade15ms hợp lệ. |
| Manual pedal không giữ playback | RMS1,2–1,4s=0 sau keyoff+850ms release. |
| Playback pedal không giữ manual | Difference với playback-only sau manual release=0 tại1,2–1,4s. |
| MIDI sustain/seek | sustain RMS1,2–1,4s≈0,00118817; sau release3,1–3,4s=0; seek attack≈0,01714616. |

Gate cuối trên **0.4.0** đã đạt **95/95**, build1.596module; JS249,87kB (gzip80,34kB), CSS20,67kB (gzip5,97kB), mypy8file; ESLint/Ruff/TypeScript/mypy không lỗi hoặc warning. Log cuối bắt đầu Vitest lúc15:04 giờ Việt Nam. Smoke launcher là kiểm tra bổ sung, không cộng vào95test case. Sample regression giải mã30/30 MP3, buffer149.029.952byte tại44,1kHz. Start.cmd và30MP3 đã đối chiếu byte với backup, ZIP backup đã kiểm tra CRC.

Đường dẫn ảnh thật: [tests/phase04-ui-playing.png](tests/phase04-ui-playing.png) (file MIDI đang phát, amber key, timeline) và [tests/phase04-ui-recording.png](tests/phase04-ui-recording.png) (bản ghi sẵn sàng/export), cùng [tests/phase04-launcher-smoke.png](tests/phase04-launcher-smoke.png). Ảnh do Playwright chụp giao diện dist thật, không mockup. Fixture biết trước chỉ nằm trong tests; không dùng bài cá nhân trong báo cáo.

## 11. Bug phát hiện và sửa

- Test ownership chỉ ra manual allocation khi playback đã64voice có thể lấy mất voice bài: tách budget/stealing theo nguồn, thêm regression.
- Test clock gap chỉ ra scheduler chậm có thể schedule attack cũ: pause/cancel khi vượt horizon, không phát bù hàng loạt nốt muộn.
- Test synthetic pointer gây setPointerCapture với pointerID không có thực: chặn untrusted pointerdown và keydown ở UI, không ghi nốt synthetic. Playwright keyboard/mouse thật vẫn PASS.
- Panic toàn engine có thể làm input còn Space/key state cũ: thêm manualEpoch và sync registry trước event kế tiếp, kiểm thử giữ Space khi panic.
- Hạn chế Phase03 future noteOff/setSustain mutate sớm được tránh bằng API scheduleNote playback riêng với toàn lifetime, không dùng API manual để queue future.
- Warning hook cleanup import revision đã được sửa bằng callback invalidate ổn định; gate cuối không còn warning lint. Một fixture tempo track ban đầu thiếu status sau delta đã được sửa trước triển khai parser, không coi là bug sản phẩm.

## 12. Hạn chế và việc cần nghiệm thu

- Chưa nghe loa laptop, chưa đo key-to-speaker/end-to-end latency; baseLatency vẫn chỉ do browser báo. Chưa chứng minh route âm thanh Windows/volume hệ thống hoặc hardware rollover.
- Chỉ Edge hiện có được kiểm chứng; chưa fuzz corpus file lớn hoặc stress95voice/tải CPU kéo dài. Resource limit không thay benchmark; có thể pause khi máy không bơm kịp100ms.
- Một lớp sample/timbre theo velocity gain, finite decay; không GM instruments, percussion, pitchbend/SysEx/effects/controller ngoài64. Seek/reconfigure có attack mới; không offset waveform.
- Chord chỉ major/minor ba pitch class, chung manual+playback; không suy root khi thiếu nốt, không recognition nâng cao.
- Recording không lưu lịch sử/DB, không preserve các event MIDI từ bài import; export là bản ghi manual mới. Tối đa15 equal-pitch nguồn khi export và15channel CC broadcast. Không có audio recording/export WAV.
- start.cmd giữ nguyên và smoke Phase04 đã PASS sau khi cổng được giải phóng. Không terminate tiến trình người dùng; chỉ dừng server do nhiệm vụ mở. Chưa xác minh bằng nghe loa con người, dù runtime AnalyserNode đã thấy PCM.

## 13. Hướng dẫn nghiệm thu và khởi chạy

Trong PowerShell: `Set-Location -LiteralPath 'C:/work/AI-Piano-Studio'`; mở `.\start.cmd`, browser `http://127.0.0.1:8765`. Nếu phiên cũ đang mở, reload trang trước; chưa cần chạy launcher thứ hai. Nếu muốn restart, người dùng tự Ctrl+C tại cửa sổ server của mình rồi mở start.cmd lại.

1. Dùng **Mở MIDI** chọn file `.mid/.midi` cá nhân; xác nhận tên/track/note/BPM rồi Play. Kiểm tra tai nghe/loa Windows có tiếng piano.
2. Thử speed10/100/200%, transpose±2, seek vào nốt dài/pedal; pause/resume/stop và Play sau End. Đánh C4 tay cùng bài rồi Stop MIDI, tay còn giữ phải còn tiếng.
3. Thử Space với manual và CC64 bài, volume đang ngân, chord C/Am/C/E. Mở file lỗi để xác nhận bài cũ còn nguyên.
4. Ghi→chơi bằng keyboard/chuột+Space→dừng khi vẫn giữ một phím/pedal→export; tiếng manual thật không bị cắt bởi Stop Recording. Import lại file xuất, nghe/timing/pedal và duration.
5. VI/EN, fullscreen và cửa sổ nhỏ; đảm bảo marker amber/manual phân biệt. Báo lại file/chuỗi thao tác nếu có lỗi; không đưa nhạc riêng vào log bàn giao công khai.

Chạy kiểm tra: `.venv\Scripts\python.exe scripts\check.py`. Đặt PIANO_MIDI_AUDIO_REPORT, PIANO_AUDIO_REPORT, PIANO_PHASE04_SCREENSHOT để lưu báo cáo mới vào tests. Không ghi đè artifact Phase03. Test tự chọn Edge nếu thiếu ChromiumPlaywright, sử dụng server/DB riêng.

## 14. Backup, rollback và điểm dừng

Backup trước sửa có timestamp: **`C:/work/AI-Piano-Studio-before-phase04-20261129-144547.zip`** (~7,4MB), gồm source/config/docs/samples/tests/dist; loại node_modules/.venv/cache. Backup Phase03 cũ giữ nguyên. Không có commit Git để revert.

Rollback an toàn: dừng **phiên do người dùng sở hữu khi người dùng muốn rollback**, giữ bản0.4 hiện tại ở thư mục riêng; giải nén backup vào một thư mục sibling mới, kiểm tra root có package.json0.3.0/start.cmd/dist và dùng môi trường phù hợp. Không giải nén chồng lên thay đổi mới, không xóa workspace bằng đường dẫn tính toán. Preferences v1 tương thích; DB schema không đổi. Source sample byte/license vẫn như cũ.

Điểm dừng: Phase04 đã có code, dist và bằng chứng tự động để review; Phase05 Falling Notes chưa bắt đầu. Technical Lead đọc handoff này, kiểm tra file MIDI cá nhân/loa/launcher rồi mới giao việc tiếp. Future Falling Notes nên dùng MidiSong raw ticks/notes/TempoMap và transport audio position; không đưa rAF thành audio clock, không đổi ownership/session semantics hoặc sample license.
