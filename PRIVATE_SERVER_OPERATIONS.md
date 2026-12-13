# Vận hành server-auth-private

Server pilot dùng cùng Basic Pitch ONNX CPU đã khóa. Caddy nhận HTTPS, Uvicorn lắng nghe trên Unix socket trong thư mục mode 0700. Backend đòi Host chính xác và proxy proof riêng. Chỉ sau xác minh backend mới thiết lập HTTPS cho policy Origin/CSRF và cookie `__Host-piano_private`. Registry, TLS bundle, IPC và cổng của pilot tách khỏi Preview.2 và Preview.3. Đăng ký đóng.

## Instance đã chuẩn bị

Chạy từ checkout Phase 15B đã có `dist/`. Trên laptop này checkout thử nằm tại `.release-build/phase15b-work` trong repo.

```bash
export PIANO_SERVER_HOME="$HOME/.local/share/ai-piano-studio-phase15b"
export PIANO_PROFILE=server-auth-private
export PIANO_STUDIO_DATA="$PIANO_SERVER_HOME/data"
export PIANO_TLS_BUNDLE="$PIANO_SERVER_HOME/tls-lan"
export PIANO_TLS_ORIGIN=https://192.0.2.249:9444
export PIANO_PRIVATE_BIND=127.0.0.1
export PIANO_PRIVATE_PORT=9445
bash scripts/private_server.sh status
bash scripts/private_server.sh tls
bash scripts/private_server.sh boundary
```

`start` chạy nền, `logs` theo dõi log, `stop` đóng đúng instance này. `status` và `tls` kiểm TLS theo CA và SAN của public origin qua địa chỉ Caddy thực. `boundary` còn đối chiếu listener và Unix socket. Muốn tạo admin, dừng pilot, chạy `bash scripts/auth_admin.sh create-admin` tương tác rồi start. Wi-Fi pilot dùng cùng một bucket giới hạn login ở ingress và bucket riêng theo username. Portproxy không cung cấp danh tính IP đã xác minh cho backend. Client tự gửi `X-Forwarded-For` không thay đổi bucket.

Kiểm IP và cổng tại Windows từ thư mục repo. Hai IP lúc khảo sát là Windows Wi-Fi `192.0.2.249/16` và WSL eth0 `172.28.178.166/20`. WSL NAT có localhost relay. Portproxy dự kiến đích là Windows `127.0.0.1:9445`, qua relay tới Caddy WSL. Nhờ đó không cần cho Caddy bind WSL eth0 hoặc lưu một IP WSL có thể đổi.

```powershell
.venv\Scripts\python.exe scripts/private_network.py check --laptop 192.0.2.249
```

## Lập kế hoạch Windows sau khi có IP điện thoại

Hiện profile firewall Private đang tắt. Bật profile ảnh hưởng các kết nối gắn nhãn Private, kể cả Tailscale trên laptop. Đây là thay đổi cần phê duyệt riêng. Wi-Fi gắn nhãn Private vẫn cần chủ dự án xác nhận là mạng tin cậy. Pilot chưa áp dụng firewall hoặc portproxy.

Chạy `plan` với từng IPv4 đã xác nhận. Script chỉ đọc trạng thái hiện hành rồi in lệnh chính xác, gồm tên rule, phạm vi địa chỉ thiết bị, lệnh forward và rollback.

```powershell
.venv\Scripts\python.exe scripts/private_network.py plan --laptop 192.0.2.249 --device <IPv4-thiết-bị>
```

Kế hoạch NAT dự kiến dùng một rule Allow TCP cho đúng IPv4 thiết bị và một rule Block TCP cho các khoảng IPv4 còn lại, cả hai gắn Private, interface Wi-Fi, local IP `192.0.2.249`, port `9444`. Sau phê duyệt và audit policy hiệu lực trong PowerShell Administrator, áp dụng firewall trước. Xác minh các rule đang hoạt động rồi mới áp dụng forward cuối cùng.

```powershell
netsh interface portproxy add v4tov4 listenaddress=192.0.2.249 listenport=9444 connectaddress=127.0.0.1 connectport=9445 protocol=tcp
```

Phải kiểm lại từ thiết bị được phép và từ IPv4 ngoài danh sách. Caddy tại WSL chỉ bind loopback, và backend vẫn qua Unix socket. Nếu NAT loopback target không chạy qua portproxy sau khi thử, rollback pilot và đánh giá đích WSL IP bằng một kế hoạch mới. Phương án đích WSL IP sẽ cần giới hạn cả luồng trực tiếp tới NIC WSL. Nếu chuyển mirrored trong một phase khác, kiểm Windows Firewall và Hyper-V Firewall, dùng bind một địa chỉ đã phê duyệt. [Microsoft WSL networking](https://learn.microsoft.com/windows/wsl/networking) · [Windows portproxy](https://learn.microsoft.com/windows-server/networking/technologies/netsh/netsh-interface-portproxy) · [Windows firewall rule](https://learn.microsoft.com/powershell/module/netsecurity/new-netfirewallrule?view=windowsserver2025-ps)

## Rollback

Sau khi được duyệt, dùng PowerShell Administrator. Script xóa cặp forward của pilot và đúng hai tên rule. Nếu phát hiện đích forwarding khác, script giữ nguyên cấu hình để operator kiểm tra. Dùng IP trong kế hoạch đã áp dụng, kể cả khi IP Wi-Fi hiện tại đã đổi.

```powershell
.venv\Scripts\python.exe scripts/private_network.py rollback --laptop 192.0.2.249 --lan-port 9444 --caddy-port 9445
```

Kiểm lại bằng `check`, thử cổng đã đóng từ điện thoại, sau đó dừng pilot bằng `scripts/private_server.sh stop`. Nếu đã thay trạng thái firewall Private, chỉ phục hồi trạng thái đó theo phê duyệt riêng của chủ máy sau khi pilot đóng.

## Khi IP hoặc CA đổi

Dừng đúng instance. Tạo TLS bundle mới trong thư mục chưa tồn tại bằng `bash scripts/tls_bundle.sh /đường/dẫn/tls-mới IPv4-WiFi-mới` hoặc hostname chính xác thuộc `.home.arpa` có DNS nội bộ. Giữ bundle và tệp key mode riêng. Kiểm chain, SAN, hạn, fingerprint và cập nhật `PIANO_TLS_ORIGIN`, `PIANO_TLS_BUNDLE`. Chỉ chuyển CA công khai sang điện thoại. Khởi động loopback và chạy `tls`, `boundary` trước khi lập rule cho IP mới. [Hướng dẫn điện thoại](MOBILE_ACCESS_GUIDE.md)
