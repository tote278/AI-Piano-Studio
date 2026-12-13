# TOTET Home Lab Control Center

Bản cài 03/12/2026 thêm thời gian chờ 120 giây và nút thử lại sau HTTP 429. Shortcut Desktop dùng EXE cập nhật tại đường dẫn bàn giao. [Kiểm thử và rollback Phase 16.1](PHASE16_1_MUSIC_HUB_HANDOFF.md)

Bản Control Center cập nhật lần bảo trì sau `f7351f4` hiển thị ngày giờ theo `dd/MM/yyyy, HH:mm:ss` tại trạng thái, hạn TLS, receipt backup và mốc nhật ký do ứng dụng thêm. EXE đang chạy tại shortcut cũ. SHA-256 `a81c29060f6ce080e5c89fbac21b422430ce79d371afbcf172ddf522aa613657`. Bản trước được lưu tại `.release-build/phase161-maint-before-desktop`.

## Mở và vận hành

Bấm **TOTET Home Lab** trên Desktop. EXE chạy bằng tài khoản Windows hiện hành, mở Ubuntu-24.04 và dùng launcher local để khởi động Docker, Portainer, Piano, Kuma, host probe và các native preview còn thiếu. Dashboard tự cập nhật mỗi phút. Nút **Kiểm tra** đo lại ngay. Hãy xem **Nhật ký** khi một bước báo lỗi.

EXE nằm tại `release/HomeLab/TOTET Home Lab/TOTET Home Lab.exe`. Thư mục `_internal` bên cạnh chứa Python và Qt. Chạy tại vị trí đã bàn giao trong checkout để tìm đúng wrapper và trust bundle. Shortcut cũ trên Desktop hiện trỏ vào EXE. Menu cứu hộ vẫn ở `deploy/homelab/scripts/home_lab.cmd`.

- **Đóng cửa sổ** thu xuống khay. Bấm biểu tượng TOTET trong khay để mở lại. Menu chuột phải có lệnh **Thoát ứng dụng**. Connector do systemd quản lý. Một tiến trình WSL chạy nền bằng quyền operator giữ phiên sống khi Home Lab đang phục vụ.
- **Tắt an toàn** đóng Dev và các dịch vụ Home Lab sau khi kiểm queue AI. Các dự án khác có thể tiếp tục dùng Docker Engine. **Khởi động hệ thống** phục hồi phần local. Chọn một hàng dịch vụ để **Khởi động lại mục đã chọn**.
- **Mở demo public** dùng lại URL đã xác minh nếu còn hiệu lực. Phiên mới cần xác nhận trên GUI, sau đó wrapper chạy security gate. Bảng demo hiển thị URL sau khi xác minh receipt, HTTPS, health và trang chủ. Sao chép hoặc quét QR tại đây. Nếu gate lỗi, xem Nhật ký. Đóng demo sẽ làm URL hết hiệu lực. Khi đóng có chủ đích dài ngày, pause monitor public trong Kuma và resume khi dùng lại.
- **Sao lưu** hiển thị thời điểm receipt Piano và Dev. Piano Docker tạm ngừng trong khi backup v5, mã hóa và restore thử, rồi khôi phục các container đã chạy. Với Dev, đóng ingress trước trong cửa sổ riêng. Việc mở lại public cần xác nhận. Xem [runbook backup](HOMELAB_BACKUP_RUNBOOK.md).
- **Cài đặt** cho phép đăng ký EXE vào Run của tài khoản Windows và chọn thu xuống khay khi đăng nhập. Mặc định tắt. Khi bật, lúc đăng nhập chỉ khởi động local.

## Kiểm tra nhanh và xử lý 429

- **Kiểm tra** làm mới trạng thái. Nếu demo còn phục vụ, bấm URL hoặc sao chép từ dashboard. Chỉ chia sẻ URL đang có receipt qua HTTPS và đúng heartbeat Kuma.
- Sau 429 lúc cấp Quick Tunnel, nút **Mở demo public** đếm ngược 120 giây rồi đổi thành **Thử mở lại demo**. Thời hạn chờ còn hiệu lực sau khi đóng và mở lại EXE. Khay hệ thống áp dụng cùng thời hạn. Bấm thử lại một lần và xác nhận phiên mới khi cần.
- Khi gặp 429 thật, ghi giờ Việt Nam, ảnh thông báo và trạng thái nút ngay sau lỗi. Đối chiếu `journalctl -b -u totet-homelab-public.service` cho đúng thời điểm. Sau 120 giây, ghi nút đã bật lại và kết quả một lần thử có xác nhận. Số 429 từ một request trên website khác với 429 lúc connector đăng ký. Trạng thái kiểm thử live xem ở biên bản chốt Phase 16.1. [Nghiệm thu](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành)

## Nguồn trạng thái và quyền

Mức dùng CPU, RAM và hệ thống tệp gốc lấy từ Ubuntu WSL. Số container lấy từ Docker Engine, gồm cả project khác. Trạng thái dịch vụ, receipt public, health và số monitor lấy từ snapshot của launcher root. Hạn TLS lấy qua handshake từng listener với đúng CA và hostname. Các snapshot không đọc được hoặc phép đo lỗi hiển thị chưa rõ hoặc lỗi. Bảng public đọc heartbeat thật của Kuma. Đường quản trị Tailscale vẫn chờ duyệt riêng.

Tài khoản Ubuntu dùng bốn quyền cũ và tám lệnh cố định mới. Mỗi lệnh mới chỉ được gọi `sudo -n /usr/bin/systemctl start` cho đúng một unit `totet-control-<tên>.service`. Các tên là `metrics`, `stop`, `close-demo`, `restart-piano`, `restart-kuma`, `restart-portainer`, `backup-piano`, `backup-dev`. Unit nằm dưới /etc/systemd/system, root sở hữu. Script đặc quyền chạy từ /opt/totet-homelab. Các native wrapper trong checkout chạy bằng user thường. GUI dùng worker và tiến trình nền ẩn cửa sổ.

Snapshot core hiện hành thuộc checkpoint 61f785c. Mã bảo trì Linux đã cài từ d71bb36. Để cài lại phần mở rộng trên máy này, quản trị viên rà soát bản Git đã commit và chạy từ repo trong terminal Ubuntu:

```bash
revision=$(git rev-parse d71bb36)
sudo /usr/bin/bash deploy/homelab/control/install.sh "$revision"
```

Để build EXE và cập nhật shortcut, thoát GUI qua khay rồi chạy từ PowerShell trong repo:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy/homelab/control/build.ps1
```

Lệnh trên dùng chính sách cho tiến trình build. Bản phát hành chạy trực tiếp từ shortcut. Để quay lại CMD, tắt khởi động cùng Windows trong Cài đặt, thoát GUI và trỏ lại shortcut tới home_lab.cmd. Nếu thu hồi quyền bảo trì, quản trị viên gỡ riêng /etc/sudoers.d/totet-control-center, kiểm visudo -c, gỡ tám unit liệt kê ở trên rồi daemon-reload sau khi các thao tác đang chạy hoàn tất.

## Nghiệm thu trên laptop ngày 02/12/2026

| Phạm vi | Kết quả |
|---|---|
| EXE, shortcut, mở lần hai, khay | **PASS**. Hai lần gọi shortcut còn một GUI. Đóng cửa sổ ẩn GUI, kích hoạt từ khay mở lại. Đã gọi Thoát ứng dụng trong menu khay. |
| Tiến trình và health | **PASS**. Khởi động local từ trạng thái các stack đã dừng phục hồi sáu listener. Lượt mở lại trên hệ thống đang chạy giữ nguyên 15 PID trong nhóm Docker, container shim, Portainer, Caddy và cloudflared được lấy mẫu. |
| Giao diện khi đang đo | **PASS**. Đổi trang được trong lúc worker chạy, EXE phản hồi. Hoạt động thường ngày dùng sudo -n. EXE loại windowed, các tiến trình WSL nền chạy ẩn. |
| Tắt an toàn | **PASS** cho các stack Home Lab trên máy này. Đã dừng sáu listener, Docker giữ cùng PID trong lượt tắt. **UNKNOWN** cho workload đang phục vụ của một chủ dự án khác, do chưa có phép đo chức năng của workload đó trong lượt tắt. |
| Public | **PASS**. Đóng demo cũ, xác nhận mở từ GUI, nhận receipt mới sau gate. Trang chủ qua external navigation trả HTML 200, health ok. QR giải mã và clipboard cùng URL. Sau khi thoát GUI, tiến trình keeper vẫn hoạt động và public unit giữ PID 3022. |
| Health cuối và TLS | **PASS** tại lần đo. Kuma 8 Up, 0 Down, 2 Paused, heartbeat đúng hostname. Portainer, Piano và ba native preview đều Up. Bốn leaf 9446, 9448, 9443 và 9445 hết hạn 28/12/2026 lúc 21:28 giờ Việt Nam. |
| Restart và backup | **PASS** restart riêng Piano Docker và kiểm health. Backup Piano qua GUI ngày 02/12 lúc 19:32, ghi archive `/var/lib/piano-home-backups/piano/home-lab-piano-20261202T123204964862979Z.zip.gpg`. Wrapper xác minh checksum, giải mã, restore sang volume QA và ghi receipt. Dev có receipt lúc 08:12. **UNKNOWN** cho việc tạo archive Dev mới từ GUI trong đợt này. |
| WSL đang tắt, đăng nhập Windows | **UNKNOWN** cho thử nghiệm end-to-end từ distro đang dừng và sau đăng xuất/đăng nhập thật. Việc ép dừng distro sẽ gián đoạn phiên public. Đã thử bật/tắt giá trị Run trong khóa registry kiểm thử tách riêng. Cấu hình đăng nhập thật vẫn tắt. |
| Quyền và hồi quy | **PASS**. Snapshot root 0700, sudoers root 0440, unit root 0644. Lệnh sudo tùy ý bị từ chối khi bỏ cache. Năm test Control Center và năm test public navigation/auth đạt. Ruff, kiểm kiểu Windows/Linux có kiểm thân hàm, bash syntax và build EXE đạt. |

[Ảnh cửa sổ EXE đang chạy](tests/homelab-control-center.png). Checkpoint bàn giao có tag `homelab-control-center-20261202`. Build dùng PySide6 6.11.2, PyInstaller 6.22.3 và qrcode 8.2. Các artifact trong release nằm ngoài Git theo quy ước của repo.
SHA-256 của EXE bàn giao: 01738963AA2366EC042F6E3DA36787804DB1B402940DD522E637C526313615E6.
