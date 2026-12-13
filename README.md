# AI Piano Studio và TOTET Home Lab

AI Piano Studio là ứng dụng web học đàn, biên tập MIDI và chuyển audio sang MIDI. Chạy trên Windows hoặc máy chủ Linux. TOTET Home Lab vận hành dịch vụ trên laptop Windows với Ubuntu WSL2, Docker Engine và Cloudflare Quick Tunnel khi cần demo qua Internet.

- **Chơi và luyện** với 88 phím, Web Audio, nhập và xuất MIDI, chế độ chờ đánh, nốt rơi, chấm timing, vòng lặp và lịch sử.
- **Music Hub** có 60 MIDI Mutopia đã đối chiếu giấy phép và SHA-256, thư viện cá nhân và kho cộng đồng có duyệt.
- **Sáng tác và biên tập** bằng AI Creator theo quy tắc, Arrangement Studio và MIDI Editor. Tác vụ Audio → MIDI dùng Basic Pitch trên CPU qua ONNX Runtime.
- **Vận hành** bằng Portainer, Uptime Kuma và ứng dụng TOTET Home Lab Control Center. Xem tài nguyên, monitor, hạn TLS và biên nhận backup tại máy quản trị.

> **English summary.** AI Piano Studio is a self-hosted piano practice and MIDI editing application. React and Web Audio run in the browser, while FastAPI, SQLite and a single CPU inference worker run on the host. TOTET Home Lab uses WSL2, Docker and Cloudflare Tunnel for operator-approved demos.

![Phòng đàn AI Piano Studio](docs/images/studio.png)

| Music Hub | AI Creator | MIDI Editor |
| --- | --- | --- |
| ![Thư viện 60 MIDI](docs/images/music-hub.png) | ![AI Creator](docs/images/ai-creator.png) | ![MIDI Editor](docs/images/midi-editor.png) |

## Kiến trúc và công nghệ

```mermaid
flowchart LR
    Browser["Trình duyệt · React / TypeScript / Web Audio"]
    API["FastAPI / Uvicorn · static assets và API"]
    Registry[("SQLite registry v5")]
    Owners[("SQLite v4 và media theo owner")]
    Worker["Một Basic Pitch / ONNX CPU worker"]
    Browser -->|"HTTP cùng origin: JSON và media"| API
    API --> Registry
    API --> Owners
    API -->|"Xếp hàng"| Worker
    Worker -->|"Kết quả MIDI"| Owners
```

Vite và TypeScript đóng gói giao diện. Trình duyệt phát nốt và diễn giải MIDI lúc tương tác. Backend xác thực phiên, chọn owner và lưu dữ liệu bền vững. Docker image phục vụ cả static assets và API. Phần quản trị dùng PySide6 trên Windows, các systemd unit và wrapper trong WSL. [Kiến trúc ứng dụng](ARCHITECTURE.md) · [Kiến trúc Home Lab](HOMELAB_ARCHITECTURE.md)

```mermaid
flowchart LR
    Client["Trình duyệt bên ngoài"] -->|HTTPS| Edge["Cloudflare Edge"]
    subgraph Host["Windows → Ubuntu WSL2 → Docker Engine"]
        Connector["cloudflared"]
        Caddy["Caddy · ingress nội bộ"]
        Studio["Studio Dev · network none"]
        Data[("Named volume")]
        Operator["Control Center · quản trị tại máy"]
        Operator --> Portainer["Portainer · HTTPS loopback"]
        Operator --> Kuma["Uptime Kuma · HTTP loopback"]
        Connector -->|"HTTP nội bộ"| Caddy
        Caddy -->|"HTTP qua Unix socket"| Studio
        Studio --> Data
    end
    Connector -->|"Kết nối outbound"| Edge
    Edge -->|"Request qua tunnel"| Connector
```

Quick Tunnel cấp hostname theo phiên. Operator lấy URL đã xác minh qua security gate trước khi chia sẻ. Portainer và Kuma dùng listener loopback riêng. Tailscale dự kiến dành cho quản trị riêng. Nghiệm thu truy cập quản trị từ xa vẫn **PENDING**. [Quick Tunnel](DEV_TUNNEL_GUIDE.md) · [Ranh giới bảo mật](HOMELAB_SECURITY_BOUNDARY.md)

## Cài đặt và chạy

**Windows Standalone x64.** Tải ZIP 1.0.0 và tệp checksum trên [GitHub Releases](https://github.com/tote278/AI-Piano-Studio/releases), đối chiếu bằng `Get-FileHash -Algorithm SHA256 -LiteralPath .\AI-Piano-Studio-1.0.0-Windows.zip`. Giải nén, mở `start.cmd`, rồi dùng `stop.cmd` để kết thúc. Gói có Python nhúng và Basic Pitch CPU. [Cài đặt Windows](INSTALLATION.md)

**Chạy mã nguồn trên Windows.** Dùng Python 3.12 và Node.js từ 22.12.0.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm.cmd ci
npm.cmd run build
.venv\Scripts\python.exe -m uvicorn backend.studio.app:create_app --factory --host 127.0.0.1 --port 8765
```

Mở http://127.0.0.1:8765. Cho Audio → MIDI ngoài gói phát hành, chạy `.venv\Scripts\python.exe scripts\setup_ai.py` để chuẩn bị runtime CPU. `PIANO_STUDIO_DATA` cho phép dùng thư mục dữ liệu riêng. [Hướng dẫn sử dụng](USER_GUIDE.md)

**Linux/WSL2 và Docker.** Dùng Docker Engine trên Linux amd64 và Compose. Từ thư mục clone, sao chép `.env.example` sang `.env` và chọn cổng loopback cùng tên volume phù hợp.

```bash
cp -n .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
curl --fail http://127.0.0.1:8766/api/health
```

Dockerfile tải model Basic Pitch từ URL ghim commit và kiểm SHA-256 trong manifest. Thiết lập Home Lab, TLS, Control Center hoặc public demo làm theo hướng dẫn operator. Các hostname thay thế kết thúc bằng `.invalid` trong các biên bản là ví dụ. [Docker](DOCKER_DEPLOYMENT.md) · [Linux native](SERVER_SETUP.md) · [Home Lab](HOMELAB_QUICK_START.md) · [Mẫu môi trường](.env.example)

## Vận hành và dữ liệu

| Portainer | Uptime Kuma | Control Center |
| --- | --- | --- |
| ![Portainer local](docs/images/portainer.png) | ![Kuma local](docs/images/kuma.png) | ![Dashboard Control Center](docs/images/control-center.png) |

[Portainer](PORTAINER_GUIDE.md) quản lý các stack. [Uptime Kuma](PHASE15C4_MONITORING_HANDOFF.md) theo dõi health, push heartbeat, TLS và backup. [Control Center](HOMELAB_CONTROL_CENTER_HANDOFF.md) gọi wrapper từ checkout đã cấu hình và dùng các systemd unit đã cài. Gói GUI cần cả thư mục runtime bên cạnh EXE. Có thể dựng từ `deploy/homelab/control/build.ps1`.

Registry dùng Argon2id và lưu hash token phiên. Backend kiểm quyền theo owner, CSRF và Host/Origin. Registry cộng đồng và media từng owner được sao lưu theo quy trình GPG, SHA-256 và restore thử riêng. Các file mẫu dùng đường dẫn tùy máy. [Bảo mật ứng dụng](SECURITY_ARCHITECTURE.md) · [Runbook backup](HOMELAB_BACKUP_RUNBOOK.md)

## Cấu trúc repository

| Thư mục | Nội dung |
| --- | --- |
| `frontend/` | React, âm thanh, MIDI, Editor, luyện tập và giao diện thư viện |
| `backend/studio/` | FastAPI, SQLite, auth, thư viện, cộng đồng và hàng đợi AI |
| `backend/studio/editions/` | Catalog, MIDI theo SHA-256 và nguồn giấy phép từng bản |
| `ai/`, `models/` | Worker, xử lý nốt, manifest và giấy phép model |
| `deploy/`, `scripts/` | Compose, Caddy, Home Lab, build, vận hành và phục hồi |
| `tests/` | Unit, integration, Playwright và fixture kiểm thử |
| `reports/Cloud_Computing/` | Báo cáo Word/PDF, hình minh chứng, vấn đáp và kịch bản demo |

## Kiểm thử và giới hạn

Chạy `.venv\Scripts\python.exe scripts\check.py` sau khi cài dependency dev và trình duyệt Playwright. Các test runtime Home Lab có điều kiện môi trường riêng trong handoff từng phase. Phase 16.1 đã nghiệm thu Music Hub, đăng ký/đăng nhập trên Chromium candidate, owner isolation, restore thử và MP3 → MIDI. Safari iPhone đã xác nhận nghe đàn và nghe thử Für Elise. Đăng ký mới, tải MIDI và Editor trên iPhone vật lý vẫn cần thử. [Báo cáo test](TEST_REPORT.md) · [Phase 16.1](PHASE16_1_MUSIC_HUB_HANDOFF.md)

Một laptop và một worker giới hạn độ sẵn sàng và thông lượng. URL Quick Tunnel có thể đổi. Hệ thống chưa có autoscaling, cân bằng tải đa replica hoặc HA. Khi nhu cầu tăng, hướng đề xuất là EC2 và EBS cho một node, sau đó tách metadata và media ra RDS/S3 nếu cần nhiều replica. Đây là phương án trong [báo cáo Điện toán đám mây](reports/Cloud_Computing/BAO_CAO_TIEU_LUAN_DIEN_TOAN_DAM_MAY.pdf).

## Tác giả và giấy phép

Dự án do **tote278** quản lý. Giấy phép dự án chưa được chủ sở hữu công bố. Các thành phần bên thứ ba giữ điều khoản riêng. Basic Pitch dùng Apache-2.0, Salamander Grand Piano của Alexander Holm dùng CC BY 3.0, tuyển tập Mutopia có 49 bản Public Domain và 11 bản CC BY-SA 4.0. Xem [thông báo bên thứ ba](THIRD_PARTY_NOTICES.txt), [giấy phép model](models/basic-pitch/LICENSE), [attribution Salamander](frontend/public/samples/salamander/ATTRIBUTION.txt) và [manifest MIDI](backend/studio/editions/catalog.json).

Tài liệu tham khảo [NIST SP 800-145](https://csrc.nist.gov/pubs/sp/800/145/final) · [WSL2](https://learn.microsoft.com/en-us/windows/wsl/compare-versions) · [Docker](https://docs.docker.com/) · [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/) · [SQLite](https://sqlite.org/) · [Basic Pitch](https://github.com/spotify/basic-pitch).
