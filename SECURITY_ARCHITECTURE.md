# AI Piano Studio · Kiến trúc bảo mật

## Ranh giới triển khai

`standalone` giữ Windows offline và schema v4. `server-local` giữ bản Linux một người dùng. `server-auth` chạy Ubuntu/WSL2 với dữ liệu riêng và bind IPv4 loopback. `server-public` bị khóa. Uvicorn một process, tắt proxy headers và access log mặc định. [Bàn giao Phase 14](PHASE14_MULTI_USER_HANDOFF.md)

## Tài khoản và phiên

Argon2id dùng 64 MiB, 3 lần lặp, 2 lane, salt ngẫu nhiên 16 byte và kết quả 32 byte. Tối đa hai phép hash đồng thời. Mật khẩu từ 12 đến 128 ký tự cho tài khoản mới. Login dùng lỗi chung và kiểm hash giả nếu tài khoản không tồn tại hoặc bị khóa. Kiểm và cập nhật tham số Argon2id khi đăng nhập thành công. Đăng ký mở chỉ khi cấu hình cho phép. [Argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html) · [Tham số và cách đo](https://argon2-cffi.readthedocs.io/en/stable/parameters.html)

Token phiên có 256 bit ngẫu nhiên. SQLite chỉ giữ SHA-256 của token và ID phiên phục vụ thao tác thu hồi. Cookie `piano_session` đặt HttpOnly, SameSite=Strict, Path=/ và max-age mặc định 8 giờ. Secure được chọn khi request là HTTPS. HTTP chỉ được dùng trên loopback ở Phase 14. Cookie theo host, các cổng loopback cùng host thuộc phạm vi cookie của trình duyệt. App phiên cũ bỏ qua cookie phiên. Password và token không nằm trong localStorage. Login luân chuyển phiên cũ. Logout, thu hồi, đổi mật khẩu, khóa và hết hạn được kiểm ở backend. Đổi mật khẩu thu hồi mọi phiên của tài khoản. [Cờ Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)

Mọi mutation HTTP cần Host loopback, Origin chính xác, Fetch Metadata hợp lệ và header đánh dấu của ứng dụng. Phiên đang đăng nhập cần thêm CSRF token tách khỏi cookie. Login/đăng ký lúc chưa có phiên dùng Origin chính xác và custom header. Hai tab dùng BroadcastChannel để đồng bộ thay đổi phiên. Tab đổi danh tính hủy fetch rồi reload để bỏ toàn bộ dữ liệu và playback của phiên trước. Native media URL của UI có ID phạm vi phiên, chỉ dùng kiểm phiên đang đọc kèm cookie.

## Cô lập và truy xuất dữ liệu

`accounts.sqlite3` schema 5 giữ users, sessions, role, quota, preferences và audit giới hạn. ID owner là UUID tạo tại backend. Sessions và audit có foreign key liên kết users. Backend xác thực cookie rồi chọn `owners/<id>/studio.sqlite3` và thư mục media của owner. Mỗi DB con giữ schema Studio v4 và các liên kết bài, bản phối, lịch sử và kết quả AI. Cô lập diễn ra trước khi router nghiệp vụ biết hash, job ID hay asset ID. Cache và deduplication hoạt động trong riêng owner, kể cả khi hai owner upload cùng byte. Catalog cũng có cache riêng theo owner. Admin xem metadata vận hành, quản trị tài khoản và hủy job theo (owner, job ID).

Guest chỉ chơi piano và mở MIDI local. API thư viện, lịch sử và AI cần phiên hợp lệ. Auth app từ chối API sao lưu/khôi phục toàn máy. User export lấy một DB con, nội dung media của owner và preferences của chính owner. Backup v5 dành cho operator chạy offline với file mode riêng, giữ password hash và bỏ phiên. Restore xác thực tên đường dẫn, CRC/manifest/SHA và schema, tạo thư mục khác để rollback và bắt đăng nhập lại. [Vận hành quản trị](ADMIN_GUIDE.md)

## Kiểm soát và kiểm thử

| Rủi ro | Kiểm soát |
|---|---|
| Brute force và tài nguyên hash | Rate theo IP loopback và hash username, khóa số phép Argon2 đồng thời. Forwarded IP bị bỏ qua. |
| CSRF, fixation, phiên bị lấy | Origin chính xác, header CSRF, cookie HttpOnly/Strict, rotation và revoke backend. Secure bắt buộc trước public. |
| XSS và rò qua cache | React render văn bản, CSP script self, từ chối inline script và eval, no-store API, nosniff, no-referrer. |
| IDOR/BOLA và tăng quyền | Chọn database theo principal, kiểm quyền admin trên mỗi API, từ chối GET, Range, preview, xóa/sửa và AI của owner khác. |
| SQL injection và path traversal | Truy vấn account parameterized, allowlist ID owner và đường dẫn restore, SHA-256, parser MIDI/validator media. |
| SSRF và upload lớn | Giữ allowlist provider, kiểm địa chỉ đích và giới hạn media hiện hành. |
| Race quota, job và cache | Reservation bytes trong tiến trình, giữ giới hạn lúc stream/publish, queue một worker, mặc định tối đa 3 queued/owner và 12 toàn server. |
| Rò log và backup | Không ghi mật khẩu/token, audit giới hạn không ghi payload, operator backup chỉ offline, user export cô lập. |

## HTTPS staging Phase 15A

`server-auth-https` chỉ chấp nhận origin `https://localhost:<port>`. Caddy giữ TLS và là listener IPv4 loopback duy nhất. Uvicorn nhận HTTP qua Unix socket riêng, yêu cầu Host theo cấu hình cùng proof do Caddy ghi đè, loại bỏ mọi forwarded header và đặt HTTPS nội bộ sau xác minh. Cookie riêng `__Host-piano_staging` luôn Secure. Đăng ký đóng trong profile này. [Cấu hình và kiểm tra TLS](HTTPS_DEPLOYMENT.md)

Admin Monitor thêm uptime, CPU process và lần backup gần nhất vào snapshot SQLite, RAM, user, queue và storage. `/api/health` trả trạng thái tối thiểu. [Disaster Recovery](DISASTER_RECOVERY.md)
