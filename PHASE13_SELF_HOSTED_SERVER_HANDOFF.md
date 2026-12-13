# AI Piano Studio · Bàn giao Phase 13

**Server preview 1.1.0-server-preview.1** đang chạy trên Ubuntu 24.04 WSL2 tại **http://127.0.0.1:8766**. Windows truy cập được qua loopback. Profile này dùng dữ liệu Linux riêng. Windows Stable tiếp tục dùng ZIP 1.0.0. [Thiết lập](SERVER_SETUP.md) · [Vận hành](SERVER_OPERATIONS.md) · [Cấu hình Docker](DOCKER_DEPLOYMENT.md)

## Môi trường đã dùng

Laptop Windows 11 Home Single Language x64 build 26200, Intel Core i5-12500H, 16 luồng CPU và khoảng 32 GiB RAM. WSL 2.7.14.0, Ubuntu 24.04.5 LTS x86_64 có systemd, Python 3.12.3 và khoảng 15 GiB RAM WSL. Lúc kiểm kê còn khoảng 928 GiB trong filesystem WSL và 503 GiB trên ổ D. Edge 158.0.4370.45 chạy phía Windows. Listener Studio trong Ubuntu chỉ ở IPv4 loopback. Docker CLI/Engine, socket, plugin Compose và tích hợp Docker Desktop vắng mặt trên môi trường kiểm tra. [Kiểm kê](tests/phase13-environment.log) · [Địa chỉ, health và trạng thái](tests/phase13-serving.log)

## Kiến trúc và dữ liệu

Một Uvicorn process giữ khóa theo thư mục dữ liệu và mở SQLite v4. Trình duyệt giữ Salamander, audio clock và MIDI transport. Backend giữ thư viện, media, lịch sử, chẩn đoán hệ thống và queue một worker. API server-local bảo vệ toàn origin với loopback Host, Origin, Fetch Metadata và header mutation. Uvicorn bỏ qua forwarded headers. Cùng profile này chạy trong Docker. Container sẽ bind nội bộ, Compose chỉ publish 127.0.0.1. [Kiến trúc](ARCHITECTURE.md)

Runtime Linux dùng 28 wheel có phiên bản và SHA-256. ONNX Runtime 1.20.1, NumPy 1.26.4, SciPy 1.13.1, SoundFile 0.13.1 với libsndfile 1.2.2, soxr 0.5.0.post1 và QuickJS 0.18.0.2 đã import và hoạt động qua luồng thực. Model `nmp.onnx`, SHA-256 `2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec`, preset và thuật toán giữ từ bản đã nghiệm thu. Bootstrap thường và bootstrap offline đều đạt. [Khóa Linux](vendor/requirements-linux-cp312-amd64.lock) · [Bootstrap](tests/phase13-bootstrap.log) · [Bootstrap offline](tests/phase13-bootstrap-offline.log)

Worker Linux là leader của session/process group do backend tạo. Stop và cancel dùng SIGTERM rồi SIGKILL sau 2 giây nếu worker chưa thoát. Signal và reaping dùng cùng khóa trong backend để tránh tái sử dụng PID. Kernel gửi parent-death signal sau khi backend chết. Worker giữ lease riêng để startup không dọn dữ liệu trong khi worker cũ còn ghi. CPU limit mặc định 180 giây và wall timeout 900 giây. Giới hạn 2.048 MiB của worker là không gian địa chỉ ảo. Docker dự kiến cấp 1.536 MiB RAM cho toàn container. [Linux parent-death signal](https://man7.org/linux/man-pages/man2/PR_SET_PDEATHSIG.2const.html) · [Native lifecycle](tests/phase13-native.json)

## Nghiệm thu

| Hạng mục | Kết quả |
|---|---|
| Windows source | PASS 216/216, gồm 144 frontend, 33 backend, 39 browser. Launcher smoke và 5/5 E2E Phase 10–11 PASS. |
| Windows AI | PASS 4/4 kỹ thuật và 6/6 hệ thống. |
| Windows portable | PASS cả ZIP Stable và ZIP tạm dựng từ source đa nền tảng qua relocation, PCM, AI CPU và khôi phục. Bản tạm lưu ngoài thư mục release. |
| Linux native | PASS runtime, khóa một server/data, 5 ca HTTP từ chối, cache bị hỏng, hủy job chờ/inference/hậu xử lý, timeout, SIGKILL fallback, worker crash, backend crash, restart và dọn tệp tạm. |
| Windows Edge → WSL | PASS Manual, Auto, Falling, Wait, Game, Library, AI → Editor, Web Crypto, PCM và persist qua restart. |
| Backup/restore native | PASS UI và CLI. Thư mục đích thử riêng giữ đúng SQLite v4, byte MIDI, hash arrangement, hash AI và lịch sử. Dữ liệu trước restore lưu dưới `backups/before-restore-…`. |
| Dockerfile và Compose | PASS kiểm tĩnh YAML, digest, healthcheck, volume, tài nguyên và loopback. |
| Container build/restart/recreate, proxy và HTTPS | UNKNOWN. Cần Docker Engine/Compose hoặc môi trường proxy được phép để nghiệm thu. |
| Research Phase 09B | Hai gate `frozen-quality` và `quality-cases` vẫn FAIL theo kết quả Phase 12. |

Hai fixture Phase 09 chạy trong namespace Linux chỉ có loopback, âm thanh WAV cho 41 nốt, MP3 cho 39 nốt. Cả hai MIDI khớp SHA-256 với Windows. Sai khác amplitude lớn nhất lần lượt khoảng 1,61×10⁻⁶ và 4,17×10⁻⁷. Thời gian bắt đầu/kết thúc và pitch của nốt trùng khớp. [So sánh](tests/phase13-cross-platform.json) · [Inference offline](tests/phase13-linux-offline.json)

### Số đo native

| Đo | Kết quả |
|---|---|
| Cold start tới health | 756 ms. |
| Health HTTP từ trong WSL | Trung bình 1,13 ms qua 20 lần đo. |
| Backend idle RSS | 51,55 MiB. |
| Audio 30 giây | 1,01 giây wall, 0,99 giây CPU, peak worker RSS 134,17 MiB. |
| Audio 180 giây | 3,46 giây wall, 4,61 giây CPU, peak worker RSS 238,32 MiB. |
| PCM RMS trong Edge | Manual 0,015609, MIDI Auto 0,000255, preview AI 0,000176. |
| Vòng lặp browser | 8 vòng MIDI/Editor/Game, 4 lần inference. Renderer working set đầu/cuối 206,10/205,27 MiB, JS heap sau GC 4,94/5,61 MiB. 1.123 DOM node, 354 listener CDP và một AudioContext ở hai đầu. |

Clip benchmark lặp từ fixture gốc để cố định thời lượng. Bộ số đo browser ngắn đủ kiểm tra thao tác lặp và cleanup. Diễn biến renderer dài hạn ghi ở Phase 12 vẫn **UNKNOWN**. Chỉ số Docker startup, image size và RSS cgroup cần nghiệm thu trên Engine. [Benchmark và lifecycle](tests/phase13-native.json) · [Browser và PCM](tests/phase13-browser-final.json) · [System Monitor](tests/phase13-linux-monitor.png) · [Editor](tests/phase13-linux-editor.png)

## Bảo toàn và rollback

Bản sao source nằm tại `C:/work/AI-Piano-Studio-before-phase13-20261130-233826.zip`. Snapshot dữ liệu trước sửa nằm tại `C:/work/AI-Piano-Studio-data-before-phase13-20261130-233826` và SQLite qua quick check. Các luồng thử dùng thư mục Linux được tạo riêng. Để rollback server, dừng phiên server-local trên đúng thư mục dữ liệu, sao lưu data của phiên đó rồi phục hồi source từ ZIP hoặc chạy Windows Stable. Bản Stable có SHA-256 `65ca8f6e9682c85c1b8118572879b330029f1286717d6027189ba8201d829066`. [Manifest backup](tests/phase13-backup.json) · [Checksum Windows Stable](release/AI-Piano-Studio-1.0.0-Windows.zip.sha256) · [Đối chiếu tệp gốc](tests/phase13-preservation.json)

Workspace chưa có Git. Đề xuất khởi tạo Git local với `git init -b main`, rà `git status --short` và tạo commit checkpoint theo `.gitignore`. Lockfile, code và tài liệu có thể theo dõi trong Git. Release, venv, model cache, dữ liệu và tệp cấu hình local nên lưu ngoài lịch sử Git.

## Thay đổi theo tệp

| Phạm vi | Tệp |
|---|---|
| Runtime | `vendor/requirements-linux-cp312-amd64.lock`, `scripts/bootstrap_linux.sh`, `scripts/server_model.py`, `ai/linux_worker.py`. |
| Backend | `backend/studio/server.py`, `worker_process.py`, `transcription.py`, `ai_runtime.py`, `app.py`, `storage.py`, `diagnostics.py`. |
| Frontend | `frontend/src/SystemMonitor.tsx`, `DataSettings.tsx`, `practice/History.tsx`, `practice/session.ts`. |
| Vận hành | `scripts/linux_server.sh`, `scripts/compose_server.sh`, `Dockerfile`, `.dockerignore`, `.env.example`, `compose.yaml`, `compose.proxy.yaml`, `deploy/Caddyfile`, `.gitignore`. |
| Kiểm thử | `tests/phase13_linux.py`, `tests/phase13_server_browser.py`, `tests/phase13_compare.py` và evidence `tests/phase13-*`. |
| Tài liệu | README, ROADMAP, ARCHITECTURE, PROGRESS, TEST_REPORT, SERVER_READINESS, DEPLOYMENT_PLAN và bốn tài liệu bàn giao Phase 13. |

## Thiết kế Phase 14

Tài khoản lưu password với Argon2id theo cấu hình được đo. Dùng cookie phiên HttpOnly/Secure/SameSite và có revoke, rotate, expiry cùng kiểm CSRF. Gắn owner vào hàng thư viện, media metadata, lịch sử, AI job và record cache. Kiểm quyền theo owner phía API cho cả đường tải file và hash. Cache mặc định theo owner, kể cả khi nguồn audio trùng. Thêm quota lưu trữ và CPU/job, rate limit theo tài khoản và IP, vai trò admin riêng và audit các thao tác quản trị có giới hạn. Khi chuyển SQLite cũ, sao lưu rồi gán dữ liệu hiện hữu cho chủ tài khoản được chỉ định. Cần kiểm trên phiên cô lập trước khi mở mạng.

Điểm chặn tiếp theo là xác nhận Docker trên môi trường được chủ dự án cho phép, rồi nghiệm thu cô lập dữ liệu, xác thực và HTTPS theo từng giai đoạn. Profile public hiện bị từ chối. [Docker](DOCKER_DEPLOYMENT.md) · [Khả năng chạy máy chủ](SERVER_READINESS.md)
