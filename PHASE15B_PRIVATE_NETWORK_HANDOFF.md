# Phase 15B · Private Network & Mobile Access

Bản `1.1.0-server-preview.4` của profile `server-auth-private` đã chạy trong môi trường cô lập. Caddy bind `127.0.0.1:9445` bên trong Ubuntu 24.04 WSL2. Windows truy cập được listener này qua localhost relay và xác minh được chứng chỉ IP SAN `192.0.2.249`. URL Wi-Fi dự kiến là `https://192.0.2.249:9444`. Cổng Wi-Fi chưa được mở.

## Nghiệm thu

| Gate | Trạng thái | Evidence |
|---|---|---|
| Private profile | PASS | Origin, host, cổng, bind, TLS bundle và data riêng. Cookie `__Host-piano_private`. Uvicorn dùng Unix socket mode 0700 và proof riêng. |
| Private HTTPS cô lập | PASS | IP SAN Wi-Fi qua Windows loopback và DNS SAN qua trình duyệt riêng. Chromium từ chối CA chưa tin, xác minh CA trong NSS riêng, chạy `isSecureContext` và Web Crypto SHA-256. |
| Security và hai phiên đồng thời | PASS trong môi trường cô lập | Hai owner thử và một phiên admin. Host/SNI, Origin/CSRF, forwarded header, proof, quota, rate limit, revoke, Guest và Range đã kiểm. Hai browser context cùng user thấy bài đã lưu. Owner khác có cache AI riêng. |
| Mobile viewport và emulator | PASS | Chromium desktop 390 px và Pixel 7 giả lập. Touch thực qua CDP, nhấn chords, thả, cancel, mô phỏng visibility, PCM một AudioContext, landscape/fullscreen, Auto/Falling/Wait/Game, import, AI preview, lưu và tải MIDI. |
| Windows/WSL forwarding | Localhost relay PASS. Wi-Fi portproxy NOT_STARTED | WSL chạy NAT. Listener Windows `127.0.0.1:9445` nhận HTTPS hợp lệ. TCP 9444 trên Wi-Fi chưa lắng nghe. |
| Firewall isolation | UNKNOWN | Windows profile Private tắt firewall. Chưa có IPv4 thiết bị đã xác nhận. Đọc được danh sách rule tổng hợp. Kiểm các port/address filter cần console Administrator. |
| Điện thoại thật và hai thiết bị vật lý đồng thời | NOT_TESTED | Cần Wi-Fi tin cậy, allowlist nguồn, phê duyệt cấu hình Windows và cài đúng CA trên điện thoại. |
| Docker runtime | UNKNOWN | Máy thiếu Docker Engine và socket. |
| Public deployment | NOT_STARTED | Pilot hiện chỉ chạy loopback. |

## Mạng và TLS

- Windows Wi-Fi `192.0.2.249/16`, Network Category Private. WSL eth0 `172.28.178.166/20`, NAT. Tailscale đang hoạt động. Trạng thái Private của Windows cần được bổ sung bằng xác nhận rằng mạng là mạng riêng tin cậy. Nếu không xác nhận được điều đó, pilot giữ ở loopback; phương án Tailscale cần kế hoạch ACL riêng.
- Dự kiến chuyển tiếp TCP từ đúng IP Wi-Fi:9444 tới Windows loopback:9445. Caddy ở WSL tiếp tục loopback, tránh phụ thuộc DHCP của WSL. Địa chỉ nguồn xác nhận mới được Allow; Block tường minh cho các địa chỉ còn lại trên cổng pilot. Bật firewall Private ảnh hưởng các interface thuộc profile Private, gồm Tailscale hiện tại.
- Bundle pilot riêng chứa CA và leaf IP SAN, khóa và proof mode 0600. CA fingerprint có trong [Hướng dẫn mobile](MOBILE_ACCESS_GUIDE.md). Leaf hiện tại hết hạn ngày 15/12/2026. Root CA chỉ được sao chép dưới dạng chứng chỉ công khai; Chromium nghiệm thu bằng kho NSS riêng. Không chấp nhận cảnh báo HTTPS làm bằng chứng.

## Thay đổi và vận hành

- `backend/studio/private_origin.py`, `tls_boundary.py`, `server.py`, `auth_app.py`, `app.py` và `auth_ops.py` mở profile riêng cùng kiểm tra origin từ gateway đến tenant, profile marker và thao tác operator. `deploy/Caddyfile.private` kiểm Host/SNI và chuyển qua socket. Client IP do NAT che khuất nên login dùng bucket ingress chung và bucket username.
- `scripts/private_server.sh` hỗ trợ start/stop/status/logs/TLS/boundary. `scripts/private_network.py` xem IP thay đổi, in kế hoạch đúng IP thiết bị và rollback đúng forward/rule pilot. `scripts/tls_bundle.sh` sinh SAN cho RFC 1918 IPv4 hoặc hostname cụ thể `.home.arpa`.
- `frontend/src/AccountStudio.tsx`, `account.css` và `studio.css` nhận diện profile, mở rộng vùng chạm nút chính. Hình học các phím đàn, đường xử lý pointer và số AudioContext giữ hành vi đã kiểm.
- Checkpoint local `phase15a-checkpoint` là `6b3860eb4ca2834594d22f52aa07b0e3d06e82a4`. Source ZIP đặt cạnh repo. Hai registry hiện hành đã snapshot SQLite v5 ở chế độ đọc, đều có 0 tài khoản và 0 DB owner lúc chụp. Các ZIP Windows Stable và Linux Preview.3 được kiểm lại SHA-256. Sau khi phiên làm việc bị gián đoạn, hai listener cũ vắng mặt. Preview.2 và Preview.3 được khởi động lại từ checkout và data gốc, sau đó kiểm lại health và phiên bản.

Trước khi mở pilot cần xác nhận Wi-Fi tin cậy, IPv4 của từng thiết bị được phép và quyền bật firewall Private. Sau đó in và duyệt cấu hình bằng lệnh `plan`, ghi nhận policy hiệu lực và thử trên điện thoại thật với một IP được phép và một IP ngoài danh sách. Kết quả các gate này là điều kiện nghiệm thu phần mạng di động trước Phase 15C.

[Vận hành và rollback](PRIVATE_SERVER_OPERATIONS.md) · [Hướng dẫn Android/iOS](MOBILE_ACCESS_GUIDE.md) · [Test Report](TEST_REPORT.md)
