# Bản đồ nguồn báo cáo

Các đường dẫn source và evidence dưới đây tính từ gốc repository. Số trong ngoặc vuông khớp danh mục tài liệu tham khảo trong Word và PDF.

| Chương | Claim và vị trí kiểm chứng | Nguồn ngoài |
| --- | --- | --- |
| 1 | Phạm vi chức năng từ README.md, ROADMAP.md, PROGRESS.md, CHANGELOG.md, AI_PIANO_STUDIO_MASTER_HANDOFF.md và PHASE12_RELEASE_HANDOFF.md. Nghiệm thu mới ở PHASE16_1_MUSIC_HUB_HANDOFF.md và tests/phase161-browser.json | HUTECH [17] |
| 2 | Tự đăng ký, pool một máy, quota từ backend/studio/auth_app.py và deploy/homelab/dev/compose.yaml. Theo dõi tài nguyên từ deploy/homelab/control/host.py | NIST [1], Docker [3], Cloudflare [6], AWS [16], Google [18], [19] |
| 3 | Sơ đồ tổng thể theo ARCHITECTURE.md, HOMELAB_ARCHITECTURE.md, HOMELAB_SERVICE_INVENTORY.md, Dockerfile, deploy/homelab/dev/compose.yaml, proxy/common.caddy. Luồng truy cập và thư viện từ frontend/src/App.tsx, backend/studio/library.py, backend/studio/community.py. Tách profile qua PHASE13_SELF_HOSTED_SERVER_HANDOFF.md đến PHASE15C3_CLOUDFLARE_DEV_HANDOFF.md | Docker [3], Cloudflare [6], FastAPI [7] |
| 4 | Component và fetch từ frontend/src/App.tsx, AccountStudio.tsx, ai/TranscriptionStudio.tsx. Nốt rơi từ visual/FallingNotes.tsx, piano roll editor từ arrangement/ArrangementRoll.tsx. Route và schema từ backend/studio/{app,auth_app,accounts,db,community,library,history,transcription}.py. Catalog ở backend/studio/editions/catalog.json. AI từ Dockerfile, ai/worker.py, ai/linux_worker.py. Hợp đồng và kết quả từ PHASE14_MULTI_USER_HANDOFF.md, PHASE16_MUSIC_HUB_HANDOFF.md, PHASE16_1_MUSIC_HUB_HANDOFF.md, tests/phase16_dev.py | FastAPI [7], React [8], SQLite [9], MDN [10], OWASP [11], Basic Pitch [15] |
| 5 | Dockerfile, Docker Compose ở deploy/homelab/{piano,dev,management,monitoring}, DOCKER_DEPLOYMENT.md, DEPLOYMENT_PLAN.md, SERVER_READINESS.md. Restart và persistence từ PHASE13_SELF_HOSTED_SERVER_HANDOFF.md, PHASE15C1_DOCKER_PORTAINER_HANDOFF.md, PHASE16_1_MUSIC_HUB_HANDOFF.md | Microsoft [2], Docker [3], [4] |
| 6 | Caddyfile.public, common.caddy, backend/studio/tls_boundary.py, auth_app.py, deploy/homelab/dev/dev.py, SECURITY_ARCHITECTURE.md. PHASE15A_DEPLOYMENT_READINESS_HANDOFF.md, PHASE15B_PRIVATE_NETWORK_HANDOFF.md, PHASE15C2_TAILSCALE_MANAGEMENT_HANDOFF.md, PHASE15C3_CLOUDFLARE_DEV_HANDOFF.md, HOMELAB_SECURITY_BOUNDARY.md, tests/phase161_cooldown.py | Cloudflare [5], [6], OWASP [11], Tailscale [14], MDN [20] |
| 7 | HOMELAB_CONTROL_CENTER_HANDOFF.md, HOMELAB_QUICK_START.md, HOMELAB_MASTER_HANDOFF.md, HOMELAB_BACKUP_RUNBOOK.md, HOMELAB_1.0_MAINTENANCE.md, HOMELAB_1.0_FINAL_ACCEPTANCE.md, PHASE15C4_MONITORING_HANDOFF.md, deploy/homelab/monitoring/compose.yaml, deploy/homelab/control/center.py, backend/studio/auth_ops.py. Evidence tests/homelab-maintenance-20261202.json, tests/phase161-ca-inventory.json | Portainer [12], Kuma [13], Docker [4] |
| 8 | TEST_REPORT.md, PHASE11_PERFORMANCE_HANDOFF.md, PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md, PHASE16_1_MUSIC_HUB_HANDOFF.md. Từng bộ đo dùng tests/phase11-after-ai-bench.json, tests/phase15c3-public-qa.json, tests/phase15c4-closeout-resources.log, tests/phase161-browser.json, tests/phase161-closeout-status.json | Cloudflare [5] |
| 9 | AWS là đề xuất. Đối chiếu kiến trúc [21], điểm nghẽn ghi SQLite và mô hình vận hành hiện hữu [22], [23] | AWS [16], SQLite [9] |

## Phép quan sát ngày 06/12/2026

- Khoảng 21:38 UTC+7, Control Center adapter đọc Engine active, 8 container running, 22 stopped, Kuma 8 Up / 2 Paused và monitor public khớp hostname hiện tại. Portainer 9446, Piano Docker 9448, staging 9443, native 8767 và private relay 9445 trả health. Dev local 9460 ở standby. Root filesystem WSL ghi 41.400.426.496 / 1.081.101.176.832 byte đã dùng / tổng; đây là filesystem ảo, không phải số dung lượng vật lý Windows còn trống.
- Cả bốn leaf loopback hết hạn 28/12/2026, 21:28:26 UTC+7. Snapshot cho thấy ngưỡng 14 ngày đã đạt và backup Dev có receipt 03/12/2026, 11:56:12. Đây là kiểm receipt ở hệ thống, không phải lượt giải mã/restore mới. Long-term CA và backup production sau Phase 16.1 chưa có receipt mới.
- Edge tải trang chủ và GET /api/health, cả hai HTTP 200. Tên tệp `index-CaGXQMRp.js` trùng ở bundle hiện tại và log build 5a07a2b. Đây là phép đối chiếu frontend, quyền operator không cho đọc trực tiếp Docker inspect. Kiểm kê dùng Docker CLI 29.10.1, Compose 5.8.1 và kernel 6.18.33.2-microsoft-standard-WSL2. Windows 11 build 26200 báo RAM 34.031.001.600 byte. Tailscale Windows trả “No serve config”.
- Cấu trúc dữ liệu được xác minh bằng DDL và PRAGMA trên hai fixture SQLite tách biệt, sau đó mở read-only. Registry v5 có 5 bảng, DB owner v4 có 7 bảng. Không truy vấn bản ghi người dùng production.
- iPhone là xác nhận từ chủ dự án trong Phase 16.1. Chromium 390 px và giả lập Android là môi trường khác. Kết quả kiểm mạng từ máy laptop ngày 06/12 không được dùng để thay cho kết quả trên điện thoại.
- Không chạy load test. Lệnh đo và ảnh chỉ đọc; không tạo tài khoản, không thay cấu hình và không thay image. Git tại thời điểm đo là `a78dce0`.

## Nguồn hình trực quan

| Hình | File trong figures/ | Nguồn |
| --- | --- | --- |
| 1.1 | home.png | Edge ngày 06/12, ảnh trang chủ phiên guest |
| 1.2 · 2.1 | client.png · responsibility.png | Sơ đồ kỹ thuật từ [1], [21] |
| 3.1–3.5 | overall.png · layers.png · web.png · library.png · share.png | Docker Compose, router và middleware [21]–[23] |
| 4.1–4.2 | erd.png · login.png | DDL và auth_app.py ở backend/studio |
| 4.3–4.4 | signup.png · catalog.png | tests/phase161-signup.png, tests/phase161-live-catalog.png |
| 4.5–4.6 | ai.png · creator.png | backend/studio/transcription.py, tests/phase161-creator.png |
| 5.1–5.2 | virt.png · stacks.png | Microsoft [2], Docker và các Compose Home Lab |
| 6.1 | tunnel.png | Connector, Caddy và Unix socket theo cấu hình Dev |
| 7.1–7.2 | portainer.png · kuma.png | Ảnh cổng đăng nhập local chụp ngày 06/12 |
| 7.3–7.4 | control.png · backup.png | tests/homelab-control-center.png đã cắt vùng URL, HOMELAB_BACKUP_RUNBOOK.md |
| 8.1 | resources.png | tests/phase15c4-closeout-resources.log, snapshot lịch sử, MiB |
| 9.1 | aws.png | Thiết kế đề xuất dựa trên tài liệu AWS [16] |
