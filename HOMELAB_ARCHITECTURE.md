# Kiến trúc Home Lab

Ubuntu 24.04 amd64 chạy systemd ở WSL2 NAT trên Windows 11. Docker Engine dùng Unix socket local. Mỗi stack có project, bridge network và volume riêng.

| Stack | Listener | Thành phần | Dữ liệu |
|---|---|---|---|
| `piano-homelab-management` | `https://localhost:9446` | Portainer CE 2.45.4. Docker socket mount riêng cho tiến trình quản trị. | `piano-homelab-management_management_data` |
| `piano-homelab-app` | `https://localhost:9448` | Caddy UID 10001 → Unix socket → Uvicorn UID 10001. | `piano-homelab-app_data` và volume IPC riêng. |
| QA | Cổng loopback riêng 9451/9452 | Cùng image production. | Dữ liệu giả, volume riêng cho nguồn và restore. |

Piano tái sử dụng Compose gốc và HTTPS override, thêm một override Home Lab để đặt tên image, volume và proxy. Caddy build từ digest ghim, dùng bản sao executable không có file capability vì listener nội bộ ở 8443. Caddy và Studio giữ `cap_drop: [ALL]`, rootfs read-only và `no-new-privileges`. Backend xác minh proof, Host và Origin. Timer grace cho Studio là 45 giây. Một worker Basic Pitch CPU dùng cùng model và lock Linux với các phiên native.

Publish thực tế chỉ `127.0.0.1`. Cổng Docker hiển thị dưới dạng `EXPOSE` trong image không tạo listener host nếu Compose không publish. Docker Engine tự quản lý các rule của mình. Kiểm cả Docker port mapping, Linux listen socket và Windows relay trước khi duyệt ingress mới. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/) · [Docker firewall](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

Portainer và Studio có leaf TLS và CA riêng. Compose chỉ mount leaf cần dùng cùng token IPC Piano vào đúng service. Ubuntu giữ Docker socket theo quyền cài đặt mặc định. Tài khoản quản trị Docker dùng sudo tương tác. Các phiên native 8767/9443/9445 và Windows Standalone có runtime, dữ liệu và vòng đời riêng.

## Điểm quản trị từ xa Phase 15C.2

Đường dự kiến là Windows Tailscale Serve TCP 10446 → Windows localhost relay → Caddy WSL loopback 9456 → Portainer TLS 9446. Caddy xác minh CA, SAN của `localhost` và giới hạn HTTP Host/Origin theo hostname tailnet thật. Cổng local 9446 và Docker socket giữ cấu trúc hiện hành. Thiết bị quản trị cần đồng thời quyền mạng phù hợp và login Portainer. Bridge đã thử và dừng; Serve chờ policy và phê duyệt. [Ranh giới](HOMELAB_SECURITY_BOUNDARY.md)

## Piano Studio Dev · Phase 15C.3

Project `piano-studio-dev` chạy profile `server-auth-tunnel`. Loopback dùng TLS local tại `https://localhost:9460`. Tuyến public sau duyệt là Cloudflare → cloudflared → bridge ingress internal/isolated → Caddy dev → Unix socket → Uvicorn. Connector có bridge egress riêng. Studio dùng `network_mode: none` và volume `piano-studio-dev_studio_dev_data`. Đường quản trị nằm ngoài tuyến dev. [Phạm vi và kiểm thử](PUBLIC_DEV_SECURITY_CHECKLIST.md)

## Giám sát local · Phase 15C.4

Kuma chạy trên Docker bridge riêng và publish 127.0.0.1:3001. SQLite nằm trong volume monitoring. Một host probe transient dưới systemd dùng bản mã nguồn và CA đã sao vào thư mục root riêng. Probe kiểm các listener cố định với TLS đúng SAN, hoặc dùng receipt của wrapper dev để kiểm public. Sau đó nó gửi status, latency và thông báo health tối thiểu về loopback bằng push token mode 0600. Kuma có giới hạn 1 CPU, 512 MiB, log rotation và dashboard quản trị riêng. [Các service và port](HOMELAB_SERVICE_INVENTORY.md) · [Cách khởi động](HOMELAB_QUICK_START.md)
