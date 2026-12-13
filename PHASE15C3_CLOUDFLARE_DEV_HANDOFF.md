# Phase 15C.3 · Piano Studio Dev và Cloudflare Quick Tunnel

| Hạng mục | Kết quả |
|---|---|
| Dev stack Docker, HTTPS loopback | **PASS**. `piano-studio-dev` chạy trên Ubuntu 24.04 WSL2 với Docker 29.10.1 và Compose 5.8.1. Profile `server-auth-tunnel`, dữ liệu dev riêng và CA loopback riêng. |
| Connector | **PASS**. Image chính thức Linux amd64 `cloudflare/cloudflared:2026.11.2@sha256:a402a90577df31aa392dbce73d056ece0fe9083642eeefff28a5a94656e9e4a2`. Xác minh version và CLI tại Engine. CLI có `--allowed-mail`. Rollout không phụ thuộc tính năng email. |
| Security gate cô lập | **PASS**. Exact Host/Origin, Fetch Metadata, CSRF, proof trên Unix socket, chặn admin ở backend và Caddy, đường dẫn biến thể, chia owner, Range, cache và export. SSRF qua tải nguồn bị đóng và Studio không có mạng egress. Upload vượt giới hạn nhận 413, rate limit nhận 429 và quota trả 413. |
| Giới hạn mạng | **PASS** trong phạm vi kiểm. Probe namespace edge kiểm 11 cổng tại 16 địa chỉ thực, gồm Docker gateway, WSL và Windows relay. Test TCP caddy qua bridge ingress internal/isolated và Uvicorn qua Unix socket. |
| Bảo toàn | **PASS**. Windows Stable và Linux Preview.3 giữ SHA-256. Các cổng 8767, 9443, 9445, 9446, 9448 đạt health với trust hiện hành. Serve/Funnel đều trống. |
| Regression | **PASS**. Windows 220/220 gồm 145 Vitest, 36 Python, 39 Edge. Build, lint, typecheck, Linux Native và AI technical/system 10/10 đạt. Quality gate nghiên cứu Phase 09B vẫn FAIL đã chấp nhận. |
| Quick Tunnel public | **PASS** sau khi chủ dự án duyệt. URL hiện tại https://piano-demo-placeholder.invalid. Edge trả maintenance 503 trước khi mở, health 200 sau khi gate đạt và HTTP thuần chuyển hướng 301 sang HTTPS. |
| Thiết bị ngoài laptop, 4G/5G | **PASS** cho mở trang và tiếng đàn cảm ứng trên điện thoại thật, do chủ dự án xác nhận. Chromium giả lập Pixel 7 qua Cloudflare đã thử tiếp MIDI và Auto/Falling/Wait/Game. |

## Số đo Docker loopback

| Mẫu | Upload | Hàng đợi và inference |
|---|---:|---:|
| WAV 2.628.404 byte | 171 ms | 1.177 ms |
| MP3 162.970 byte | 110 ms | 1.159 ms |

Mười health request HTTPS trung bình 47,54 ms. PCM RMS nốt guest 0,0170. Idle Caddy 13,79 MiB, Studio 38,52 MiB trong lượt lấy mẫu. Giới hạn container Studio 2 CPU và 1.536 MiB. Backup v5 fixture đã tạo, đối chiếu SHA-256 và kiểm CRC.

## Số đo và kiểm thử qua Cloudflare

| Mẫu | Upload | Hàng đợi và inference |
|---|---:|---:|
| WAV 2.628.404 byte | 3208 ms | 2190 ms |
| MP3 162.970 byte | 954 ms | 2696 ms |

Health request HTTPS qua edge đo 671 ms. PCM RMS guest 0,00846 trên phiên Chromium thử. Hai phiên đồng thời, cache owner, Range, tải/lưu MIDI, MIDI Editor, arrangement, user export và revoke đều PASS. Các phản hồi private đã kiểm giữ `no-store` và `CF-Cache-Status: DYNAMIC`. Cổng host relay và quản trị bị từ chối từ namespace connector thật. Cloudflare từ chối yêu cầu có `CF-Connecting-IP` do khách đặt. Header `X-Forwarded-Host` giả không thay đổi exact origin đã cấu hình. Hai tài khoản demo được tạo qua CLI offline, dữ liệu đăng nhập nằm trong thư mục Ubuntu riêng của operator, quyền 0600. [Kết quả qua Cloudflare](tests/phase15c3-public-qa.json) · [Trình tự rollout](tests/phase15c3-public.log)

Lượt đầu dừng trước khi mở ứng dụng vì DNS mặc định có lúc chưa thấy hostname mới. Lượt hai đã xác minh maintenance qua edge rồi mới phục vụ app. Wrapper có thêm DNS-over-HTTPS dự phòng cho xác minh hostname trên chính laptop, giữ SNI và chứng chỉ TLS đầy đủ.

## Vận hành và bằng chứng

- `sudo python3 deploy/homelab/dev/dev.py start` mở loopback tại `https://localhost:9460`. Dừng dev bằng `sudo python3 deploy/homelab/dev/dev.py stop`, giữ volume. Rollback từ public về loopback bằng `stop` rồi `start`.
- Checkpoint trước phase là `phase15c2-checkpoint` (`691725a`). ZIP `AI-Piano-Studio-before-phase15c3.zip` nằm cạnh repo, CRC đạt. SHA-256 `81cebf25b22fd8ab401d1161aa666d0398d26bd1f89b62980ecda709d44e2656`.
- [Runbook](DEV_TUNNEL_GUIDE.md) · [Security gate](PUBLIC_DEV_SECURITY_CHECKLIST.md) · [Docker QA](tests/phase15c3-dev-qa.json) · [Docker và CLI](tests/phase15c3-docker.log) · [Linux Native](tests/phase15c3-native.log) · [Windows](tests/phase15c3-windows.log) · [Artifact và health](tests/phase15c3-preservation.json)
