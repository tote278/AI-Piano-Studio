# AI Piano Studio · Bàn giao Phase 12

Bản **1.0.0 Standalone Windows x64**. Ngày bàn giao 30/11/2026. Gói chạy cùng origin trên loopback, với CPython 3.12.10 nhúng, Salamander, SQLite v4 và Basic Pitch 2 qua ONNX Runtime CPU 1.20.1.

## Gói phát hành

| Thành phần | Đường dẫn hoặc số đo |
|---|---|
| Launcher | `C:/work/AI-Piano-Studio\release\AI-Piano-Studio-1.0.0-Windows\start.cmd` |
| Shutdown | `C:/work/AI-Piano-Studio\release\AI-Piano-Studio-1.0.0-Windows\stop.cmd` |
| ZIP | `C:/work/AI-Piano-Studio\release\AI-Piano-Studio-1.0.0-Windows.zip` |
| SHA-256 | `65ca8f6e9682c85c1b8118572879b330029f1286717d6027189ba8201d829066` |
| Dung lượng ZIP | 95.519.406 byte (91,09 MiB) |
| Runtime giải nén | 269.370.974 byte (256,89 MiB) |
| Toàn gói giải nén | 273.078.469 byte (260,43 MiB) |

[ZIP](release/AI-Piano-Studio-1.0.0-Windows.zip) · [Checksum](release/AI-Piano-Studio-1.0.0-Windows.zip.sha256) · [Bản kê dung lượng](tests/phase12-storage.json)

## Vận hành

Giải nén toàn bộ ZIP vào thư mục có quyền ghi. Chạy `start.cmd` và chờ launcher in URL. Launcher mở trình duyệt mặc định sau khi health trả OK. Dùng `stop.cmd` để đóng phiên. Nếu cổng yêu cầu đang bị chiếm, launcher chọn cổng loopback còn trống. Các thiết lập `PIANO_STUDIO_DATA`, `UVICORN_HOST` và `UVICORN_PORT` được mô tả trong hướng dẫn. Ứng dụng giữ dữ liệu mặc định ở `%LOCALAPPDATA%\AiPianoStudio`. [Cài đặt](INSTALLATION.md) · [Sử dụng](USER_GUIDE.md) · [Ghi chú phát hành](RELEASE_NOTES_1.0.0.md)

Gói Windows chứa frontend đã build, mã backend, runtime và phụ thuộc production khóa hash, model và bản quyền. Python đọc `python312._pth` để giới hạn đường dẫn import trong gói. Bốn bài giai điệu, hợp âm, hai tay và nốt lặp dùng CC0 và đi qua parser/sampler thực. [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) · [Python embeddable](https://docs.python.org/3.12/using/windows.html) · [Microsoft VC++ Redistributable](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)

## Sao lưu và khôi phục

**Cài đặt → Sao lưu và khôi phục** xuất ZIP chứa preferences, SQLite, library media, MIDI, bản phối, lịch sử và kết quả AI đã lưu. SQLite Backup API chụp nhất quán dưới khóa ghi. Tải ZIP khôi phục yêu cầu xác nhận. API kiểm định định dạng, tên đường dẫn, schema, SQLite và SHA-256 trước khi ghi staging. Backup và yêu cầu restore trả 409 khi có tác vụ AI đang chạy. Có thể hủy bản đang chờ trong Settings.

Chạy `stop.cmd` rồi `start.cmd` với cùng thư mục dữ liệu. Shutdown kết thúc worker và trả khóa. Launcher chuyển dữ liệu cũ vào `backups/before-restore-…` và áp dụng staging dưới khóa độc quyền. Khi cần rollback, dừng ứng dụng và sao chép thư mục dữ liệu hiện tại để đối chiếu rồi phục hồi SQLite và media từ bản trước lần restore. Dùng cùng origin để thấy cài đặt Chrome/Edge trước đó. Trình duyệt giữ cài đặt trước restore trong `piano.preferencesBeforeRestore`.

Backup trước khi sửa gồm mã nguồn tại `C:/work/AI-Piano-Studio-before-phase12-20261130-222130.zip` và snapshot SQLite đã qua quick check tại `C:/Users/operator\AppData\Local\AiPianoStudio\backups\before-phase12-20261130-222130`. Thư mục thư viện thật có 0 tệp media khi sao lưu. Các phép khôi phục dùng SQLite và media tạm. [Manifest backup trước Phase 12](tests/phase12-backup.json)

## Nghiệm thu

| Phạm vi | Kết quả |
|---|---|
| Baseline 0.11.0 | PASS 213/213 và smoke launcher trước khi sửa. |
| Build, lint, typecheck và regression 1.0.0 | PASS 216/216, gồm 144 frontend, 33 backend, 39 Edge. |
| Phase 10–11 | PASS 5/5 E2E bổ sung chạy trên production dist. |
| Kỹ thuật AI | PASS 4/4 technical và 6/6 system. |
| Chơi và học piano | PASS PCM manual, nhập MIDI, Auto, Falling, Wait, Game, Practice A–B và lịch sử trên SQLite. |
| Mutopia và thư viện | PASS tìm L’Arabesque, tải và đối chiếu SHA-256, mở Studio rồi reload và phát khi tắt provider. |
| Audio → MIDI | PASS WAV Basic Pitch Cân bằng trên ZIP. E2E Audio-to-MIDI chạy cả MP3/WAV, Piano Clean, preview, sửa rồi lưu và chuyển sang Studio. |
| Phối nhạc và MIDI Editor | PASS ba mức Beginner, Intermediate và Advanced, chỉnh nốt, A/B, lưu, xuất/import MIDI và học. |
| Sao lưu và khôi phục | PASS kiểm byte MIDI, hash kết quả AI, lịch sử, bản trình duyệt VI/EN và khôi phục qua launcher. Bản rollback giữ media của thư viện trước restore. |
| Windows portable | PASS ở thư mục có dấu và khoảng trắng trên ổ C ngoài workspace. PATH chỉ chứa Windows, PYTHONHOME/PYTHONPATH trỏ vào đường dẫn giả. Runtime x64 nhúng đọc đúng các đường dẫn của gói. |
| Launcher | PASS cổng động, đổi cổng khi bị chiếm, giữ socket do tiến trình khác sở hữu, nối lại phiên đang hoạt động, stop/start, IPv4 và IPv6. Nhánh lỗi mở trình duyệt in URL để mở thủ công. |
| Máy Windows khác hoặc sạch | UNKNOWN. Laptop kiểm thử chạy Windows 11 Home Single Language x64 build 26200 và Edge 158.0.4370.45. Windows Sandbox chưa có sẵn. |
| Phase 09B research | FAIL ở `frozen-quality` và `quality-cases` theo lần chạy lại. Giới hạn đã được chủ dự án chấp nhận. |
| Linux AI worker | UNKNOWN. Kiểm chứng WSL Phase 11 gồm backend, static, SQLite và MIDI. |

Smoke trên ZIP đối chiếu CRC và SHA-256 của 3.342 tệp. Đường dẫn giải nén lúc thử là `C:/Users/operator\AppData\Local\Temp\Piano kiểm thử ngoài dự án 1_gghqs0\AI-Piano-Studio-1.0.0-Windows`. Chơi Salamander, bốn bài mẫu và chuyển WAV sang MIDI qua Basic Pitch cho PCM đo được. Không có lỗi trang hay yêu cầu mạng ngoài từ trình duyệt trong luồng ZIP. Màn hình kiểm ở 1366×768, 1920×1080 và 380×780. [Guide](tests/phase12-guide.png) · [Data Settings](tests/phase12-data.png) · [Mobile](tests/phase12-mobile.png) · [Full HD](tests/phase12-full-hd.png)

[Regression](tests/phase12-regression-release-final.log) · [Launcher](tests/phase12-launcher-release-final.log) · [Bootstrap source sạch](tests/phase12-source-fresh.log) · [Phase 10–11](tests/phase12-phase10-11-release.log) · [Mutopia](tests/phase12-library-live.json) · [AI technical](tests/phase12-ai-technical-release.log) · [AI system](tests/phase12-ai-system-final.log) · [Research gates](tests/phase12-ai-acceptance.json) · [ZIP E2E](tests/phase12-verified-artifact.json)

## Soak RAM

Đối chứng chạy 1801,86 giây, 245 vòng trên dist 0.11.0 của Phase 11. Đây là cùng workload với Phase 11, đổi cơ chế import MIDI sang `File`/`DataTransfer` từ trong trang. Tải bao gồm bản 6.144 nốt, các chế độ học, editor, thư viện và AI chạy song song. Một lượt dùng cùng phương pháp trên dist 1.0.0 chạy 183,50 giây qua 23 vòng.

| Đo sau GC ở đối chứng | Kết quả |
|---|---|
| JS heap | Trung vị 10 vòng đầu 6,28 MiB, 10 vòng cuối 7,65 MiB, cực đại 7,66 MiB. |
| Renderer working set | Trung vị 10 vòng đầu 233,26 MiB, 10 vòng cuối 341,29 MiB, cực đại 345,46 MiB. |
| DOM | 1101–1102 node, trung vị 1101. Phase 11 với `set_input_files` đã tăng từ 1.298 đến 54.291 node. |
| Listener | 27 listener toàn cục. CDP có trung vị 358, khoảng 358–470. |
| Audio và worker | Một AudioContext, quan sát worker đang chạy trong 245 vòng và 0 worker còn sống ở các lần đo cleanup. |
| Lỗi | 0 lỗi trang và 0 truy cập mạng ngoài trong cả lượt 30 phút và lượt 1.0.0. |

Việc đổi cách cấp File loại được xu hướng tích lũy DOM trong công cụ đo cũ. Sampler giữ cache AudioBuffer giới hạn theo bộ mẫu, còn GC trả JS heap về khoảng hẹp dần sau giai đoạn khởi động. Hai phép đo bổ sung giảm hoạt động lấy số liệu CDP. Trong lượt có thời lượng phát tương đương, trung vị working set từ 231,52 lên 244,84 MiB. Bộ nhớ backing storage của V8 giữ quanh 0,37 MiB, renderer về 132,78 MiB sau một lần reload. Giữ trạng thái **UNKNOWN** cho nguyên nhân của phần working set native tăng và xu hướng dài hạn. Phạm vi đã kiểm cho thấy ứng dụng tiếp tục phản hồi, audio chạy và worker dọn xong.

[Soak đầy đủ](tests/phase12-soak.json) · [Tóm tắt số liệu](tests/phase12-soak-summary.json) · [Phương pháp đo](tests/phase12-soak-method.txt) · [Native với nhịp tương đương](tests/phase12-native-timed.json) · [Probe giảm đo](tests/phase12-native-probe.json) · [Lượt v1.0.0](tests/phase12-release-repeat.json)

## Tệp thay đổi

| Phần | Tệp |
|---|---|
| Launcher và build | `start.cmd`, `stop.cmd`, `scripts/launch.py`, `scripts/build_portable.py`, `scripts/smoke_launcher.py`, `.gitignore`, `package.json`, `package-lock.json`. |
| Backend | `backend/studio/app.py`, `portable_data.py`, `ai_runtime.py`, `transcription.py` cùng thư mục. |
| UI và MIDI | `frontend/src/App.tsx`, `DataSettings.tsx`, `studio.css`, `ai/transcription.css` và bốn MIDI/lưu ý CC0 trong `frontend/public/examples/`. |
| Kiểm thử | `tests/test_portable_data.py`, `tests/phase12_portable.py`, `tests/ai_system.py`, evidence `tests/phase12-*`. |
| Tài liệu | `README.md`, `ARCHITECTURE.md`, `PROGRESS.md`, `ROADMAP.md`, `CHANGELOG.md`, `TEST_REPORT.md`, `SERVER_READINESS.md`, `THIRD_PARTY_NOTICES.txt` và năm tài liệu bàn giao Phase 12. |

## Môi trường máy chủ

Windows local đã chạy trên laptop phát triển. Self-hosted laptop/VM cần thử trong mạng cô lập. Linux WSL Phase 11 đã qua backend, dist và SQLite. Phase 13 cần lock wheel Linux, ONNX Runtime CPU, process group, tài nguyên, cancellation, crash recovery, Dockerfile, Compose, volume, healthcheck và reverse proxy. Trình duyệt tiếp tục giữ sampler và audio clock. [Kế hoạch Phase 13](DEPLOYMENT_PLAN.md) · [Khả năng chạy trên máy chủ](SERVER_READINESS.md)
