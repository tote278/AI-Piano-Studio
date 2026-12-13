# HTTPS staging · Linux amd64

Profile `server-auth-https` chạy trên `https://localhost:9443`. Caddy bind `127.0.0.1` và giữ leaf certificate. Uvicorn chạy một process sau Unix socket với thư mục mode 0700. TLS staging có data riêng và cookie `__Host-piano_staging`. Registry được tạo rỗng. Operator tạo admin và sau đó tạo user trong Dashboard.

## Chuẩn bị native

- Ubuntu 24.04 amd64 hoặc Ubuntu 24.04 trên WSL2, Python 3.12 với `venv`, OpenSSL, curl, Bash và filesystem Linux có hỗ trợ Unix socket. Đặt runtime, SQLite, socket và TLS bundle trong filesystem Linux.
- Gói Linux có sẵn `dist/`. Với Git checkout, dùng Node 22, `npm ci` và `npm run build`.
- Đặt Caddy amd64 chính thức ở `$PIANO_SERVER_HOME/tools/caddy` hoặc chỉ rõ `PIANO_CADDY_BIN`. Kiểm tra archive với SHA-512 do upstream công bố trước khi giải nén. Bản đã dùng để nghiệm thu là 2.10.2. [Caddy release và checksum](https://github.com/caddyserver/caddy/releases/tag/v2.10.2)
- Bootstrap kiểm tra hash cho wheel và Basic Pitch ONNX CPU. Offline cần wheel đã xác minh trong `$PIANO_SERVER_HOME/wheels` và model đã chuẩn bị bằng `PIANO_MODEL_FILE`. Xem [Thiết lập Linux](SERVER_SETUP.md).

```bash
export PIANO_SERVER_HOME="$HOME/.local/share/ai-piano-studio-phase15a"
export PIANO_PROFILE=server-auth-https
export PIANO_TLS_BUNDLE="$PIANO_SERVER_HOME/tls"
export PIANO_TLS_ORIGIN=https://localhost:9443
bash scripts/bootstrap_linux.sh
# Sau khi đặt Caddy vào tools/caddy
bash scripts/tls_bundle.sh "$PIANO_TLS_BUNDLE"
# Tùy chọn tạo quản trị viên trước khi khởi động (nhập mật khẩu trên terminal)
bash scripts/auth_admin.sh create-admin
bash scripts/https_staging.sh start
bash scripts/https_staging.sh status
curl --noproxy localhost --cacert "$PIANO_TLS_BUNDLE/ca.pem" https://localhost:9443/api/health
```

`start` chạy nền, `run` chạy foreground, `logs` theo dõi log xoay vòng, `stop` đóng frontend proxy và backend có điều phối. `PIANO_STUDIO_DATA` mặc định là `$PIANO_SERVER_HOME/data`. Đặt giá trị mới cho mỗi thử nghiệm và dùng cùng origin/data khi start, status và stop. Cổng preview HTTP 8767 là một instance riêng.

## Xác minh chứng chỉ

`tls_bundle.sh` tạo CA thử nghiệm 30 ngày, leaf SHA-256/ECDSA có SAN DNS `localhost` hiệu lực 14 ngày, và token IPC ngẫu nhiên. Giữ cả private key và token trong thư mục mode 0700, file mode 0600. Copy duy nhất `ca.pem` để xác minh TLS. Dùng `curl --cacert` hoặc profile Firefox riêng với CA nhập trong Certificate Authorities. NSS CLI có thể tạo profile bằng `certutil -N -d sql:[profile] --empty-password`, rồi `certutil -A -d sql:[profile] -n 'Piano staging' -t 'C,,' -i ca.pem`. Dùng đường dẫn profile tuyệt đối dưới quyền operator. Kiểm SHA-256 fingerprint của CA từ máy sinh trước khi import. Sử dụng URL `localhost` đúng với SAN.

Trước khi chứng chỉ hết hạn, tạo bundle trong thư mục mới, xác minh SAN/chuỗi, cập nhật CA riêng nếu đổi CA, dừng đúng instance, đổi `PIANO_TLS_BUNDLE` và khởi động lại. Kiểm tra health, login và Secure cookie. Bundle cũ hỗ trợ rollback trong thời hạn còn hiệu lực. [Mozilla Certificates](https://firefox-admin-docs.mozilla.org/reference/policies/certificates/)

## Ranh giới và vận hành

Caddy từ chối Host không khớp SNI, loại bỏ các forwarded header chuẩn và ghi đè proof do client gửi. Backend tắt Uvicorn proxy headers. Trên socket, backend đòi đúng Host `localhost:<port>` và proof bí mật, bỏ mọi forwarded header rồi mới đặt scheme HTTPS. Origin mutation phải khớp chính xác, có header đánh dấu ứng dụng và CSRF sau xác thực. Rate limit của TLS staging dùng một bucket ingress local và bucket username riêng. Cookie là host-only, HttpOnly, Secure, SameSite=Strict, Path=/ và có tên riêng cho staging.

`GET /api/health` là phép kiểm tối thiểu. Đăng nhập admin để xem `/api/admin/summary` hoặc System Monitor. Log native giữ tối đa bốn file, mỗi file xấp xỉ 4 MiB. `start` và `logs` quản lý log riêng của instance. [Disaster recovery](DISASTER_RECOVERY.md) · [Checklist](DEPLOYMENT_SECURITY_CHECKLIST.md)

## Chuẩn bị Phase 15B cho điện thoại

1. Chọn hostname trên Wi-Fi riêng, ví dụ `https://piano.home.arpa:9443`, hoặc hostname/IP của VPN riêng đã phê duyệt. Trước khi triển khai cần thêm profile riêng cho hostname đó, SAN phù hợp và Origin chính xác. Giữ profile staging phục vụ loopback.
2. Chọn đường dẫn Windows → WSL. NAT cần listener/forwarding trên đúng IP Windows được duyệt và kiểm IP WSL khi restart. Với mirrored mode, xét cả Windows Firewall và Hyper-V Firewall. Chỉ bind proxy vào interface Wi-Fi private hoặc VPN đã chọn, backend tiếp tục dùng Unix socket. [Microsoft WSL networking](https://learn.microsoft.com/windows/wsl/networking)
3. Giới hạn nguồn theo địa chỉ thiết bị đã duyệt hoặc VPN ACL. Ưu tiên VPN riêng nếu cần thu hồi quyền thiết bị. Duyệt phạm vi rule trước khi áp dụng.
4. Cài CA cho đúng thiết bị thử theo cơ chế của iOS/Android, xác minh SAN và fingerprint, rồi kiểm chứng TLS, `isSecureContext`, `crypto.subtle`, PCM, canvas, Media Range, Phân tích AI và xuất MIDI trên điện thoại thật.
5. Rollback bằng cách dừng proxy của Phase 15B, gỡ đúng rule/forwarding của pilot, thu hồi ACL và xóa trust thử nghiệm trên thiết bị. Kiểm từ điện thoại rằng endpoint đã đóng và thử lại health loopback.
