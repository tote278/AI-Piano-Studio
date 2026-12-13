# Vận hành Home Lab

Trên laptop, dùng [Control Center](HOMELAB_CONTROL_CENTER_HANDOFF.md) cho kiểm tra trạng thái, URL hiện tại và các thao tác vận hành thường ngày. Backup Dev dùng quy trình có cửa sổ bảo trì trong [runbook backup](HOMELAB_BACKUP_RUNBOOK.md#backup-production-dev-từ-control-center).

Các lệnh dưới đây chạy trong Ubuntu 24.04 WSL2, từ repo. Terminal cần cho thao tác sudo.

```bash
bash deploy/homelab/scripts/install_engine.sh
bash deploy/homelab/scripts/lab.sh prepare
bash deploy/homelab/scripts/lab.sh build
bash deploy/homelab/scripts/lab.sh management-start
bash deploy/homelab/scripts/lab.sh piano-start
bash deploy/homelab/scripts/lab.sh status
bash deploy/homelab/scripts/lab.sh stats
```

Dùng `management-stop`, `management-restart`, `management-logs` và `piano-stop`, `piano-restart`, `piano-logs` để thao tác vào đúng stack. Dữ liệu/tệp CA ở filesystem Ubuntu dưới `~/.local/share/ai-piano-studio-phase15c1`. Khi Windows tắt, ngủ hoặc WSL ngừng thì các listener có thể ngừng phục vụ. Kiểm lại `systemctl status docker` và stack status khi quay lại.

```bash
# Offline backup, dùng tên ZIP mới mỗi lần.
bash deploy/homelab/scripts/lab.sh piano-stop
bash deploy/homelab/scripts/lab.sh backup lab-20261201.zip
bash deploy/homelab/scripts/lab.sh piano-start
bash deploy/homelab/scripts/lab.sh restore lab-20261201.zip piano-homelab-restore-dec01
```

Lệnh restore kiểm backup v5 rồi nhập vào volume mới đang tách khỏi stack. Kiểm checksum và thử volume mới trong Compose project riêng với cổng loopback riêng trước cutover. Dùng cùng bộ Compose và thay `PIANO_HOMELAB_DATA_VOLUME` qua env-file riêng. Backup có dữ liệu tenant và password hash, lưu mode riêng và mã hóa khi lưu ngoài máy.

Rollback triển khai bằng `piano-stop` và `management-stop`. Giữ hai volume để có thể start lại. Rollback dữ liệu quay về đúng volume trước cutover. Trước khi dừng Engine cấp hệ thống cần kiểm inventory để tránh ảnh hưởng project khác. Không có tác vụ xóa volume hoặc dọn toàn Engine trong wrapper. [Logic DR](DISASTER_RECOVERY.md)

## Quản trị tailnet

Dùng `python deploy/homelab/scripts/tailnet_management.py status --host <DNS-name>` trên Windows để kiểm node, listener Serve, HTTPS capability và health Portainer với CA riêng. `plan` in mapping; `logs` đọc log bridge. `start --approved` chỉ dùng sau duyệt policy và cấp cert. `stop` chỉ gỡ đúng mapping Home Lab. Giữ các endpoint khác qua xác minh scope trước khi dừng. [Runbook](REMOTE_MANAGEMENT_GUIDE.md)

## Demo Cloudflare · Phase 15C.3

Chạy `sudo python3 deploy/homelab/dev/dev.py start` để mở loopback. `status`, `logs`, `verify-network`, `create-demo` và `backup` chỉ dùng project dev. `enable-public` cần chủ dự án duyệt. `stop` đóng ingress và giữ volume. [Runbook, TLS và rollback](DEV_TUNNEL_GUIDE.md)
