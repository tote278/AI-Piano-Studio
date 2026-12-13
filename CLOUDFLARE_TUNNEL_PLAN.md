# Phase 15C.3 · Cloudflare Quick Tunnel cho demo

Đề xuất tuyến Internet → Cloudflare → cloudflared → Caddy riêng → Piano Studio dev. Quick Tunnel sinh hostname tạm thời, dành cho demo, giới hạn 200 request đồng thời và thiếu SSE. Cần giữ UI/API polling như hiện tại hoặc xác nhận tương đương trong lúc thử. Phiên 15C.1 chỉ thiết kế. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

Tạo profile `server-auth-tunnel` và registry dev riêng. Sau khi tunnel báo URL, xác minh hostname cụ thể do tiến trình tunnel cấp. Lập allowlist đúng scheme và hostname đó, khóa host sớm trước request nghiệp vụ, kiểm Origin, Fetch Metadata, CSRF, Secure cookie namespace riêng, cache private no-store, upload limit và rate limit. Khi host đổi, vô hiệu URL cũ trước khi chấp nhận origin mới. Dùng proxy proof và Unix socket khi Caddy nói chuyện với Uvicorn. Caddy xác định scheme theo origin đã cấu hình và bỏ forwarded header tùy ý. Tránh lấy client IP làm bằng chứng xác thực.

Cấp service route duy nhất cho Caddy của dev. Docker socket, Portainer, SSH, DB và các API quản trị riêng nằm ngoài tuyến. Giữ đăng ký đóng. Dùng dữ liệu demo có thể bỏ. Nếu cần giới hạn audience, xác minh lại chính sách user/email của Quick Tunnel hiện hành trước khi mở. Rollback dừng cloudflared và proxy dev, kiểm URL public đã đóng, bỏ origin tạm và thu hồi phiên dev.

## Mốc an toàn trước Phase 15C.3

Cho cloudflared một đường tới origin dev duy nhất, tách management bridge, Portainer socket và mạng quản trị. Caddy dev có read-header/read-body timeout, upload size và quay vòng hostname theo lần tunnel. Thiết lập rate limit dựa trên dữ liệu ingress đã xác minh; kiểm phản hồi 429/413, thời hạn job, no-store private media, tenant isolation và session revoke từ Internet. Kiểm cả API admin và các route dashboard bị chặn ở cả gateway và profile dev. Quy trình rollback đóng ingress trước rồi thu hồi origin và phiên dev. Phase 15C.2 giữ public tunnel ở trạng thái NOT_STARTED.

## Triển khai Phase 15C.3

Profile dev, allowlist và wrapper riêng đã được dựng. Caddy và cloudflared dùng bridge ingress internal/isolated. Studio chỉ nghe Unix socket. Bản loopback và quy trình duyệt URL public được ghi trong runbook. [Vận hành](DEV_TUNNEL_GUIDE.md) · [Security gate](PUBLIC_DEV_SECURITY_CHECKLIST.md)
