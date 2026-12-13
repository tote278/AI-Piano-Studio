# Kiểm tra bảo mật Piano Studio Dev

## Phạm vi duyệt public

- **Dịch vụ** Piano Studio dev. URL dự kiến `https://<hostname-do-cloudflared-cap>.trycloudflare.com`. Mỗi lần tạo tunnel phải xác minh lại HTTPS, Host, Origin và phiên.
- **Dữ liệu** Registry dev, tài khoản demo do operator tạo, tệp dùng thử và kết quả thử trong volume dev.
- **Cho phép** Trang Studio, bundle, Salamander và MIDI mẫu. Health tối giản, account login/logout/status, quản lý phiên cá nhân, mật khẩu, tùy chọn, stats và user export. Sau đăng nhập có thư viện đã lưu, import, media, editor/arrangement, AI job/result/MIDI và lịch sử luyện tập của chính owner.
- **Chặn** Đăng ký, Portainer, SSH, Docker API, DB, admin API, system diagnostics, backup/restore toàn server, log, secret, cài model và tải nguồn nhạc online. File export chỉ chứa dữ liệu của owner đã xác thực.
- **Tài nguyên** 2 CPU, 1.536 MiB RAM, một Uvicorn process, một AI inference worker. Hàng đợi 8, tối đa 2 queued/owner, quota mặc định 256 MiB/owner, upload audio tối đa 64 MiB, tối đa 300 giây. 600 request/phút trên ingress, tối đa 24 lần login/phút toàn ingress và 6 lần/phút cho mỗi tên đăng nhập. Owner có tối đa 10 upload và 10 yêu cầu AI/phút.
- **Lệnh rollout** `sudo python3 deploy/homelab/dev/dev.py enable-public`. Lệnh dừng `sudo python3 deploy/homelab/dev/dev.py stop`. Rollback về chế độ loopback bằng `start`, dữ liệu giữ trong volume dev.

## Ranh giới

| Lớp | Xác minh |
|---|---|
| Cloudflare | Xác minh CA/SNI mặc định trước khi mở gateway. Caddy chỉ chấp nhận scheme HTTPS từ header do Cloudflare đặt trên bridge ingress riêng. Cloudflare ghi đè `X-Forwarded-Proto` của khách. Caddy tạo proof mới cho backend, còn backend bỏ các forwarded header và danh tính IP ngoài. [Cloudflare HTTP headers](https://developers.cloudflare.com/fundamentals/reference/http-headers/) |
| Container | Hai network riêng cho egress và ingress. Ingress bridge chế độ isolated, internal. Caddy public chỉ nằm trên ingress. Studio chỉ nghe Unix socket với `network_mode: none`. Connector dùng DNS của Docker để tới đúng `caddy-dev:8080`. Ba service đều bỏ capabilities, chạy UID 10001 và root filesystem read-only. |
| Auth | Exact Host/Origin, Fetch Metadata, CSRF, cookie `__Host-piano_tunnel` host-only/Secure/HttpOnly/Strict, login rotation, logout và thu hồi phiên. |
| API | Gateway và backend dùng cùng allowlist path lấy từ inventory source. Backend từ chối chứng thực proxy sai trước khi truy cập tài khoản. Quyền tenant được áp dụng trước khi định tuyến thư viện/AI/history. |
| Media | API và HTML `no-store`. Asset công khai 200/206/304 có thể cache trong 1 giờ. Kiểm Range và session scope tại owner trước khi trả file. |
| SSRF | Chức năng nguồn online bị chặn ở cả hai lớp route. Studio chạy với network none. Kiểm TCP chỉ theo các địa chỉ và cổng quản trị đã biết trên máy, thêm một lượt từ container connector thật trước khi mở. |
| Hostname | Chỉ lấy exact hostname từ tiến trình connector, qua TLS và 503 maintenance trước khi tạo origin. Cổng probe không publish. Phiên terminal theo dõi connector và đóng gate nếu instance dừng hoặc khởi động lại. |

## Điểm nghiệm thu

Kiểm độc lập exact Host, sai Origin, Fetch Metadata, thiếu CSRF, forwarded header, session rotation/revoke, hai owner, 413, 429, quota, phương thức và đường dẫn bị chặn. Kiểm truy cập Uvicorn cần proof trên Unix socket. Chỉ ghi PASS cho HTTPS Quick Tunnel và truy cập mạng ngoài khi đã quan sát URL thực. Điện thoại thật và cache Cloudflare cần bằng chứng qua đường public. [Hướng dẫn và rollback](DEV_TUNNEL_GUIDE.md)
