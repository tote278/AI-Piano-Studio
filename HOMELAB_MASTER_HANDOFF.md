# TOTET Home Lab · Bàn giao vận hành

**Mốc chốt 03/12/2026.** Docker Dev đang chạy `5a07a2b` với 60 MIDI Mutopia. Mốc phát hành là `af263cd`, tag `phase161-music-hub-20261203`. Control Center tiếp tục tra receipt và heartbeat Kuma cho URL hiện hành. Biên bản chốt ghi tình trạng backup production, nghiệm thu iPhone, kiểm thử 429 và lịch chuẩn bị CA trước 14/12. [Bàn giao Phase 16.1](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành)

**Mở Home Lab từ Windows.** Bấm biểu tượng **TOTET Home Lab** trên Desktop để mở Control Center. Ứng dụng khởi động các dịch vụ local còn thiếu, đo health và hiển thị URL demo hiện hành. Nút đóng cửa sổ thu ứng dụng xuống khay. Chọn **Tắt máy chủ an toàn** trong khay khi muốn dừng dịch vụ. CMD bên dưới dùng để cứu hộ. [Hướng dẫn GUI và kết quả kiểm thử](HOMELAB_CONTROL_CENTER_HANDOFF.md)


**Launcher ngày 02/12/2026.** Shortcut Desktop **TOTET Home Lab** mở Ubuntu-24.04, khởi động phần local còn thiếu và in health, trạng thái Kuma cùng URL demo sau xác minh. Snapshot root đã cài từ Git `61f785c`. Xem checkpoint bàn giao bằng `git show -s --oneline homelab-launcher-20261202`. [Mở, dừng và gỡ quyền launcher](HOMELAB_QUICK_START.md#launcher-một-lần-bấm)

| Kiểm thử launcher | Kết quả trên laptop |
|---|---|
| Windows → Ubuntu đã chạy | **PASS** shortcut đã mở menu. Local start kích hoạt Native Auth, HTTPS staging và private preview đang thiếu. |
| Hai lần chạy liên tiếp | **PASS** cùng PID Docker, host probe và ba listener native. Lượt thử đầu phát hiện preview giữ file khóa. Đã đóng descriptor trước khi tạo tiến trình nền và kiểm lại hai lượt. |
| Quyền sudo | **PASS** `visudo -c`, `sudo -kn` cho status, start qua menu. `sudo -kn /usr/bin/true` và `sudo -kn /usr/bin/systemctl --version` bị từ chối. Operator không ghi được snapshot hoặc unit. |
| Health, màn hình trạng thái và public đang chạy | **PASS** sáu listener Windows đều ở loopback. Kuma **8 Up, 0 Down, 2 Paused**, hostname public khớp heartbeat. Trang chủ public với Fetch Metadata external navigation và UTM trả 200. Một lần dò public hết thời gian và launcher tạm ẩn URL cho đến lượt đo đạt tiếp theo. |
| WSL cold start, stack Docker đang dừng và mở/đóng tunnel mới bằng unit | **UNKNOWN** vì các stack lõi và phiên demo hiện hữu đang phục vụ. Đã kiểm cấu hình systemd và việc đọc IPv4 Windows từ systemd trên WSL. |

Ba thay đổi đang làm dở của đợt CA dài hạn được giữ trong working tree. Snapshot launcher dùng probe ở checkpoint đã commit. Khi probe transient cũ đang chạy, launcher giữ tiến trình đó. Sau khi WSL khởi động lại, nếu probe transient đã mất, launcher dùng unit `totet-homelab-probe.service`. Nếu bảo trì bằng wrapper cũ sau đó, kiểm tra để chỉ có một probe hoạt động.

**Phiên demo tối 02/12.** URL buổi sáng đã hết hiệu lực sau khi WSL dừng. Link mới qua security gate, Kuma đã nhận heartbeat đúng hostname. Safari iPhone qua 5G VNPT mở được đàn và phát tiếng. Mở Piano Studio · [Evidence trình duyệt và AI → MIDI](tests/public-navigation-closeout.json)

**Mốc 02/12/2026.** [Biên bản vận hành trên laptop](HOMELAB_MAINTENANCE_2026-12-02.md) ghi URL, hạn TLS, vị trí backup mã hóa, kết quả restore và heartbeat mới nhất. Thông tin ngày 01/12 bên dưới là mốc lịch sử.

**Mốc 01/12/2026.** Technical Lead chấp nhận Home Lab 1.0 cho local và public demo. Laptop Windows 11 chạy Ubuntu 24.04 amd64 dưới WSL2 NAT và systemd, Docker Engine 29.10.1 và Compose 5.8.1. Kuma theo dõi 10 monitor, gồm Dev local và Tailscale đang pause. Demo tiếp tục chạy qua Quick Tunnel đã được chủ dự án duyệt. [Nghiệm thu 1.0](HOMELAB_1.0_FINAL_ACCEPTANCE.md)

## Hệ thống đang chạy

| Project hoặc runtime | Đường vào, network, volume | Vận hành |
|---|---|---|
| Native và staging | Auth 8767, HTTPS staging 9443, preview 9445. Có runtime và state riêng trên WSL. | Theo runbook của từng profile. [HTTPS](HTTPS_DEPLOYMENT.md) · [Preview riêng](PHASE15B_PRIVATE_NETWORK_HANDOFF.md) |
| `piano-homelab-management` | Portainer CE 2.45.4, bridge mặc định của project, 9446 loopback, volume `management_data` của project. | `home_lab.sh start-management`, `lab.sh management-stop`. |
| `piano-homelab-app` | Studio/Caddy image Home Lab 15C.1, Basic Pitch ONNX CPU, 9448 loopback. Caddy → Unix socket; volume dữ liệu `piano-homelab-app_data` và `https_socket`. | `home_lab.sh start-piano`, `lab.sh piano-stop`. |
| `piano-studio-dev` | Image Studio 15C.3, Caddy Home Lab và cloudflared 2026.11.2. Các bridge `local`, `edge`, `ingress` theo profile; Studio dùng Unix socket. Volume `studio_dev_data` và `studio_ipc` nằm trong project dev. | `dev.py status/start/stop`; mở public bằng `enable-public` và xác nhận tương tác. |
| `piano-homelab-monitoring` | Kuma 2.5.13 trên 127.0.0.1:3001. Bridge riêng, volume SQLite riêng. Host probe gửi kết quả TLS và dịch vụ qua push. Monitor backup đọc HTTP nội bộ với trạng thái 503 khi thiếu archive hoặc dữ liệu probe đã cũ. | `home_lab.sh start-monitoring/stop-monitoring`; dùng `configure-monitoring` để tái lập token host và cấu hình monitor backup. |
| Tailscale Windows | Node online. Serve và Funnel đang trống. Tuyến dự kiến 10446 → 9456 → 9446. | Chờ duyệt grants/ACL nguồn, thiết bị quản trị và chứng chỉ đúng hostname. [Runbook](REMOTE_MANAGEMENT_GUIDE.md) |

Đường quản trị Docker dùng Unix socket. Kuma chỉ mount `/app/data`; cloudflared không có mount. Probe không nhận request hay URL từ client. Khi mở demo, wrapper hiện maintenance, kiểm exact origin, TLS và security gate trước khi ghi receipt. Khi operator đóng, pause monitor trước, rồi đóng ingress. Sự cố ngoài kế hoạch được ghi nhận trong Kuma và cần quyết định riêng của operator để mở lại. [Toàn bộ cổng và health](HOMELAB_SERVICE_INVENTORY.md) · [Lifecycle URL](DEV_TUNNEL_GUIDE.md)

## Tài nguyên và dữ liệu

Trong mẫu doctor sau triển khai, Piano Docker dùng khoảng 115 MiB, Portainer 23 MiB, Kuma 112 MiB và stack dev 77 MiB. Hai studio có 0 worker đang suy luận tại thời điểm lấy mẫu. Image Kuma chiếm khoảng 2,54 GB theo Docker Engine; giới hạn runtime 1 CPU, 512 MiB RAM, log 3 × 5 MiB. Filesystem Ubuntu dùng khoảng 37 GiB. Lấy mẫu mới bằng `resource-summary`. [Số đo](tests/phase15c4-doctor.log)

Bản backup Kuma có 1 user, 10 monitor và 18 heartbeat đã phục hồi thành công ở thư mục mới. Backup v5 của Piano Docker được thử bằng tenant và media QA. `doctor` thấy archive Portainer, còn hai thư mục backup vận hành Piano Docker và public dev chưa có archive. Cần cửa sổ downtime riêng để tạo các bản đó. Chi tiết nguồn dữ liệu, khóa giải mã, lệnh và điểm phục hồi nằm trong [runbook backup](HOMELAB_BACKUP_RUNBOOK.md).

## Trạng thái nghiệm thu

| Phạm vi | Kết quả |
|---|---|
| Monitoring local, cảnh báo dashboard, lịch sử và restore | PASS trong các lượt nêu tại [biên bản](PHASE15C4_MONITORING_HANDOFF.md). |
| HTTPS private | Health PASS. Cảnh báo bảo trì ở ngưỡng 14 ngày cho Portainer, Piano Docker, HTTPS staging và private preview. |
| Cloudflare | PASS trên phiên hiện hành. Hai trình duyệt, AI, MIDI Editor, export và tenant isolation được thử lại. Chủ dự án đã xác nhận điện thoại thật trên 4G/5G có tiếng trong Phase 15C.3. |
| Windows, Linux Native, AI technical/system, Docker | PASS. Windows Stable và Linux Preview.3 khớp SHA-256. |
| Tailscale remote | PENDING policy/chứng chỉ và bài thử từ thiết bị admin. |
| Research gate 09B | FAIL đã được chấp nhận tại phase nghiên cứu. |
| Cảnh báo khi cả laptop tắt, kênh ngoài, bản sao off-device | UNKNOWN đối với việc phát hiện từ bên ngoài, gửi thông báo ngoài và phục hồi sau mất ổ đĩa. Hiện giám sát và backup được kiểm tra local. |

## Artifact và checkpoint

- Windows Stable `release/AI-Piano-Studio-1.0.0-Windows.zip`; Linux Preview.3 `release/AI-Piano-Studio-1.1.0-server-preview.3-linux-amd64.zip`. [Hai checksum đối chiếu](tests/phase15c4-preservation.json)
- Checkpoint trước monitoring `phase15c3-checkpoint`, commit `c340298`. ZIP nguồn/cấu hình `../AI-Piano-Studio-before-phase15c4.zip`, SHA-256 `3646ed1787d527ff1476b00974aa479e881b8afa7cf9fdf9a91d5ecc370c0f5b`.
- Checkpoint bàn giao sau triển khai là tag local `phase15c4-checkpoint`. Dùng `git show --stat phase15c4-checkpoint` để xem phạm vi thay đổi.
- Cấu hình và công cụ monitoring dưới `deploy/homelab/monitoring`; điều phối tại `deploy/homelab/scripts/home_lab.sh`. Evidence local dùng tiền tố `tests/phase15c4`. Bản backup chính thức và khóa nằm trong state Linux riêng của operator.
- Tag `homelab-1.0-closeout` ghi checkpoint chuẩn bị. Tag `homelab-1.0-maintenance` ghi thay đổi giám sát backup. Bốn leaf dự tuyển đã được kiểm tra lại. Cutover TLS và backup thật của Piano Docker/Dev chờ cửa sổ đã duyệt. [Kế hoạch bảo trì](HOMELAB_1.0_MAINTENANCE.md)
- Agent tiếp nhận đọc `AGENTS.md`, [Quick Start](HOMELAB_QUICK_START.md), [kiểm kê](HOMELAB_SERVICE_INVENTORY.md) và [biên bản phase](PHASE15C4_MONITORING_HANDOFF.md). Chạy `status`, đối chiếu monitor active/paused với profile thực, và thử `doctor` trước khi thay đổi stack. Remote management có gate nghiệm thu riêng.
