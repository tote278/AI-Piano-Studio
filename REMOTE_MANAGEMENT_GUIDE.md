# Quản trị Home Lab qua Tailscale

URL dự kiến cho nút Windows hiện tại là `https://operator.example.invalid:10446`. MagicDNS đã bật. Windows chưa báo khả năng cấp chứng chỉ cho hostname này. Serve hiện chưa cấu hình. Portainer local tiếp tục ở `https://localhost:9446`.

## Trình tự xin duyệt

1. Xác nhận từng thiết bị quản trị và một thiết bị đối chứng. Đọc bản policy hiện hành ở [Access controls](https://login.tailscale.com/admin/acls/file) bằng phiên admin được phép. Giữ bản chụp ngoài Git. Tách các rule Robotics và các nguồn hoặc đích wildcard có thể chạm node Windows.
2. In diff thật trước khi duyệt. Chỉ cho phép thiết bị đã xác nhận tới TCP 10446 của hai địa chỉ Tailscale của node Windows. Nếu rule cũ cấp quyền rộng, chỉnh phần chồng lấn hoặc giữ pilot đóng trong lúc làm rõ ảnh hưởng. Thêm test phía admin console cho nhóm được phép, ngoài allowlist và đường Robotics cần giữ.
3. Duyệt riêng việc cấp chứng chỉ HTTPS. Tên `operator.example.invalid` có thể xuất hiện trong Certificate Transparency sau khi được cấp cert. CT công bố tên, còn khả năng truy cập dịch vụ do policy và Serve kiểm soát. [Tailscale HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates)
4. Sau phê duyệt policy, thiết bị và certificate, kiểm hostname Windows, port, bridge TLS cùng listener. Dùng Windows Administrator nếu CLI cần quyền. Dùng wrapper phát lệnh cho riêng cổng 10446.

```powershell
$hostName = 'operator.example.invalid'
.venv\Scripts\python.exe deploy/homelab/scripts/tailnet_management.py status --host $hostName
.venv\Scripts\python.exe deploy/homelab/scripts/tailnet_management.py plan --host $hostName
# Sau khi đã duyệt diff, xác nhận thiết bị và sẵn sàng cấp HTTPS
.venv\Scripts\python.exe deploy/homelab/scripts/tailnet_management.py start --host $hostName --approved
```

Lệnh Serve đề xuất là `tailscale serve --bg --https=10446 --set-path=/ http://127.0.0.1:9456`. Tailscale giữ Host của request HTTP proxy. Windows localhost relay tiếp cận bridge Caddy ở WSL 127.0.0.1:9456. Caddy nối tới HTTPS 9446, xác minh CA Home Lab và SAN `localhost`. Không cài root CA mới lên Windows. Portainer vẫn xác thực tài khoản của chính nó. Nếu Portainer thực tế từ chối Origin đúng, xem log và chỉ cân nhắc thêm origin chính xác `https://operator.example.invalid:10446` qua cơ chế chính thức sau khi duyệt thay đổi stack. [Serve](https://tailscale.com/docs/reference/tailscale-cli/serve) · [Portainer CLI](https://docs.portainer.io/advanced/cli) · [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy)

## Kiểm thử từ thiết bị thật

- Từ thiết bị quản trị ngoài đường LAN, bật Tailscale, mở URL chính xác và xác minh chứng chỉ. Đăng nhập, xem environment, containers, networks, volumes, logs và CPU/RAM. Thử start/stop/restart chỉ container QA, rồi logout.
- Từ cùng mạng bên ngoài nhưng thiết bị chưa vào tailnet, HTTPS endpoint phải không truy cập được. Lặp lại từ một node tailnet ngoài allowlist. Kiểm cả đường IPv4/IPv6 nếu thiết bị dùng hai họ địa chỉ.
- Xác minh không có Funnel. Kiểm Portainer loopback, Docker API TCP 2375/2376, Studio 9448 và các preview native. Portainer SSH là luồng riêng và cần quyết định khác. Laptop ngủ, tắt hoặc WSL dừng có thể làm remote gián đoạn.

## Rollback

```powershell
.venv\Scripts\python.exe deploy/homelab/scripts/tailnet_management.py stop --host operator.example.invalid
```

Wrapper chỉ gỡ mapping dự kiến nếu host, port và target khớp. Sau đó nó dừng bridge riêng. Lệnh Serve tương ứng là `tailscale serve --bg --https=10446 --set-path=/ off`. Hoàn nguyên đúng diff policy đã duyệt, xác minh lại kết nối Robotics và health Portainer local. Dừng Serve không xóa lịch sử hostname từng được ghi vào CT. [Syntax và policy tests](https://tailscale.com/docs/reference/syntax/policy-file)
