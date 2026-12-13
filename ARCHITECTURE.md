# Kiến trúc

Các mục có số phiên bản mô tả lần bổ sung từng lớp.

## Bản portable Windows

Gói Windows chạy CPython 3.12.10 nhúng, dependency production theo hai lock hash, CRT tại thư mục runtime và Basic Pitch ONNX CPU. `app/dist` chứa bản build Vite, mẫu Salamander và bài mẫu. Backend FastAPI định tuyến API, thư viện, SQLite v4, media và hàng đợi AI. Trình duyệt tiếp tục sở hữu Web Audio clock, sampler và MIDI transport.

Launcher giữ khóa theo thư mục dữ liệu, kiểm tra SQLite qua health, phục vụ loopback và lưu PID cùng executable/owner. `stop.cmd` yêu cầu shutdown hợp tác dùng token phiên. Uvicorn đóng worker trước khi nhả khóa dữ liệu. Cài đặt tạo ZIP phiên bản 1 cùng manifest SHA-256. Launcher chỉ áp dụng dữ liệu đã xác thực khi giữ khóa dữ liệu độc quyền và đưa bộ dữ liệu cũ vào thư mục rollback. Nhật ký restore cho phép hoàn tất lần khởi động tiếp theo nếu quá trình di chuyển bị ngắt. [Cài đặt](INSTALLATION.md) · [Kế hoạch triển khai](DEPLOYMENT_PLAN.md)

## Server-local · Phase 13

Ubuntu lắp venv CPython 3.12 từ wheel Linux x64 khóa SHA-256. Linux entry point dùng cùng model và thuật toán Basic Pitch với Windows. Fingerprint Linux gồm nền tảng và hash lock để cache cùng fixture có nguồn gốc rõ ràng. Windows dùng Job Object. Linux dùng session riêng, SIGTERM với SIGKILL sau 2 giây nếu cần, chặn worker sống qua backend chết bằng parent-death signal và đồng bộ phục hồi bằng lease. Cả hai nhánh cùng giới hạn một job inference hoạt động mỗi thư mục dữ liệu.

Linux launcher và app giữ các lease riêng để bảo vệ một phiên Uvicorn, áp dụng ZIP restore tại startup rồi mở SQLite v4. FastAPI duy trì bảo vệ cùng origin trên toàn bộ server-local, bao gồm lịch sử, dữ liệu và health. App bỏ qua forwarded headers. Dockerfile gắn code/model chỉ đọc và dữ liệu trên named volume. Caddy là proxy tùy chọn qua cùng origin trên loopback. Browser luôn giữ audio clock và transport. [Vận hành](SERVER_OPERATIONS.md) · [Docker](DOCKER_DEPLOYMENT.md)

## Server-auth · Phase 14

Schema tài khoản v5 quản lý Argon2id, phiên hash token, quota và vai trò. Backend định tuyến các API riêng vào database/media của principal đã xác thực. Mỗi tenant dùng payload v4 nên các luồng Studio và định dạng user export tiếp tục tương thích. Hàng đợi chia sẻ một worker, còn cache theo owner. Admin quản trị trạng thái, phiên, quota và queue. Full backup/restore chỉ thực hiện qua CLI có lease. [Kiến trúc bảo mật](SECURITY_ARCHITECTURE.md)

## Kiến trúc nguồn

Ứng dụng web local. Bản phát hành phục vụ giao diện đã build và API cùng origin qua FastAPI tại 127.0.0.1:8765. Khi phát triển, Vite proxy /api tới cổng này. Không cần CORS. SQLite dùng thư viện chuẩn Python, khởi tạo hoặc nâng schema lên phiên bản 4 trong một giao dịch, không giữ connection xuyên request.
- frontend/src chứa UI React/TypeScript, hợp đồng health và các module giao diện. Vite + Tailwind CSS đóng gói toàn bộ tài nguyên tĩnh. Không phụ thuộc CDN khi sử dụng.
- backend/studio chứa application factory, lifespan, health và khởi tạo cơ sở dữ liệu. GET /api/health thực hiện truy vấn SQLite thực, trả 503 khi mất kết nối.
- tests/frontend, tests/test_backend.py chứa kiểm thử riêng của từng lớp. Thư mục dist là sản phẩm build có thể tạo lại.
- Phase 03 dùng engine độc lập với React, chạy Web Audio API trực tiếp và sample nạp theo nhu cầu. Cùng MIDI ID 21–108 cho input/audio. Transport MIDI và worker AI vẫn chưa triển khai; khi có transport sẽ dùng audio clock.

## Thành phần của UI Foundation

| Module | Trách nhiệm |
|---|---|
| frontend/src/piano.ts | Mô hình hình học 52 phím trắng/36 phím đen. Định danh MIDI 21–108, nhãn QWERTY vật lý, các giới hạn quãng tám/zoom và xác thực preferences phiên bản 1. |
| frontend/src/Keyboard.tsx | Hiển thị/cuộn/điều hướng, gắn listener input và pointer capture. Nốt chọn, nguồn giữ và voice đang ngân là các trạng thái riêng. |
| frontend/src/Instrument.tsx | Canvas vẽ phối cảnh từ cùng mô hình 88 nốt. Chỉ vẽ lại khi kích thước, nốt hoặc quãng tám đổi. ResizeObserver được giải phóng khi unmount, giới hạn DPR ở 2. |
| frontend/src/App.tsx | Shell, inspector, cài đặt, dialog, fullscreen, library/timeline trống. Đọc/ghi thiết lập theo origin. Thăm dò API có timeout. Chỉ đo FPS bằng requestAnimationFrame khi bật debug. |
| frontend/src/i18n.ts | Từ điển Việt/Anh cùng hợp đồng kiểu. UI dùng tiếng Việt lần mở đầu. |
| scripts/check.py, scripts/browser_test.py | Cổng kiểm thử và bộ E2E chạy trên bản dist thực qua Uvicorn cùng cơ sở dữ liệu tạm. |

localStorage phù hợp với tùy chọn hiển thị từng trình duyệt và hoạt động khi API gián đoạn. SQLite đã có cơ chế khởi tạo/version cùng bảng preferences nền tảng; bản này chưa dùng bảng đó để đồng bộ các thiết lập UI. Phase 08 thêm metadata thư viện, tệp media và cache trong migration v3. Mọi listener, timer và animation loop của UI đều có cleanup.

Phiên bản này dùng Canvas cho sơ đồ nhạc cụ và DOM cho các phím có focus. Dùng React, TypeScript, Vite, Tailwind CSS, FastAPI và SQLite như stack đã chọn. Gói Windows có wheel CPython 3.12 x64 và lock kèm SHA-256. start.cmd dùng pip offline và chỉ bind loopback.

## Piano Engine · 0.3.0

| Module | Trách nhiệm |
|---|---|
| frontend/src/audio/PianoEngine.ts | AudioContext, cache AudioBuffer/promise, voice, pedal, release, volume, cleanup và snapshot chỉ chứa metadata. |
| frontend/src/PianoInput.ts | Gán source ID cho từng event.code/pointerId; keyup dùng ID cũ, không tính lại MIDI. Chặn repeat/modifier/editing, Space và panic. |
| frontend/src/AudioControls.tsx | Điều khiển âm thanh VI/EN và editor 13 phím chữ có kiểm tra trùng. |
| frontend/public/samples/salamander | 30 MP3, README upstream, ATTRIBUTION.txt và manifest nguồn/byte/SHA-256. Vite sao chép nguyên vào dist. |
| tests/audio_harness.ts, tests/audio_probe.js | Harness đo PCM offline bằng engine thật, và probe quan sát AudioContext thật của dist. Chỉ được browser test nạp từ thư mục tạm, không có trong sản phẩm. |

### Quyết định dùng Web Audio API trực tiếp

Tone.js là ưu tiên ban đầu. Phase 03 cần ownership theo từng nguồn, hủy press đang chờ decode, sustain theo từng voice và kiểm thử OfflineAudioContext; chưa cần transport/effects của Tone. Dùng AudioBufferSourceNode → GainNode của từng voice → master GainNode → destination giúp quản lý chính xác vòng đời này, không thêm dependency hay scheduling look-ahead. Bundle JS cuối 229,27 kB (gzip 73,64 kB), so với baseline 217,26 kB (gzip 69,46 kB). Đây không phải benchmark chứng minh độ trễ tốt hơn Tone.js. Không có oscillator, model hoặc audio bytes trong React state.

### Hợp đồng engine và xử lý âm

- `noteOn(midi, velocity, sourceId, when?)`, `noteOff(sourceId, when?)`, `setSustain(down, when?)`, `setVolume(value, when?)`, `allNotesOff()`, `dispose()`. Tham số thời gian dùng giây trên clock của context; có thể cấp OfflineAudioContext để render kiểm thử. noteOn trả Promise khi load/start đã xử lý.
- Mỗi source ID đang giữ có một press riêng. Hai nguồn cùng MIDI có hai voice; nhả một nguồn không dừng nguồn kia. Khi đánh lại, voice cũ được phép hoàn thành release trong khi voice mới bắt đầu.
- 30 nốt gốc cách nhau ba bán âm; chọn nốt gần nhất và dùng `2 ** ((midi - root) / 12)`, sai khác tối đa một bán âm, có sample gốc A0 và C8. Không loop sample. Độ dài MP3 giải mã đo được khoảng 3,88–25 giây.
- Attack 4 ms, release tuyến tính 850 ms. Pedal-up chỉ release voice không còn held. Anchor gain tại đúng thời điểm release để ramp không làm giảm âm trước thời điểm nhả pedal. Velocity mô phỏng dùng gain `velocity ** 1.5`; master mặc định 70%, hệ số headroom 0,5 và smoothing 10 ms khi đổi volume. Không thay đổi timbre theo velocity.
- Tối đa 64 voice trong tập phát, ưu tiên thu hồi voice không còn held rồi voice cũ nhất. Fade thu hồi 15 ms; tối đa 8 tail thu hồi tạm thời. `onended` disconnect source/gain và bỏ khỏi tập; dispose đóng context thuộc engine, xóa cache và listeners. Panic fade 15 ms, xóa presses và pedal ngay.

### Lazy loading và vòng đời

Không tạo AudioContext hoặc request sample lúc mở studio. User gesture gọi unlock/resume; nút bật/nạp chỉ chuẩn bị các nốt gốc cần cho quãng đang chọn. Phím khác nạp theo nhu cầu. Cache chia sẻ cả request/decode đang chạy và AudioBuffer hoàn tất, không giải mã lại cho mỗi lần đánh. HTTP timeout 15 giây, lỗi có trạng thái VI/EN và thử lại. Failed load không nằm trong cache.

Mỗi note-on giữ một object press; sau await chỉ phát nếu chính object đó vẫn thuộc source ID. Nhả phím, panic hoặc dispose vô hiệu hóa press ngay, kể cả đang sustain. Generation bảo vệ cache khi dispose hoặc unmount; async warm-up không tạo lại context đã đóng.

Dung lượng MP3 2.012.677 byte (1,919 MiB). PCM float32 stereo giải mã ở 44,1 kHz: cả 30 file 149.029.952 byte (142,126 MiB); riêng quãng C4 khoảng 25,43 MiB. Đây là dung lượng buffer tính từ số frame/channel, không phải RAM tổng của trình duyệt; sample rate khác có thể khác. Cache tối đa 30 sample, giữ đến dispose để tránh decode lại.

### Input, UI và preferences

Listener keyup giải phóng source ID đã ghi lúc keydown bất kể modifier/mapping thay đổi. Pointer capture và window pointerup/pointercancel/lostpointercapture xử lý nhả ngoài phím. Blur, document.hidden, modal, unmount/chuyển trang, đổi octave hoặc mapping gọi panic. Chính sách đổi octave/mapping là dừng ngay nốt cũ; không tự chuyển nốt đang giữ sang octave mới. Bỏ qua auto-repeat và nhập trong input/textarea/select/contenteditable/dialog. Space chỉ chặn cuộn khi dùng làm pedal trong phòng đàn. Focus vào slider không ngắt voice; volume vẫn ảnh hưởng âm đang ngân.

React dùng snapshot qua useSyncExternalStore: selected là nốt đang xem, held là presses, sounding là voices gồm release. Preferences giữ key `ai-piano-studio.view.v1`, bổ sung bindings/volume/velocity có xác thực và fallback; dữ liệu 0.2.0 vẫn đọc được. Chỉ cho gán 13 chữ A–Z duy nhất; thông báo trùng, reset mapping hoặc reset toàn bộ.

Debug chỉ hiển thị `AudioContext.baseLatency` do browser báo, hoặc “Không có số liệu / No data”. Không gọi đó là độ trễ nhấn-phím-đến-loa. Mục tiêu cảm giác chơi/latency thực cần kiểm tra trực tiếp trên loa laptop.

## MIDI Engine · 0.4.0

`frontend/src/midi/` độc lập React: types.ts (MidiSong/MidiNote/MidiEvent/MidiError), parser.ts (SMF 0/1 PPQ), tempoMap.ts (TempoMap), transport.ts (MidiTransport), recorder.ts (MidiRecorder), exporter.ts (exportRecording), chords.ts (recognizeChord). MidiControls.tsx là lớp UI; strings.ts chứa VI/EN có hợp đồng kiểu. Không thêm dependency, không đổi schema/backend API.

Parser giữ event tick/track/order/channel/data/meta, note tick/endTick/soundEndTick và các thời gian tương ứng. Thứ tự toàn cục là tick → track index → order trong track; tempo trùng tick lấy event cuối. Note pairing FIFO trong từng track/channel/pitch; CC64 gộp theo MIDI channel trên mọi track. `soundEndTick` là key-off nếu pedal không giữ, hoặc pedal-up tiếp theo/end bài. Metadata không được thực thi nhưng còn trong model; SysEx/program/expression/CC ngoài64 được giữ và cảnh báo. Giới hạn 8 MiB, 256 track, 200.000 event, 2 giờ; reject format2/SMPTE/invalid/empty bằng MidiError. UI chỉ thay bài sau parse thành công.

Transport giữ MidiSong ngoài React state, snapshot chỉ metadata/cursor. Clock duy nhất là engine.now() = AudioContext.currentTime; setInterval 25 ms chỉ bơm hàng đợi tới horizon100 ms, lead40 ms. Preload tập sample theo những pitch được phát sau transpose trước khi chạy. Token revision ngăn promise preload cũ khởi động session đã bị thay đổi. Mỗi lần play/resume/reconfigure dùng scope playback:<serial>; engine.scheduleNote tạo voice đã có start/keyEnd/effectiveEnd và release envelope, không đẩy future noteOff/setSustain vào API manual cũ.

API thêm vào PianoEngine: now/isRunning/refresh, scheduleNote(scope,id,midi,velocity,start,end,keyEnd?,channel?), cancelScope(scope,channel?), panicManual, getManualEpoch/manualState/onManual. Voice playback có scope/id/channel; manual vẫn dùng presses/sourceId key/pointer và một pedal chung. Pedal playback được biên dịch từ raw CC64 từng channel thành effective ends trong parser, nên không thể giữ voice manual. cancelScope dừng source tương lai trước start, fade source đã bắt đầu 15 ms, không xóa presses/pedal manual. Voice budgets tách nhau: tối đa64 manual +8 retiring tail và64 playback; playback không lấy voice manual, manual không lấy voice playback.

PianoInput.panic dùng panicManual; blur/modal/octave/mapping/unmount chỉ xóa manual. Dừng mọi nốt trên UI gọi transport.stop + engine.allNotesOff. Epoch làm PianoInput bỏ keys/Space đã stale sau panic toàn engine. DOM synthetic keydown/pointerdown không được coi là thao tác chơi; Playwright key/mouse thật vẫn hoạt động. Engine statechange không running panic và transport pump chuyển paused. Hidden document hoặc khoảng cách hai pump >horizon làm pause/cancel an toàn.

Seek boundary: restore note.start < target < note.end; queue chỉ chứa start >= target. Nốt exact-boundary không phát hai lần, note đã hết effective end không restore. Pause/seek khi dừng im lặng; Play resume tái đánh nốt còn active tại đích, không cố phục hồi waveform offset. Stop đưa về0, Play sau ended bắt đầu lại. Speed thay khoảng cách thời gian theo1/speed, không đổi playbackRate; transpose chỉ đổi pitch phát, không sửa model. GM channel10 và pitch ngoài21–108 được bỏ qua/đếm. Timeline/BPM là thời gian/tempo bài gốc; speed là hệ số riêng.

Snapshot audio thêm manualActive/playbackActive, musical active loại release tails, playback tính theo start/end thật; sounding vẫn là voice kể cả tail. Chord nhận major/minor từ đúng3 pitch class và bass thấp nhất, lặp octave được gộp; ambiguous/thiếu nốt trả null. UI ghi rõ phân tích manual+MIDI, marker amber cho playback và viền cyan cho giữ tay.

Recorder nghe riêng onManual (on/off/pedal/reset); scheduler không emit bus này. Clock ghi là context.currentTime tương đối. Start capture notes/pedal đang held; stop/reset đóng note-off/pedal-up trong recording, không thay engine thật. Giới hạn100.000 sự kiện và2 giờ. Export SMF0, PPQ480,120BPM, round-to-nearest tick (nửa tick≈0,521ms). Các nguồn cùng pitch chồng lấn được gán channel melodic riêng (tối đa15), CC64 broadcast melodic channels để preserve sustain và reverse-order release khi import FIFO.

`tests/midi_audio_harness.ts` dùng parser+transport+PianoEngine production và OfflineAudioContext để đo PCM/timing/speed/pedal/cancel; reference schedule được tính từ fixture có thời điểm biết trước. Adapter clock inject chỉ phục vụ render offline; runtime dùng AudioContext thật. Browser E2E chạy dist bằng FastAPI/cổngDB tạm, probe AnalyserNode output thật. Xem PHASE04_MIDI_ENGINE_HANDOFF.md cho API/acceptance đầy đủ và các giới hạn.

## Phím đàn và nốt rơi · 0.5.0

`MidiTransport.position()` chiếu thời gian audio sang giây trong bài bằng điểm neo và hệ số speed. Khi pause, stop hoặc seek trong lúc dừng, vị trí là cursor trong snapshot. Timeline và BPM đọc snapshot của cùng transport. Renderer lấy vị trí hiện tại tại lần vẽ. rAF chỉ quyết định lúc vẽ.

`PianoEngine.scheduleNote` giữ khoảng nhấn và khoảng pedal tương ứng với lịch native của từng nốt. `readKeys()` trả 88 cờ kết hợp cho manual, MIDI và pedal. Việc sample kết thúc tự nhiên không làm mất note-off của một phím dài. Cancel theo scope/channel xóa các khoảng thuộc nguồn đó. KeyLights chỉ thông báo khi các cờ đổi và giải phóng rAF khi hết subscriber. Keyboard và Instrument đọc cùng snapshot. Nốt chọn vẫn thuộc điều hướng của người dùng.

`ScoreView` lập chỉ mục một lần cho mỗi bài. Từng cao độ chứa danh sách theo onset và cây lưu key-off lớn nhất của mỗi đoạn. Truy vấn cắt nhánh đã hết hoặc chưa vào cửa sổ, bỏ cột ngoài viewport, kênh trống và pitch ngoài đàn. Khoảng dùng để vẽ là [start, keyEnd). Cột dùng hình học `piano.ts`, zoom và scrollLeft của phím thực. Canvas giới hạn DPR ở 2, phục hồi ảnh từ vị trí mới khi seek, resize, đổi bộ lọc hay fullscreen. Bộ lọc, thời gian nhìn trước và màu nằm ở lớp hiển thị. Phần lập lịch âm thanh vẫn dùng horizon 100 ms riêng.

Chế độ căn bài dựa trên pitch sau transpose. Auto Follow áp dụng cho zoom thủ công, có vùng dung sai 12%, thời gian nghỉ giữa hai lần dịch và ưu tiên thao tác đang diễn ra. Các thành phần dùng selector hoặc snapshot giữ định danh để vị trí nốt rơi mỗi frame không đưa cả App qua một lượt render.

## Guided Learning Engine · Phase 06

`learning/lesson.ts` lấy note instance từ parser, phân tay bằng cùng hàm `classifyHand` với ScoreView, áp dụng transpose rồi tạo nhóm theo tick. Mỗi nhóm chứa các instance/hand, tập pitch duy nhất, ID bài + tick và trạng thái của lượt luyện. Tempo map đã xác định giây của từng onset. Bộ chọn tay/track học tập tách biệt với view. Tập target ID cho phép scheduler quyết định theo từng instance kể cả khi đệm và giai điệu trùng cao độ.

`LearningEngine` độc lập React. `PracticePolicy` cung cấp cho transport điều kiện phát, bộ lọc instance, thời điểm barrier kế tiếp và hàm reset cho thao tác thay đổi cursor. Transport chặn onset tại hoặc sau barrier trước khi gọi Web Audio. Nốt đệm bắt đầu trước đó được giới hạn keyEnd/end tại barrier. Khi đến điểm chờ, transport đóng scope theo quy tắc pause, giữ cursor chính xác và giải phóng timer. Sau khi đủ pitch hoặc skip, một session mới lấy AudioContext.currentTime làm mốc và tái dựng nốt đệm giao với cursor. Mảng prefix max end hỗ trợ tìm vùng tái dựng, danh sách pitch preload tái sử dụng theo bài.

Bus manual cung cấp attack từ nguồn key/pointer đã được PianoInput gắn ID. Learning nghe cùng bus với recorder qua subscription riêng. Matching không phát âm, không phát sinh input và chỉ thay trạng thái tạm trong RAM. Manual panic khi đổi quãng cho phép tiếp tục hợp âm đã đánh dở. Global panic reset lượt luyện, audio suspend hoặc rời tab đưa transport về pause.

App dùng selector mode và `KeySelection` tách nốt chọn khỏi state toàn trang. LearningControls và Keyboard đăng ký snapshot nhóm. FallingNotes tiếp tục đọc chung transport, chỉ chạy rAF khi cần. Chế độ học liên tục tìm nhóm lân cận bằng tìm kiếm nhị phân và cửa sổ theo giây audio. [Chi tiết barrier, matching và bằng chứng](PHASE06_GUIDED_LEARNING_HANDOFF.md)

## Scoring và Practice · Phase 07

LearningEngine cung cấp các nhóm pitch có thể chơi. ScoreRun ghép từng manual attack với mục tiêu gần nhất trên cùng pitch, dùng mốc AudioContext của MidiTransport. PracticeSession sở hữu vòng đời một lượt, recorder, thống kê Wait và thao tác đổi lại nguồn khi kết thúc replay. Scheduler trực tiếp cắt lịch native ở B. Mỗi vòng mới dùng scope playback và session ID riêng.

FastAPI mở SQLite theo request. Migration v2 thêm bảng kết quả cùng chỉ mục theo ngày và fingerprint. API cục bộ nhận bản tổng hợp tối đa 64 KiB và giữ tính idempotent theo UUID. Trang lịch sử lọc ngày trong múi giờ máy và chỉ so các lượt hoàn thành có cùng cấu hình. [Công thức, schema và giao diện API](PHASE07_SCORING_PRACTICE_HANDOFF.md)

## Music Library · Phase 08

Adapter Mutopia đọc catalog theo trang và RDF theo bản phối. Hai worker nhận nội dung vào staging, xác thực file, kiểm tra hash và công bố vào SQLite/filesystem. Backend nhúng bundle parser production bằng quickjs-ng. Frontend dùng lại parser, transport, recorder và fingerprint Phase 07. Audio preview dùng phần tử audio. SQLite v3 thêm library_songs, song_sources, managed_media và catalog_cache. Chi tiết hợp đồng API, quy tắc ownership khi phục hồi và ranh giới HTTPS nằm trong báo cáo Phase 08. [Bàn giao Phase 08](PHASE08_ONLINE_MUSIC_LIBRARY_HANDOFF.md)

## Audio-to-MIDI · Phase 09

React chọn asset WAV/MP3 bằng SHA-256. FastAPI giữ metadata và trạng thái trong SQLite v4. Mỗi lần chạy có UUID, thư mục riêng và khóa hệ điều hành cho một lượt inference trên cùng thư mục dữ liệu. Worker Python dùng venv AI tùy chọn, ONNX Runtime CPU và model đã kiểm hash. Payload MIDI được kiểm bởi cùng parser Phase 04 trước khi công bố. Khi lưu vào thư viện, MIDI có ID là hash byte thực. Chế độ luyện và lịch sử dùng lại ID này. [Hợp đồng API, cache, giới hạn và vòng đời tệp](PHASE09_AI_TRANSCRIPTION_HANDOFF.md)

## Preset transcription · Phase 09B

Bộ trích nốt dùng chung weights ONNX. Piano Clean ước lượng lúc nhả phím từ activation sau attack. Worker báo số candidate, số nốt đã loại và thời gian từng bước. Fingerprint của job bao gồm cấu hình thực, phiên bản pipeline và phiên bản hậu xử lý. Trace chi tiết chỉ được yêu cầu bởi công cụ đánh giá. [Bàn giao Phase 09B](PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md)

## Arrangement Studio · Phase 10

Lịch sửa nốt giữ tick, PPQ, pitch, velocity, track và channel. Bộ phối, quantize và serializer chạy trong trình duyệt. MIDI đầu ra được parse bằng parser production trên trình duyệt và được xác thực lại khi lưu. Preview A/B dùng cùng MidiTransport và PianoEngine với Studio. File và lịch sử dùng fingerprint SHA-256 của MIDI xuất. API `POST /api/library/arrangements/{parent}?name=&level=` nhận SMF và lưu quan hệ nguồn qua metadata trên SQLite v4. API dùng URL tương đối; dữ liệu cấu hình qua PIANO_STUDIO_DATA; bộ phối hoạt động độc lập với runtime AI. [Bàn giao Phase 10](PHASE10_AI_ARRANGEMENT_HANDOFF.md)

## Hiệu năng và chẩn đoán · Phase 11

Router trạng thái trong App nạp riêng màn hình Arrangement, thư viện, AI, lịch sử và Hệ thống. Piano roll lập chỉ mục các khoảng nốt theo pitch. Backend dùng truy vấn đếm không join metadata khi không có từ khóa. Endpoint /api/system chạy theo yêu cầu của popup, đo working set theo hệ điều hành và đọc trạng thái thực từ SQLite/runtime. AudioContext và transport thuộc vòng đời App. [Bàn giao Phase 11](PHASE11_PERFORMANCE_HANDOFF.md) · [Khả năng chạy trên máy chủ](SERVER_READINESS.md)

## Phase 15A · TLS staging và vận hành

Caddy khai báo TLS cho `localhost`, nhận một cổng loopback. Uvicorn dùng Unix socket private, xác minh Host và proxy proof, bỏ các forwarded header trước khi thiết lập scheme HTTPS. Profile `server-auth-https` dùng registry và cookie riêng rồi chuyển request đã xác thực đến các tenant như Phase 14. Xác thực API, media và SQLite được giữ trong một process với một AI worker CPU.

Admin có uptime, CPU, SQLite health, RAM, queue, số user, storage và thời điểm backup. Client health chỉ nhận `{"status":"ok"}`. Operator backup v5 offline có checksum và restore sang data path mới. Caddy sidecar Docker dùng Unix socket qua volume riêng. [HTTPS Deployment](HTTPS_DEPLOYMENT.md)

## Phase 15B · Private HTTPS

`server-auth-private` cấu hình origin RFC 1918 IPv4 hoặc hostname `.home.arpa` chính xác, port ngoài tách port bind khi dùng WSL NAT. Caddy so Host và SNI, cho phép client IP SAN v4 không gửi SNI, và xác minh proof qua socket trước khi backend đặt scheme HTTPS. `__Host-piano_private` và marker dữ liệu tách riêng pilot. NAT giữ Caddy trên loopback, phương án Windows forward chỉ sau duyệt danh sách thiết bị. Bucket login chung cho ingress, kèm bucket username. [Vận hành private](PRIVATE_SERVER_OPERATIONS.md)
