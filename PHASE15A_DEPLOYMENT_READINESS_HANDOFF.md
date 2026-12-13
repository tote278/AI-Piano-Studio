# Phase 15A · Deployment Readiness & HTTPS Security

Bản Linux amd64 `1.1.0-server-preview.3` được nghiệm thu native trên Ubuntu 24.04 WSL2 và Firefox 153 trên Windows. Instance staging tại `https://localhost:9443` dùng dữ liệu riêng và chỉ nhận loopback. Preview.2 tại `http://127.0.0.1:8767` tiếp tục phục vụ. Windows Stable 1.0.0 giữ nguyên SHA-256 `65ca8f6e9682c85c1b8118572879b330029f1286717d6027189ba8201d829066`.

Checkpoint local Phase 14 là `695864fdaf67e3bca46e87a5e3573f50227e8586`, tag `phase14-checkpoint`. Source backup ZIP nằm cạnh repo. SQLite Backup API đã chụp registry v5 của Preview.2 ở trạng thái đọc, lúc chụp có 0 tài khoản và 0 DB owner. [Đối chiếu bảo toàn](tests/phase15a-preservation-verified.json)

## Kết quả nghiệm thu

| Gate | Trạng thái | Kết quả |
|---|---|---|
| Windows regression | PASS | 145 Vitest, 36 Python unit, 39 Edge browser. Build, lint, typecheck và launcher đạt. |
| Windows Stable portable | PASS | ZIP gốc chạy trong thư mục sạch, PATH tối giản. Bài kiểm thử restore đường dẫn Unicode chạy với `PYTHONUTF8=1`. |
| AI technical/system | PASS | 4 technical và 6 system. Quality gate nghiên cứu Phase 09B giữ FAIL đã được chấp nhận. |
| Linux Native | PASS | HTTP single-user và multi-user, Basic Pitch ONNX CPU, timeout/reap, lifecycle, quota reservation, queue và restore. |
| TLS / trust boundary | PASS | Caddy 2.10.2 từ archive upstream xác minh SHA-512. Firefox và client từ chối CA chưa tin, chứng chỉ được xác minh với CA riêng và Web Crypto SHA-256 chạy. Host sai trả 421, truy cập Unix socket thiếu proof trả 403. |
| HTTPS multi-user | PASS | Hai owner và một phiên admin. Secure/HttpOnly/Strict, Guest MIDI, CSRF/Origin, rotation/logout/revoke, đổi tài khoản hai tab, Range, upload, arrangement, Game, export và AI/cache theo owner. |
| Disaster recovery | PASS | Backup ZIP v5 mode 0600 và SHA-256, restore vào data mới. Login, SHA-256 media, MIDI, bản phối và Game được kiểm tra. Cookie trước restore mất hiệu lực. |
| Docker static | PASS | Compose CLI v2.39.4 chạy `config` cho ba cấu hình. Caddy kiểm tra hai Caddyfile. Dockerfile có dependency lock, Argon2id, build production và worker CPU. |
| Docker runtime | UNKNOWN | Máy thiếu Docker Engine và socket. Build image, healthcheck container, restart/recreate và volume cần Engine đã được phê duyệt. |
| Public deployment | NOT_STARTED | `server-public` bị khóa và ingress staging giới hạn loopback. |

Evidence chính nằm trong [TEST_REPORT](TEST_REPORT.md), [Firefox TLS](tests/phase15a-firefox-trust.json), [HTTPS E2E](tests/phase15a-https-e2e.json), [Docker static](tests/phase15a-docker-static.json), [Monitoring/log](tests/phase15a-ops.json) và [Deployment ZIP](tests/phase15a-deployment-package.json).

## Kiến trúc và file

- `backend/studio/server.py`, `tls_boundary.py` và `auth_app.py` giữ Uvicorn một process phía sau Unix socket, tắt tin proxy header tự động, xác minh đúng Host/proof rồi đặt scheme HTTPS. Cookie staging có namespace riêng. Root health chỉ trả trạng thái tối thiểu.
- `deploy/Caddyfile.staging`, `scripts/tls_bundle.sh`, `caddy_staging.sh` và `https_staging.sh` cung cấp TLS loopback, CA thử nghiệm và thao tác operator. Registration đóng.
- `auth_ops.py`, `backup_staging.sh` và `DISASTER_RECOVERY.md` giữ restore v5 offline, checksum và kiểm tra version, schema, owner và tệp.
- `AccountStudio.tsx` hiển thị profile, phiên bản, health SQLite, uptime, CPU/RAM, queue, storage, số tài khoản và backup. `server_log.py` giữ 4 file log native dưới 4 MiB/file. Compose dùng rotation theo service.
- `PianoEngine.ts` dùng fallback automation khi Firefox thiếu `cancelAndHoldAtTime()`. Firefox nghiệm thu lại nhả phím với PCM và 0 lỗi JS. [Web Audio API](https://webaudio.github.io/web-audio-api/#dom-audioparam-cancelandholdattime)
- `Dockerfile`, `compose.yaml`, `compose.proxy.yaml`, `compose.https.yaml` và `scripts/package_linux.py` cung cấp build context, publish loopback, non-root, healthcheck, persistent volume, resource limit và gói triển khai. ZIP chứa `dist/`, nguồn, tệp khóa, model manifest và SHA-256 bên trong. Runtime Python và model được chuẩn bị theo tài liệu native hoặc build image.

## Vận hành và các phase tiếp theo

[TLS và Phase 15B](HTTPS_DEPLOYMENT.md) · [Checklist](DEPLOYMENT_SECURITY_CHECKLIST.md) · [Disaster recovery](DISASTER_RECOVERY.md) · [Docker](DOCKER_DEPLOYMENT.md) · [Cloud Phase 15C](CLOUD_DEPLOYMENT_GUIDE.md)

Phê duyệt cần thiết cho Docker Engine cấp hệ thống, Wi-Fi/VPN và thiết bị của Phase 15B, thay đổi firewall/WSL, lịch backup hệ thống, domain, VPS/EC2 và ngân sách Phase 15C. Cloud 2 vCPU, 4 GiB và 20–40 GB là cấu hình thử nghiệm. Kết quả laptop chỉ mô tả workload đã đo.

Tạo lại ZIP từ checkout đã build bằng `python scripts/package_linux.py --build <thư-mục-build>`. So SHA-256 sidecar trước giải nén và `sha256sum -c checksums.sha256` sau khi giải nén. [Prerequisite](HTTPS_DEPLOYMENT.md#chuẩn-bị-native)
