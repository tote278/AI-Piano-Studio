# Khả năng chạy trên máy chủ

Gói Windows v1.0.0 dùng runtime Python nhúng, phụ thuộc CPU được khóa hash và model Basic Pitch. Dữ liệu mặc định tách khỏi gói trong `%LOCALAPPDATA%\AiPianoStudio`. Backup ZIP có schema/checksum và hỗ trợ phục hồi qua launcher. Trình duyệt client vẫn giữ sampler, Web Audio clock và MIDI transport. API, dữ liệu, media, thư viện và hàng đợi AI nằm ở backend. [Chi tiết đóng gói](INSTALLATION.md) · [Bàn giao Phase 13](PHASE13_SELF_HOSTED_SERVER_HANDOFF.md)

## Ba môi trường

| Môi trường | Đã kiểm chứng | Trạng thái |
|---|---|---|
| Windows x64, chạy tại máy | Gói nhúng và launcher `start.cmd`/`stop.cmd`, FastAPI, dist, SQLite, Salamander và Basic Pitch ONNX CPU. Kiểm tra thư mục ngoài workspace, loopback IPv4/IPv6, sao lưu và khôi phục. | Chạy local trên laptop đã kiểm thử. Máy Windows sạch chưa được xác minh. |
| Server-local trên laptop WSL2 | Ubuntu 24.04, CPU inference Linux, Windows Edge/PCM, SQLite v4, crash recovery, backup và restore sang thư mục riêng. | PASS native tại loopback. [Thiết lập](SERVER_SETUP.md) |
| Container Linux amd64 hoặc máy chủ riêng | Dockerfile ghim digest, Compose loopback, named volume và proxy Caddy tùy chọn. YAML đã được kiểm tĩnh. | UNKNOWN runtime Docker và máy riêng. Laptop chưa có Engine/Compose. [Docker](DOCKER_DEPLOYMENT.md) |

## Server-auth

Phase 14 dùng loopback WSL2 tại `http://127.0.0.1:8767`, dữ liệu tài khoản v5 và phân quyền tenant. Standalone và server-local giữ schema v4. HTTPS/proxy public và Docker runtime đang chờ nghiệm thu. [Bàn giao](PHASE14_MULTI_USER_HANDOFF.md) · [Bảo mật](SECURITY_ARCHITECTURE.md)

## Bố cục và cấu hình

- Frontend dùng URL API tương đối cùng origin. Vite đang tạo đường dẫn asset gốc như `/assets` và `/samples`. Khi thêm reverse proxy, phục vụ ở root của một origin. Nếu muốn dùng prefix, cần kiểm tra lại base của Vite, đường dẫn mẫu và route API.
- Browser giữ PianoEngine, Web Audio clock, cache AudioBuffer và MIDI transport. Backend nhận/lưu media, trả static và chạy inference trong worker. SHA-256 ở browser dùng Web Crypto nên dùng loopback hoặc HTTPS.
- `GET /api/health` xác minh đọc SQLite và trả 503 khi DB không sẵn sàng. `GET /api/system` trả phiên bản, RAM tiến trình nếu đo được, trạng thái AI/SQLite và dung lượng logic. Chỉ số hệ thống nằm sau bảo vệ local.
- Chạy trên một tiến trình Uvicorn cho mỗi thư mục dữ liệu ở cấu hình hiện tại. Worker AI dùng khóa file, queue một tiến trình và watchdog. Matched cache lưu trên SQLite và filesystem. Browser chạy audio trên máy người dùng dù máy chủ đặt ở đâu.

| Biến | Tác dụng | Mặc định |
|---|---|---|
| `UVICORN_HOST` | Bind của launcher Windows. Chấp nhận `127.0.0.1`, `localhost`, `::1`. | `127.0.0.1` |
| `UVICORN_PORT` | Cổng Uvicorn trong launcher. Smoke dùng `0` để OS chọn cổng. | `8765` |
| `PIANO_STUDIO_DATA` | Thư mục ghi SQLite, media, staging và kết quả transcription. | `%LOCALAPPDATA%/AiPianoStudio` trên Windows, `data/` dưới runtime của Linux launcher |
| `PIANO_AI_HOME` | Root của môi trường AI riêng và thư mục model. | Root source trên Windows. Launcher Linux dùng `PIANO_SERVER_HOME` và model `.ai-runtime/nmp.onnx`. |
| `PIANO_CHROMIUM` | Tùy chọn executable của Playwright trong kiểm thử. | Edge có sẵn trên Windows hoặc Chromium đã cài |

API giữ các kiểm tra Host, Origin, Fetch Metadata và header đánh dấu thay đổi thư viện. Reverse proxy cần có chính sách Host/Origin, địa chỉ proxy được tin cậy và HTTPS được kiểm thử cùng cơ chế đăng nhập. Không dùng thay đổi header đơn thuần để đưa app local ra Internet.

## Cần làm ở các phase sau

- **Nghiệm thu Docker.** Cần Engine v28+ và Compose plugin theo hướng dẫn. Kiểm proxy/localhost trên host, startup/image size/cgroup, offline sau build, restart và recreate với volume. Thử backup/restore sang volume riêng.
- **Trước khi triển khai nhiều người dùng qua mạng.** Kiểm auth và owner isolation qua proxy/TLS, giám sát rate limit/quota, phục hồi backup và xác nhận Secure cookie.
- **Trước cloud.** Kiểm thử HTTPS/Web Crypto, Host/Origin qua proxy, lưu trữ bền vững, backup restore, giám sát và CI/CD. Khi thử statics trên Linux, browser vẫn là client phát audio.

[Linux native](tests/phase13-native.json) · [Cấu hình Docker](tests/phase13-compose-static.log) · [Launcher Windows](tests/phase13-windows-launcher.log)


## Phase 15A · HTTPS staging

TLS loopback với Caddy và browser có CA riêng đã nghiệm thu trên WSL2. Chạy profile `server-auth-https` qua Unix socket với một AI worker CPU. Docker Compose đã qua kiểm tra tĩnh. Docker runtime UNKNOWN và public NOT_STARTED. [Gate vận hành](DEPLOYMENT_SECURITY_CHECKLIST.md) · [Số đo](TEST_REPORT.md#phase-15a--ubuntu-2404-wsl2-và-windows-laptop-01122026)
