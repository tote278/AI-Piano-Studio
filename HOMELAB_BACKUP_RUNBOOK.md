# Sao lưu và phục hồi Home Lab

| Thành phần | Nguồn, cơ chế sao lưu | Kiểm tra phục hồi |
|---|---|---|
| Git và cấu hình | Tag local cùng ZIP mã nguồn đặt cạnh repo. Compose và wrapper nằm trong Git. | Mở ZIP ở thư mục mới, kiểm CRC, SHA-256 và đối chiếu tag. |
| Piano Docker, SQLite và media | Dừng riêng project Piano trong cửa sổ bảo trì, dùng `lab.sh backup <tên-mới>.zip` rồi khởi động Piano lại. ZIP v5 chứa dữ liệu tenant và hash mật khẩu. | `lab.sh restore <tên>.zip piano-homelab-restore-<tên-mới>`; khởi động project thử ở cổng loopback riêng, đối chiếu MIDI/media, owner và cookie cũ. |
| Piano native | Dùng công cụ backup đúng profile và đúng thư mục dữ liệu đã chọn. | Restore vào thư mục trống rồi kiểm SQLite, login và tenant theo [quy trình DR](DISASTER_RECOVERY.md). |
| Dev public | Khi được duyệt downtime, **Pause monitor public**, đóng ingress bằng wrapper dev, dừng dev rồi `sudo python3 deploy/homelab/dev/dev.py backup <tên>.zip`. | Restore v5 trong môi trường thử tách biệt. Mở lại demo cần xác nhận operator, security gate mới và receipt mới. |
| Portainer | `python3 deploy/homelab/scripts/portainer_audit.py` gọi API backup có mã hóa sau khi admin nhập xác thực tại terminal. | Khi cần diễn tập dùng instance Portainer mới, cùng phiên bản, volume trống và cổng loopback khác. Đối chiếu archive và key cùng basename trong hai thư mục riêng. [Hướng dẫn](PORTAINER_GUIDE.md) |
| Kuma | Archive nguội toàn bộ volume, mã hóa GPG AES-256 có kiểm tra toàn vẹn. Chỉ dừng Kuma trong lúc đọc volume. | Khôi phục sang thư mục Linux mới, kiểm toàn bộ SQLite, số monitor, heartbeat, user. |
| CA, TLS key, thông tin operator | Các bundle dưới state riêng của stack, state root dev, dữ liệu đăng nhập demo nằm ngoài source. Sao lưu private key, token và archive có dữ liệu riêng bằng kho mã hóa của chủ dự án. | Khôi phục trong thư mục riêng, xác minh quyền truy cập, SAN, chain, expiry và kết nối đúng hostname. |
| Token probe | `/var/lib/piano-monitoring/push.json` thuộc root, mode 0600. Có thể tái lập sau restore bằng `configure-monitoring` với phiên admin chính chủ. | Xác nhận heartbeat mới đến đúng monitor. |

## Backup production Dev từ Control Center

1. Xác nhận giờ bảo trì và việc mở phiên public mới với chủ dự án. Dự kiến gián đoạn 2–5 phút nếu queue rỗng và Cloudflare cấp lại URL bình thường. Hoãn cửa sổ nếu còn tác vụ AI. Đối chiếu dung lượng Ubuntu bằng `df -h /var/lib`.
2. Trong cửa sổ đã duyệt, dùng **Đóng demo public**, sau đó **Sao lưu → Sao lưu Studio Dev**. Unit đóng Dev kiểm queue trước và sau khi ngắt ingress và dừng đúng project Dev. Unit backup từ chối chạy nếu Studio, Caddy hoặc connector còn chạy. Các lệnh cho cùng quy trình, dùng từ Ubuntu:

   ```bash
   sudo -n /usr/bin/systemctl start totet-control-close-demo.service
   sudo -n /usr/bin/systemctl start totet-control-backup-dev.service
   python3 -IB deploy/homelab/control/host.py status
   ```

3. Đối chiếu thời điểm receipt mới trong Control Center. Trong phiên quản trị cục bộ, kiểm tệp `.zip.gpg`, `.zip.gpg.sha256` và `.verified` cùng basename tại `/var/lib/piano-home-backups/dev`. Chạy `sha256sum -c` trên tệp checksum. Receipt chỉ sinh sau khi giải mã, đối chiếu byte, restore bằng image đúng profile vào volume riêng và kiểm SQLite. Khi xác nhận phạm vi dữ liệu, chỉ báo số tài khoản, thư viện owner, bản nhạc và mục cộng đồng. Archive chứa registry v5 gồm bảng cộng đồng và dữ liệu từng owner, gồm SQLite, media và kết quả AI được hỗ trợ. Phiên đăng nhập cũ bị thu hồi trong bản restore.
4. Theo phê duyệt đã ghi, chọn **Mở demo public**, chờ security gate và kiểm URL mới, HTTPS trang chủ, health và heartbeat Kuma. Nếu gặp HTTP 429, Control Center đặt thời gian chờ 120 giây. Giữ archive, khóa, môi trường thử và dữ liệu đang chạy ở đúng các vị trí Linux hiện hành. [Control Center](HOMELAB_CONTROL_CENTER_HANDOFF.md) · [Tình trạng nghiệm thu](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành)

## Quy trình Kuma

Đối với backup vận hành Piano Docker và Dev, dùng `home_lab.sh backup-piano` hoặc `home_lab.sh backup-dev` sau khi dừng đúng project trong cửa sổ đã duyệt. Hai lệnh dùng backup v5, mã hóa và kiểm restore trong thư mục QA trước khi ghi receipt cho monitor backup. Archive, SHA-256 và khóa nằm trong state WSL riêng. [Trình tự và downtime dự kiến](HOMELAB_1.0_MAINTENANCE.md)

Từ repo trong Ubuntu, chạy `bash deploy/homelab/scripts/home_lab.sh backup-monitoring`. Wrapper dùng lock, dừng riêng Kuma nếu đang chạy, tạo archive trong `/var/lib/piano-monitoring/backups`, in SHA-256 và khởi chạy lại theo trạng thái ban đầu. Tệp có đuôi `.partial` là lượt ghi chưa hoàn tất. Khóa giải mã nằm tại `/var/lib/piano-monitoring/keys/backup.key`. Sao chép khóa sang nơi bảo quản riêng khi mang archive ra ngoài máy. Bản giữ trên cùng ổ đĩa chỉ phục vụ khôi phục local.

Dùng tên archive vừa in với `bash deploy/homelab/scripts/home_lab.sh restore-monitoring-qa <tên>.tar.gpg`. Mỗi lượt giải mã vào một thư mục mode 0700 mới dưới `/var/lib/piano-monitoring/restore-qa`. So SHA-256 với biên bản lúc tạo. Sau thông báo SQLite integrity OK, so số monitor và heartbeat với bản ghi trước backup. Khi cần phục hồi để vận hành, cấp một volume mới, nhập nội dung thư mục đã xác minh với quyền sở hữu phù hợp cho image ghim và kiểm bằng project/cổng local riêng. Giữ volume ban đầu để rollback cho tới khi duyệt chuyển đổi. Mỗi lần dựng lại host cần phục hồi CA công khai dùng bởi probe.

Backup v5 tạo ZIP tại state Ubuntu riêng. Trước khi đưa ZIP chứa dữ liệu người dùng ra ngoài state này, mã hóa bằng `gpg --symmetric --cipher-algo AES256 <archive.zip>`, nhập passphrase qua pinentry và thử giải mã ở thư mục riêng. Lưu khóa tách khỏi bản archive. Kiểm ngày backup và diễn tập theo lịch vận hành do chủ dự án chọn. Phase 15C.4 chỉ thực hiện các lần backup thủ công đã ghi evidence. [Các lệnh Piano](HOMELAB_OPERATIONS.md)
