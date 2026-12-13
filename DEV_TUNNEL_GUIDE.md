# Vận hành Piano Studio Dev qua Cloudflare Quick Tunnel

Chạy các lệnh dưới đây trong Ubuntu 24.04 WSL2 tại thư mục repo. Compose project là **piano-studio-dev**. Registry, media, AI result và history nằm trong volume **piano-studio-dev_studio_dev_data**. Chỉ dùng tệp và tài khoản dành cho demo. Backup dev lưu dưới thư mục Linux riêng **/var/lib/piano-studio-dev/backups**.

| Lệnh | Tác dụng |
|---|---|
| `sudo python3 deploy/homelab/dev/dev.py build` | Build image dev từ Dockerfile hiện có, dùng lại model Basic Pitch ONNX CPU. Pull và kiểm CLI cloudflared đã ghim. |
| `sudo python3 deploy/homelab/dev/dev.py start` | Mở `https://localhost:9460` trên loopback. Gateway local dùng CA riêng. |
| `sudo python3 deploy/homelab/dev/dev.py trust-file` | Xuất CA công khai của loopback để dùng với `curl --cacert` hoặc profile trình duyệt thử nghiệm. |
| `sudo python3 deploy/homelab/dev/dev.py status` | Xem đúng project, listener, origin thực tế, trạng thái connector, Studio và khả năng chạy Basic Pitch. |
| `sudo python3 deploy/homelab/dev/dev.py logs` | Đọc tối đa 80 dòng mỗi service của project. |
| `sudo python3 deploy/homelab/dev/dev.py verify-network` | Kiểm TCP tới gateway Docker, địa chỉ WSL, Windows relay và cổng quản trị đã biết. Connector chỉ ở trạng thái Created. |
| `sudo python3 deploy/homelab/dev/dev.py create-demo` | Dừng phần dev, yêu cầu nhập tài khoản và mật khẩu qua terminal, tạo role user trong registry dev. Dùng `start` để mở lại loopback. |
| `sudo python3 deploy/homelab/dev/dev.py backup demo-20261201.zip` | Đóng ingress trước, tạo bản ZIP v5 nhất quán, in SHA-256. Giữ site dừng đến khi operator chạy `start` hoặc duyệt phát hành lại. |
| `sudo python3 deploy/homelab/dev/dev.py enable-public` | Sau khi chủ dự án duyệt và kiểm thử cô lập đạt, nhập đúng `OPEN PIANO DEMO`. Giữ terminal này mở để theo dõi connector. |
| `sudo python3 deploy/homelab/dev/dev.py stop` | Đóng ingress, dừng riêng project dev, thu hồi phiên dev và giữ các volume. |

Thông tin đăng nhập của hai tài khoản demo đã cấp nằm ở `~/.local/share/ai-piano-studio-phase15c3/demo-access.json` trên Ubuntu của operator, quyền 0600. Đọc trong terminal khi cần.

## Vận hành Phase 16.1

Lấy URL tại **TOTET Home Lab → Kiểm tra**. Control Center ưu tiên receipt đang hợp lệ. Khi 429 xuất hiện trong lúc đăng ký connector, ứng dụng hiển thị nguyên nhân và đợi 120 giây trước khi cho thử lại. Nếu đóng riêng Dev để backup, ghi lại receipt archive rồi chỉ mở phiên mới theo phê duyệt. [Biên bản và hướng dẫn khôi phục](PHASE16_1_MUSIC_HUB_HANDOFF.md#chốt-vận-hành)

## Rollout đã duyệt

1. Tạo tài khoản demo tương ứng với người thử bằng CLI. Nhập mật khẩu trực tiếp tại terminal. Chuẩn bị WAV, MP3 và MIDI dành riêng cho demo.
2. Chạy `enable-public` và xác nhận. Gateway trả 503 maintenance trong lúc cloudflared đăng ký một hostname ngẫu nhiên. Script lấy URL từ log của chính container, xác minh HTTPS công khai bằng CA mặc định và chỉ cài exact Host/Origin vừa nhận.
3. Kiểm network từ namespace connector thật và kiểm gateway qua Unix socket probe riêng. Site tiếp tục trả 503 cho đến khi các gate đạt. Nếu có lỗi, script đóng ingress, dừng project dev và thu hồi phiên.
4. Chia sẻ URL vừa in. Thử từ trình duyệt ngoài laptop và điện thoại 4G/5G. Kiểm HTTPS, piano, chạm, MIDI, Auto/Falling/Wait/Game, đăng nhập, WAV/MP3, inference, editor, arrangement, tải MIDI, hai owner và revoke.
5. Ghi `CF-Cache-Status` nếu có trên JS/CSS, sample, media owner và export. Ghi thời gian API, upload và queue/inference riêng với số đo PCM.
6. Kết thúc bằng Ctrl+C hoặc `stop` trong terminal khác. Xác minh URL cũ mất truy cập và thử `start` để quay về loopback. Muốn mở URL mới cần chạy lại quy trình duyệt.

Cloudflare công bố giới hạn Quick Tunnel 200 request đang xử lý, HTTP 429 khi vượt giới hạn và thiếu SSE. Trang dùng polling cho job. Cloudflare công bố mức upload Free 100 MB, lỗi 413 khi vượt giới hạn và timeout phía proxy đọc 125 giây, ghi 30 giây với HTTP 524. Mức 64 MiB của Studio phù hợp giới hạn dung lượng công bố. Tốc độ upload thực tế và giới hạn qua Quick Tunnel vẫn cần đo sau khi được duyệt. [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) · [413](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/4xx-client-error/error-413/) · [Connection limits](https://developers.cloudflare.com/fundamentals/reference/connection-limits/)
