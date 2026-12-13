# Phase 11 · Hiệu năng, ổn định và khả năng chạy máy chủ

**Nghiệm thu chức năng PASS, phiên bản 0.11.0.** Bản đối chứng là 0.10.0. Môi trường đo trên laptop Intel Core i5‑12500H, khoảng 32 GB RAM, RTX 3060 Laptop 6 GB, Windows 11 và Edge 158 headless. Basic Pitch chạy CPU. Phép đo PCM quan sát tín hiệu số. Khoảng rAF của Edge headless dùng để so cùng workload và không biểu thị tần số màn hình hay độ trễ vật lý tới loa.

[System Monitor trên dist](tests/phase11-system.png) · [Khả năng chạy trên máy chủ](SERVER_READINESS.md)

## Thay đổi có số đo

- Tách màn hình Phối nhạc, Thư viện, Audio → MIDI, Lịch sử và Hệ thống thành chunk nạp theo màn hình. App vẫn giữ PianoEngine và transport dùng chung. Suspense có key theo trang để ứng dụng các listener của màn hình mới sau khi màn hình cũ được tháo.
- Piano roll chia chỉ mục theo cao độ, sắp note-on và lưu prefix maximum của note-off. Tìm nhị phân điểm bắt đầu có thể giao với viewport rồi lấy nốt trong vùng. Chỉ mục dựng lại khi lịch nốt thay đổi. Chỉ dựng DOM cho các nốt cắt viewport và nốt đang kéo. Undo giữ tối đa 40 bước của phiên chỉnh trong bộ nhớ theo giới hạn hiện có. File đã lưu độc lập với lịch sử undo.
- Thư viện bỏ truy vấn metadata trong phép đếm khi ô tìm kiếm rỗng. Tìm kiếm có từ khóa vẫn dùng logic bỏ dấu và metadata nguyên gốc. Tách câu đếm khỏi danh sách theo trang, schema SQLite v4 và API dữ liệu giữ tương thích.
- Settings → Hệ thống đọc endpoint local mỗi 5 giây khi đang hiện. Đóng hộp thoại hoặc ẩn trang thì hủy request. Clipboard chỉ gồm các dòng hiển thị. RAM Windows lấy working set tiến trình, Linux đọc `/proc`. Bộ đếm hiển thị trống nếu hệ điều hành chưa cung cấp số đo.
- Windows launcher nhận `UVICORN_HOST` trong ba địa chỉ loopback và `UVICORN_PORT`. WSL Linux chỉ báo runtime Basic Pitch Windows là không khả dụng, kể cả khi source dùng chung qua ổ đĩa đã mount. [Thiết lập và các giới hạn trước Docker](SERVER_READINESS.md)

Giữ chất lượng sample, sample rate, 88 phím, giới hạn RAM worker, ngưỡng nhận diện, preset và cache hiện có. PianoEngine giữ cache theo sample root, voice ownership theo nguồn và hủy theo playback scope. Chất lượng âm thanh, sustain, release, hủy tải sample và PCM được kiểm tra lại bằng bộ regression.

## Phương pháp đo

- So trên snapshot nguồn/dist trước thay đổi và bản Windows mới. Các trạng thái gồm vừa mở giao diện, manual, MIDI 6.144 nốt, Falling, Editor, Game, Wait, Practice Loop, Audio → MIDI, thư viện, manual song song inference và trạng thái sau cleanup. Thời gian tải giao diện tính từ reload tới khi h1 Studio sẵn sàng. API health loopback đo riêng.
- CPU trang là phần trăm thời gian CDP TaskDuration trên khoảng lấy mẫu. Working set Windows lấy theo PID của Edge/backend/worker. Các số cột renderer là renderer có working set lớn nhất trong phiên Edge riêng của lần đo. Chúng khác JS heap và có thể bao gồm trang chia sẻ.
- AI benchmark chạy ba tiến trình nguội cho mỗi mốc 30, 180 và 300 giây. Đầu vào từ cùng PCM lặp lại, Piano Clean đã khóa. Có log model load, decode, inference, post, CPU time, wall, RTF và peak worker. Đồng thời chạy một số kiểm thử UI trên laptop nên độ dao động cần xem cùng min/max. Không sửa model hoặc ngưỡng để giảm thời gian.
- Soak đo liên tục, lưu từng vòng. Một vòng có chơi manual, phát bài lớn, vào/ra Editor và sửa/undo, đổi sang bài ngắn, Game, Wait, Practice Loop, mở Audio → MIDI và thư viện, chơi khi worker chạy rồi hủy job. Đếm AudioContext, listener Window/Document được theo dõi riêng, listener CDP, JS heap sau GC, RSS tiến trình và lỗi browser. Browser chặn truy cập ngoài loopback. Lượt đầu dừng vì health probe timeout khoảng phút 3,4. Sau đó chạy lại với health probe HTTP độc lập và drain stderr của máy chủ kiểm thử. Dấu vết lượt đầu được giữ riêng. [Log lượt đầu](tests/phase11-soak-initial.log)

## Dung lượng và rollback

App dùng cache catalog có thể tải lại. Có nút dọn catalog trong **Thư viện**. API dọn được kiểm tra qua SQLite tạm. Bản đã lưu, MIDI xuất, SQLite cá nhân, checkpoint, môi trường nghiên cứu và backup được giữ. Cache pip là dùng chung, không nằm trong bộ build của Studio. [Bản kê đường dẫn và byte](tests/phase11-storage.json)

Các thư mục nghiên cứu 09C nằm trong workspace. `.ai-piano-env` khoảng 3,54 GiB, `.ai-piano-cuda-env` khoảng 2,15 GiB kể cả wheel dở và `.ai-piano-runtime` khoảng 164,5 MiB. Production dist chỉ gồm tài nguyên frontend, không có các thư mục này. Chủ dự án có thể xem lệnh sau khi cần thu hồi dung lượng. Chạy xem trước để đối chiếu thư mục cần dọn.

```powershell
Set-Location -LiteralPath 'C:/work/AI-Piano-Studio'
$workspace = (Get-Location).Path
$targetNames = '.ai-piano-env', '.ai-piano-cuda-env', '.ai-piano-runtime'
foreach ($name in $targetNames) {
  $target = Get-Item -LiteralPath (Join-Path $workspace $name) -ErrorAction SilentlyContinue
  if ($target -and $target.Parent.FullName -eq $workspace -and -not $target.LinkType) {
    Remove-Item -LiteralPath $target.FullName -Recurse -WhatIf
  }
}
```

Để dọn thật, chủ dự án chọn thư mục và bỏ `-WhatIf` sau khi đối chiếu. Để xem cache pip, chạy `.venv\Scripts\python.exe -m pip cache info`.

Bản sao code/dist và snapshot SQLite được kiểm SHA-256, CRC ZIP và SQLite quick_check. Media được kiểm kê và sao chép nếu có. Khi rollback, giải nén ZIP vào cây mới và đặt `PIANO_STUDIO_DATA` trỏ tới bản sao DB/media phù hợp. Giữ thư mục dữ liệu hiện hành để còn các bài lưu sau thời điểm backup. [Vị trí backup và checksum](tests/phase11-backup.json)

## Kết quả trước và sau

| Phép đo | 0.10.0 | 0.11.0 |
| --- | --- | --- |
| Bundle khởi động .js | 369,801 byte / 120,030 gzip | 305,478 byte / 98,761 gzip |
| Bundle khởi động .css | 34,791 byte / 9,395 gzip | 30,168 byte / 8,242 gzip |
| Uvicorn tới health OK | 570.7 ms | 545.6 ms |
| Reload Edge tới h1 | 90.3 ms | 81.6 ms |
| Duyệt thư viện 5.000 bài, ô trống | 46.50 ms | 7.97 ms |
| Tìm có từ khóa, 5.000 bài | 51.69 ms | 54.55 ms |
| 2.000 vùng nhìn piano roll, 6.144 nốt | 63.43 ms | 1.93 ms + dựng chỉ mục 2.18 ms |

Các giá trị là median, trừ dung lượng và một lần dựng chỉ mục. Bộ đếm cửa sổ piano roll được so với tập kết quả quét và kiểm bằng hai unit test. Mở thư viện trống dùng câu đếm tránh metadata, còn tìm có từ khóa giữ nguyên thuật toán và mức chênh lệch trong phép đo. [Bundle](tests/phase11-storage.json) · [Startup và IPv6](tests/phase11-startup.json) · [SQLite trước](tests/phase11-baseline-db.json) · [SQLite sau](tests/phase11-after-db.json) · [Piano roll](tests/phase11-editor-bench.json)

Mỗi ô là median của ba lượt trước → ba lượt sau. Frame dùng p95 trong từng cửa sổ đo. Các số có thể dao động theo tải máy. Mục Falling có p95 cao hơn trong lượt sau và mục Editor có CPU trang cao hơn ở lần lấy mẫu ngắn. Benchmark tách biệt cho thấy riêng truy vấn vùng nhìn giảm đáng kể.

| Trạng thái | Frame p95 ms | CPU trang % | Health ms | Backend MiB | Renderer MiB | Worker MiB |
| --- | --- | --- | --- | --- | --- | --- |
| Vừa mở | 6.5 → 6.2 | 2.4 → 3.8 | 12.5 → 12.2 | 51.7 → 52.0 | 99.2 → 98.8 | — → — |
| Manual | 6.2 → 6.2 | 2.9 → 3.4 | 11.2 → 12.2 | 51.7 → 51.9 | 118.8 → 118.3 | — → — |
| MIDI | 10.9 → 9.2 | 25.1 → 25.2 | 3.3 → 13.2 | 51.9 → 52.2 | 198.3 → 197.5 | — → — |
| Falling Notes | 7.4 → 11.0 | 25.0 → 34.2 | 12.5 → 12.0 | 51.9 → 52.2 | 207.2 → 206.1 | — → — |
| Editor | 6.3 → 6.2 | 7.6 → 10.0 | 12.8 → 3.1 | 51.9 → 52.2 | 218.3 → 219.3 | — → — |
| Game | 6.4 → 6.5 | 19.0 → 24.1 | 2.8 → 3.2 | 51.9 → 52.2 | 249.2 → 247.8 | — → — |
| Wait | 6.2 → 6.4 | 3.0 → 4.3 | 12.6 → 13.1 | 52.1 → 52.4 | 251.1 → 252.6 | — → — |
| Practice | 6.5 → 6.6 | 15.2 → 20.3 | 2.8 → 12.6 | 52.1 → 52.4 | 254.6 → 254.9 | — → — |
| Audio → MIDI | 7.3 → 7.9 | 28.3 → 22.4 | 4.7 → 4.4 | 52.9 → 53.0 | 265.1 → 265.3 | — → — |
| Thư viện | 6.2 → 6.2 | 9.2 → 3.9 | 12.7 → 3.5 | 52.9 → 53.0 | 265.9 → 267.2 | — → — |
| Manual + AI | 6.2 → 6.2 | 11.5 → 17.8 | 12.9 → 12.6 | 53.0 → 53.0 | 267.7 → 265.8 | 97.6 → 98.1 |
| Sau cleanup | 6.2 → 6.4 | 3.4 → 5.7 | 12.9 → 12.6 | 53.0 → 53.0 | 232.4 → 232.5 | — → — |

### Basic Pitch và Piano Clean

| Audio s | Phiên đo | Wall s (min–max) | Model s | Decode s | Inference s | Post s | CPU s | Max MiB | RTF |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 30 | baseline | 1.180 (1.169–1.259) | 0.219 | 0.047 | 0.391 | 0.422 | 1.250 | 119.3 | 0.0393 |
| 30 | after | 1.153 (1.128–1.199) | 0.219 | 0.047 | 0.422 | 0.344 | 1.234 | 119.3 | 0.0384 |
| 180 | baseline | 4.249 (3.624–4.366) | 0.203 | 0.203 | 2.609 | 0.782 | 5.641 | 236.6 | 0.0236 |
| 180 | after | 3.999 (3.608–4.213) | 0.203 | 0.219 | 2.703 | 0.750 | 5.453 | 236.6 | 0.0222 |
| 300 | baseline | 6.297 (6.185–6.412) | 0.234 | 0.313 | 3.984 | 1.578 | 8.516 | 357.9 | 0.0210 |
| 300 | after | 7.155 (6.768–7.441) | 0.219 | 0.312 | 4.640 | 1.797 | 9.641 | 357.6 | 0.0239 |

Mốc 300 giây chậm hơn trong lượt sau. Worker, weights và cấu hình đều trùng SHA-256. Mục 180 giây đạt dưới 10 giây, peak dưới 512 MiB. Test hệ thống đi qua cache hit, loại cache hỏng, hủy đang xếp hàng và khi hậu xử lý, timeout, lỗi worker, restart và chạy cùng sampler. [AI baseline](tests/phase11-baseline-ai-bench.json) · [AI 0.11.0](tests/phase11-after-ai-bench.json) · [Số đo chung](tests/phase11-summary.json)

## Phạm vi mã thay đổi

- Frontend: App, SystemMonitor, PianoEngine (chỉ đọc trạng thái context), ArrangementWorkspace, ArrangementRoll, chỉ mục viewport, kiểu nguồn MIDI, trang thư viện/Audio → MIDI và CSS chẩn đoán.
- Backend và launcher: diagnostics, app, ai_runtime, transcription, storage và start.cmd. Schema v4. Kiểm tra setup Windows được trả đúng cả khi Linux đọc chung thư mục Windows.
- Kiểm thử: script profile/soak, benchmark worker và SQLite, phép đo chỉ mục, bộ test chẩn đoán/API, E2E editor lớn và Linux smoke. Probe Canvas lưu cả hai thời điểm trước và sau lần vẽ vì một frame có thể đi qua audio quantum. Test chọn file đợi đúng màn hình đã được lazy-load. Harness đọc stderr liên tục để ghi log trong soak.
- 245 tệp bằng chứng Phase 09–10 và 33 file Salamander được đối chiếu hash. Các kiểm thử dùng DB tạm. [Kiểm tra toàn vẹn](tests/phase11-preservation.json)

## Soak và chẩn đoán bộ nhớ

Sau 30 phút, harness hoàn thành **270 vòng**, ghi 2.971 mẫu, thoát mã 0, không có lỗi console hay request ngoài loopback. Có đúng một AudioContext sau mỗi cleanup, 27 listener Window/Document được theo dõi và 0 worker còn chạy sau hủy. PCM đo được trong từng vòng cùng AI. Mẫu cuối được ghi tại 1.799,44 giây, sau đó harness chờ nốt khoảng đo trước khi thoát. [Soak raw](tests/phase11-soak.json) · [Mã thoát](tests/phase11-soak-exit.txt) · [Tóm tắt tài nguyên](tests/phase11-summary.json)

Trong lượt 30 phút, renderer khoảng 233.2 → 436.6 MiB, JS heap sau GC khoảng 5.47 → 13.07 MiB. DOM count tăng 1.298 → 54.291 và CDP listeners 380 → 6.298. Lượt đối chứng giữ cùng luồng ứng dụng và chuyển bước chọn MIDI từ lệnh Playwright set_input_files sang File/DataTransfer bên trong trang. Kết quả DOM giữ 1,101 và CDP listener giữ 358 sau 13 vòng. Khi giữ set_input_files nhưng giải phóng JSHandle, API response và mảng PCM probe, số DOM vẫn tăng 1,298 → 5,041. Dữ liệu xác định thành phần tăng DOM phụ thuộc đường mô phỏng chọn tệp. JS heap tăng nhẹ trong các đối chứng ngắn. Độ ổn định resident memory qua một lượt 30 phút đã bỏ đường mô phỏng này còn cần đo. [Đối chứng tổng hợp](tests/phase11-cleanup-comparison.json) · [File/DataTransfer sau tối ưu](tests/phase11-file-probe.json) · [Probe DOM](tests/phase11-dom-probe.json)

## Kết quả nghiệm thu

| Phép kiểm | Trạng thái |
|---|---|
| Build, lint, typecheck và hồi quy Phase 01–10 | **PASS** · 213/213 gồm 144 frontend, 30 backend, 39 Edge. Baseline 209/209. |
| Ba luồng Arrangement Phase 10 trên dist 0.11.0 | **PASS** · 3/3. Bao gồm Audio → MIDI, bản thu, xuất và lưu thư viện. |
| Chẩn đoán và Editor 6.144 nốt | **PASS** · 2/2. Báo cáo thật, clipboard, dừng polling, clipping, zoom, fullscreen, chỉnh hàng loạt, undo, quantize và reimport. |
| AI offline, kỹ thuật/hệ thống, tham chiếu | **PASS** · 10/10 kỹ thuật/hệ thống. `check_ai.py` thoát mã 1 vì hai nhóm nghiên cứu 09B đã biết. |
| Launcher Windows và API configurable | **PASS** · IPv4/IPv6 loopback, port động và thư mục dữ liệu có khoảng trắng. |
| Linux WSL2 có sẵn | **PASS** · backend, assets, SQLite, nhập và đọc lại MIDI byte-identical. **UNKNOWN** · worker AI Linux và độ trễ playback trên máy chủ từ xa. |
| Soak 30 phút | **PASS** chức năng, listener global, AudioContext, hủy worker. Đối chứng ngắn xác định tăng DOM phụ thuộc phép mô phỏng chọn tệp. |
| Chất lượng nghiên cứu transcription | **FAIL đã chấp nhận** · `frozen-quality` và `quality-cases`. Nghiệm thu chức năng giữ nguyên đánh giá nghiên cứu. |
| Nghe loa vật lý, tài nguyên dài hạn, triển khai public | **UNKNOWN** |

[Hồi quy](tests/phase11-regression.log) · [E2E Phase 10](tests/phase11-arrangement.log) · [E2E Phase 11](tests/phase11-system.log) · [AI](tests/phase11-ai-acceptance.json) · [Launcher](tests/phase11-launcher.log) · [Linux](tests/phase11-linux-smoke.log)

Bản ZIP rollback nằm ở `C:/work/AI-Piano-Studio-before-phase11-20261130-211448.zip`. Snapshot SQLite ở `C:/Users/operator\AppData\Local\AiPianoStudio\backups\before-phase11-20261130-211448\studio.sqlite3`. Hai tệp qua xác minh SHA-256. Phase 12 là bước kế tiếp trong lộ trình.

