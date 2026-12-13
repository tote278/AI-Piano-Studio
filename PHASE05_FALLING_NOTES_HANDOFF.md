# AI Piano Studio · Bàn giao Phase 05 · 0.5.0

**29/11/2026 · Windows · C:/work/AI-Piano-Studio**

Đã sửa phản hồi phím MIDI ở cả bàn phím 2D và mô hình đàn Canvas. Chọn **Nốt rơi → Mở MIDI → Phát nhạc** để xem bài trên cùng bàn phím có thể chơi bằng tay. Nếu đang mở phiên studio cũ, tải lại trang. Bản phát hành đạt 112/112 kiểm thử, build, lint, typecheck và smoke Windows. [Ảnh bản dist đang phát ở 1366 × 768](tests/phase05-playing.png)

## Chẩn đoán từ bản 0.4.0

Người dùng xác nhận đã nghe MIDI trên laptop. Dùng Edge mở bản dist do FastAPI phục vụ, import fixture C4–E4–G4 dài hai giây và quan sát đồng thời nguồn Web Audio, class DOM, transform CSS và ảnh Canvas nguyên vẹn trước/trong hợp âm.

| Quan sát | Trước sửa | Sau sửa |
|---|---|---|
| Lịch phát và PCM | Ba native buffer source, AnalyserNode có tín hiệu | Ba source, ngưỡng RMS và kiểm thử PCM cũ đạt |
| Subscription 2D | Cả ba phím nhận class playback. Transform của E4 là `none` cả trước và trong nốt | Từ `none` sang `matrix(1, 0, 0, 0.973, 0, 2)`, nền cam và nhả cả ba phím |
| Mô hình đàn | Ảnh trước và trong hợp âm giống hệt. Instrument chỉ nhận selected và octave | Instrument đọc chung KeyLights với bàn phím 2D, mặt phím thay màu và hạ khi nhấn. Ảnh thay đổi khi bài phát |
| Pedal | Keyboard dùng playbackActive tới effective end, gộp thời gian giữ phím và pedal | Gate theo keyEnd và end. Sau keyEnd phím trở lại chiều cao ban đầu, còn viền nhẹ đến lúc nhả pedal |
| Âm vực | Cửa sổ zoom cũ căn theo quãng tám manual. Nốt ngoài màn hình vẫn được phát | Mặc định căn bài sau khi import, có toàn đàn và Auto Follow trong zoom thủ công. E2E đã theo tới C8 từ vùng giữa |

Nguyên nhân tái hiện được trong trường hợp hợp âm giữa đàn là cách trình bày playback và đường dữ liệu bị thiếu ở Instrument. CSS cũ chỉ vẽ dấu và cạnh cam. React đã nhận playback ở Keyboard. Âm vực ngoài cửa sổ là trường hợp độc lập. File MIDI ban đầu của người dùng chưa được cung cấp để xác định chính xác những nốt nào nằm ngoài vùng nhìn trong lần báo lỗi. Regression được viết và chạy thất bại trên 0.4.0 trước khi sửa. [Log trước sửa](tests/phase05-regression-red.log) · [Log sau sửa](tests/phase05-release.log)

## Luồng thời gian và dựng hình

```mermaid
flowchart LR
    File[MIDI local] --> Parser[Parser và tempo map]
    Parser --> T[MidiTransport]
    Parser --> Index[ScoreView theo cao độ]
    Clock[AudioContext.currentTime] --> T
    T --> Native[Sampler và lịch start / keyEnd / end]
    Native --> Output[Audio output]
    Native --> Lights[KeyLights]
    Manual[Keyboard / pointer / Space] --> Lights
    Manual --> Native
    Lights --> Keys[Bàn phím 2D và Instrument]
    T --> Cursor[Timeline / BPM / playhead]
    T --> Roll[FallingNotes Canvas]
    Index --> Roll
    Geometry[Hình học A0–C8 và scrollLeft] --> Roll
    Geometry --> Keys
```

- Một transport ánh xạ giờ audio sang giây trong bài bằng điểm neo, vị trí và speed. Audio scheduler vẫn bơm mỗi 25 ms với horizon 100 ms và lead 40 ms. Canvas đọc `position()` ở mỗi lần vẽ. Slider đọc snapshot từ cùng transport, bước 0,01 giây. Thời gian nhìn trước mặc định 3 giây trong bài, có thể chỉnh 1–10 giây.
- Mỗi lần schedule thành công, engine lưu scope/channel/pitch và các biên native của nốt. Manual held lấy từ các nguồn input thật. Trong khoảng `start ≤ now < keyEnd` phím MIDI nhấn. Trong `keyEnd ≤ now < end` phím ngân do pedal. Khoảng gate độc lập với thời lượng vật lý của file sample. Pump loại gate hết hạn và cancel loại đúng scope. Đuôi release tiếp tục trong audio.
- KeyLights lấy mẫu trạng thái khi engine/transport thay đổi và theo rAF khi chạy. Chỉ snapshot có thay đổi mới báo lại subscriber. Hai chủ sở hữu cùng nhấn một phím hiện hai màu. Stop playback giữ phần manual. Dấu chọn riêng phục vụ điều hướng.
- ScoreView tổ chức nốt theo cao độ gốc, thứ tự onset và cây lưu key-off lớn nhất của từng đoạn. Truy vấn bỏ nhánh đã hết, nhánh bắt đầu ngoài cửa sổ và cột ngoài viewport. Một nốt dài bắt đầu trước vị trí seek vẫn được tìm thấy. Cây chỉ dựng lại khi nhận bài mới. Cả cuộn, zoom, resize và transpose dùng `piano.ts` cho vị trí và bề rộng phím trắng/đen.
- Với chiều cao H và cửa sổ L, đầu thanh ở `H − (start − position) × H/L`, đuôi ở `H − (keyEnd − position) × H/L`. Canvas clip vào vùng nhìn và vẽ vạch đánh ngay trên mép phím. rAF không cộng thời gian. Pause giữ cursor, seek vẽ tại đích, đổi bài bỏ index cũ. ResizeObserver và listener cuộn đánh dấu cần vẽ lại. Unmount hủy rAF, observer và subscription. Canvas giới hạn DPR ở 2.
- Bộ lọc track/tay chỉ áp dụng cho thanh rơi. Tên track có chỉ dẫn tay được ưu tiên, còn lại dùng ngưỡng cao độ gốc. Mặc định nốt từ C4 thuộc tay phải. Gán tay giữ ổn định khi transpose. Mỗi track có thể dùng nhiều kênh, số kênh đơn lẻ không đủ để suy ra tay. Phím và audio tiếp tục biểu diễn tất cả nốt melodic hợp lệ.
- Tự cuộn có vùng dung sai 12%, giữ nguyên vùng nhìn nếu đã thấy một phần của hợp âm quá rộng. Hai lần dịch cách nhau ít nhất 700 ms, đổi hướng liên tục cần ổn định 450 ms sau lần dịch trước. Cuộn tay có ưu tiên 1,8 s, giữ chuột hoặc phím manual chặn tự cuộn. Chế độ căn bài và toàn đàn dùng âm vực ổn định.
- Đổi tốc độ, transpose hoặc resume sau seek tiếp tục dùng chính sách tái kích sample của Phase 04. Tempo hiển thị được cập nhật cả khi seek trong lúc pause và khi stop.

## Acceptance

| Hạng mục | Kết quả | Cơ sở kiểm tra |
|---|---|---|
| Phím MIDI, hợp âm, nhả, pedal, release, manual cùng pitch | PASS | Hồi quy hai bàn phím, test gate cùng cao độ, E2E PCM + class, suite ownership Phase 04 |
| Hình học, A0/C8, phím đen, độ dài và clipping | PASS | 5 ca tọa độ unit, so sánh Canvas với DOM thật của C4/C♯4/E4, interval query gồm nốt dài |
| 88 phím, fit, manual zoom, Auto Follow và thao tác tay | PASS | E2E C8, cuộn trái trong lúc phát, tắt follow, toàn bộ 88 phím vừa viewport |
| Tay, track, transpose | PASS | Kiểm thử ưu tiên tên track, ngưỡng gốc, track index, clips; trong E2E chỉ vẽ tay trái nhưng hai cao độ sau transpose vẫn nhấn |
| Pause/resume, seek hai chiều, stop/replay, đổi bài | PASS | Ảnh Canvas giữ nguyên khi pause, seek làm đổi đúng tập thanh, bài thay thế có pitch khác và phát lại được |
| Speed, tempo change, timeline | PASS | Đo vị trí từ tọa độ thanh sau seek qua mốc đổi 120 → 60 BPM ở 10% và 200% |
| Resize, fullscreen, tab ẩn, cleanup | PASS | Edge resize 850 px, fullscreen trong Falling Notes, ẩn tab chuyển pause, rời chế độ thì số lần vẽ Canvas ngừng tăng |
| Ghi/xuất/import, mapping, VI/EN, sampler offline | PASS | Giữ 95 test trước, gồm PCM thật, 30 sample, round-trip và thao tác phím thực từ Playwright |
| FPS, số thanh, parse và heap với MIDI lớn | PASS | 6.144 nốt, một context audio, số đo ở bảng dưới |
| Build, ESLint, Ruff, TypeScript, mypy và launcher | PASS | Gate trước nâng version và gate sau nâng version, smoke chính start.cmd |
| Độ trễ vật lý đến loa và thời gian photon trên màn hình | UNKNOWN | Chưa đo bằng microphone/camera hoặc phần cứng loopback |
| Nghiệm thu chính file MIDI người dùng từng mở | UNKNOWN | Đã tái hiện bằng fixture tự tạo. Chưa có file ban đầu |

## Số đo bản phát hành

Máy Windows, Intel Core i5-12500H, Node 24.18.0, Python 3.12.4, Edge headless 158.0.4370.45. Browser test tải bundle release từ FastAPI. Probe trong tests quan sát `AudioBufferSourceNode.start`, PCM qua AnalyserNode, lệnh vẽ Canvas thật và mutation class của phím. Test không thay renderer, sampler hoặc transport.

| Chỉ tiêu | Kết quả |
|---|---|
| Fixture đồng bộ | Chờ 0,5 s, phát C4/C♯4/E4 trong 0,5 s, giữ pedal thêm 0,5 s |
| Native start ba nốt | Cùng 0,601333 s của AudioContext |
| Đầu thanh tới vạch / phím nhấn so với native start | +9,33 ms / +9,33 ms |
| Thanh hết ở vạch / phím nhả so với key-off fixture | 0,00 ms / 0,00 ms theo độ phân giải đồng hồ audio |
| PCM RMS quan sát khi tấn công | 0,022911 |
| Sai lệch ngang tối đa của ba cột | 0,008 CSS px. Thanh nửa giây dài 51,667 px ở chiều cao 310 px và lookahead 3 s |
| Test đổi speed qua mốc tempo, Full HD | 10% cho vị trí từ thanh 0,516 s, slider 0,52 s. 200% cho 1,200 s và 1,16 s |
| Benchmark | Fixture 6.144 nốt, viewport 1366 × 768, lookahead 3 s, 398 lượt vẽ trong 2,405 s |
| Nhịp vẽ | 165,05 lượt vẽ/s, khoảng cách frame trung vị 6,10 ms, p95 6,80 ms |
| Công việc mỗi frame | 72–75 thanh ở vùng nhìn, một AudioContext suốt phép đo |
| Parse cô lập | 6,20 ms cho cùng byte fixture qua parser production được bundle trong test harness |
| JS heap trình duyệt | 5.196.030 byte trước import, 13.725.830 byte khi phát, gồm cả probe và dữ liệu đo |

Các số thời gian hình ảnh dùng clock ở lệnh vẽ và thay đổi DOM. Ngưỡng E2E là từ −3 ms đến dưới +60 ms so với lịch native. RMS xác nhận có tín hiệu số. Số FPS là nhịp gọi vẽ của Edge headless trong cửa sổ ngắn, chưa đo việc compositor thực sự đưa từng frame lên màn hình. Heap JS không bao gồm toàn bộ RAM native của audio/GPU. [Đồng bộ](tests/phase05-sync.json) · [Speed](tests/phase05-speed.json) · [Benchmark](tests/phase05-benchmark.json)

## Kiểm thử và launcher

| Lần chạy | Frontend | Backend | Browser | Tổng |
|---|---:|---:|---:|---:|
| Baseline 0.4.0 | 75 | 3 | 17 | 95 |
| Gate trước đổi version | 86 | 3 | 23 | 112 |
| Gate phát hành 0.5.0 | 86 | 3 | 23 | 112 |

Build Vite đóng gói JavaScript 261,32 kB (gzip 84,48 kB). Release gate chạy `.venv\Scripts\python.exe scripts\check.py`. Để thu lại JSON và ảnh, đặt `$env:PIANO_PHASE05_EVIDENCE='1'` trước khi chạy. [Baseline](tests/phase05-baseline.log) · [Gate trước nâng version](tests/phase05-before-version.log) · [Gate 0.5.0](tests/phase05-release.log)

Cổng 8765 đang do phiên studio đã có sử dụng. `.venv\Scripts\python.exe scripts\smoke_launcher.py` mở đúng `start.cmd` với SQLite tạm và `UVICORN_PORT=0` để hệ điều hành cấp cổng. Lần chạy release dùng 58839, nhận health OK, footer 0.5.0, mở MIDI, thấy Canvas và đủ ba phím nhấn/nhả, RMS 0,025809, không có page error. Script đóng riêng cây tiến trình đã tạo. Nhấp đúp launcher vẫn dùng 8765 theo mặc định. [Bằng chứng launcher](tests/phase05-launcher.json)

## Các file thay đổi

| Khu vực | File |
|---|---|
| Mới, lớp hiển thị | `frontend/src/visual/score.ts`, `keyLights.ts`, `FallingNotes.tsx`, `ViewSettings.tsx` |
| Trạng thái và đồng bộ | `frontend/src/audio/PianoEngine.ts`, `frontend/src/midi/transport.ts` |
| UI | `frontend/src/App.tsx`, `Keyboard.tsx`, `Instrument.tsx`, `i18n.ts`, `studio.css` |
| Test mới | `tests/frontend/visual.test.ts`, `tests/visual_probe.js`, `scripts/smoke_launcher.py` |
| Test mở rộng | `scripts/browser_test.py`, `tests/audio_probe.js`, `tests/midi_audio_harness.ts` |
| Đóng gói | `start.cmd`, `package.json`, `package-lock.json`, `backend/studio/app.py`, bundle trong `dist/` |
| Tài liệu và evidence | README, PROGRESS, ARCHITECTURE, ROADMAP, CHANGELOG, TEST_REPORT, tài liệu này và `tests/phase05-*` |

## Giới hạn, khôi phục và điểm dừng

Đã xác nhận tiếng loa ở Phase 04 theo phản hồi người dùng. Bản 0.5.0 có bằng chứng E2E số trên Edge. Chưa đánh giá bằng người nghe cho từng đường xuất audio, màn hình ngoài, thiết bị cảm ứng hoặc các trình duyệt khác. Nốt ngắn hơn một chu kỳ làm tươi có thể rơi giữa hai frame. File thiếu nhãn tay dùng phân loại ước lượng. Các nốt đang ngân khi seek có thể được đánh lại từ đầu sample.

Dự án chưa dùng Git. Bản sao **trước khi sửa** là [AI-Piano-Studio-before-phase05-20261129-161049.zip](../AI-Piano-Studio-before-phase05-20261129-161049.zip), 182 mục, 8.369.840 byte, đã kiểm CRC. SHA-256 `690aa8736cb6324e27955dbdeff81d0a0546aa2af1b303788003b4b279e9277c`. Đã đối chiếu byte của đủ 30 MP3 nguồn. Parser, recorder, exporter, dependency và schema dùng lại từ Phase 04.

Để quay về 0.4.0, dừng launcher mình mở, giải nén bản sao vào một thư mục mới và mở `start.cmd` ở đó. Gói đã có dist, sample và wheel Windows. Launcher có thể tái tạo .venv. Khi cần công cụ phát triển, cài lại bằng lockfile theo README. Bản sao dự án không chứa SQLite cá nhân của người dùng.

**Điểm dừng là Phase 05.** Phase 06 vẫn ở roadmap.
