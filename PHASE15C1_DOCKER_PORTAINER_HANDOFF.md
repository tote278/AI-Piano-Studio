# Phase 15C.1 · Docker Engine và Portainer CE

Docker Engine **29.10.1**, Docker Compose **v5.8.1**, containerd **2.4.2** và Portainer CE **2.45.4 LTS** chạy trên Ubuntu 24.04.5 WSL2 amd64, systemd, NAT. Xác thực sudo đi qua terminal tương tác. Official `hello-world` đã chạy thành công.

## Dịch vụ và kiểm thử

| Gate | Trạng thái | Bằng chứng |
|---|---|---|
| Docker Engine | PASS | CLI/server, Compose, systemd Docker/containerd, socket, hello-world, build, network, named volume, logs và lifecycle. |
| Piano Studio trên Docker | PASS | Image React/FastAPI/Argon2id/Basic Pitch CPU build thật. Caddy HTTPS tại `https://localhost:9448`. Backend healthy qua Unix socket. |
| Auth và tenant | PASS | Hai owner và admin fixture. Guest PCM, HTTPS, Secure cookie, CSRF/Origin, Host/proxy proof, quota, Range, revoke và cache owner. |
| Studio browser | PASS | MIDI, Auto/Falling/Wait, Game/Practice, WAV và MP3, MIDI Editor, arrangement, preview PCM, thư viện và tải MIDI. Piano Clean, worker cancellation, fault recovery và timeout đã chạy trên image thật. |
| Persistence và disaster recovery | PASS | Restart, recreate, backup offline v5, restore sang volume khác. So media/MIDI, bản phối, Game, access owner và từ chối cookie cũ. |
| Portainer Engine và TLS/UI | PASS | UI tại `https://localhost:9446`, version 2.45.4, TLS xác minh qua CA riêng trong Chromium. Image ghim digest amd64. |
| Portainer authenticated management | PENDING | Setup token đã được đọc từ log và hiển thị trực tiếp ở terminal. Admin đã được tạo và còn tồn tại sau khi WSL chạy lại. Chờ xác minh phiên đăng nhập và thao tác dashboard. |
| Ingress Tailscale, Cloudflare và public | NOT_STARTED | Chỉ khảo sát và lập phương án. |

Lượt chạy đầu, proxy image Caddy báo `Operation not permitted` vì executable có file capability trong container bỏ all capabilities. Home Lab build một proxy image mỏng từ digest Caddy cũ, dùng bản sao executable không giữ file capability. Caddy giữ UID 10001, cap-drop ALL và listener nội bộ 8443. Đây là thay đổi cần thiết từ kiểm thử Engine thật.

## Kích thước, tài nguyên

Image Studio **694.366.246 byte**. Snapshot sau khi triển khai ban đầu ghi 1,038 GB image và 1,179 GB build cache. Trong workload QA đo backend RSS khoảng 54,6 MiB idle và 60,5 MiB khi queue bận. Cgroup backend và worker trong một lượt docker stats dùng 154,9 MiB trên giới hạn 1,5 GiB, 138,39% CPU trong giới hạn 2 CPU. Hai số RAM đo ở hai phạm vi khác nhau.

| WAV fixture | Worker wall time | CPU time | Worker peak RSS |
|---|---:|---:|---:|
| 30 giây | 1,94 s | 2,49 s | 137,4 MiB |
| 180 giây | 7,87 s | 10,34 s | 242,4 MiB |

Admin snapshot thấy một chạy, một chờ. Tổng thời gian quan sát cả hai job là 10,76 giây. PCM RMS trong khi chạy AI là 0,02219. Cold start QA 7,90 giây. Account stats trung bình 53,18 ms qua TLS từ 20 request. Diễn tập crash đo queue tiếp tục sau 0,60 giây. Bài kiểm timeout dùng 0,05 giây qua override QA và tiến trình đã được thu hồi.

## Bảo toàn và vận hành

Checkpoint local Phase 15B là `9b6c96661bbec1c0ec75b96885ab07af2bcf0058`. Code snapshot ZIP ở cạnh workspace. Windows Stable và Linux Preview.3 đã kiểm lại checksum. Ba instance native 8767, 9443 và 9445 được khởi động lại từ checkout và dữ liệu gốc sau lúc WSL ngừng trong phiên gián đoạn. Docker tự đưa hai stack Home Lab lên khi WSL chạy lại. Wi-Fi Phase 15B vẫn hoãn. Windows 220/220, AI 10/10, Linux Native, HTTPS staging và private regression đều PASS. Quality gate nghiên cứu Phase 09B giữ FAIL đã chấp nhận.

[Home Lab architecture](HOMELAB_ARCHITECTURE.md) · [Lệnh vận hành và rollback](HOMELAB_OPERATIONS.md) · [Thiết lập Portainer](PORTAINER_GUIDE.md) · [Kế hoạch Tailscale](TAILSCALE_MANAGEMENT_PLAN.md) · [Kế hoạch Cloudflare](CLOUDFLARE_TUNNEL_PLAN.md)

[Engine](tests/phase15c1-engine-install.log) · [Runtime](tests/phase15c1-runtime-verification.log) · [Container E2E](tests/phase15c1-container-e2e.json) · [Worker và sandbox](tests/phase15c1-worker-evidence.json) · [Portainer UI](tests/phase15c1-portainer-ui.json)
