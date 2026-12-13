# Checklist bảo mật triển khai

| Gate | Cách xác nhận |
|---|---|
| Profile và dữ liệu | Đúng origin, cổng, cookie và dữ liệu dành riêng cho staging. `server-public` bị khóa. |
| Trust TLS | TLS được xác minh đúng SAN/CA trong client riêng. Client chưa có CA phải từ chối. Web Crypto SHA-256 chạy trong browser. |
| Proxy và route | Chỉ một listener Caddy loopback, Uvicorn qua socket private. Từ chối Host ngoài allowlist và socket thiếu proof. Giá trị `X-Forwarded-*` từ client không đổi origin/scheme/bucket. |
| Phiên | Cookie `__Host-piano_staging`, Secure, HttpOnly, SameSite Strict, Path=/, host-only. Kiểm rotation, logout, revoke và hai tab. |
| API | Origin/Fetch Metadata, CSRF, custom header mutation, no-store, CSP, nosniff và no-referrer. Kiểm Guest, upload, Range, MIDI, PCM và canvas. |
| Tenant | Hai owner với media cùng SHA, owner DB/cache/job riêng, arrangement, history, export và admin boundary. |
| Năng lực | Một backend và một worker, queue/quota/rate, đo CPU/RAM, upload/download và AI 180 giây. |
| Backup | Offline v5, ZIP mode 0600, SHA-256, restore sang thư mục mới, login, tenant và media hash. Cookie cũ bị từ chối. |
| Vận hành | Health tối thiểu và metrics admin; log xoay vòng; backup, rollback và certificate rotation. |
| Container | Compose merged bỏ cổng backend TLS, bind loopback proxy, UID 10001, volume tách, init, healthcheck, giới hạn tài nguyên. Runtime xác nhận sau khi có Engine. |

Phê duyệt riêng cho Docker Engine cấp hệ thống, firewall hoặc WSL networking mới, VPN và thiết bị, chi phí cloud, domain, DNS và ingress public. Sau mỗi thay đổi điểm ingress, chạy lại test TLS, origin, proxy và tenant qua chính ingress mới. [Bàn giao Phase 15A](PHASE15A_DEPLOYMENT_READINESS_HANDOFF.md)
