# Bắt đầu vận hành Home Lab

**Mở Home Lab từ Windows.** Bấm biểu tượng **TOTET Home Lab** trên Desktop để mở Control Center. Ứng dụng khởi động các dịch vụ local còn thiếu, đo health và hiển thị URL demo hiện hành. Nút đóng cửa sổ thu ứng dụng xuống khay. Chọn **Tắt máy chủ an toàn** trong khay khi muốn dừng dịch vụ. CMD bên dưới dùng để cứu hộ. [Hướng dẫn GUI và kết quả kiểm thử](HOMELAB_CONTROL_CENTER_HANDOFF.md)


## Mở Studio Phase 16.1

1. Bấm **TOTET Home Lab** trên Desktop rồi **Kiểm tra**. Đọc URL ở khu vực demo khi trạng thái hợp lệ. Nút **Mở demo public** mở lại phiên đã có receipt.
2. Trong Studio, đăng nhập rồi vào **Thư viện → Khám phá** để nghe, tải MIDI hoặc chọn **Mở bằng → MIDI Editor**.
3. Nếu Cloudflare giới hạn cấp URL, đợi đếm ngược 120 giây rồi dùng **Thử mở lại demo**. Đối chiếu **Nhật ký** nếu lần thử vẫn lỗi.
4. Sao lưu production dùng **Đóng demo public → Sao lưu → Sao lưu Studio Dev** trong cửa sổ được duyệt. URL hiện tại hết hiệu lực sau khi đóng và lần mở lại phải qua gate. [Quy trình backup](HOMELAB_BACKUP_RUNBOOK.md#backup-production-dev-từ-control-center) · [Biên bản chốt](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành)

## Launcher một lần bấm

Mở **TOTET Home Lab** trên Desktop, hoặc chạy `& .\deploy\homelab\scripts\home_lab.cmd` trong PowerShell. Launcher mở Ubuntu-24.04, bảo đảm Docker và ba stack local sẵn sàng, mở các preview đang thiếu bằng tài khoản Ubuntu thường rồi in health và bảng đếm monitor Kuma. Chọn giao diện cần mở trong menu. `--start` chạy cùng luồng và thoát sau khi in trạng thái. `--status` chỉ kiểm trạng thái.

Mục **Mở demo public qua security gate** yêu cầu một xác nhận Y trên menu. Nếu URL hiện hành đạt HTTPS, health và trang chủ, launcher hiển thị lại URL đó. Phiên mới chạy trong unit systemd sau khi chủ động chọn. Giữ cửa sổ launcher mở trong lúc chia sẻ demo để duy trì phiên WSL. Sau khi kết thúc demo, Pause monitor public trên Kuma nếu đây là downtime đã định, rồi dùng menu ở cửa sổ khác để chọn **Đóng demo public**. Khi mở phiên mới, Resume monitor public nếu đang Pause. Launcher hiển thị khi Kuma có heartbeat thật mang đúng hostname hiện hành.

Thiết lập quyền lần đầu từ checkout đã kiểm duyệt và đã commit. Lệnh sau yêu cầu chủ máy nhập mật khẩu trực tiếp tại terminal Ubuntu.

```bash
sudo /usr/bin/bash deploy/homelab/launcher/install.sh
```

Installer chụp các file Git và bản sao chứng chỉ leaf đang dùng vào `/opt/totet-homelab`. Quy tắc sudoers chỉ khớp bốn lệnh `/usr/bin/systemctl start totet-homelab-{core,status,public,close}.service` riêng lẻ. Unit core gọi probe khi thiếu. Mỗi lần đổi cấu hình Docker, Caddy, proof hoặc TLS, người quản trị rà lại và cập nhật snapshot root trong cửa sổ bảo trì. Giữ cùng proof với container Studio và kiểm leaf với trust tương ứng. Các mục tài nguyên, log chuyên sâu và backup dùng quy trình quản trị hiện hành.

Khi cần tháo quyền launcher, xóa đúng `/etc/sudoers.d/totet-homelab` bằng phiên quản trị rồi chạy `visudo -c`. Đóng phiên public của launcher bằng quy trình Dev trước khi gỡ unit. Dừng riêng `totet-homelab-probe.service` nếu đã sử dụng, xóa năm file unit `totet-homelab-{core,status,probe,public,close}.service` đã cài rồi chạy `systemctl daemon-reload`. Giữ snapshot cho tới khi xác minh các container đã chuyển về bind mount theo runbook cũ. Xóa shortcut Desktop khi ngừng dùng menu launcher.

Sau khi bật lại laptop, vào Ubuntu-24.04 và chạy `status`. Nếu host probe đang inactive, chạy `bash "$lab" start-monitoring` sau khi đặt biến `lab` như bên dưới. Kiểm `sudo python3 deploy/homelab/dev/dev.py status` để biết profile Dev đang chạy. Mỗi lần mở Quick Tunnel cần duyệt và cấp hostname mới. [URL và các lần restore đã kiểm ngày 02/12](HOMELAB_MAINTENANCE_2026-12-02.md)

Từ PowerShell ở repo, chạy `& .\deploy\homelab\scripts\home_lab.cmd` để mở menu. Menu dùng Windows Command Prompt và hoạt động với chính sách PowerShell hiện hành. Các mục demo gọi wrapper tương tác trong Ubuntu. Khi đóng public, Pause monitor Quick Tunnel trước. [Nghiệm thu 1.0 và các URL](HOMELAB_1.0_FINAL_ACCEPTANCE.md)

Từ PowerShell ở thư mục dự án, chạy `wsl -d Ubuntu-24.04`. Trong Ubuntu, chuyển đến thư mục chứa Compose rồi dùng các lệnh sau.

```bash
cd '/mnt/d/work/AI-Piano-Studio'
lab=deploy/homelab/scripts/home_lab.sh
bash "$lab" status
bash "$lab" doctor
bash "$lab" resource-summary
```

Mở [Kuma trên laptop](http://127.0.0.1:3001/dashboard) để xem heartbeat, thời gian phản hồi và các lần mất/phục hồi. [Portainer local](https://localhost:9446) quản lý container. Đàn Docker có tại [Piano Studio local](https://localhost:9448). Dùng CA đã tin cậy cho từng cổng HTTPS.

| Việc cần làm | Lệnh trong Ubuntu |
|---|---|
| Mở quản trị hoặc đàn local | `bash "$lab" start-management` hoặc `bash "$lab" start-piano` |
| Khởi chạy Kuma và host probe sau khi WSL khởi động | `bash "$lab" start-monitoring` |
| Xem log | `bash "$lab" logs` và `journalctl -u piano-kuma-probe -n 30` |
| Dừng riêng monitoring | `bash "$lab" stop-monitoring` |
| Xem kế hoạch backup | `bash "$lab" backup-plan` |
| Sao lưu Kuma, có gián đoạn ngắn riêng dashboard | `bash "$lab" backup-monitoring` |
| Khôi phục thử vào thư mục mới | `bash "$lab" restore-monitoring-qa TÊN_ARCHIVE.tar.gpg` |

**Lần đầu hoặc khi dựng lại host probe.** Tạo tài khoản trên giao diện local. Chạy `bash "$lab" configure-monitoring` trong terminal của tài khoản Ubuntu vận hành. Đăng nhập tại cửa sổ Chromium vừa mở, nhập sudo tại terminal nếu được hỏi. Công cụ tạo các monitor còn thiếu, giữ trạng thái pause hiện có và ghi token vào file Linux chỉ root đọc được. Chạy `start-monitoring` sau đó. Khi đổi CA, cập nhật bản CA công khai đúng nguồn rồi chạy lại `start-monitoring` để nạp lại trust cho probe.

**Khi chuyển profile dev.** Pause monitor của profile sắp đóng trên dashboard trước lệnh stop. Sau khi mở local, kiểm health 9460 rồi Resume monitor local. Khi mở public, chỉ Resume monitor Quick Tunnel sau khi `dev.py enable-public` đã hoàn tất gate và health thật trên URL mới. Probe đọc lại receipt mỗi lần đo. Nếu URL mất ngoài kế hoạch, giữ monitor active để Kuma ghi incident, kiểm `sudo python3 deploy/homelab/dev/dev.py status` rồi quyết định có mở phiên mới hay không. [Runbook tunnel](DEV_TUNNEL_GUIDE.md)

**Khi nhận cảnh báo.** Mở monitor để xem nguyên nhân và thời điểm, so với `doctor`. Monitor TLS cảnh báo trước 14 ngày. Monitor backup hiện có kiểm archive Kuma và backup đã restore thử của Piano Docker và Dev trong 7 ngày. Xem ngày tạo từng archive qua `resource-summary`. Kênh hiện hành là dashboard. Laptop tắt hoặc ngủ sẽ ngừng cả dịch vụ lẫn khả năng phát cảnh báo của Kuma. [Cửa sổ TLS và backup](HOMELAB_1.0_MAINTENANCE.md)
