# Phase 15C.2 · Quản trị Home Lab qua Tailscale

Nút Windows đang tham gia tailnet, MagicDNS bật. URL **dự kiến** là `https://operator.example.invalid:10446`. Serve đang tắt và chưa có cert capability báo về từ node. Caddy bridge đã qua nghiệm thu cô lập với Portainer thật. Tailscale WSL hiện có được giữ nguyên.

| Gate | Trạng thái | Evidence |
|---|---|---|
| Docker runtime | PASS | Docker 29.10.1 và Compose 5.8.1. 13 container, 3 đang chạy. Đọc danh sách mount, port publish, network, volume, logs và CPU/RAM từ Docker. |
| Portainer local login | PASS theo ảnh do chủ dự án xác nhận | Trình duyệt có kho CA riêng đã xác minh HTTPS tại `localhost:9446`. Đường API quản trị trả 401 khi chưa đăng nhập. |
| Portainer authenticated management | PASS qua API đã xác thực | Docker environment local Up. Đọc 13 container, 5 image, 10 network, 13 volume, logs và stats. Start/stop/restart giới hạn container QA. Backup online mã hóa đã tạo và kiểm checksum. |
| Portainer persistence | PASS cho admin configuration | Kiểm admin tồn tại qua restart WSL đã ghi nhận; volume management được kiểm ở inventory hiện tại. |
| Tailscale node Windows | PASS | Running, Tailscale 1.102.4, MagicDNS và IP node thật. Ping sang nút WSL trên cùng laptop thành công; thử thiết bị ở xa còn chờ. Serve/Funnel chưa có mapping mới. |
| Bridge local và upstream TLS | PASS | Caddy 127.0.0.1:9456. Kiểm với Portainer thật; CA sai và SAN sai đều bị từ chối; Windows tới bridge qua WSL localhost relay. WebSocket 101 ở fixture được mô tả riêng. |
| HTTPS Tailscale, remote Portainer, Grants/ACL và điện thoại thật | UNKNOWN | Chờ bản policy nguồn, thiết bị được chủ dự án chọn, phê duyệt Diff và cấp chứng chỉ có CT. |
| SSH | NOT_STARTED | Kiểm kê read-only, chưa quan sát listener TCP 22. |
| Public isolation | PASS tại laptop | Portainer 9446 và các preview/Studio bind loopback; Funnel và TCP Docker API chưa mở. Kiểm từ thiết bị mạng thật chờ rollout được duyệt. |
| Cloudflare dev | NOT_STARTED | Chỉ thiết kế pipeline riêng cho dev. |

Checkpoint local Phase 15C.1 là `a45efc5`. ZIP source/Compose đã kiểm CRC, nằm cạnh repo. Windows 220/220 và AI 10/10 đều PASS. Hai artifact phát hành cũ và health các cổng 8767, 9443, 9445, 9446, 9448 đã đối chiếu. Bridge thử đã dừng đúng tiến trình sau hai lượt kiểm. Backup Portainer nằm trong filesystem Linux, thư mục archives và keys riêng, mode 0700 với tệp mode 0600. Đây là backup cấu hình Portainer. Backup v5 Piano giữ quy trình riêng. Không thay router, Tailscale node, policy hoặc runtime Piano.

[Hướng dẫn và rollback](REMOTE_MANAGEMENT_GUIDE.md) · [Ranh giới bảo mật](HOMELAB_SECURITY_BOUNDARY.md) · [Cấu hình Cloudflare kế tiếp](CLOUDFLARE_TUNNEL_PLAN.md)

[Inventory Docker](tests/phase15c2-docker-host.json) · [Audit Portainer](tests/phase15c2-portainer-audit.json) · [Backup](tests/phase15c2-backup-verified.json) · [Bridge TLS](tests/phase15c2-bridge.json) · [Windows relay](tests/phase15c2-bridge-ops.json) · [Serve plan](tests/phase15c2-serve-plan.log)
