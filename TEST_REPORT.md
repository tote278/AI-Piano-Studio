# Kiểm thử

## 03/12/2026 · Chốt vận hành Phase 16.1

Đối chiếu live TLS bằng trust đúng phạm vi và chạy thử ký CA tạm, trust chồng lấp, handshake loopback trên bốn SAN. Bốn CSR lưu trên Ubuntu đã khớp khóa và đúng quyền. Kiểm EXE đúng SHA-256, test cooldown mô phỏng và kiểm worker WSL. Snapshot Kuma ghi đúng hostname. Tình trạng kiểm thử iPhone thật, 429 thật và backup production cập nhật tại [biên bản chốt](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành).

## 03/12/2026 · Phase 16.1 · Music Hub

Windows đạt build, lint, typecheck, 151 Vitest, 44 Python unit và 39 kiểm thử Edge. Một test worker chạy riêng trên Ubuntu WSL. AI đạt 4 technical và 6 system. Docker candidate đạt đăng ký, quota và giới hạn tài khoản, download MIDI, các chế độ luyện, Editor, cộng đồng, backup/restore và xử lý MP3. Trên URL public, Edge đạt điều hướng từ origin khác và Safari iPhone phát được bản tìm từ tuyển tập. [Kết quả và phạm vi nghiệm thu](PHASE16_1_MUSIC_HUB_HANDOFF.md)

## 03/12/2026 · Phase 16 · Docker Dev

Windows đạt build, lint, typecheck, 151 Vitest, 44 Python unit và 39 Edge. Test worker public dành cho Linux đạt trên WSL. AI đạt 4 technical và 6 system. Candidate chạy bằng UID 10001 với dữ liệu tạm đã kiểm tài khoản, quota theo cấu hình, cách ly owner, chia sẻ và restore. Registry thử riêng đã kiểm thay quota, khóa, mở khóa và revoke.

Trên Quick Tunnel thật đã tạo hai tài khoản, đăng nhập lại sau thay backend, xuất MIDI từ Creator, lọc và luyện bài từ Mutopia, duyệt/chia sẻ/sao chép/hủy chia sẻ và chạy Basic Pitch từ MP3. Safari iPhone trên 5G được xác nhận mở trang và phát tiếng. [Bản bàn giao và giới hạn kiểm thử](PHASE16_MUSIC_HUB_HANDOFF.md)

## 01/12/2026 · Phase 14 · 1.1.0-server-preview.2

- Baseline trước sửa Windows 216/216 và Linux Native v4 PASS. Cuối phase kiểm lại 216/216, 5/5 E2E Phase 10–11, launcher, portable ZIP nguyên bản, 4 technical và 6 system AI. Ba unit test Phase 14 chạy riêng và đạt. [Windows](tests/phase14-windows-verified.log) · [AI](tests/phase14-windows-ai.log) · [Linux v4](tests/phase14-linux-regression.json) · [Edge → WSL v4](tests/phase14-legacy-wsl-browser.json) · [Unit](tests/phase14-unit.log)
- Kiểm thử Auth Linux chạy network namespace chỉ có loopback. Auth, tenant isolation, quyền admin, chống CSRF, expiration/revoke/rotation, quota, queue, backup v5, migrate v4 và resume sau restart. [Native offline](tests/phase14-offline-final.json) · [Argon2](tests/phase14-argon2.json)
- Edge dùng hai context và hai tab để kiểm cookie, đăng ký/đăng nhập, ghi thư viện, AI + PCM, bản phối, Game, logout và đổi tài khoản. Luồng admin riêng dùng CLI nhập mật khẩu tương tác và dashboard thật. [Edge](tests/phase14-browser-verified.json) · [Admin](tests/phase14-admin.json)
- Hai gate nghiên cứu Phase 09B giữ trạng thái FAIL. Engine Docker và HTTPS public còn UNKNOWN. [Bàn giao Phase 14](PHASE14_MULTI_USER_HANDOFF.md)

## 30/11/2026 · Phase 13 · 1.1.0-server-preview.1

- Windows baseline và hồi quy cuối đều đạt 216/216, gồm 144 Vitest, 33 backend và 39 Edge. Launcher, 5/5 E2E Phase 10–11, 4/4 AI technical và 6/6 AI system đạt. ZIP Stable và ZIP dựng thử từ source mới đều qua relocation, PCM, Basic Pitch CPU và restore. SHA-256 Stable giữ nguyên. [Windows regression](tests/phase13-windows-final.log) · [E2E](tests/phase13-windows-phase10-11.log) · [AI](tests/phase13-windows-ai.log) · [ZIP Stable](tests/phase13-windows-portable.json) · [ZIP thử](tests/phase13-windows-candidate.json)
- Linux native đạt khóa runtime, 5 ca Host/Origin/Fetch Metadata/mutation, cache, cancel và crash recovery. WAV/MP3 inference chạy với loopback duy nhất trong namespace. Hai MIDI khớp byte với Windows. [Native](tests/phase13-native.json) · [Offline](tests/phase13-linux-offline.json) · [So sánh](tests/phase13-cross-platform.json) · [Kiểu Python Linux](tests/phase13-linux-typecheck.log)
- Edge trên Windows chạy đúng server WSL. Đã đo PCM, Web Crypto, 8 vòng lặp browser và restore sang dữ liệu riêng. Bài, media, AI và lịch sử được đối chiếu sau restart. [Edge → WSL](tests/phase13-browser-final.json) · [CLI](tests/phase13-operations.log)
- Docker chỉ qua kiểm tra tĩnh. Build/image size, Compose runtime, proxy, cgroup và recreate volume có trạng thái UNKNOWN. Hai gate nghiên cứu AI Phase 09B vẫn FAIL theo mốc Phase 12. [Kiểm tĩnh](tests/phase13-compose-static.log) · [Bàn giao](PHASE13_SELF_HOSTED_SERVER_HANDOFF.md)

## 30/11/2026 · Phase 12 · 1.0.0 Standalone Windows

- Baseline 0.11.0 trước sửa đạt 213/213 hồi quy và smoke launcher. Mã nguồn và dữ liệu đã được sao lưu. [Baseline](tests/phase12-baseline-regression.log) · [Backup](tests/phase12-backup.json)
- Build, lint, typecheck và 216/216 hồi quy đạt trên 1.0.0, gồm 144 frontend, 33 backend và 39 Edge. Ba ca backend mới kiểm ZIP, giữ bản dữ liệu trước restore, chặn đường dẫn sai/hash/schema và từ chối yêu cầu khi AI đang chạy. [Log hồi quy](tests/phase12-regression-release-final.log)
- Năm E2E bổ sung Phase 10–11 đạt trên dist 1.0.0. Mutopia trả bài L’Arabesque, xác minh đúng SHA-256 và phát lại với provider ngắt mạng. [E2E](tests/phase12-phase10-11-release.log) · [Mutopia](tests/phase12-library-live.json)
- AI 4 ca kỹ thuật và 6 ca hệ thống. Ca nghe tiếng mẫu Falling phát lại từ đầu sau khi thay đổi tùy chọn để cố định thời điểm đo PCM. Các gate nghiên cứu Phase 09B `frozen-quality` và `quality-cases` vẫn FAIL. [Kỹ thuật](tests/phase12-ai-technical-release.log) · [Hệ thống](tests/phase12-ai-system-final.log) · [Gate nghiên cứu](tests/phase12-ai-acceptance.json)
- Trạng thái ZIP, backup/restore trên gói, số đo soak, giới hạn máy Windows mới và worker Linux ghi ở bàn giao. [Bàn giao Phase 12](PHASE12_RELEASE_HANDOFF.md)

## 30/11/2026 · Phase 11 · 0.11.0

213/213 hồi quy gồm 144 frontend, 30 backend, 39 Edge. Phase 10 E2E 3/3 và Phase 11 E2E 2/2. AI kỹ thuật/hệ thống 10/10. Hai nhánh chất lượng nghiên cứu tiếp tục FAIL theo số liệu lịch sử. Windows launcher IPv4 và IPv6 đạt. WSL Ubuntu 24.04 chạy backend/dist, SQLite v4, nhập và tải lại MIDI đúng SHA-256. [Bàn giao Phase 11](PHASE11_PERFORMANCE_HANDOFF.md) · [Khả năng chạy trên máy chủ](SERVER_READINESS.md)

## 30/11/2026 · Phase 10 · 0.10.0

209/209 hồi quy (142 frontend, 28 backend, 39 Edge), 3/3 E2E Arrangement, 10/10 kỹ thuật và hệ thống AI. Build, lint, typecheck và launcher trên Windows đạt. Kiểm tra lưu bản chỉnh MIDI, fingerprint riêng, nguồn audio/bản thu, PCM, Wait và Game. Hai lỗi nghiên cứu transcription của Phase 09B vẫn tái hiện và nằm trong phạm vi giới hạn đã được chủ dự án chấp nhận. [Bàn giao](PHASE10_AI_ARRANGEMENT_HANDOFF.md) · [Log hồi quy](tests/phase10-regression.log) · [E2E](tests/phase10-e2e.log) · [AI](tests/phase10-ai.json)

## 30/11/2026 · Đánh giá Phase 09C

High-resolution chạy offline trên CPU. Trên 108 nốt kiểm định mới đạt F1 onset 0,9345, recall 0,9907. Duration MAE WAV chuẩn 1.058,5 ms và F1 onset+offset bằng 0. Có 10 khoảng pedal suy ra trên WAV chuẩn không pedal. 196/196 hồi quy, 10/10 kỹ thuật/hệ thống và 3/3 ca 09C đạt. Giữ 0.8.0. [Bàn giao Phase 09C](PHASE09C_SPECIALIZED_PIANO_HANDOFF.md)

## 30/11/2026 · Nghiệm thu Phase 09B

196/196 hồi quy, 10/10 kỹ thuật và hệ thống, launcher ngoại tuyến và tham chiếu upstream đạt. Trong 11 ca chất lượng bổ sung, 10 đạt và 1 bỏ sót nốt cao yếu trên bass mạnh. Hai điều kiện nghiệm thu trượt: duration MAE 233,9 ms so với trần 222,649 ms và nhóm quãng tám 7/8 so với 8/8 của Basic Pitch gốc. Phiên bản 0.8.0. [Bàn giao Phase 09B](PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md) · [Kết quả từng nhóm](tests/phase09b-acceptance.json)

## 30/11/2026 · Nghiệm thu Phase 09

Baseline 188/188. Bộ regression bổ sung 7 kiểm thử backend. Bộ AI độc lập gồm 4 kiểm thử tín hiệu/giới hạn, 3 tích hợp worker và 2 trình duyệt. Tham chiếu Spotify khớp cả 28 nốt. Chỉ số onset F1 trên WAV Salamander là 0,845, onset+offset F1 bằng 0. Trạng thái cổng phát hành 0.9.0 là **FAIL**. [Biên bản](PHASE09_AI_TRANSCRIPTION_HANDOFF.md) · [Kết quả từng nhóm](tests/phase09-acceptance.json)
Kết quả thực thi được ghi sau từng phase. Phase 03 đã chạy native trên laptop Windows; phần nghe trực tiếp loa vẫn chưa xác nhận.

## Phase 01 · 2026-11-28
Linux x86_64, Node 24.22.3, npm 11.19.1, Python 3.12.14. Đã chạy scripts/check.py.
- Vite 7.2.2 build thành công (28 module). ESLint và Ruff đạt. TypeScript strict và mypy strict (6 file) đạt.
- Vitest 2/2: nhận diện trạng thái API hợp lệ và loại dữ liệu bất thường.
- unittest 3/3: mất tệp SQLite trả 503, khởi động lại giữ nguyên dữ liệu, static entry/đường dẫn API không tồn tại.
- Starlette phát cảnh báo deprecation cho TestClient dùng httpx trong môi trường kiểm thử; các phép thử đạt.

## Phase 02 · 0.2.0 · 2026-11-28

Đã chạy scripts/check.py từ một môi trường Python 3.12 sạch cài requirements-dev.txt. Chromium headless 158.0.8127.0 chạy bộ Playwright 1.62.0 qua PIANO_CHROMIUM. Môi trường được cấp là Linux x86_64, thấy 9 CPU logic và khoảng 9,7 GiB RAM. Chưa truy cập trực tiếp laptop Windows của người dùng.

| Kiểm tra | Kết quả thực tế |
|---|---|
| Vite production build | Thành công. 1.584 module, JS 217,26 kB (gzip 69,46 kB), CSS 18,03 kB (gzip 5,35 kB). |
| ESLint + Ruff | Đạt. |
| TypeScript strict + mypy strict | Đạt. Mypy kiểm tra 7 file nguồn. |
| Vitest | 9/9. API health, miền MIDI, hình học đủ 88 phím, mapping/quãng biên, preferences và cấu trúc từ điển. |
| unittest backend | 3/3. SQLite tồn tại qua lần khởi động, lỗi khi mất DB và phục vụ tài nguyên tĩnh. |
| Playwright E2E trên bản dist | 7/7. Đã khởi động tiến trình Uvicorn, truy cập HTTP và tương tác bằng Chromium thật. |
| Chuỗi phụ thuộc Windows | pip dry-run ngoại tuyến với win_amd64, CPython 3.12, --require-hashes và --ignore-installed đã giải quyết được toàn bộ 14 gói trong vendor. |

Bộ E2E kiểm tra đủ 88 nút phím, chord trực quan, keyup khi giữ Shift, xóa trạng thái giữ phím khi blur, điều hướng A0/C8, thay ngôn ngữ, zoom, nhãn nốt, khôi phục mặc định, lưu thiết lập khi reload, fullscreen, chặn phím đàn bên dưới modal và trả focus khi đóng, chuyển trang, trạng thái API lỗi, điều khiển playback vô hiệu hóa và các request tài nguyên đều cùng origin. Đã kiểm tra ảnh render 1366×768 và thử viewport 360×780 không tràn ngang trang. FPS được tính từ khung hình trình duyệt khi bật debug.

Lần chạy E2E đầu không khởi động được Chromium qua wrapper hệ thống. Đã dùng Chromium headless cài độc lập. Test phát hiện focus không trở về nút hướng dẫn sau Esc. Đã sửa dialog và chạy lại toàn bộ cổng kiểm tra. Đã sửa release phím khi modifier đang giữ và bổ sung regression test. Cảnh báo TestClient ở Phase 01 đã được xử lý bằng dependency phát triển httpx2.

**Giới hạn kiểm chứng:** chưa chạy start.cmd hay nghe âm thanh trên Windows thật. Dry-run xác nhận wheel và hash, không chạy mã nhị phân Windows. Chưa có audio engine để đo latency. Chưa benchmark mục tiêu 60 FPS trên laptop thật. Các engine của Phase 03–12 nằm ngoài bản 0.2.0.

Kiểm tra bàn giao: giải nén ZIP vào thư mục riêng, chạy npm ci theo package-lock rồi chạy lại scripts/check.py. Bản build có cùng tên asset theo content hash, toàn bộ 19 test đạt lần nữa. ZIP cuối đã kiểm tra CRC.

## Phase 03 · 0.3.0 · 2026-11-29 · Windows thật

### Môi trường và baseline

Thực thi tại `C:/work/AI-Piano-Studio` trên Windows x64 build 26200, Node 24.18.0, npm 11.16.0, Python 3.12.4 trong .venv hiện có. Playwright 1.62.0 điều khiển Microsoft Edge 158.0.4370.45 (Chromium), headless, executable `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`.

Không có Git. Đã sao lưu source/dist/tài liệu trước khi sửa vào ZIP ở thư mục cha. Dependency phát triển ban đầu còn thiếu; cài npm ci và requirements-dev.txt vào môi trường sẵn có. PowerShell chặn npm.ps1 nên dùng npm.cmd, không đổi execution policy. Sau khi cài đủ, baseline đạt **9 frontend + 3 backend + 7 browser test**, build/lint/typecheck đạt. Không sửa luồng ứng dụng trước khi baseline hoàn tất.

### 1. Kiểm thử tự động đã đạt

Đã chạy đầy đủ `scripts/check.py` trên bản 0.3.0, không chỉ chạy test riêng:

| Kiểm tra | Kết quả thực tế |
|---|---|
| Production build | Vite 7.2.2, 1.587 module; JS 229,27 kB (gzip 73,64 kB), CSS 19,62 kB (gzip 5,75 kB). |
| ESLint + Ruff | Đạt. |
| TypeScript strict + mypy strict | Đạt; mypy 8 file nguồn. Harness audio cũng được typecheck. |
| Vitest | **27/27**: giữ 9 test cũ, thêm 18 test audio/input/preferences/tính toàn vẹn sample. |
| Backend unittest | **3/3**, giữ kiểm tra SQLite và static serving cũ. |
| Playwright E2E trên dist/FastAPI | **14/14**, gồm 7 phép thử cũ và 7 phép thử Phase 03. |
| Tổng | **44/44**. |

Các hồi quy mới bao phủ:

- MIDI 21–108, sample gần nhất và playbackRate, cache request/decode, retry sau lỗi; 30 MP3 và README có SHA-256 trùng manifest, byte trong source/dist khớp và attribution có trong dist.
- Note-on/off, release, sustain chỉ nhả các voice không còn held, retrigger, hai nguồn cùng nốt, giới hạn voice và dispose.
- Nhả phím trong lúc tải (kể cả sustain), press mới cùng source không bị promise cũ phát thay, panic hủy pending.
- Key repeat, modifier, keyup theo source gốc sau đổi octave/mapping; dữ liệu localStorage cũ/hỏng, binding trùng.
- UI thật: chord, Space, volume trên voice đang giữ **khi slider có focus**, pointer/keyboard cùng giữ, nhả chuột ngoài phím, pointercancel, blur, visibility, đổi octave, modal và chuyển trang.
- Mapping/volume/velocity lưu sau reload, VI/EN, reset, nhập liệu không kích hoạt piano; giữ điều hướng, fullscreen, zoom và viewport 360 px.
- Lỗi sample HTTP 503 hiện thông báo và thử lại; nốt đã nhả trước response không tạo AudioBufferSource mới.
- Chặn mọi request ngoài origin localhost rồi chơi A0/C4/C8 bằng chuột và hợp âm A+D+G bằng bàn phím; nút Dừng mọi nốt xóa âm/held/sustain. Trước thao tác bật/nhấn không có AudioContext hoặc request sample. Không chỉ dựa vào cache trình duyệt từ phiên trước.

E2E dùng Uvicorn cổng tạm (`--port 0`) và SQLite trong thư mục tạm. Test tự cleanup tiến trình của nó; không can thiệp phiên studio của người dùng. Tự chọn Edge trên Windows nếu thiếu Chromium Playwright; có thể override bằng PIANO_CHROMIUM.

### 2. Tín hiệu âm thanh đã đo được

**Đã xác minh âm thanh số**, không chỉ CSS/mock/request:

- `tests/audio_harness.ts` import chính PianoEngine, được bundle vào thư mục tạm và nạp bằng route E2E; không phát hành harness trong dist.
- Engine giải mã **30/30 MP3 thật**, qua AudioBufferSourceNode, gain từng voice và master gain vào OfflineAudioContext stereo 44.100 Hz.
- PCM float32 toàn bộ sample: **149.029.952 byte = 142,126 MiB**; một quãng C4 khoảng **25,43 MiB**. Đây là dung lượng buffer tính từ frame/channel, không phải số đo RAM tiến trình.
- Render nốt 21, 22, 60, 61, 62, 107, 108 và hợp âm C trưởng đều có RMS khác 0. Kiểm tra mute, velocity, retrigger, hai nguồn cùng nốt và giữ phím khi nhả pedal.
- Probe chỉ trong test quan sát AudioContext của **giao diện dist thật**, đo RMS khi chơi bằng input; không thay thế engine hay sample.

Một số số đo C4 (RMS tuyến tính, kênh trái; bắt đầu tại 0,05 s):

| Kịch bản / cửa sổ đo | RMS |
|---|---:|
| Attack, 0,10–0,20 s | 0,0211202911 |
| Nhả tay 0,25 s, pedal còn giữ, đo 1,25–1,40 s | 0,0016517013 |
| Nhả pedal 1,50 s, đuôi release tại 1,80–2,00 s | 0,0006649566 |
| Sau hết release, 2,60–2,80 s | 0 |
| Còn giữ E4 khi nhả pedal, 2,60–2,80 s | 0,0012619355 |
| Đánh lại C4 ở 1,50 s, đo 1,60–1,70 s | 0,0189558526 |

Test so sánh sustain trước pedal-up với một voice còn held: RMS bằng nhau trong sai số 1e-7. Đây cũng là hồi quy cho lỗi ramp bị bắt đầu sớm. Đổi velocity 0,8 → 0,2 cho tỷ lệ RMS 0,125 như gain đã định; volume 0 đưa output về im lặng trong khi voice vẫn held.

Dữ liệu chi tiết: `tests/audio-measurements.json`. Ảnh giao diện: `tests/studio-phase03.png`; ảnh smoke launcher với chord/pedal: `tests/launcher-phase03.png`.

### 3. start.cmd và loa laptop

**start.cmd: ĐÃ KIỂM CHỨNG.** Cổng 8765 trống trước khi chạy. Đã gọi đúng `cmd.exe /c .\start.cmd`; giữ nguyên nội dung launcher, pip dùng wheel offline, Uvicorn khởi động thành công. Kiểm tra HTTP /api/health = 200, footer **0.3.0**, bật audio, A → W → S hiển thị C4 → C♯4 → D4 và có PCM, chord A+D+G còn ngân dưới Space rồi kết thúc sau nhả pedal. Lần smoke đầu gặp lỗi in ký tự ♯ qua stdout cp1252 trong script kiểm thử; chạy lại với UTF-8 và toàn bộ smoke đạt, không phải lỗi ứng dụng.

Server do phiên phát triển mở đã được dừng sau smoke test để người dùng mở start.cmd bình thường, không bị trùng cổng. Không dừng server của người dùng.

**Nghe trực tiếp trên loa laptop: CHƯA KIỂM CHỨNG.** Không có xác nhận nghe của con người hoặc bản ghi âm loopback từ loa. Các số đo trên là PCM trong trình duyệt, không chứng minh chất lượng loa, âm lượng hệ thống, route thiết bị hay độ trễ cảm nhận.

**Độ trễ nhấn-phím-đến-loa: CHƯA ĐO.** UI chỉ hiển thị AudioContext.baseLatency khi API có số liệu và ghi rõ ý nghĩa; không dùng số này làm số đo end-to-end. Giới hạn rollover của bàn phím laptop, chất âm và cảm giác sustain/release cần người dùng thử.

### Lỗi đã sửa và phạm vi dừng

Đã sửa anchor gain tại thời điểm release sau khi số đo offline cho thấy automation có thể giảm âm trước pedal-up; thêm phép so sánh PCM. Đã bỏ panic khi focus slider để volume thay đổi chính voice đang ngân; E2E xác minh bằng tương tác slider thật. Sau các sửa đổi đã chạy lại toàn bộ cổng kiểm tra và build bản 0.3.0.

Sample là bộ MP3 nhỏ một lớp ghi âm trên mỗi nốt gốc; velocity chỉ chỉnh gain, không gồm đủ 16 lớp, pedal noise hoặc sympathetic resonance của thư viện gốc. Release là envelope trên bản ghi thật; sample có finite decay. Chưa benchmark FPS/latency trên phần cứng bằng thiết bị đo. Dừng tại Phase 03, không triển khai MIDI/import/falling notes/tìm bài/AI.

## Phase 04 · 0.4.0 · 2026-11-29 · Windows thật

### Baseline và bảo toàn

Đã đọc tài liệu quản lý, master handoff0.3, source/test/config thực tế. Vẫn không có Git. Backup trước sửa: `C:/work/AI-Piano-Studio-before-phase04-20261129-144547.zip` (7.410.587byte), ngoài root, có timestamp; không ghi đè backup Phase03. ZIP CRC đạt; start.cmd và30MP3 sau triển khai khớp byte với backup. Không thêm/nâng dependency, thay framework, chuyển Tone.js hoặc đổi backend/schema/preferences key.

Baseline `scripts/check.py` trên0.3.0 thực chạy đạt44/44:27frontend,3backend,14browser; build/lint/typecheck đạt. Log riêng `tests/phase04-baseline.log`, không ghi đè bằng chứng Phase03. Môi trường Windows11 x64 build26200, Python3.12.4 trong.venv, Node24.18.0/npm11.16.0, Playwright1.62.0, Edge158.0.4370.45 tại executable Edge hiện có.

### Release gate cuối trên0.4.0

Đã chạy toàn bộ `.venv\Scripts\python.exe scripts\check.py` trước nâng version và sau đồng bộ0.4.0. Gate cuối exit0, log **tests/phase04-release-final.log**, bắt đầu Vitest khoảng15:04 giờ Asia/Saigon. Log được chuyển UTF-8 sau redirect PowerShell. NativeCommandError/RemoteException quanh stderr unittest trong log không phải test fail; căn cứ exit0 và summary OK. Không có warning lint.

| Bộ/cổng | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| Frontend health.test.ts | 2 | 0 | 0 |
| Frontend piano.test.ts | 7 | 0 | 0 |
| Frontend audio.test.ts | 18 | 0 | 0 |
| Frontend midi.test.ts | 24 | 0 | 0 |
| Frontend ownership.test.ts | 5 | 0 | 0 |
| Frontend transport.test.ts | 14 | 0 | 0 |
| Frontend recorder.test.ts | 5 | 0 | 0 |
| **Tổng frontend** | **75** | **0** | **0** |
| Backend unittest integration | 3 | 0 | 0 |
| Browser E2E dist/FastAPI | 17 | 0 | 0 |
| **Tổng test case** | **95** | **0** | **0** |
| Vite build | Đạt:1.596module; JS249,87kB/gzip80,34kB; CSS20,67kB/gzip5,97kB | — | — |
| ESLint + Ruff | Đạt, không warning | — | — |
| TypeScript strict + mypy strict | Đạt, mypy8file; gồm harness MIDI trong tsc | — | — |

75frontend gồm27cũ và48mới. 17browser gồm14cũ và3mới; smoke launcher riêng không cộng vào95. Một case PCM nhiều scenario không được đếm thành nhiều test. Backend dùng TestClient/SQLite thật; frontend unit engine/transport dùng fake clock/context để kiểm soát thời gian, bổ sung PCM thật và browser runtime để xác minh âm thanh.

### Phạm vi mới đã chạy

- Parser fixture SMF0/1, PPQ/default120/tempo changes, raw ticks/track/channel/metadata, running status/VLQ/velocity0, FIFO same-pitch overlap, CC64 cross-track theo channel và thứ tự tick/track/order. TempoMap tick↔seconds tại và sát boundary trong sai số1e-7tick.
- Reject typed lỗi empty/truncated/format2/SMPTE/PPQ0/bad data/running status/VLQ/tempo0/file quá8MiB. Resource policy còn giới hạn256track,200.000event,2giờ; chưa fuzz toàn bộ corpus ngoài fixture.
- Transport fake audio clock: play/pause/resume/stop/end/replay, speed10/100/200 và đổi speed lúc phát, transpose, seek exact boundary/long note/sustain, thay bài, rapid pending preload/cancel, preload fail/retry, suspend và scheduler gap>horizon.
- Ownership: manual+playback cùng pitch, stop/cancel session giữ manual, future source không phát, musical active bỏ tail, channel trong session, panic khi Space/key còn giữ; tách voice allocation manual/playback khi đầy budget.
- Recorder chỉ nhận manual bus, capture held/pedal ban đầu, stop đóng note/pedal mà giữ audio thật, hai nguồn samepitch nhả ngược thứ tự, panic/blur reset, velocity/CC64/duration và export/import round-trip. Lượng tử hóa≤nửa tick≈0,521ms ởPPQ480/120BPM.
- Browser mới thao tác UI: import→Play→speed→seek→pause→resume→transpose→manual cùng MIDI→Stop giữ manual→bad import giữ song cũ→Record→Export→Reimport→VI/EN/fullscreen/360px. Route chặn mọi request ngoài localhost. Synthetic DOM key/pointer không tạo nốt hoặc recording. Empty transport vẫn disabled và các kiểm tra cũ được giữ.
- Vòng Red→Green được lưu trong tests/phase04-*-red/green.log; parser, ownership, transport, recorder và UI có test-first. Phép đo PCM mới và sample regression nằm trong release gate cuối. Không dùng oscillator/CDN/AI model.

### Tín hiệu audio đã đo — digital PCM, không phải nghe loa

`tests/midi_audio_harness.ts` dùng **parseMidi + MidiTransport + PianoEngine production**, OfflineAudioContext stereo44.100Hz, render7s; scheduler được pump bằng clock inject. Fixture literal có tempo change và các note C4/E4/G4; reference schedule tính từ thời điểm biết trước độc lập. `audio_probe.js` bổ sung AnalyserNode quan sát runtime UI thật trên Edge, không mock noteOn/sample.

| Phép đo | Kết quả cuối / cửa sổ |
|---|---|
| MIDI output khác0 | RMS0,02170905995 tại0,06–0,20s ở10/100/200%, ngưỡng>1e-5. |
| Timing so reference | Difference0 ở10%/100%;200%=1,6491609867e-10 trên0–6s, ngưỡng<1e-8. |
| Speed giữ cao độ | Waveform difference0 tại attack chung0,06–0,20s. |
| Hủy session trước onset | RMS0 toàn0–6s; không phát nốt đã schedule. |
| Stop MIDI giữ manual cùng C4 | Difference với manual baseline0; đo sau cancel fade tại0,4–4s. |
| Pedal độc lập | Manual pedal không giữ playback: RMS0 tại1,2–1,4s sau release; playback pedal không giữ manual: difference với playback-only0. |
| Sustain/seek | MIDI pedal-held RMS0,00118817086 tại1,2–1,4s; sau release3,1–3,4s=0; seek attack RMS0,01714616006. |

Ngưỡng difference1e-8 cho sai số floating-point/audio scheduling; cửa sổ stop bỏ15ms fade hợp lệ, cửa sổ no-pedal nằm sau keyoff+850ms release. Có phép so sánh waveform để phân biệt tail hợp lệ và stale attack; không kết luận chỉ từ voice count/CSS. File số đo: **tests/phase04-midi-audio.json**. Sample regression: **tests/phase04-piano-regression-audio.json**,30/30MP3 giải mã thật, buffer149.029.952byte tại44,1kHz; giữ nguyên các số đo sustain/release Phase03 trong ngưỡng.

### Smoke start.cmd và ảnh thật

Ban đầu8765 thuộc studio người dùng; không can thiệp tiến trình. Cuối phiên cổng được giải phóng; sau khi xác nhận không listener đã chạy đúng **cmd.exe /c .\start.cmd**. Launcher cài runtime offline/khởi động Uvicorn thành công. Phiên bị ngắt giữa chừng rồi tiếp tục vẫn xác nhận đúng server do nhiệm vụ mở trước đó; không tạo server trùng cổng.

Smoke trên127.0.0.1:8765 bằng Edge: health200; footer0.4.0; import fixture; Play có runtime RMS>1e-4/chordC; giữ C4 tay rồi Stop bài vẫn held/có PCM; manual Record/CC64→Export→Reimport đạt; không pageerror. **tests/phase04-launcher-smoke.json** và ảnh **tests/phase04-launcher-smoke.png** lưu evidence. Sau đó chỉ dừng server do nhiệm vụ mở; không dừng tiến trình người dùng.

Ảnh release E2E: **tests/phase04-ui-playing.png**, **tests/phase04-ui-recording.png** (giao diện bản ghi sẵn sàng/xuất). Chụp UI dist thật1366×768, không mockup; browser E2E còn kiểm tra fullscreen/viewport360px. Dữ liệu thử có tên fixture chung, không gồm bài cá nhân.

### Lỗi đã sửa và giới hạn

Test phát hiện allocation manual ở playback limit có thể lấy voice bài; đã tách budget và regression. Scheduler gap có thể bù attack cũ; đã pause/cancel vượt horizon. Synthetic pointer vớiID không active gây setPointerCapture lỗi; đã chặn untrusted pointer/key event trong UI. Epoch đồng bộ keys/Space sau panic toàn engine. Future noteOff/pedal API manual không dùng cho playback, thay bằng immutable scheduleNote theo session/channel. Warning effect cleanup đã sửa trước gate cuối.

**Chưa xác minh:** nghe trực tiếp loa laptop, route/volume Windows, key-to-speaker latency, rollover phần cứng, stress rất nhiều voice/file cực lớn trên máy tải nặng, Firefox/Safari/touch thật, file MIDI cá nhân ngoài fixtures. Chưa có fuzz/property suite hoặc benchmark RAM/FPS. Dừng tạiPhase04; không triển khai Falling Notes/Guided/scoring/library/AI.

Seek/speed/transpose có thể tái kích sample còn active thay vì phục hồi waveform offset. Chỉ major/minor triad/slash, không chord mở rộng. MIDI melodic dùng chung piano; bỏ drum10/out-of-range; controller khácCC64/program/SysEx giữ metadata và cảnh báo nhưng không phát hiệu ứng. Recorder không lưu DB/lịch sử luyện tập; tối đa15nguồn cùng pitch khi export. Chi tiết acceptance/API/rollback và hướng dẫn nghe file riêng ở **PHASE04_MIDI_ENGINE_HANDOFF.md**.


## Phase 05 · 0.5.0 · 29/11/2026

Windows, Intel Core i5-12500H, Python 3.12.4, Node 24.18.0, Edge headless 158.0.4370.45. Baseline 0.4.0 đạt 75 frontend + 3 backend + 17 browser. Trên dist cũ, fixture hợp âm phát đủ ba source và có class MIDI ở 2D nhưng transform vẫn là none, ảnh Instrument không đổi. Regression viết trước khi sửa đã thất bại đúng ở điều kiện chuyển động phím.

| Gate 0.5.0 | Kết quả |
|---|---|
| Build dist, ESLint, Ruff, TypeScript và mypy | PASS |
| Frontend | 86/86, gồm 11 ca mới về hình học, màu tay, khoảng nốt, pedal và vùng theo dõi |
| Backend | 3/3 |
| Browser trên dist qua FastAPI | 23/23, gồm 6 ca mới cho bàn phím, nốt rơi, E2E timing, Auto Follow, speed/tempo và benchmark |
| Tổng | **112/112** |
| Smoke Windows ngoài tổng test | Chạy chính start.cmd với cổng do Windows cấp vì 8765 bận. Health, footer 0.5.0, Canvas, ba phím, RMS và nhả phím đều đạt |

E2E độc lập so sánh tọa độ thanh vẽ thực với tâm phím DOM, timestamp native start với frame chạm vạch/class phím, và key-off đã biết với lúc nhả. Kết quả phát hành cho hợp âm đo được +9,33 ms ở cả thanh lẫn phím khi bắt đầu, 0,00 ms ở note-off theo audio clock, RMS 0,022911. Sai khác ngang tối đa 0,008 CSS px. Sau key-off tiếp tục thấy pedal, rồi đến release. Đổi tốc độ 10% và 200% qua tempo change vẫn cho cùng vị trí bài khi suy ra từ hình học. Đã thử pause, seek lùi/tiến, transpose, fullscreen, resize, ẩn tab, đổi bài và gỡ renderer.

Fixture 6.144 nốt, 1366 × 768, lookahead 3 giây. Ghi 398 lượt vẽ trong 2,405 giây, trung bình 165,05 lượt/s, frame time trung vị 6,10 ms và p95 6,80 ms. Vẽ 72–75 thanh/frame. Parse cô lập 6,20 ms. JS heap trước import 5.196.030 byte, khi phát 13.725.830 byte, bao gồm probe. Phép đo headless không đo tốc độ trình chiếu vật lý, RAM toàn tiến trình hoặc độ trễ loa.

[Bàn giao và acceptance](PHASE05_FALLING_NOTES_HANDOFF.md) · [Gate release](tests/phase05-release.log) · [Số đo sync](tests/phase05-sync.json) · [Speed và timeline](tests/phase05-speed.json) · [Benchmark](tests/phase05-benchmark.json) · [Smoke launcher](tests/phase05-launcher.json) · [Ảnh khi phát](tests/phase05-playing.png)

## Phase 06 · 0.6.0 · 29/11/2026

Baseline 0.5.0 đạt 112/112. Trước sửa, regression tại onset 50 ms trong horizon 100 ms quan sát thấy một source đã được queue. Bản 0.6.0 chặn ngay trong transport. Gate trước nâng version và gate release đều đạt **139/139**, gồm 106 frontend, 3 backend và 30 browser. Build, ESLint, Ruff, TypeScript và mypy đạt. Chạy smoke chính start.cmd qua SQLite/cổng tạm, footer 0.6.0, nhận health, phím, PCM và hoàn thành hợp âm Wait. [Release](tests/phase06-release.log) · [Smoke](tests/phase06-launcher.json)

- 20 unit test mới kiểm tra barrier, tempo, ba tốc độ, nguồn manual, repeat, pedal, trùng pitch, hợp âm rộng, skip/retry, trạng thái nhóm, mode, pause/seek/transpose, cancellation và lifecycle.
- 7 browser test mới gồm luồng Wait đầy đủ, Guided bỏ lỡ vẫn chạy, chuyển mode, bàn phím remap và Auto Octave, chuột A0–C8, recorder/export/import, suspend/blur, cleanup, benchmark và đối chiếu âm thanh. Các phép đo chạy trên dist thật qua FastAPI hoặc bundle test của cùng module production.
- PCM live tại barrier đầu bằng 0. Sau Skip, bass RMS 0,005505. Tại barrier kế tiếp sau khi hết tail, RMS bằng 0. Phím manual đang giữ sau Stop cho RMS 0,017225. So toàn waveform offline với lịch viết độc lập có RMS sai khác bằng 0. [PCM live](tests/phase06-pcm.json) · [PCM offline](tests/phase06-offline-pcm.json)
- Guided 6.144 nốt, Edge headless 1366 × 768, 399 lượt vẽ/2,4053 s, 165,47 lượt/s, khoảng frame p95 7,0 ms và 72–75 thanh/frame. Qua 15 lần đổi mode, listener 324 → 324, một audio context và 0 callback rAF mới còn chờ ở trạng thái nghỉ. Chưa đo FPS màn hình hay độ trễ âm học. [Benchmark](tests/phase06-benchmark.json) · [Cleanup](tests/phase06-cleanup.json)

[Acceptance, ảnh, những giới hạn và rollback](PHASE06_GUIDED_LEARNING_HANDOFF.md)

## Phase 07 · 0.7.0 · 29/11/2026

Baseline 0.6.0 đạt 139/139 (106 frontend, 3 backend, 30 trình duyệt). Bản phát hành đạt **172/172** (130 Vitest, 7 unittest backend, 35 E2E), bao gồm các test cũ. Cả tám bước trong check.py đạt. Smoke launcher chạy riêng và không tính vào tổng.

| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Baseline và bảo toàn | PASS | [Baseline](tests/phase07-baseline.log), [kiểm ZIP, sample, dependency và 59 tệp evidence cũ](tests/phase07-preservation.json) |
| Timing, matching, độ khó, combo, hạng, 10–200% và tempo | PASS | [Red khi thiếu module chấm](tests/phase07-scoring-red.log), [unit và regression cuối](tests/phase07-release.log) |
| Wait, phản hồi, retry, skip và đệm | PASS | [Kết quả Wait thật](tests/phase07-wait.json) |
| Loop, adaptive và giữ voice manual | PASS | [Hai lượt A–B](tests/phase07-workflow.json), [PCM đối chiếu](tests/phase07-pcm.json) |
| Replay, export, trả về bài gốc và lịch sử qua reload | PASS | [Game và các lượt luyện](tests/phase07-workflow.json) |
| Migration v1, rollback DDL, preferences, CRUD và lỗi SQLite | PASS | [Các test HistoryTests](tests/phase07-release.log) |
| UI VI/EN, mapping, fullscreen, dọn listener và rAF | PASS | [Hồi quy](tests/phase07-release.log), [5 lượt Game](tests/phase07-activity-cleanup.json), [15 lần chuyển mode](tests/phase07-cleanup.json) |
| Fixture 6.144 nốt và số AudioContext | PASS | [Game](tests/phase07-benchmark.json), [Guided đối chứng](tests/phase07-guided-control.json) |
| Gate trước/sau nâng version và launcher Windows | PASS | [Gate trước nâng](tests/phase07-verified.log), [smoke trước nâng](tests/phase07-verified-smoke.log), [gate 0.7.0](tests/phase07-release.log), [launcher 0.7.0](tests/phase07-launcher.json) |
| Độ trễ vật lý từ bàn phím tới loa của laptop ở bản 0.7.0 | UNKNOWN | Chưa đo bằng thiết bị ngoài. |

Trong lượt Game E2E, ba pitch mục tiêu cho ra 1 Perfect, 0 Good, 0 Fair, 2 Miss và 1 Wrong. Tổng 100 điểm, chính xác 25.0%, hạng D. Hai lượt đoạn yếu có ID riêng, lượt hai giảm từ 100% xuống 95%. Replay phát PCM qua sampler, trả lại bài gốc và giữ nguyên số bản ghi trong SQLite. Backend đã lưu Game khi chạy start.cmd ở cổng thử riêng 63114.

PCM qua OfflineAudioContext được so với lịch sample tham chiếu có một phím tay giữ xuyên biên. RMS sai khác toàn đoạn 4.62e-11. RMS hai lượt lần lượt 0.014597 và 0.022545, sau vòng cuối phím tay còn 0.002664. Test lịch tham chiếu cũng bắt nốt có onset đúng B nếu bị phát thừa.

Đo Edge headless, cửa sổ 1366 × 768. Game đạt 165.0 frame/s, trung vị 6.1 ms, p95 6.7 ms. Guided cùng build và fixture đạt 165.1 frame/s, p95 6.9 ms. Game vẽ tối đa 75 thanh trong khung nhìn và dùng 1 AudioContext. Đây là khoảng cách giữa các khung Canvas quan sát trong khoảng 2.41 giây, không phải số đo FPS hiển thị vật lý. Qua 5 lần bắt đầu/kết thúc Game, số listener quan sát được là 331 trước và 331 sau, rAF còn chờ bằng 0.

**Hồi quy đã sửa.** Nhãn tiếng Anh của thiết lập lượt ban đầu trùng với tìm kiếm nút Settings. Đã đổi thành Configure pass. Canvas có thể vẽ khung đầu trước khi keyboard căn lại cuộn ngang, lệch 424 px trong phép thử cũ. Đã dời lượt vẽ đầu sang rAF trước paint để lấy hình học sau layout. Bộ lọc bài trong lịch sử có nhãn truy cập riêng. Một lần kiểm thử gặp Sample HTTP 404 trong lúc build khác đang thay dist. Hai gate nghiệm thu ở trên chạy trên dist ổn định, giữ nguyên ngưỡng PCM và tọa độ của test cũ. [Hồi quy giao diện](tests/phase07-regression-red.log) · [Log trung gian](tests/phase07-acceptance.log) · [Bản thử bộ lọc](tests/phase07-candidate.log)

[Bàn giao và bốn ảnh giao diện](PHASE07_SCORING_PRACTICE_HANDOFF.md)

## Phase 08 · 0.8.0 · 30/11/2026

Baseline 0.7.0 đạt 172/172 test. Gate 0.8.0 đạt **188/188**, gồm 133 Vitest, 16 unittest backend và 39 E2E. Live smoke với Internet và smoke launcher là hai phép kiểm riêng, nằm ngoài tổng trên. [Baseline](tests/phase08-baseline.log) · [Red trước triển khai](tests/phase08-red.log) · [Gate trước nâng](tests/phase08-pre-release.log) · [Gate phát hành](tests/phase08-release.log)

| Phạm vi | Kết quả | Bằng chứng |
|---|---|---|
| Tìm, lấy metadata/giấy phép, tải từ Mutopia | PASS | [HTTP thực và hash](tests/phase08-live.json) |
| Phát sampler, reload và phát lại khi chặn Internet | PASS | [Live smoke](tests/phase08-live-release.log), [RMS và request đối chứng](tests/phase08-live.json) |
| Tải trực tiếp MP3 thuộc allowlist | PASS | [Receipt và hash so khớp manifest](tests/phase08-live.json) |
| VI/EN, MIDI, WAV/MP3, preview, bản thu, favorite, recent, đổi bài và history | PASS | [Regression Edge và backend](tests/phase08-release.log) |
| Migration mới/v1/v2, rollback và bảo toàn dữ liệu | PASS | [HistoryTests và LibraryTests](tests/phase08-release.log) |
| Giới hạn file/request, Host/Origin, địa chỉ, redirect, HTTP lỗi, cancel, retry, staging và file ngoài quản lý | PASS | [Các test backend](tests/phase08-release.log) |
| Offline launcher, offline wheel từ venv trống | PASS | [Launcher](tests/phase08-launcher.json), [cài bằng hash](tests/phase08-offline-install.json) |
| Fixture 6.144 nốt trên dist, không thêm AudioContext | PASS | [Falling](tests/phase08-benchmark-falling.json), [Guided](tests/phase08-benchmark-guided.json), [Game](tests/phase08-benchmark-game.json) |
| Độ trễ/phản hồi loa vật lý bản 0.8.0 | UNKNOWN | Phép đo ở Phase này lấy tín hiệu số qua AnalyserNode. |

**Phép thử thật.** l'Arabesque, J. F. F. Burgmüller (1806–1874), Opus 100. Metadata bản phối ghi Public Domain và người đóng góp Bas Wassink. HTTP cho kết quả tìm kiếm, RDF và MIDI đều trả 200. File 2,643 byte, 3 track, 283 nốt, 26.053 giây, hash `9b689a9b3f178e7bb2b5899d0559e223e9d8de7081d83fc087760ac2b4d378e1`. Mẫu RMS lúc phát 0.0001040, sau reload với Internet bị chặn 0.0063441. Truy vấn buộc ra Internet lúc đó trả 503. Môi trường thử chỉ chặn kết nối ngoài của tiến trình test, vẫn cho phép localhost. [Trang bản phối](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=203) · [RDF](https://www.mutopiaproject.org/ftp/BurgmullerJFF/O100/25EF-02/25EF-02.rdf) · [MIDI](https://www.mutopiaproject.org/ftp/BurgmullerJFF/O100/25EF-02/25EF-02.mid)

**Số đo.** Trong lần chạy live, từ nhập truy vấn đến chi tiết 1829 ms, tải và xác thực 2844 ms, parse MIDI trong trình duyệt 2.80 ms, mở bài tới có PCM 515 ms. JS heap lấy mẫu khi duyệt là 6,062,129 byte, payload cache 17,750 byte. Cache tính byte payload SQLite, chưa gồm overhead page của SQLite. Với 6.144 nốt, p95 khoảng cách khung Canvas lần lượt là 7.4 ms ở Falling, 6.8 ms ở Guided và 6.9 ms ở Game. Mỗi lần đo có một AudioContext. Bốn lần mở lại cùng bài và một lượt tải nền trong E2E vẫn giữ một AudioContext và có PCM. Các số là phép đo Edge headless trên máy này.

[Bàn giao Phase 08](PHASE08_ONLINE_MUSIC_LIBRARY_HANDOFF.md)


## Phase 15A · Ubuntu 24.04 WSL2 và Windows laptop, 01/12/2026

| Gate | Kết quả thực tế |
|---|---|
| Build, lint, typecheck | Vite production và MIDI validator, ESLint, Ruff, TypeScript, mypy đều PASS. |
| Windows regression | **220/220** gồm 145 Vitest, 36 Python unit và 39 browser Edge trên bản build mới. Launcher riêng PASS. |
| Windows portable | PASS trên ZIP 1.0.0 gốc, kiểm SHA, sample, AI, arrangement, Game và backup/restore trong thư mục Unicode bằng `PYTHONUTF8=1`. |
| AI technical/system | **10/10**, gồm 4 technical và 6 system. Phase 09B research quality gate giữ FAIL đã được chấp nhận. |
| Linux Native | PASS cho `server-local` và `server-auth`, gồm timeout dọn worker, offline CPU, queue/quota và restore v5. |
| Firefox TLS và một luồng HTTPS E2E nhiều assertion | PASS. Firefox 153, NSS riêng, chuỗi TLS xác minh, Web Crypto SHA-256, 2 owner và 1 admin. Chứng chỉ CA chưa tin bị từ chối. Host sai 421, socket không proof 403, rate limit 429, browser errors 0. |
| Backup/restore | PASS. Backup offline v5 + checksum, mode 0600, restore sang thư mục mới, kiểm SHA-256 media, arrangement và Game. Session cũ bị thu hồi. Timestamp backup hiển thị cho admin. |
| Docker static | PASS cho Compose local, HTTP proxy, HTTPS proxy và hai Caddyfile. Docker Engine/socket vắng mặt, runtime **UNKNOWN**. |
| Gói Linux | PASS. 211 tệp trong manifest, CRC và SHA-256 khớp. Tạo lại cho cùng SHA. Khởi động bản giải nén trong thư mục Linux riêng và kiểm TLS nghiêm ngặt. |
| Public | **NOT_STARTED**. |

### Số đo một lần chạy HTTPS

Hai WAV 180 giây tổng 63.504.088 byte tải lên trong 8,20 giây. Admin thấy một job chạy và một chờ. Job thứ hai bắt đầu được quan sát sau 4,17 giây. Hai worker chạy 3,89 và 3,80 giây, dùng 5,53 và 5,32 giây CPU, peak RSS khoảng 238 MiB/clip. PCM RMS trong lúc AI hoạt động đạt 0,0196. Tải MIDI AI mất 16 ms. 20 lượt account stats trung bình 8,54 ms. Admin ghi nhận backend khoảng 62 MiB RSS, 3,71 giây CPU trong 47 giây uptime và khoảng 61 MiB dữ liệu nghiệm thu. Các số đo thuộc laptop và ba phiên đã thử.

[HTTPS / tenant / restore](tests/phase15a-https-e2e.json) · [Firefox trust](tests/phase15a-firefox-trust.json) · [Linux Native](tests/phase15a-native-local.json) · [Linux Auth](tests/phase15a-native-auth.json) · [Docker static](tests/phase15a-docker-static.json) · [Log rotation](tests/phase15a-ops.json) · [ZIP Linux](tests/phase15a-deployment-package.json) · [Bảo toàn 8767 và Stable](tests/phase15a-preservation-verified.json)

## Phase 15B · Windows và Ubuntu 24.04 WSL2, 01/12/2026

- Build production, lint và typecheck PASS. Windows regression **220/220** gồm 145 Vitest, 36 Python unit và 39 browser Edge. AI technical/system **10/10**. Research quality gate Phase 09B giữ FAIL đã được chấp nhận.
- Linux Native HTTP single-user/multi-user PASS. HTTPS staging Preview.3 qua Firefox PASS với source mới. Hai bản release có SHA-256 khớp và hai instance hiện hành vẫn trả health. [Bằng chứng bảo toàn](tests/phase15b-preservation.json)
- Private HTTPS PASS qua Caddy loopback. Chromium 151 dùng CA trong kho NSS riêng, từ chối nếu thiếu CA. Kiểm SHA-256 bằng Web Crypto, Host/SNI, Origin/CSRF, proof, cookie Secure/HttpOnly/Strict, rate limit, quota, revoke và owner cache. Windows TLS xác minh IP SAN của Wi-Fi qua localhost relay 9445. [Private E2E](tests/phase15b-private-e2e.json) · [IP SAN](tests/phase15b-lan-tls.json)
- Chromium desktop 390 px và Pixel 7 giả lập PASS. Phím chơi hợp âm cảm ứng qua CDP, cancel và release, mô phỏng chuyển visibility, landscape/fullscreen, Falling/Wait/Auto/Game, upload, AI preview, tải MIDI và mở lại dữ liệu ở phiên cùng owner. Nút chính đã đo và nâng chiều cao từ 26–33 px lên tối thiểu 44 px trên touch. [Private E2E](tests/phase15b-private-e2e.json)
- Wi-Fi forwarding NOT_STARTED, firewall isolation UNKNOWN, điện thoại thật và hai thiết bị vật lý cùng lúc NOT_TESTED. Docker runtime UNKNOWN. Public NOT_STARTED. [Bàn giao 15B](PHASE15B_PRIVATE_NETWORK_HANDOFF.md)

## Phase 15C.1 · Home Lab WSL2, 01/12/2026

- Windows 220/220 (145 Vitest, 36 Python unit, 39 browser Edge). AI technical/system 10/10. Linux Native và E2E tương thích HTTPS staging và private đều PASS. Hai ZIP cũ khớp SHA-256. Preview.2/.3/.4 đã xác minh health.
- Engine 29.10.1, Compose 5.8.1, containerd 2.4.2 và hello-world PASS. Production image build và phục vụ qua Caddy trên Docker thực. Stage UID 10001, Argon2id, ONNX 1.20.1 CPU, SQLite và IPC 0700. Runtime thiếu torch/CUDA, backend TCP 8765 từ chối kết nối. [Engine](tests/phase15c1-engine-install.log) · [Worker và sandbox](tests/phase15c1-worker-evidence.json)
- Strict TLS, Caddy trusted proof, cookie/CSRF và tenant PASS. Hai owner thực hiện WAV/MP3, PCM, Piano Clean, MIDI, Auto/Falling/Wait, Game/Practice, editor, arrangement, Range, export, timeout/cancel/crash và restore. Image 694.366.246 byte. Cold start QA 7,90 s. Worker 30/180 s lần lượt 1,94/7,87 s. Cgroup active 154,9 MiB trên 1,5 GiB. [QA container](tests/phase15c1-container-e2e.json)
- Portainer CE 2.45.4, TLS/UI loopback PASS. Setup token hiển thị riêng trong terminal. Admin tồn tại sau WSL restart, endpoint quản trị khi chưa đăng nhập từ chối 401. Phiên đăng nhập và chức năng dashboard chờ xác minh. [Portainer](tests/phase15c1-portainer-admin-state.json)
- Tailscale ingress, Cloudflare Quick Tunnel và public deployment NOT_STARTED. Gate chất lượng Phase 09B giữ FAIL đã chấp nhận.

## Phase 15C.2 · Bridge quản trị Tailscale, 01/12/2026

- Windows regression 220/220 và AI 10/10 PASS. Cổng native 8767, 9443, 9445 cùng Docker 9446 và 9448 đã đối chiếu. Hai artifact cũ khớp SHA-256.
- Docker inventory 13 container, 3 running. Portainer TLS với CA riêng đạt. API dùng phiên admin được kiểm containers/images/networks/volumes, stats, logs và start/stop/restart trên riêng fixture QA. Backup config mã hóa qua API đạt, checksum và mode đã kiểm.
- Bridge Caddy TLS cô lập và Windows loopback relay PASS. Fake Host 421, Origin sai 403, CA/SAN upstream sai 502, thiếu auth 401. WebSocket 101 và stripping forwarded/identity được kiểm bằng fixture riêng. Bridge start/stop hai lượt và đã dừng.
- Windows Tailscale Running, MagicDNS bật, cert capability chưa báo. Activation guard trống approval từ chối và Serve giữ nguyên. Remote HTTPS, policy isolation và thiết bị thật UNKNOWN. SSH và Cloudflare chưa triển khai.

[Audit](tests/phase15c2-portainer-audit.json) · [Regression](tests/phase15c2-windows.log) · [Bridge](tests/phase15c2-bridge.json) · [Bàn giao](PHASE15C2_TAILSCALE_MANAGEMENT_HANDOFF.md)

## 01/12/2026 · Phase 15C.3 · Cloudflare Dev Tunnel

- Windows build/lint/typecheck PASS, 145 Vitest, 36 Python và 39 Edge PASS. AI 4 technical + 6 system PASS. WSL2 Native server-local/auth PASS.
- Docker dev và Caddy local: browser TLS, PCM, touch Pixel 7 giả lập, MIDI và các mode luyện. Hai owner upload WAV/MP3, AI result/MIDI, arrangement, media Range, owner export, rotation và revoke. Kiểm route, proxy proof, admin cấp backend và gateway, 413/429, cache và quota đạt. Backup fixture v5 kiểm CRC.
- TCP ingress chuyển 503 → 200 theo exact Host/HTTPS proof và cờ operator trong project QA. Bridge edge không nối các cổng quản trị đã biết. Quick Tunnel thật đạt HTTPS 503 maintenance rồi 200 sau gate. Kiểm hai phiên, WAV/MP3, AI, MIDI Editor, lưu/tải MIDI, Range, cache và revoke qua edge. Chủ dự án xác nhận tiếng đàn trên 4G/5G. [Kết quả public](tests/phase15c3-public-qa.json). [Docker](tests/phase15c3-dev-qa.json) · [Windows](tests/phase15c3-windows.log) · [Handoff](PHASE15C3_CLOUDFLARE_DEV_HANDOFF.md)

## Phase 15C.4 · Monitoring, tích hợp và restore

Windows 11 + Ubuntu 24.04 WSL2, Docker Engine 29.10.1, Compose 5.8.1. Build, lint, typecheck, Windows 220/220, Linux Native local/auth và AI technical/system 10/10 đạt. Docker HTTPS smoke kiểm worker, tenant và restore. Edge public kiểm lại hai browser session, admin bị chặn, upload, AI, Editor, MIDI export và revoke. Hai artifact phát hành giữ đúng SHA-256.

Kuma QA thử 200 → 503 → timeout → container dừng → 200 sau start. Dashboard, add/edit, pause/resume, lịch sử incident, response time và history qua restart đạt. Live backup đã mã hóa, khôi phục vào thư mục riêng, SQLite integrity OK, 10 monitor / 18 heartbeat / 1 user. Test TLS bắt được sai CA, sai SAN và hết hạn. Bốn chứng chỉ thật còn khoảng 13 ngày. Quản trị tailnet chờ duyệt và 09B giữ kết quả FAIL đã chấp nhận. [Evidence theo hạng mục](PHASE15C4_MONITORING_HANDOFF.md)

## Bảo trì vận hành ngày 02/12/2026

**Launcher một lần bấm.** Windows 11 25H2, Ubuntu-24.04 WSL2. `bash -n`, Ruff và 5 test navigation/auth đều đạt. `visudo -c` đạt. Đã chạy menu Windows hai lần, kiểm PID giữ nguyên và đọc trạng thái Kuma thật. [Kết quả và giới hạn nghiệm thu](HOMELAB_MASTER_HANDOFF.md)

**Hotfix liên kết public, tối 02/12.** Trên Cốc Cốc, Chrome và Edge, fixture dùng middleware ở checkpoint `36d8962` trả 403 cho bấm liên kết từ site khác, có và không có UTM. Nhập trực tiếp trả 200. Bản sửa qua 5 test navigation/auth. Trên URL public mới, cả 6 lượt bấm đều mang `cross-site / navigate / document`, trả 200 và hiển thị phím đàn. Safari iPhone qua 5G VNPT đã được chủ dự án xác nhận nghe tiếng. Đăng nhập hai owner, PCM, xử lý WAV/MP3, tải MIDI và kiểm owner isolation đều đạt. [Chi tiết HTTP, heartbeat và phép đo](tests/public-navigation-closeout.json)

Windows 11 và Ubuntu-24.04 WSL2. Bốn lần chuyển leaf có HTTPS 200, kiểm CA/SAN/fingerprint, thử guest 401 và heartbeat Up sau từng lượt. Hai archive vận hành v5 giải mã khớp byte, có checksum và restore độc lập, gồm 1 DB Piano và 3 DB Dev. Ba chu kỳ Kuma số 9 trả 200 liên tiếp. Demo mới đạt security gate. [Biên bản, phép đo PCM và giới hạn kiểm tra](HOMELAB_MAINTENANCE_2026-12-02.md)

**TOTET Home Lab Control Center, 02/12/2026.** EXE Windows, thao tác qua khay, receipt và QR public, backup và restore Piano đã kiểm trên laptop. Năm test Control Center và năm test auth/navigation đạt. [Bằng chứng, phạm vi và ca chưa kiểm](HOMELAB_CONTROL_CENTER_HANDOFF.md)
