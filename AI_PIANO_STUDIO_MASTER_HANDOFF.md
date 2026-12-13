# AI Piano Studio — Bàn giao kỹ thuật tổng hợp

> **Checkpoint lịch sử 0.3.0.** Bản mới là **0.4.0 / Phase 04**. Xem [PHASE04_MIDI_ENGINE_HANDOFF.md](PHASE04_MIDI_ENGINE_HANDOFF.md), PROGRESS.md và TEST_REPORT.md. Nội dung dưới giữ làm bằng chứng trước Phase 04; các nhận định MIDI NOT_STARTED không còn mô tả bản mới.

Ngày đối chiếu: **29/11/2026**, múi giờ **Asia/Saigon**. Người nhận: AI Technical Lead mới. Đây là bản tổng hợp từ tài liệu, source trên đĩa và lần chạy kiểm thử trong nhiệm vụ bàn giao; không cần cuộc hội thoại cũ để tiếp quản.

## 0. Kết luận và quy ước bằng chứng

- Workspace: thư mục checkout AI-Piano-Studio của operator.
- Project root thực tế: **`C:/work/AI-Piano-Studio`**, có package.json, start.cmd, frontend, backend, dist và PROGRESS.md.
- Phiên bản **0.3.0**, khớp package.json, hai vị trí version của package-lock.json, FastAPI trong app.py và footer trong App.tsx. Build mới vẫn tạo `dist/assets/index-C51-GLP5.js` và `index-B-98sk50.css`.
- Phase 01–03 đã triển khai; Phase 03 đạt nghiệm thu tự động. **Phase 04–12 chưa bắt đầu**. Chưa có xác nhận nghe trực tiếp loa laptop.
- Đã chạy lại toàn bộ `scripts/check.py`: **44 PASS, 0 FAIL, 0 SKIP**. Build, lint và typecheck đạt. Kết quả mới nằm ở [tests/handoff-validation.log](tests/handoff-validation.log), PCM mới ở [tests/handoff-audio-measurements.json](tests/handoff-audio-measurements.json).
- Không có repository Git tại root/ancestor mà Git nhận diện: status, log và diff đều trả “not a git repository”. Không xác định được commit hoặc thay đổi chưa commit; không được diễn giải là working tree sạch. Không reset/ghi đè source nào.
- Trong nhiệm vụ này chỉ tạo tài liệu và bằng chứng test mới; chạy release gate có tạo lại dist/cache. Không refactor, sửa runtime code, đổi version, cài dependency hoặc triển khai phase mới. E2E tự tạo server/cổng/DB tạm; không dừng tiến trình ứng dụng của người dùng. Cổng 8765 không có listener lúc kiểm tra ban đầu.

Quy ước: **PASS** = có hành vi đã kiểm chứng trong phạm vi nêu; **FAIL** = hành vi yêu cầu đã thử và sai; **UNKNOWN** = chưa đủ chứng cứ; **NOT_STARTED** = chưa thấy triển khai trong source. Code có sẵn không tự động đồng nghĩa PASS. “MIDI ID” trong piano.ts chỉ là số định danh nốt, không phải MIDI file engine.

Các đường dẫn tương đối dưới đây tính từ project root. Bằng chứng chính:

| Mã | Nguồn bằng chứng |
|---|---|
| E1 | [package.json](package.json), [package-lock.json](package-lock.json), [backend/studio/app.py](backend/studio/app.py), [frontend/src/App.tsx](frontend/src/App.tsx): version và entry points. |
| E2 | [PianoEngine.ts](frontend/src/audio/PianoEngine.ts), [PianoInput.ts](frontend/src/PianoInput.ts), [piano.ts](frontend/src/piano.ts), [Keyboard.tsx](frontend/src/Keyboard.tsx), [AudioControls.tsx](frontend/src/AudioControls.tsx): hành vi audio/input. |
| E3 | [scripts/check.py](scripts/check.py), [scripts/browser_test.py](scripts/browser_test.py), tests/frontend, tests/test_backend.py: kiểm thử có thể chạy lại. |
| E4 | tests/handoff-validation.log và tests/handoff-audio-measurements.json: kết quả mới của nhiệm vụ này, 29/11/2026, lượt Vitest bắt đầu khoảng 14:31 giờ Việt Nam. |
| E5 | [TEST_REPORT.md](TEST_REPORT.md), tests/phase03-check.log, tests/audio-measurements.json, tests/studio-phase03.png, tests/launcher-phase03.png: bằng chứng/báo cáo phiên trước. Không gán thành phép thử mới. |
| E6 | [AGENTS.md](AGENTS.md), [PROGRESS.md](PROGRESS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), [README.md](README.md): quy tắc và định hướng đã lưu. |
| E7 | [ATTRIBUTION.txt](frontend/public/samples/salamander/ATTRIBUTION.txt), README upstream, manifest.json cùng thư mục, [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt): nguồn sample và giấy phép. |

Đã tìm các Markdown dự án trong workspace, bỏ dependency/vendor/cache/dist: chỉ có bảy tài liệu quản lý ở E6/E5 trước khi tạo bản này; không thấy checkpoint, thiết kế Phase 04 hoặc báo cáo Markdown khác. Đã đọc frontend, backend, cấu hình, scripts và tests được liệt kê trong cây thư mục phần B. Tệp __init__.py chỉ là package marker; không có engine ẩn trong đó.

Các chỗ dễ hiểu nhầm khi đọc tài liệu cũ: TEST_REPORT phần Phase 01/02 ghi chưa chạy Windows là trạng thái lịch sử, không phải trạng thái 0.3.0. README gọi Phase 01–03 hoàn tất nhưng PROGRESS giới hạn là hoàn tất triển khai/nghiệm thu tự động; bản handoff giữ giới hạn đó vì chưa có xác nhận nghe loa. Kiến trúc cũ từng định dùng Tone.js, còn source/package hiện tại dùng Web Audio trực tiếp và ARCHITECTURE đã ghi lý do. Yêu cầu bàn giao nhắc Phase 04 “đã giao trước đó” nhưng source và roadmap hiện tại chưa có triển khai hay tài liệu đặc tả chi tiết tương ứng. Không phát hiện mâu thuẫn version giữa các điểm quản lý version đã kiểm tra.

## A. Tổng quan sản phẩm

Mục tiêu được thể hiện trong README/ROADMAP: studio piano local trên laptop Windows, cho người chơi bằng bàn phím laptop/chuột và tiến tới học/luyện piano với MIDI, Falling Notes, Guided/Wait, scoring, thư viện và AI chuyển audio thành MIDI. Đối tượng sử dụng suy ra từ các luồng này là người học và người muốn luyện/chơi piano trên laptop; chưa có nghiên cứu người dùng hay PRD kinh doanh riêng trên đĩa.

Định hướng dài hạn: local-first, ưu tiên CPU, SQLite, dịch vụ loopback; tách UI, audio, MIDI và AI; chỉ tải model/phụ thuộc ở phase cần; có quyền sử dụng nguồn nhạc; duy trì VI/EN. Chi tiết mười hai phase ở phần H, lấy nguyên định hướng ROADMAP.md, không bổ sung scope mới.

| Mốc | Hiện trạng có căn cứ |
|---|---|
| Phase 01 | Hoàn tất nền tảng React/FastAPI/SQLite, launcher, kiểm thử. |
| Phase 02 / 0.2.0 | Hoàn tất UI song ngữ, hình học 88 nốt, điều hướng, zoom/fullscreen/preferences. |
| Phase 03 / 0.3.0 | Engine sample piano offline, input, sustain, volume/velocity, remapping; 44 test hiện tại đạt. Nghe loa/latency end-to-end còn UNKNOWN. |
| Phase đang viết code | Không có hạng mục triển khai dang dở được ghi nhận; điểm dừng sau Phase 03. |
| Phase 04–12 | NOT_STARTED theo source và PROGRESS/ROADMAP. |

Người dùng thực sự chơi được A0–C8 bằng pointer và nhóm 13 phím vật lý trong quãng đang chọn. Chọn C4: A/W/S phát C4/C♯4/D4; A+D+G là C/E/G. Có đa âm, retrigger, Space sustain, âm lượng tác động cả âm đang ngân, velocity mô phỏng cho lần đánh mới; đổi mapping và tự lưu. Có VI/EN, zoom 75–200%, cuộn, chọn octave A0…C8, fullscreen, tên nốt/nhãn laptop, inspector, FPS debug. Chưa import/phát/ghi/export bài hát. Evidence E1–E4, App/Keyboard/AudioControls.

## B. Kiến trúc hệ thống

### Công nghệ và phiên bản

Phiên bản trực tiếp được pin trong package.json/requirements; đây không phải đề xuất nâng cấp:

| Nhóm | Phiên bản |
|---|---|
| UI runtime | react 19.2.0; react-dom 19.2.0; lucide-react 0.468.0. |
| Build/style | vite 7.2.2; tailwindcss 4.1.17; @tailwindcss/vite 4.1.17. |
| TypeScript/types | typescript 5.9.3; @types/node 22.15.30; @types/react 19.2.2; @types/react-dom 19.2.2. |
| Lint/test JS | eslint 9.39.1; @eslint/js 9.39.1; typescript-eslint 8.46.4; eslint-plugin-react-hooks 5.2.0; globals 16.5.0; vitest 3.2.4. |
| Backend runtime | fastapi 0.141.1; uvicorn 0.52.1; SQLite qua stdlib sqlite3. |
| Python dev | httpx2 2.16.2; mypy 1.16.1; ruff 0.11.13; playwright 1.62.0. |
| Python transitive đã thấy trong .venv | starlette 1.10.0; pydantic 2.14.4; pydantic_core 2.50.5; anyio 4.16.0. Danh sách production đầy đủ và hash ở vendor/requirements-windows.lock. |
| Audio | Web Audio API gốc của browser, không cài Tone.js. Không có MIDI parser, AI/GPU runtime. |

package-lock.json khóa dependency npm. vendor/windows-py312 có 14 wheel runtime cho Windows/Python 3.12 (có wheel native win_amd64); dependency dev không được đóng gói offline ở đây. Chưa chạy audit bảo mật mới trong nhiệm vụ bàn giao này, không suy ra an toàn dependency từ test chức năng.

### Cây thư mục cần biết

```text
AI-Piano-Studio/
├── AGENTS.md, README.md, PROGRESS.md, ARCHITECTURE.md
├── ROADMAP.md, CHANGELOG.md, TEST_REPORT.md
├── AI_PIANO_STUDIO_MASTER_HANDOFF.md
├── THIRD_PARTY_NOTICES.txt
├── package.json, package-lock.json, tsconfig.json
├── vite.config.ts, eslint.config.js, pyproject.toml
├── requirements.txt, requirements-dev.txt, start.cmd
├── frontend/
│   ├── index.html
│   ├── public/mark.svg
│   ├── public/samples/salamander/
│   │   └── 30 MP3 + README + ATTRIBUTION.txt + manifest.json
│   └── src/
│       ├── main.tsx, App.tsx, studio.css, i18n.ts, api.ts
│       ├── piano.ts, Keyboard.tsx, Instrument.tsx
│       ├── PianoInput.ts, AudioControls.tsx
│       └── audio/PianoEngine.ts
├── backend/
│   ├── __init__.py
│   └── studio/__init__.py, app.py, db.py
├── scripts/check.py, browser_test.py, fetch_samples.py
├── tests/
│   ├── frontend/health.test.ts, piano.test.ts, audio.test.ts
│   ├── test_backend.py, audio_harness.ts, audio_probe.js
│   ├── audio-measurements.json, phase03-check.log
│   ├── studio-phase03.png, launcher-phase03.png
│   └── handoff-validation.log, handoff-audio-measurements.json
├── vendor/requirements-windows.lock, windows-py312/*.whl
└── dist/  (build phát hành: index.html, assets, mark.svg, samples)
```

Ẩn khỏi cây: node_modules, .venv, __pycache__, .vite, .mypy_cache, .ruff_cache. dist là sinh tự động nhưng giữ trong cây vì start.cmd cần nó. Bản backup trước Phase 03 nằm ngoài root tại `C:/work/AI-Piano-Studio-before-phase03.zip`; không dùng nó làm source mới hơn.

### Module và luồng dữ liệu

```mermaid
flowchart LR
    User[Phím laptop / pointer / điều khiển] --> UI[React App / Keyboard / AudioControls]
    UI --> Input[PianoInput: source ID và MIDI ID]
    Input --> Engine[PianoEngine độc lập React]
    UI --> Engine
    Engine --> Cache[Promise + AudioBuffer cache]
    Cache -->|fetch cùng origin| Static[FastAPI StaticFiles: dist/samples]
    Engine --> Voice[AudioBufferSourceNode → voice GainNode]
    Voice --> Master[Master GainNode → AudioDestination]
    Engine -->|snapshot metadata| UI
    UI <--> Pref[localStorage preferences v1]
    UI -->|GET /api/health| API[FastAPI health]
    API --> DB[(SQLite schema v1)]
```

| Module | Trách nhiệm / điểm vào |
|---|---|
| main.tsx | createRoot, React StrictMode, mount App. |
| App.tsx | Sở hữu prefs, engine, selected, page, modal, fullscreen. useHealth poll API; FrameRate đo rAF khi bật. useEffect cleanup dispose engine. |
| piano.ts | KEYS, byMidi, NAMES, DEFAULT_BINDINGS, mappedMidi/mappedLabel, ZOOMS, octaveAnchor, parsePrefs/validBindings. |
| Keyboard.tsx | DOM 88 phím, scroll/zoom/octave; tạo PianoInput; gắn/cleanup listener; render held/sounding/chosen; pointer capture. |
| Instrument.tsx | Canvas phối cảnh theo cùng KEYS; chỉ nhận selected/octave, không biểu diễn từng voice audio. ResizeObserver, DPR tối đa 2. |
| PianoInput.ts | Class độc lập React; NoteSink interface; keyDown/keyUp, pointerDown/pointerUp, panic; isEditing. |
| AudioControls.tsx | AudioControls bật/preload, volume, velocity, panic, status; MappingEditor 13 binding. |
| i18n.ts | copy.vi/copy.en, Strings; từ điển tiếng Anh có type theo tiếng Việt. |
| api.ts | isHealthy, readHealth; fetch /api/health cache no-store. |
| backend/studio/app.py | create_app(database?, assets?), lifespan initialize DB, health route và StaticFiles. |
| backend/studio/db.py | default_database, initialize, check_database; connection mở/đóng theo thao tác. |
| scripts/check.py | Chạy tuần tự tám cổng build/lint/types/tests; dừng ở cổng lỗi. |
| scripts/browser_test.py | unittest + Playwright, server port 0/DB tạm, browser context mới mỗi test. |
| scripts/fetch_samples.py | Tái tải sample từ commit cố định và ghi manifest; chỉ dùng lúc phát triển, không chạy lúc sử dụng. |

Frontend gọi backend chỉ để kiểm tra dịch vụ và lấy static/sample qua HTTP. Backend không xử lý DSP, không phát âm và không điều khiển audio clock. Byte âm thanh nằm trong engine/cache ngoài React state.

### API và lưu trữ

| Endpoint | Hợp đồng thực tế |
|---|---|
| GET /api/health | 200 `{"status":"ok"}` sau truy vấn read-only bảng preferences. sqlite3.Error → 503 `{"detail":"Database unavailable"}`. Không trả version. |
| GET /, /assets/…, /mark.svg, /samples/salamander/… | StaticFiles từ dist, chỉ mount nếu thư mục tồn tại. |
| API chưa tồn tại | Không có import/export MIDI, upload, song/job/AI hoặc CRUD preferences. /api/missing trả 404. OpenAPI/docs/redoc bị tắt. |

SQLite: `PRAGMA user_version = 1`; bảng `preferences(name TEXT PRIMARY KEY, value TEXT NOT NULL)`. Version 0 được khởi tạo bằng transaction; version >1 ném RuntimeError yêu cầu app mới hơn. Mặc định `%LOCALAPPDATA%\AiPianoStudio\studio.sqlite3`; `PIANO_STUDIO_DATA` thay thư mục chứa DB. Frontend **chưa dùng bảng này để lưu cài đặt**. Không có bảng bài hát/recording.

UI lưu JSON theo origin bằng key **`ai-piano-studio.view.v1`**:

```json
{"lang":"vi","notes":true,"mapping":true,"debug":false,"zoom":1,"octave":4,"bindings":["A","W","S","E","D","F","T","G","Y","H","U","J","K"],"volume":0.7,"velocity":0.8}
```

parsePrefs phục hồi dữ liệu hỏng/thiếu; octave 0–8, zoom trong danh sách, volume 0–1, velocity 0.05–1, binding đúng 13 chữ A–Z duy nhất. Giữ key v1 để đọc thiết lập 0.2.0; field audio thiếu dùng mặc định. localStorage bị chặn thì dùng state trong phiên. `localhost` và `127.0.0.1` hoặc cổng khác có preferences riêng.

## C. Piano Engine — hiện trạng chi tiết

### Sample và chạy offline

- Tác giả **Alexander Holm**, Salamander Grand Piano, Yamaha C5; giấy phép **CC BY 3.0** ghi trong README upstream và ATTRIBUTION.txt trên đĩa.
- Nguồn đúng của gói: `https://github.com/Tonejs/audio/tree/efd8296360f9526e379bfbe5c1698ff54d6a1d34/salamander`; download URL từng file ở manifest.json. Bản bàn giao này đối chiếu tệp local/hash bằng test; không tải lại Internet.
- 30 MP3: A0, C/Ds/Fs/A của octave 1–7, C8; cách nhau ba bán âm. **2.012.677 byte ≈ 1,919 MiB**. Source: frontend/public/samples/salamander; bản chạy: dist/samples/salamander.
- Không cắt/normalize/resample/re-encode tại dự án; file phân phối là MP3 upstream nguyên byte. README upstream ghi tiêu đề V2 nhưng có changelog V3; không khẳng định bộ này là toàn bộ V3 SFZ. Encoder/layer velocity chính xác của MP3 upstream chưa có tài liệu. Các giới hạn được ghi trong ATTRIBUTION.txt.
- Source/dist có README, manifest nguồn + SHA-256 và attribution; test kiểm tra tất cả MP3 và README khớp manifest, dist khớp source. Giấy phép phần mềm ở THIRD_PARTY_NOTICES.txt; metadata wheel chứa giấy phép Python.
- Offline nghĩa là browser vẫn truy cập HTTP localhost đến FastAPI. Không mở bằng file://; không phụ thuộc CDN khi chơi. Không có service worker/offline backend-less mode.

### Context, cache, voices

`new PianoEngine()` chỉ tạo cấu trúc dữ liệu; `ensureContext()` tạo AudioContext({latencyHint:'interactive'}) khi unlock từ gesture. `unlock()` resume context; OfflineAudioContext test không gọi resume. status có idle/loading/ready/suspended/error; React nhận snapshot metadata qua subscribe/getSnapshot và useSyncExternalStore.

`prepare(midis)` unlock rồi warm-up các sample cần. Nút bật/nạp chỉ chuẩn bị vùng mapping hiện tại. `buffer(midi)` dùng Map cache buffer và Map promise theo root: chia sẻ request/decode đang chạy; fetch timeout 15 s, kiểm tra HTTP rồi decodeAudioData. Lỗi không được giữ trong cache để retry; đổi generation khi dispose tránh promise cũ ghi vào cache mới. Cả 30 sample chỉ nạp khi cần, không tải lúc mở trang.

`sampleFor(midi)` chọn root gần nhất, playbackRate = `2 ** ((midi-root)/12)`, tối đa lệch một bán âm với miền 21–108. Không oscillator hoặc loop sample. Mỗi voice có source, gain, MIDI, held/releasing, thời gian/level envelope. Chuỗi phát: source → gain voice → gain master → destination.

Cache tối đa 30 buffer, không có LRU; giữ đến dispose. Lần đo 44,1 kHz stereo giải mã tổng **149.029.952 byte = 142,126 MiB** float32; đây là buffer bytes, không phải tổng RAM trình duyệt. Độ dài sample đo khoảng 3,88–25 giây; sample tự tắt, giữ sustain không tạo âm vô hạn. Evidence E2, E4, E7.

### API công khai của class PianoEngine

| API | Ý nghĩa / lưu ý |
|---|---|
| constructor({context?, load?}) | Có thể inject BaseAudioContext/loader để kiểm thử; mặc định dùng AudioContext/fetch thật. |
| unlock(): Promise<void> | Gọi trực tiếp từ gesture để tạo/resume context. |
| prepare(midis: number[]): Promise<void> | Preload theo nhu cầu sau unlock; không gọi tự động khi mount. |
| noteOn(midi, velocity=0.8, sourceId=`note:${midi}`, when?) | Trả Promise<void>; chỉ nhận số nguyên 21–108, bỏ source trùng đang held. when là giây theo context clock, clamp về hiện tại sau await. |
| noteOff(sourceId, when=currentTime) | Xóa press ngay, hủy note-on pending. Nếu voice có thật và không pedal thì schedule release. |
| setSustain(down, when=currentTime) | Một pedal chung toàn engine; pedal-up release voice không held. |
| setVolume(value, when=currentTime) | Clamp 0–1, đổi gain master bằng setTargetAtTime với time constant 10 ms. |
| allNotesOff() | Xóa presses/pedal và fade các voice 15 ms; không xóa cache. |
| dispose() | Xóa voice/cache, disconnect node/listener; đóng context thuộc engine. Context inject do caller sở hữu. |
| subscribe, getSnapshot | Snapshot: status, held MIDI[], sounding MIDI[], sustain, voices, cached, baseLatency. Không có PCM trong snapshot. |

Các helper private đáng đọc khi tiếp tục: ensureContext, stateChanged, buffer, publish, release, remove. noteOn bắt lỗi nội bộ; Promise hoàn tất không phải cam kết nốt đã nghe được, phải quan sát status/signal khi test.

### Input và mapping

| Offset từ C của octave đang chọn | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Phím mặc định | A | W | S | E | D | F | T | G | Y | H | U | J | K |
| Nốt tại C4 | C4 | C♯4 | D4 | D♯4 | E4 | F4 | F♯4 | G4 | G♯4 | A4 | A♯4 | B4 | C5 |

MIDI = `(octave+1)*12 + offset`; chỉ giữ trong 21–108. Octave 0 là vùng không đầy đủ: A0 không gán KeyA; mặc định H/U/J/K phủ A0/A♯0/B0/C1. Octave 8 chỉ KeyA=C8. Chọn A0 chỉ cuộn/chọn A0, không đổi công thức mapping thành bắt đầu từ A0. mappedLabel là phép tra ngược.

PianoInput giữ keys theo event.code và pointers theo pointerId. keyDown dùng prefs mới nhất qua ref; source là `key:KeyA`… hoặc `pointer:1`…; keyUp không tính lại MIDI nên modifier/octave/mapping thay đổi không nhả sai nguồn. Key repeat và Ctrl/Alt/Meta/Shift/composition bị bỏ qua ở keydown. isEditing chặn input/textarea/select/dialog/contenteditable/role=textbox. Space pedal trong phòng đàn preventDefault để không cuộn. Arrow/Home/End trên keybed chỉ đổi selected/focus.

MappingEditor chỉ nhận 13 chữ vật lý A–Z khác nhau; cảnh báo duplicate/invalid, Tab/Escape vẫn điều hướng/đóng dialog. Có reset mapping và reset toàn bộ preferences. Không có hỗ trợ tùy gán số/ký hiệu/Space.

### Note-on/off, sustain và đa âm

- noteOn tạo object Press trước await; sau decode/resume chỉ phát nếu Map vẫn giữ đúng object đó. Nhả trước decode, panic hoặc press mới thay source không gây phát muộn.
- Hai source cùng MIDI có hai voice, nhả một không cắt voice của source kia. Đánh lại sau noteOff tạo voice mới và cho tail cũ kết thúc. Duplicate cùng source chưa noteOff bị bỏ qua.
- Attack tuyến tính 4 ms; gain velocity = clamp(velocity)^1.5; đây là velocity mô phỏng cường độ, không đổi timbre/layer. Master default 0.7 × headroom 0.5. Không có limiter/compressor.
- Release tuyến tính 850 ms, stop thêm 5 ms; cancelAndHoldAtTime và anchor gain tại thời điểm release. Pedal-up giữ những voice còn held. Test PCM xác nhận envelope không bắt đầu giảm trước pedal-up.
- MAX_VOICES=64 trong tập chính; ưu tiên lấy voice không held rồi voice cũ nhất. Fade thu hồi 15 ms, tối đa 8 tail retiring; vượt ngưỡng tail có thể bị remove ngay. Snapshot voices/sounding không tính retiring. onended gọi remove, stop/disconnect source/gain và bỏ voice khỏi tập.

### Chống kẹt và vòng đời

Keyboard dùng pointer capture, window pointerup/pointercancel và lostpointercapture. Blur, document.hidden, modal mở/đóng qua effect, đổi octave/bindings, Keyboard unmount/chuyển trang gọi PianoInput.panic. Panic xóa held input rồi gọi engine.allNotesOff. Mở settings không tiếp tục bắt phím đàn bên dưới. Chuyển focus vào volume slider vẫn giữ voice để chỉnh âm đang ngân. stateChanged panic nếu context không running. App unmount dispose engine; đóng tab/browser giải phóng context theo vòng đời browser, không có explicit beforeunload/shutdown API hay test đóng app vật lý.

**Giới hạn tích hợp Phase 04 cần lưu ý:** sourceId đã phân biệt phím/pointer nhưng chưa có namespace playback hoặc registry theo channel. Sustain là một boolean toàn engine; allNotesOff và panic của Keyboard tác động toàn bộ voice. Tham số when không cung cấp transport, time cursor hay hủy riêng lịch đã schedule. setSustain đổi pedal boolean khi gọi; không được coi là một hàng đợi CC64 hoàn chỉnh. Cần thiết kế/test các phần này khi được giao Phase 04; chưa sửa trong nhiệm vụ bàn giao.

## D. Đối chiếu MIDI Engine — Phase 04

Nguồn yêu cầu chi tiết cho bảng này là danh sách người dùng gửi trong nhiệm vụ bàn giao hiện tại. ROADMAP.md xác nhận các nhóm tổng quát; **không tìm thấy bản đặc tả Phase 04 đầy đủ đã giao trước đó trong workspace**. Vì vậy không khẳng định có đủ lịch sử acceptance/edge case ngoài danh sách dưới đây.

Evidence tìm kiếm: cây source chỉ có UI, API health, DB và PianoEngine; package.json không có MIDI dependency; App.tsx transport disabled; scripts/browser_test.py::test_navigation_transport_fullscreen_and_modal xác nhận nút Phát nhạc disabled. Không có MIDI fixture/round-trip test. Mỗi mục chưa triển khai dùng NOT_STARTED, không phải FAIL do test thất bại.

| Tính năng | PASS/FAIL/UNKNOWN/NOT_STARTED | Evidence | Source liên quan |
|---|---|---|---|
| MIDI import format 0 | NOT_STARTED | Không có file input/parser/import route/test SMF. | frontend/src/App.tsx; backend/studio/app.py; package.json |
| MIDI import format 1 | NOT_STARTED | Không có parser/merge track logic. | Cây frontend/src và backend/studio |
| PPQ, division và giới hạn format | NOT_STARTED | Không đọc MIDI header; chưa có chính sách SMPTE/format 2. | piano.ts chỉ chứa MIDI note ID |
| Tempo map, tick ↔ time | NOT_STARTED | Không có tempo event, conversion hoặc test đổi tempo. | PianoEngine.ts chỉ nhận when giây |
| Tracks | NOT_STARTED | Không có mô hình track hoặc UI chọn/mute track. | App.tsx; db.py |
| Channels | NOT_STARTED | Voice không có field channel. | PianoEngine.ts::Voice |
| Velocity từ MIDI | NOT_STARTED | Gain theo velocity đã có cho input/harness, chưa đọc event MIDI. | PianoInput.ts; PianoEngine.ts::noteOn |
| CC64 từ MIDI | NOT_STARTED | Space/manual sustain có test; không có decode CC64/channel pedal. | PianoInput.ts::keyDown; PianoEngine.ts::setSustain |
| Playback scheduler theo audio clock | NOT_STARTED | noteOn có when, nhưng chưa có look-ahead/transport/cancel scheduler. | PianoEngine.ts; App.tsx transport |
| Play / pause / resume / stop bài | NOT_STARTED | Nút Play và Stop timeline disabled; nút Dừng mọi nốt là panic piano. | App.tsx; browser test navigation |
| Seek và khôi phục trạng thái | NOT_STARTED | Không có playhead, checkpoint, phục hồi note/pedal/program khi seek. | App.tsx; PianoEngine.ts |
| Speed 10–200% | NOT_STARTED | Không có control hoặc scale timeline. Pitch-shift sample không phải speed bài. | AudioControls.tsx; App.tsx |
| Transpose | NOT_STARTED | Chọn octave mapping không phải transpose playback. | piano.ts; Keyboard.tsx |
| Phân biệt playback với người dùng | NOT_STARTED | Source IDs key/pointer dùng được; chưa có playback source, stop riêng hay pedal riêng. | PianoInput.ts; PianoEngine.ts |
| Chord recognition | NOT_STARTED | Chơi hợp âm đã kiểm chứng, chưa có phân tích/đặt tên hợp âm. | AudioControls.tsx chỉ liệt kê nốt; tests/audio_harness.ts |
| Recording | NOT_STARTED | Không recorder/event log/record control hoặc schema lưu bản ghi. | App.tsx; db.py |
| MIDI export | NOT_STARTED | Không writer/download/export endpoint. | package.json; App.tsx; app.py |
| Import/export round-trip | NOT_STARTED | Không parser/writer/fixture/test round-trip. | tests/frontend; tests/test_backend.py |
| MIDI lỗi/không hỗ trợ | NOT_STARTED | Chưa có validate MIDI/truncated file/format error UI. | App.tsx; api.ts; app.py |

Kết luận: **0 tính năng Phase 04 được xác nhận PASS**; không coi API khi phát nốt của Phase 03 là bằng chứng nghiệm thu MIDI Engine.

## E. Giao diện và trạng thái UI

| Khu vực / điều khiển | Hành vi hiện tại |
|---|---|
| Header | Brand về studio, Studio/Thư viện, API status, VI/EN, Settings. Page là state trong App, không dùng router/URL riêng. |
| Phòng đàn | Fullscreen, banner Grand Piano và Canvas 88 phím phối cảnh. |
| Thanh audio | Bật/nạp/thử lại, status VI/EN, volume 0–100%, velocity 5–100%, Space sustain indicator, Dừng mọi nốt, danh sách nốt ngân. |
| Keyboard panel | Zoom 75/100/125/150/200%, A0…C8, cuộn, 88 nút DOM, click chọn/pointer giữ để chơi, Arrow/Home/End chọn nốt. |
| Inspector | Tên nốt đang chọn, binding laptop, switch tên nốt/nhãn phím, mở hướng dẫn. |
| Timeline | Trống, --:--/--:--, Play/Stop disabled. Không có logic playback. |
| Library | Trang trống, ghi Phase 08, nút về phòng đàn. Chưa tìm bài/import/library storage. |
| Settings dialog | Language, FPS, API status, baseLatency + giải thích, 13 ô mapping/reset, reset toàn bộ. |
| Help dialog | Mapping QWERTY, điều hướng, Space, Escape và lưu ý rollover. Đóng bằng X/Escape/backdrop; phục hồi focus opener. |
| Footer | 0.3.0, nhãn sampled piano; FPS/baseLatency khi debug. |

State App: prefs, selected, page ('studio'/'library'), modal ('settings'/'help'/null), full, fullFailed; health qua hook; audio qua external-store snapshot. Keyboard giữ PianoInput/ref prefs; không đưa buffer vào state. Selected/chosen (màu tím), held (viền xanh), sounding (chấm xanh) tách biệt. Sounding chứa voice kể cả đuôi release và không phải phép đo output theo từng nốt; volume 0 vẫn có voice. Canvas banner chỉ biết selected/octave. FPS lấy số khung rAF theo khoảng lấy mẫu, không phải benchmark đảm bảo 60 FPS.

UX còn mở: lần nhấn rất nhanh khi sample chưa nạp có thể không nghe vì đã nhả trước decode — chính sách an toàn có hướng dẫn preload; một quãng chỉ 13 binding; không có glissando chuyển nốt giữa các key khi pointer đang capture; sample finite decay; hardware rollover không được phần mềm khắc phục. Chưa có bài hát/tutorial tương tác hay visual learning. Giao diện VI/EN đã có test key parity và E2E đổi ngôn ngữ; chưa kiểm thử toàn bộ trình đọc màn hình.

## F. Kiểm thử và chất lượng

### Kết quả chạy lại trong nhiệm vụ bàn giao

Lệnh: `.venv\Scripts\python.exe scripts\check.py`, exit code **0**. Log mới lưu UTF-8 sau khi chuyển từ encoding redirect mặc định PowerShell. Dòng NativeCommandError/RemoteException bao quanh output unittest trong log là cách PowerShell hiển thị stderr; không phải test fail — cả hai summary unittest đều OK và process exit 0.

| Bộ kiểm tra | Loại / phạm vi | PASS | FAIL | SKIP |
|---|---|---:|---:|---:|
| tests/frontend/health.test.ts | Unit: isHealthy | 2 | 0 | 0 |
| tests/frontend/piano.test.ts | Unit: MIDI domain/hình học/mapping/preferences/i18n keys | 7 | 0 | 0 |
| tests/frontend/audio.test.ts | Unit engine/input bằng Web Audio mock + kiểm tra file sample/dist | 18 | 0 | 0 |
| tests/test_backend.py | Integration qua TestClient, SQLite/file thật; không phải mạng TCP | 3 | 0 | 0 |
| scripts/browser_test.py | Browser E2E dist + FastAPI/Uvicorn TCP thật; gồm một integration render PCM offline | 14 | 0 | 0 |
| **Tổng số test case** | Không tính mỗi assert/nốt/fixture là một test riêng | **44** | **0** | **0** |

Build Vite: 1.587 module; JS **229,27 kB / gzip 73,64 kB**; CSS **19,62 kB / gzip 5,75 kB**. ESLint, Ruff, tsc strict và mypy strict đạt (8 file Python). Hash SHA-256 JS dist được đối chiếu lần này: `8c06f1d06714d0002099c0e17d7c04b092a80af8bff59062b92cf91a28f210c6`.

Unit audio kiểm tra: nearest sample/playbackRate, lazy/in-flight/cache, release tail, pedal-up giữ held, retrigger, hai nguồn cùng nốt, cancel pending dưới sustain, stale promise, panic, master gain, voice limit/dispose, retry và invalid/duplicate source; input kiểm tra repeat/modifier/octave/mapping/keyUp, editing/Space, pointer/panic; preferences migration và file integrity. Web Audio mock không tự chứng minh sample có phát âm.

14 browser test hiện có (tên phương thức chính xác trong BrowserTests):

1. test_open_keyboard_and_physical_preview
2. test_key_release_with_modifiers_and_focus_loss
3. test_settings_survive_reload
4. test_navigation_transport_fullscreen_and_modal
5. test_narrow_screen_and_scroll
6. test_api_failure_and_visualization_without_server_status
7. test_release_uses_only_local_assets
8. test_audio_chord_sustain_and_live_volume
9. test_pointer_keyboard_shared_note_cancel_and_outside_release
10. test_audio_reset_on_octave_blur_visibility_modal_and_navigation
11. test_mapping_duplicate_persistence_editing_and_repeat
12. test_released_pending_sample_never_plays_late_and_retry
13. test_offline_localhost_audio_and_edge_notes
14. test_real_engine_offline_pcm_and_all_sample_decodes

Blur/visibility/pointercancel có event giả lập trong browser thật; không phải thao tác Alt-Tab vật lý hoặc thiết bị cảm ứng thật. Mỗi test có browser context riêng, viewport 1366×768; test narrow đặt 360×780. Không có MIDI fixtures/test, coverage phần trăm hoặc benchmark stress dài hạn.

### Bằng chứng audio thật và giới hạn phép đo

tests/audio_harness.ts import chính PianoEngine, được esbuild bundle tạm và browser route phục vụ riêng trong test; không nằm trong dist. renderScenario dùng OfflineAudioContext stereo 44.100 Hz, 4 giây. decodeAll đọc MP3 local qua HTTP/decodeAudioData thật. renderRange đo nốt 21,22,60,61,62,107,108; các scenario gồm held/released/sustain/held-pedal/shared/mute/soft/chord/retrigger. Probe tests/audio_probe.js thêm AnalyserNode và đếm start của AudioContext runtime thật; không thay sample bằng oscillator hay mock noteOn.

Số đo mới từ tests/handoff-audio-measurements.json:

| Đo RMS kênh trái | Kết quả |
|---|---:|
| A0 attack, 0,10–0,20 s | 0,0330586376 |
| C4 attack, 0,10–0,20 s | 0,0211202911 |
| C8 attack, 0,10–0,20 s | 0,0042607340 |
| C4 sau nhả tay nhưng giữ pedal, 1,25–1,40 s | 0,0016517013 |
| C4 sau nhả pedal 1,50 s, tail ở 1,80–2,00 s | 0,0006649566 |
| C4 sau release, 2,60–2,80 s | 0 |
| E4 còn held sau nhả pedal, 2,60–2,80 s | 0,0012619355 |

Giải mã **30/30** sample thật. Trước pedal-up, RMS sustain và held bằng nhau với sai số test 1e-7; soft/held attack có tỷ lệ 0,125; mute giảm về im lặng; retrigger và chord có tín hiệu. E2E dùng route chặn mọi request ngoài origin localhost và chơi A0/C4/C8/chord, xác nhận không cần Internet khi dùng. Chưa kiểm tra bằng cách tắt card mạng toàn Windows.

**Ba lớp bằng chứng phải giữ riêng:** (1) test tự động 44 PASS mới; (2) PCM digital thật đã đo mới; (3) **nghe loa laptop chưa xác nhận**. PCM không chứng minh route loa/volume Windows/chất lượng loa/độ trễ cảm nhận. UI baseLatency là số browser báo, không là key-to-speaker latency. Chưa đo latency bằng mic/loopback, chưa benchmark RAM tiến trình hoặc cam kết 60 FPS.

start.cmd đã được báo cáo chạy thành công ở phiên Phase 03 trước (E5), footer 0.3.0/chord/Space và ảnh launcher-phase03.png. Nhiệm vụ bàn giao này đọc launcher và chạy E2E server tạm, **không chạy lại start.cmd** hay mở browser dùng profile của người dùng. Không cộng smoke cũ vào 44 test mới.

### Bug đã sửa, technical debt và rủi ro

| Nội dung | Trạng thái bằng chứng / hướng tiếp quản |
|---|---|
| Focus không trở về opener sau Escape; keyup khi đang giữ modifier | Lịch sử Phase 02 đã sửa; E2E hiện tại đạt. |
| Release automation làm giảm gain trước pedal-up | Lịch sử Phase 03 đã sửa anchor; so sánh PCM hiện tại đạt. |
| Focus volume slider ngắt held voice | Phase 03 đã bỏ focus panic; E2E hiện tại chỉnh slider bằng Home, voice vẫn held/output mute. |
| Pending note phát muộn, nguồn trùng note cắt nhau | Hồi quy unit/E2E hiện tại đạt. |
| Pedal/panic toàn engine, không stop playback riêng, async khi schedule | Khoảng trống kiến trúc Phase 04, đã thấy từ source, chưa có implementation/test MIDI. Cần thiết kế trước tích hợp playback. |
| noteOn lỗi bị catch nội bộ; “ready” không đồng nghĩa mọi nốt đã nạp | Theo source, cần quan sát status/signal khi kiểm chứng. Không có error detail UI cho từng sample. |
| Panic button gọi engine trực tiếp | AudioControls gọi allNotesOff nhưng không xóa keys/space trong PianoInput. Hiện test nhả phím sau panic; hành vi tiếp tục bấm lại khi vẫn giữ Space chưa có test riêng. Đây là điểm cần kiểm thử tiếp, không gán là bug đã tái hiện. |
| Sample một lớp, finite decay, cache giữ đến dispose | Giới hạn đã công bố; không đủ timbre 16 velocity layer/resonance/pedal noise. |
| cancelAndHoldAtTime, AbortSignal.timeout và browser khác | Chỉ Edge Chromium được kiểm chứng tại máy này; không có fallback riêng/test Firefox/Safari. |
| Không limiter; 64 voice + 8 tail, buffer có thể >142 MiB | Headroom chỉ gain cố định; stress clipping/tổng RAM và tiếng click khi buộc thu hồi chưa được đo/nghe. |
| Recording/preferences backend/chord label chưa có | Scope tương lai; không có dữ liệu giả để bù vào UI. |
| Quy trình lint và test | ESLint chỉ frontend/src, tests/frontend, vite.config.ts; không lint audio_probe.js. Harness được tsc include. Browser harness dùng esbuild transitive của Vite, không dependency trực tiếp. |
| Startup test server | browser_test.py chờ dòng startup trên stderr chưa có deadline riêng; server lỗi có thể cần chẩn đoán thủ công. Không sửa trong handoff. |
| Không Git, version lặp nhiều nơi | Không có lịch sử commit/diff baseline; phải tự giữ thay đổi người dùng và đồng bộ version có chủ đích ở phiên phát triển sau. |

Không có lỗi chức năng tái hiện mới khiến cổng test thất bại trong nhiệm vụ này. Bảng rủi ro từ source không được coi là các test FAIL đã chạy.

## G. Môi trường và vận hành

Môi trường mới được xác nhận: **Windows 11 Home Single Language 64-bit, 10.0.26200 (build 26200)**; Python **3.12.4** tại `.venv\Scripts\python.exe`; Node **v24.18.0**, npm **11.16.0**. E2E dùng Playwright **1.62.0**, Edge **158.0.4370.45**, executable `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`. Không cài thêm gì trong nhiệm vụ bàn giao.

### Khởi động cho người dùng

```powershell
Set-Location -LiteralPath 'C:/work/AI-Piano-Studio'
.\start.cmd
```

Launcher cd về thư mục chứa nó; kiểm tra dist/index.html; nếu chưa có .venv thì `py -3.12 -m venv .venv`; pip cài **offline** từ vendor/windows-py312 bằng --no-index/--require-hashes; chạy Uvicorn factory bound **127.0.0.1:8765**. Script **không tự mở trình duyệt**; vào `http://127.0.0.1:8765`, giữ cửa sổ lệnh và Ctrl+C khi dừng. Máy cần sẵn Python 3.12 x64/Python Launcher nếu tạo venv mới. Nếu dist thiếu phải build bằng Node, không cần tải sample lúc launch.

Nếu cổng bận, xác định chủ tiến trình và dùng phiên studio hiện tại khi phù hợp. Không tự kill tiến trình của người dùng. start.cmd chưa nhận tham số port; lệnh test riêng có thể dùng:

```powershell
$env:PIANO_STUDIO_DATA = Join-Path $env:TEMP 'AiPianoStudio-manual-test'
.venv\Scripts\python.exe -m uvicorn backend.studio.app:create_app --factory --host 127.0.0.1 --port 8766
```

Mở origin 8766 riêng; prefs khác origin 8765. Ví dụ này chỉ là hướng dẫn, không được chạy trong phiên bàn giao. Bộ E2E tự dùng `--port 0`, DB TemporaryDirectory, chỉ terminate/kill subprocess do chính nó tạo và cleanup browser.

### Setup phát triển khi cần và các lệnh kiểm tra

Các lệnh cài dưới đây để AI tiếp quản dùng khi dependency thiếu, **chưa chạy trong nhiệm vụ này**:

```powershell
Set-Location -LiteralPath 'C:/work/AI-Piano-Studio'
py -3.12 -m venv .venv   # chỉ khi chưa có môi trường phù hợp
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd ci
# Có thể dùng Edge có sẵn; chỉ cài Chromium nếu cần:
.venv\Scripts\python.exe -m playwright install chromium
```

Lệnh kiểm tra hiện hữu (release gate là lệnh nên chạy khi tiếp tục):

```powershell
.venv\Scripts\python.exe scripts\check.py
# Hoặc từng cổng theo đúng thứ tự:
npm.cmd run build
npm.cmd run lint
.venv\Scripts\python.exe -m ruff check backend tests scripts
npm.cmd run typecheck
.venv\Scripts\python.exe -m mypy backend scripts tests/test_backend.py
npm.cmd test
.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py' -v
.venv\Scripts\python.exe scripts\browser_test.py
```

Build trước unit audio vì test integrity đọc cả dist. Vite root=frontend, public assets tự copy, outDir=../dist và emptyOutDir=true. Không đặt file tự soạn cần giữ trong dist. Sửa source rồi build, reload browser; không sửa trực tiếp bundle. Dev server `npm.cmd run dev` bind 127.0.0.1, Vite proxy /api về 8765; sample do Vite public phục vụ. Build không đóng gói test harness.

`PIANO_CHROMIUM` chỉ định executable browser; nếu không đặt và thiếu Playwright Chromium, scripts/browser_test.py tự chọn Edge trên Windows. `PIANO_AUDIO_REPORT` ghi JSON số đo; `PIANO_TEST_SCREENSHOT` ghi ảnh giao diện. Không trỏ chúng vào artifact cũ nếu cần giữ lịch sử. tests/handoff-validation.log và handoff-audio-measurements.json được tạo mới trong nhiệm vụ này.

Các lỗi môi trường lịch sử (E5): npm.ps1 bị execution policy → dùng **npm.cmd**, không cần đổi policy; thiếu dependency dev → cài đúng requirements/lockfile; wrapper Chromium Linux từng không chạy → chọn browser executable phù hợp; stdout cp1252 in ♯ lỗi trong smoke script → PYTHONIOENCODING=utf-8. Browser Edge hiện tại hoạt động. Không có blocker công cụ khiến kiểm thử mới không chạy.

## H. Roadmap đã thống nhất

Bảng giữ nội dung ROADMAP.md; các công nghệ tương lai dưới đây là kế hoạch, chưa cài/triển khai và không phải đề xuất mới:

| Phase | Định hướng đã lưu | Trạng thái hiện tại |
|---|---|---|
| 01 Project Architecture | Source, backend loopback/SQLite, pipeline và khởi chạy Windows. | Hoàn tất |
| 02 UI Foundation | Song ngữ, 88 phím, zoom/cuộn, timeline shell và công cụ hiển thị. | Hoàn tất |
| 03 Piano Engine | Sample được phép phân phối, cache/đa âm/sustain/volume/velocity/remap/octave/chống kẹt. | Hoàn tất triển khai + test tự động; nghe loa mở |
| 04 MIDI Engine | Import, tempo map, tracks/channels/velocity, transport, speed 10–200%, seek, transpose, hợp âm, export bản ghi. | NOT_STARTED |
| 05 Falling Notes Engine | Canvas đồng hồ MIDI/audio chung, clipping, hai tay, fullscreen. | NOT_STARTED |
| 06 Guided Learning | Free/Auto/Guided/Wait/Falling, hợp âm, gợi ý phím/nốt sắp tới, chọn tay. | NOT_STARTED |
| 07 Scoring & Practice | Game/Practice/Record, timing, Perfect/Good/Miss, combo, loop, đoạn luyện. | NOT_STARTED |
| 08 Online Music Library | Tìm tên/nghệ sĩ từ nguồn được phép, thư viện riêng, MIDI/audio/URL, cache. | NOT_STARTED |
| 09 AI Audio-to-MIDI | Worker CPU, FFmpeg, Basic Pitch; thử Demucs tùy chọn, Librosa, Pretty MIDI, ONNX; job progress/hủy thật. | NOT_STARTED |
| 10 AI Arrangement | Hai tay, năm mức Beginner đến Original, hiệu chỉnh MIDI/mapping. | NOT_STARTED |
| 11 Performance | Nhận diện cấu hình, cache/RAM/worker, FPS/latency trên thiết bị thật. | NOT_STARTED |
| 12 Integration & Release | E2E Windows thật, giấy phép sample/model, đóng gói/offline/phát hành. | NOT_STARTED |

Phase 04 có export bản ghi, Phase 07 có workflow Record trong luyện tập; roadmap chưa có tài liệu phân ranh chi tiết hơn. AI tiếp quản cần làm rõ khi thực hiện, không tự chuyển scope giữa phase. Các lưu ý kỹ thuật phần I là thứ tự công việc khuyến nghị để tiếp quản, không thay đổi roadmap hay cho phép triển khai ngay.

## I. Bàn giao cho AI Technical Lead

### Điểm dừng và việc đang mở

Điểm dừng chính xác: **bản 0.3.0 / sau Phase 03**, source và dist có engine sample hoạt động, toàn bộ 44 test vừa chạy lại đạt. Nhiệm vụ hiện tại chỉ tổng hợp handoff, đã dừng phát triển tính năng. Không có branch/commit để merge. Không có source dang dở Phase 04 được tìm thấy.

Công việc còn mở: người dùng nghe trực tiếp loa và xác nhận chất âm/sustain/release/volume, giới hạn bàn phím và latency cảm nhận; đặc tả Phase 04 lịch sử chưa có trên đĩa; rủi ro scheduler/pedal/source ownership cần xử lý ở lần giao Phase 04. Chưa có blocker kỹ thuật cho việc bàn giao; các khoảng trống này ngăn khẳng định nghiệm thu loa hoặc MIDI Engine.

Thứ tự ưu tiên tiếp quản (đề xuất quy trình, không triển khai trong phiên này):

1. Đọc AGENTS.md, bản handoff, PROGRESS/ROADMAP và kiểm tra thay đổi mới của người dùng; không chép đè bằng backup 0.2.0.
2. Nhận kết quả nghe thử Phase 03. Nếu có lỗi tái hiện, ghi regression và sửa trong scope được giao trước khi mở rộng.
3. Chỉ khi người dùng yêu cầu Phase 04: khôi phục/xác nhận acceptance chi tiết, dùng bảng D làm inventory ban đầu; định nghĩa model MIDI/tempo map và giới hạn format.
4. Thiết kế source/pedal ownership, cancellation và trạng thái seek/transport với audio clock trước khi nối UI. Hiện API audio cần preload/scheduling policy; không chỉ gọi async noteOn từ setInterval rồi cho là scheduler hoàn chỉnh.
5. Kiểm thử parser/tempo/transport/CC64/speed/transpose/seek/chord/record/export/round-trip với fixture và PCM thật khi phù hợp; giữ toàn bộ regression Phase 01–03.
6. Chỉ cập nhật version, roadmap/progress/test report khi đạt tiêu chí của phase được giao. Không bắt đầu Falling Notes/AI trong khi MIDI chưa nghiệm thu.

### Quyết định cần bảo toàn

- Dịch vụ local loopback, static/API cùng origin, offline sample; không đổi launcher hoặc tải model lúc mở studio.
- Một miền MIDI **21–108** và hình học KEYS chung DOM/Canvas/audio; giữ mapping QWERTY tương thích và prefs key v1.
- Audio độc lập React; byte/cache ngoài React state; selected/held/sounding khác nhau. Gọi clock Web Audio khi schedule; không suy FPS hoặc baseLatency thành key-to-speaker latency.
- Web Audio trực tiếp là quyết định Phase 03 đã lưu: quản lý ownership/pending cancel/voice và OfflineAudioContext, chưa cần Tone transport/effects. Không có benchmark chứng minh nhanh hơn Tone.js; không thay engine chỉ vì roadmap ban đầu từng ưu tiên Tone.
- Không bật nút chưa có logic; không dùng dữ liệu/test/fake tiến độ trong sản phẩm. Giữ VI/EN, accessibility cơ bản, focus/scroll/zoom/fullscreen.
- Giữ nguồn/giấy phép/hash samples và dependency lock; không tự nâng dependency trong nhiệm vụ tiếp quản nếu chưa cần chức năng phase.

Các module nên giữ ổn định nếu không liên quan thay đổi: piano.ts (hình học/range/prefs), Instrument.tsx (phối cảnh), i18n.ts (hợp đồng hai ngôn ngữ), backend/db.py (schema v1), start.cmd và vendor lock/sample bytes. Đây là khuyến nghị giảm regression, không cấm sửa khi có nhu cầu có căn cứ.

### Tiêu chí Phase 03 và trạng thái nghiệm thu

| Tiêu chí | Trạng thái và evidence |
|---|---|
| 88 nốt, sample có attribution/offline, cache lazy | PASS: unit integrity/range/cache, E2E localhost-only, decodeAll. |
| Chơi keyboard/pointer, chord, retrigger, release, sustain giữ held | PASS trong phạm vi unit/E2E/PCM, xem phần F. |
| Volume đang ngân, velocity mô phỏng, mapping lưu/reset/trùng | PASS: unit + browser slider/mapping persistence + tỷ lệ PCM. |
| Không phát muộn/stuck khi nhả/loading, blur/ẩn/modal/octave/pointercancel | PASS với các tình huống đã nêu trong E3/E4. Không suy thành mọi lỗi phần cứng/browser đều đã phủ. |
| Build/lint/typecheck và test cũ+mới | PASS: 44/44 mới, exit 0. |
| Version/dist và start.cmd Windows | Version/dist PASS mới; launcher smoke đã PASS theo E5, không chạy lại ở handoff. |
| Nghe trực tiếp trên loa/chất âm/latency cảm nhận | UNKNOWN: chưa có xác nhận nghe hoặc đo acoustic/loopback. |

### File đọc đầu tiên và thông tin chưa xác minh

Đọc theo thứ tự: AGENTS.md → PROGRESS.md → ROADMAP.md → bản handoff này → PianoEngine.ts → PianoInput.ts/Keyboard.tsx → piano.ts/AudioControls.tsx/App.tsx → tests/frontend/audio.test.ts → scripts/browser_test.py/tests/audio_harness.ts → backend/studio/app.py/db.py → scripts/check.py/start.cmd. Dùng README cho thao tác người dùng, ARCHITECTURE cho quyết định và TEST_REPORT cho lịch sử; không coi tài liệu lịch sử là code đang có.

Chưa xác minh: loa vật lý, thiết bị audio/volume Windows, end-to-end latency, rollover thực, touch thật, browser ngoài Edge, stress nhiều voice kéo dài/clipping/RAM tiến trình, benchmark 60 FPS, full accessibility, đặc tả Phase 04 lịch sử, lịch sử Git (không có repo). Những mục này không có test/phép đo/đầu vào để kết luận. Không có API key/token hoặc thông tin bí mật được đưa vào báo cáo.

**Kết thúc bàn giao:** chuyển file Markdown này cùng workspace cho Technical Lead. Không tiếp tục triển khai phase mới chỉ vì đọc được phần ưu tiên ở trên.
