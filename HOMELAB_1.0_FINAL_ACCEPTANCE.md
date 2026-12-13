# TOTET Home Lab 1.0 · Nghiệm thu vận hành

**Mốc chốt 03/12/2026.** Xem [trạng thái Phase 16.1](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành) để lấy URL hiện hành, tình trạng backup Dev và chuẩn bị CA.

**Biên bản ngày 02/12/2026.** Xem [biên bản bảo trì thực tế](HOMELAB_MAINTENANCE_2026-12-02.md) để lấy chứng chỉ đang phục vụ, kết quả restore, heartbeat và URL demo. Các bảng ngày 01/12 bên dưới lưu trạng thái trước bảo trì.

**Ngày 01/12/2026, giờ Việt Nam.** Technical Lead chấp nhận Home Lab 1.0 trong phạm vi local và public demo. Các thao tác cần cửa sổ bảo trì được ghi PENDING. Checkpoint cài monitoring là `842da9c` (`phase15c4-checkpoint`). Checkpoint của đợt closeout dùng tag local `homelab-1.0-closeout`.

## Trạng thái đang chạy

| Dịch vụ | URL hoặc cổng quan sát được | Trạng thái |
|---|---|---|
| Portainer 2.45.4 | `https://localhost:9446` | PASS · HTTPS và API status 200 |
| Piano Docker | `https://localhost:9448` | PASS · HTTPS health 200 |
| Native Auth | `http://127.0.0.1:8767` | PASS · health 200 |
| HTTPS staging | `https://localhost:9443` | PASS · HTTPS health 200 |
| Private preview | Origin `https://192.0.2.249:9444` qua relay `127.0.0.1:9445` | PASS · health qua relay với SAN IP và Host đúng. Truy cập trực tiếp từ LAN chưa nghiệm thu. |
| Kuma 2.5.13 | `http://127.0.0.1:3001/dashboard` | PASS · HTTP 200, 10 monitor với 8 active và 2 pause |
| Public demo | `https://piano-demo-placeholder.invalid` | PASS · HTTPS health xác minh bằng hostname trong receipt |
| Dev local | `https://localhost:9460` khi dùng profile local | Standby · monitor pause trong phiên public |
| Tailscale | Tuyến dự kiến 10446 | PENDING · node online, Serve/Funnel trống, chờ thiết bị admin, ACL/Grants và HTTPS certificate |

Đã chạy `status`, `doctor` và `resource-summary`. Docker Engine 29.10.1, Compose 5.8.1, 7 container đang chạy. Số đo lấy mẫu khoảng 115 MiB cho Piano Docker, 24 MiB Portainer, 116 MiB Kuma, 77 MiB Dev. Filesystem Ubuntu còn 919 GiB. Kuma chỉ mount `/app/data` và publish loopback. WSL/Windows không có listener Docker TCP 2375/2376. Probe từ namespace của connector không đến được 12 cổng host trên 16 địa chỉ thử. [Kiểm kê](tests/phase15c4-closeout-status.log) · [Điều tra runtime](tests/phase15c4-closeout-doctor.log) · [Tài nguyên](tests/phase15c4-closeout-resources.log) · [Kuma](tests/phase15c4-closeout-boundary.log) · [Cloudflare](tests/phase15c4-closeout-edge.log)

## TLS ở thời điểm đo

Thời gian trong bảng là UTC. Fingerprint là SHA-256 của leaf đang phục vụ. Ba CA có cùng tên issuer `CN = AI Piano Studio Staging CA` và dùng khóa riêng cho từng dịch vụ.

| Listener | notBefore | notAfter | SAN | Issuer | SHA-256 fingerprint |
|---|---|---|---|---|---|
| 9446 | 2026-12-01 09:20:35Z | 2026-12-15 09:20:35Z | DNS:localhost | AI Piano Studio Staging CA | `80:3F:C7:5A:6E:DD:1B:F5:85:AE:47:F3:C0:B1:18:D9:EB:72:7C:51:71:E3:2D:91:77:12:17:1A:2B:F4:05:12` |
| 9448 | 2026-12-01 09:20:35Z | 2026-12-15 09:20:35Z | DNS:localhost | AI Piano Studio Staging CA | `A1:31:AD:6A:D9:92:8C:6B:39:74:EC:1D:B8:74:6A:3F:27:A3:37:BD:FE:C9:94:FA:F7:88:6A:87:2B:37:F7:DF` |
| 9443 | 2026-12-01 04:10:41Z | 2026-12-15 04:10:41Z | DNS:localhost | AI Piano Studio Staging CA | `13:F7:86:DB:BD:90:0F:30:43:7B:55:A6:48:A2:10:75:87:93:54:9A:5A:B0:E0:B1:F4:34:D4:C9:D6:3C:82:D9` |
| 9445 | 2026-12-01 04:38:59Z | 2026-12-15 04:38:59Z | IP:192.0.2.249 | AI Piano Studio Private Pilot CA | `C3:69:BD:CB:5F:AF:D2:BE:3E:A9:BB:FE:C5:85:D8:F1:9C:BB:5E:9E:9C:36:F4:84:F0:B1:68:8E:4F:87:3C:23` |

**PASS** cho chain/SAN live và bốn leaf staged. Leaf mới cùng hạn 2026-12-28 14:28:26Z. Khóa CA hiện tại thuộc operator, quyền 0600 trong thư mục 0700. TLS âm tính thử lại với CA sai, SAN sai và leaf hết hạn đều bị từ chối. Bốn endpoint xác thực đều trả 401 khi gọi không có phiên. **PENDING** cho cutover, login sau chuyển đổi và monitor TLS trở lại Up. Ngưỡng cảnh báo thực tế 14 ngày đang báo Down. [Chi tiết cả leaf, CA và staging](tests/phase15c4-closeout-tls.json) · [Kiểm xác thực](tests/phase15c4-closeout-auth.log) · [Kế hoạch theo từng listener và rollback](HOMELAB_1.0_MAINTENANCE.md)

## Backup và restore

| Hạng mục | Kết quả |
|---|---|
| Portainer và Kuma | PASS dựa trên backup đã kiểm chứng trong Phase 15C.2 và 15C.4. Các archive vẫn hiện trong kiểm kê. |
| Preflight dữ liệu vận hành | PASS · SQLite quick check. Piano Docker khoảng 52 KiB, 0 user. Dev khoảng 3 MiB, 2 user, 2 job đã hoàn tất. Hai stack có 0 worker và 0 job chờ lúc đo. |
| Mã hóa và restore v5 | PASS trên fixture cô lập với cả hai image/profile. Kho mã AES-256 giải mã khớp byte với ZIP trước restore. Mỗi lượt kiểm integrity của 3 DB và 0 session. |
| Archive thật Piano Docker và Dev | PENDING cửa sổ downtime. Monitor backup hiện có báo thiếu cả hai. |
| Bản sao lưu trên ổ độc lập | UNKNOWN. Có thể chép ciphertext và checksum sang USB/SSD do chủ dự án chọn, giữ khóa ở nơi riêng. |

[Kiểm dữ liệu và queue](tests/phase15c4-closeout-queue.log) · [Dung lượng](tests/phase15c4-closeout-data.log) · [Restore fixture](tests/phase15c4-closeout-backup-fixture.log) · [Heartbeat](tests/phase15c4-closeout-kuma.log)

## Lệnh hằng ngày và phê duyệt

Mở menu từ PowerShell bằng `& .\deploy\homelab\scripts\home_lab.cmd`. Trong Ubuntu dùng `bash deploy/homelab/scripts/home_lab.sh status`, `doctor`, `resource-summary`, `logs` hoặc `backup-plan`. Mục mở demo chuyển tới security gate tương tác chính thức. Mục đóng chỉ xử lý phiên public, sau khi operator xác nhận. [Quick Start](HOMELAB_QUICK_START.md)

- **Cửa sổ 1, khuyến nghị làm trước:** gia hạn lần lượt bốn dịch vụ, gộp backup Piano Docker vào lượt 9448. Lượt 9448 khoảng 1–3 phút, ba lượt TLS còn lại khoảng 10–60 giây mỗi lượt. Demo tiếp tục phục vụ trong cửa sổ này.
- **Cửa sổ 2:** backup Dev lúc ít người dùng. Capture khoảng 1–3 phút, cộng thời gian xác nhận và gate để mở lại. Việc đóng phiên thu hồi URL hiện tại và phiên mới có hostname mới.
- **Remote management:** duyệt thiết bị, policy và cấp chứng chỉ ở quy trình Tailscale riêng. Phạm vi local/demo đã được chấp nhận.

**Regression tương xứng.** Bash syntax, Ruff, quyền và chain của cert staged, TLS âm tính, menu Windows, backup/restore fixture và boundary runtime đều đạt. Windows Stable 1.0.0 và Linux Preview.3 khớp SHA-256 đã ghi. Phase 09B giữ trạng thái **FAIL đã được chấp nhận**. [SHA-256 đối chiếu](tests/phase15c4-preservation.json)

## Đợt bảo trì monitoring

Kuma 2.5.13 ghi xen kẽ heartbeat Down thật với `No heartbeat in the time window`. Lịch sử cho thấy probe gửi khoảng 300 giây một lần, thấp hơn cửa sổ 345 giây. Mã Kuma coi lần đo Push có trạng thái Down là lỗi timeout khi bộ hẹn giờ đánh giá. systemd đang chạy service transient `piano-kuma-probe`. Probe tự lập lịch, token cũ có quyền 0600 và khớp bản ghi Kuma trước khi đổi monitor. [Mã xử lý Push](https://github.com/louislam/uptime-kuma/blob/2.5.13/server/model/monitor.js#L699-L733) · [Lịch sử trước sửa và SHA-256 archive](tests/phase15c4-maintenance-before.log)

**PASS** cho việc sửa heartbeat. Monitor backup số 9 đã chuyển tại chỗ sang HTTP 60 giây, timeout 5 giây, giữ ID và lịch sử. Đã quan sát ba lần kiểm liên tiếp cách nhau 60 giây đều trả HTTP 503 và ghi Down. Kết quả phản ánh việc Piano Docker và Dev chưa có archive hoặc receipt. Endpoint chỉ nhận kết nối trong bridge Kuma và chỉ đọc kết quả backup của host. Kuma vẫn có 10 monitor với Dev local và Tailscale pause. Hai tệp mã hóa Kuma có SHA-256 khớp. [Ba chu kỳ thật](tests/phase15c4-maintenance-after.log) · [Kiểm kê sau đổi](tests/phase15c4-maintenance-status.log)

**PASS** cho restore thử với dữ liệu QA. Hai archive mã hóa đã được giải mã, đối chiếu byte và restore vào hai volume mới `piano-backup-qa-piano-fixture` và `piano-backup-qa-dev-fixture`. Mỗi lượt xác minh ba SQLite DB và session mới. Dữ liệu vận hành nằm ở volume nguồn riêng. [Backup và restore QA](tests/phase15c4-maintenance-restore.log)

Menu `home_lab.cmd`, `status`, `doctor` và `resource-summary` chạy đạt. Mẫu sau thay đổi ghi 8 container chạy, stack monitoring dùng khoảng 123 MiB. Demo giữ URL hiện hành và edge connector vẫn không truy cập được 12 cổng host trên 16 địa chỉ thử. [Tài nguyên](tests/phase15c4-maintenance-resources.log) · [Cloudflare boundary](tests/phase15c4-maintenance-edge.log)

**PENDING** cho rollout TLS, auth sau rollout, hai backup vận hành và receipt. Bốn leaf dự tuyển đã kiểm chain, SAN, key và fingerprint lại sau kiểm kê. Kế hoạch riêng đề xuất CA 5 năm, leaf 90 ngày và cửa sổ chuyển trust. Demo đang chạy trên URL hiện hành. [Kiểm leaf dự tuyển](tests/phase15c4-maintenance-staged.log) · [Kế hoạch CA](HOMELAB_1.0_MAINTENANCE.md)

Checkpoint local của đợt bảo trì là `homelab-1.0-maintenance`.
