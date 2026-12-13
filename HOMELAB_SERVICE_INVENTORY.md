# Kiểm kê dịch vụ và cổng

| Nhóm | Dịch vụ | Listener hoặc đường vào | Dữ liệu và trạng thái dự kiến |
|---|---|---|---|
| Core | Portainer CE 2.45.4 LTS | HTTPS loopback 9446, `/api/status` | `piano-homelab-management_management_data`. Quyền truy cập Docker socket thuộc stack quản trị. |
| Core | Piano Docker | HTTPS loopback 9448, `/api/health` | `piano-homelab-app_data`, volume IPC riêng. Caddy chuyển qua Unix socket đến Studio. |
| Core | Uptime Kuma 2.5.13 | HTTP loopback 3001 | `piano-homelab-monitoring_monitoring_data`, mount tại `/app/data`; SQLite. |
| Core | Host probe | systemd transient `piano-kuma-probe`, chỉ gửi tới 127.0.0.1:3001 | CA riêng và danh sách endpoint cố định, không tạo listener. |
| Core | Backup health | `http://backup-health:8080/backup` trong bridge Kuma | Chỉ đọc trạng thái backup do host probe ghi. HTTP 503 khi thiếu archive đã xác minh hoặc khi trạng thái quá cũ. Cổng nội bộ không publish. |
| Development | Dev local | HTTPS loopback 9460, `/api/health` | Profile local. Pause trong phiên public. |
| Development | Dev public | HTTPS 443, hostname ngẫu nhiên do Cloudflare cấp | `piano-studio-dev_studio_dev_data`. Đọc receipt sau gate tại `/var/lib/piano-studio-dev/public-url`. |
| Optional | Native auth | HTTP loopback 8767 | Runtime native và state riêng; có thể pause khi chủ động dừng. |
| Optional | HTTPS staging | HTTPS loopback 9443 | CA staging riêng, kiểm tra SAN localhost. |
| Optional | Private preview | Relay loopback 9445 | Kết nối loopback với SAN/Host riêng lấy từ cấu hình preview đã nghiệm thu. |
| Remote | Quản trị tailnet | Dự kiến TCP 10446 → loopback 9456 → Portainer 9446 | Pause trong khi chờ policy nguồn và chứng chỉ. |
| QA | Piano và Kuma fixture | 9451/9452 hoặc 13001/13002, chỉ loopback trong lượt thử | Project, volume và lịch sử thử riêng; container thử dừng sau nghiệm thu. |

Stack dev dùng bridge edge cho cloudflared, bridge ingress nội bộ cô lập đến Caddy, và Studio chạy không có network riêng ra ngoài. Stack monitoring dùng đúng bridge `piano-homelab-monitoring_monitoring`. Portainer và Piano Docker dùng các network khai báo trong Compose riêng. Docker API quản trị qua Unix socket. Các cổng 2375/2376 không có listener trong lần kiểm kê. [Cấu hình quản trị](deploy/homelab/management/compose.yaml) · [Piano](deploy/homelab/piano/compose.override.yaml) · [Dev](deploy/homelab/dev/compose.yaml) · [Monitoring](deploy/homelab/monitoring/compose.yaml)

Monitor push đo 60 giây, hoặc 300 giây đối với public và thời hạn TLS. Khi phép đo hỏng, probe thử lại sau 10 giây. Kuma cho phép trễ thêm 45 giây và một lần retry để phát hiện probe im lặng. Monitor backup kiểm qua HTTP mỗi 60 giây, timeout 5 giây và một lần thử lại sau 20 giây. Kết quả nguồn được làm mới mỗi 30 giây và hết hạn sau 150 giây. Uptime và latency nằm trong lịch sử từng monitor. Tailscale tiếp tục pause. [Evidence health](tests/phase15c4-health.json) · [Biên giới Windows](tests/phase15c4-windows-boundary.json)
