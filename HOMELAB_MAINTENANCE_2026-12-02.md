# TOTET Home Lab 1.0 · Bảo trì ngày 02/12/2026

**PASS cho bảo trì local và demo.** Bốn listener đang phục vụ leaf staged đã duyệt. Piano Docker và Dev đã có archive vận hành mã hóa, checksum và receipt sau restore độc lập. Kuma ghi 8 Up, 0 Down, 2 Paused. [Evidence trước/sau, fingerprint và heartbeat UTC](tests/homelab-maintenance-20261202.json)

## Khôi phục sau khi bật máy

Windows 11 khởi động lúc 07:56 giờ Việt Nam. Ubuntu-24.04 WSL2 ban đầu ở trạng thái Stopped. Sau khi vào Ubuntu, Docker tự mở Portainer, Piano và Kuma. Đã khởi chạy lại Native Auth, HTTPS staging, private preview trên loopback và systemd host probe. Ba container Dev cũ đã thoát. Lúc kiểm tra đầu ngày, monitor public Down, monitor TLS báo còn 13 ngày và monitor backup #9 trả 503 do thiếu cả hai archive.

## Chứng chỉ đang phục vụ

| Dịch vụ | Địa chỉ kiểm tra | SAN | Hết hạn leaf (giờ Việt Nam) |
|---|---|---|---|
| Portainer | https://localhost:9446 | DNS localhost | 28/12/2026 21:28:26 |
| Piano Docker | https://localhost:9448 | DNS localhost | 28/12/2026 21:28:26 |
| HTTPS staging | https://localhost:9443 | DNS localhost | 28/12/2026 21:28:26 |
| Private preview | Relay 127.0.0.1:9445 với origin https://192.0.2.249:9444 | IP 192.0.2.249 | 28/12/2026 21:28:26 |

Đã sao lưu cặp cert/key cũ riêng trên filesystem Ubuntu, triển khai từng dịch vụ và đợi heartbeat Up mới của dịch vụ đó. Chain, SAN, fingerprint, health 200 và endpoint bảo vệ trả 401 đều đạt. Windows xác minh được cả bốn qua relay với CA tương ứng. Piano Docker phát PCM khi thử phím MIDI 60 trên trình duyệt, RMS 0.008455475365626072. Phiên thử đo tín hiệu trong Web Audio.

CA Portainer và Piano hết hạn ngày 31/12/2026 lúc 16:20:35, staging lúc 11:10:41, private lúc 11:38:59 giờ Việt Nam. Đề nghị duyệt chuyển trust trước 14/12 để có thời gian chồng lấp. CA 5 năm ngoại tuyến, leaf 90 ngày và lịch chuẩn bị CSR khi còn 30 ngày được mô tả trong [kế hoạch CA](HOMELAB_1.0_MAINTENANCE.md).

## Backup và restore vận hành

Đã kiểm dung lượng và queue trước capture. Piano được dừng riêng trong lượt 9448. Dev đã dừng sau khi laptop tắt. Wrapper chính thức thu hồi gate và phiên cũ trước capture. Cả hai lượt dùng v5, GPG AES-256, so byte ZIP sau giải mã, kiểm SHA-256 ciphertext, file riêng mode 0600, restore sang volume mới và kiểm SQLite integrity. Sau restore đã so tất cả hàng dữ liệu theo từng owner và SHA-256 từng file media với nguồn. Mỗi registry phục hồi có 0 session.

### Piano Docker

- Archive Ubuntu `/var/lib/piano-home-backups/piano/home-lab-piano-20261202T010901322020389Z.zip.gpg`.
- SHA-256 `4ef3a2c04afb45734641be65c3a45922668553086b2dc083e374d9ecbd6e3209`.
- Receipt `/var/lib/piano-home-backups/piano/home-lab-piano-20261202T010901322020389Z.verified`.
- Volume restore `piano-backup-qa-home-lab-piano-20261202T010901322020389Z`, dữ liệu nằm dưới `restored/`.
- Restore có 0 tài khoản, 0 database owner và 0 file media/transcription.

### Dev

- Archive Ubuntu `/var/lib/piano-home-backups/dev/home-lab-dev-20261202T011201858194720Z.zip.gpg`.
- SHA-256 `9f89a95a32b299608a0a4af92b3e927fbb5e7100643337596f2ed59ba70a8a37`.
- Receipt `/var/lib/piano-home-backups/dev/home-lab-dev-20261202T011201858194720Z.verified`.
- Volume restore `piano-backup-qa-home-lab-dev-20261202T011201858194720Z`, dữ liệu nằm dưới `restored/`.
- Restore có 2 tài khoản, 2 database owner và 13 file media/transcription.

Dev có 4 session trước khi wrapper thu hồi. Đối chiếu sau restore xác nhận 7 bản ghi thư viện, 2 job đã hoàn tất, 2 file MIDI, 4 JSON và 7 file media. Bảng lịch sử luyện tập có 0 hàng ở cả nguồn và đích. Lượt đối chiếu đầu tiên đếm dư hai file khóa tiến trình `inference.lock` và `.worker-live.lock`. Kiểm lại từng đường dẫn và byte dữ liệu theo owner đã đạt trước khi mở tunnel. Dữ liệu nguồn có sẵn quyết định phạm vi của phép kiểm này.

Bảng số hàng của từng loại dữ liệu có trong evidence, kể cả các bảng trống. Phép kiểm owner ở mức registry, hàng SQLite theo owner và byte nội dung. Hai volume restore được giữ lại trên laptop. Bản sao trên thiết bị lưu trữ khác còn **UNKNOWN**. Có thể sao chép ciphertext và checksum sang USB/SSD do chủ dự án chọn, giữ khóa giải mã ở vị trí riêng.

## Monitoring và vận hành

- Demo đã qua security gate mới và HTTPS health. Mở phiên demo ngày 02/12
- Trong lúc gate đang đóng, HTTPS trả 503 với dấu hiệu maintenance đúng. Kiểm tra từ phía connector ghi nhận 12 cổng trên mỗi địa chỉ trong 16 địa chỉ host đều đóng. Sau khi gate mở, HTTPS trả 200, receipt và heartbeat public cùng ghi hostname mới.
- [Kuma local](http://127.0.0.1:3001/dashboard) và [Native Auth](http://127.0.0.1:8767) cùng trả HTTP 200. Dev local 9460 và Tailscale 10446 đang pause. Node Tailscale online, Serve/Funnel trống.
- Host probe chạy bằng systemd. File push config thuộc root, mode 0600. Lệnh healthcheck cũ của container backup-health được kế thừa từ image Piano và khiến Compose báo unhealthy. Healthcheck mới gọi HTTP nội bộ của chính service. Monitor #9 giữ HTTP 60 giây, timeout 5 giây. Khi còn thiếu archive, endpoint thực trả 503. Sau restore, endpoint trả 200 và Kuma ghi ba heartbeat Up liên tiếp.
- Monitor TLS báo Down nếu một trong bốn listener bắt buộc từ chối kết nối. Dev local chỉ tham gia đo khi đang mở. Ngưỡng 14 ngày giữ nguyên. Quy trình prepare của Piano giữ cặp leaf đã gia hạn khi chạy lại.
- Đã chạy status, doctor, resource-summary, backup-plan, menu Windows mục 7, kiểm Compose, Bash, Ruff và regression cho probe, tình trạng backup và việc prepare lại sau gia hạn. Hai ZIP Windows Stable và Linux Preview.3 khớp SHA-256 gốc.

Từ PowerShell mở `deploy\homelab\scripts\home_lab.cmd`. Trong Ubuntu dùng `bash deploy/homelab/scripts/home_lab.sh status`, `doctor`, `resource-summary` hoặc `backup-plan`. Khi cần đóng riêng demo, dùng mục 9 theo [Quick Start](HOMELAB_QUICK_START.md). URL mới chỉ có hiệu lực trong phiên tunnel này.

**PENDING** cho thay CA/trust, sao lưu trên ổ độc lập và rollout Tailscale. **UNKNOWN** cho login thành công bằng tài khoản quản trị sau cutover, kiểm LAN trực tiếp của private preview và nghe loa điện thoại trên URL mới. API bảo vệ đã từ chối request guest. **FAIL đã được chấp nhận** cho nghiên cứu Phase 09B.

Checkpoint đầu ngày `5113a64` (`homelab-1.0-maintenance`). Checkpoint cuối ngày dùng tag local `homelab-1.0-maintenance-20261202`. Lệnh đối chiếu là `git show -s --oneline homelab-1.0-maintenance-20261202`.
