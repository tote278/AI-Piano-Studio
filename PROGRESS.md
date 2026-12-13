# Tiến độ · 2026-12-03

| Phase | Trạng thái | Mốc bàn giao |
|---|---|---|
| 01 · Project Architecture | Hoàn tất | FastAPI/SQLite thực, React/Vite, kiểm thử và launcher Windows. |
| 02 · UI Foundation | Hoàn tất | Bản 0.2.0: 88 phím, VI/EN, fullscreen, zoom, điều hướng và preferences. |
| 03 · Piano Engine | Hoàn tất triển khai và nghiệm thu tự động | Bản 0.3.0: Salamander offline, đa âm, sustain, volume/velocity, mapping, chống kẹt; 44 test đạt. Đã chạy start.cmd trên Windows. |
| 04 · MIDI Engine | Hoàn tất triển khai và nghiệm thu tự động | 0.4.0: SMF 0/1 PPQ, transport/tempo/speed/seek/transpose, ownership session/channel, chord, recorder/export. |
| 05 · Falling Notes | Hoàn tất triển khai và nghiệm thu tự động | 0.5.0, sửa phản hồi phím 2D/Canvas, nốt rơi, căn vùng bài, bộ lọc tay/track, 112 test đạt. |
| 06 · Guided Learning | Hoàn tất triển khai và nghiệm thu tự động | 0.6.0, năm chế độ, barrier trong scheduler, hợp âm và Auto Octave. |
| 07 · Scoring & Practice | Hoàn tất nghiệm thu tự động | 0.7.0, Game, vòng A–B, tốc độ thích nghi, replay và lịch sử SQLite. |
| 08 · Online Music Library | Hoàn tất nghiệm thu | 0.8.0, Mutopia live, media local, SQLite v3, MIDI và audio offline. |
| 09 · AI Audio-to-MIDI | Chủ dự án chấp nhận giới hạn chức năng | Basic Pitch chạy CPU. Điểm nghiên cứu F1 0,845 dưới 0,90 vẫn là FAIL. [Bàn giao](PHASE09_AI_TRANSCRIPTION_HANDOFF.md) |
| 09B · Chất lượng transcription | Đã đánh giá, chưa đủ điều kiện phát hành 0.9.0 | Holdout F1 0,9434. Duration MAE 233,9 ms và recall quãng tám 7/8. [Bàn giao Phase 09B](PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md) |
| 09C · Piano chuyên dụng | Đã đánh giá, FAIL phát hành | High-resolution đạt onset F1 0,9345 nhưng sai số trường độ 1.058,5 ms. [Bàn giao Phase 09C](PHASE09C_SPECIALIZED_PIANO_HANDOFF.md) |
| 10 · Arrangement Studio | Hoàn tất kiểm thử chức năng | 0.10.0 gồm ba mức phối, chỉnh MIDI và lưu bản mới. [Bàn giao Phase 10](PHASE10_AI_ARRANGEMENT_HANDOFF.md) |
| 11 · Hiệu năng và ổn định | Nghiệm thu chức năng 0.11.0 | Tách bundle, chỉ mục piano roll, System Monitor, smoke Windows/Linux. [Bàn giao Phase 11](PHASE11_PERFORMANCE_HANDOFF.md) |
| 12 · Tích hợp và phát hành | 1.0.0 Standalone Windows x64 | ZIP với CPython nhúng, hướng dẫn và ví dụ MIDI offline, sao lưu/khôi phục. [Bàn giao Phase 12](PHASE12_RELEASE_HANDOFF.md) |
| 13 · Self-hosted | Linux native PASS, Docker runtime UNKNOWN | 1.1.0-server-preview.1. WSL, Basic Pitch, worker recovery, Windows PCM và restore. Dockerfile/Compose chờ Engine. [Bàn giao Phase 13](PHASE13_SELF_HOSTED_SERVER_HANDOFF.md) |
| 14 · Auth và multi-user | Server-auth PASS trên loopback | Preview 1.1.0-server-preview.2. Account, tenant isolation, guest, admin, quota, AI queue, user export và backup/migration. [Bàn giao Phase 14](PHASE14_MULTI_USER_HANDOFF.md) |
| 15 · Cloud Deployment | Trong lộ trình | Kiểm TLS, proxy, container và vận hành. [Kế hoạch triển khai](DEPLOYMENT_PLAN.md) |
| 16 · Tài khoản, Music Hub và AI Creator | Đã triển khai Docker Dev | Đăng ký trên public, thư viện riêng, kho cộng đồng có duyệt và MIDI theo seed. Safari iPhone trên 5G có tiếng. [Bàn giao Phase 16](PHASE16_MUSIC_HUB_HANDOFF.md) |
| 16.1 · Music Hub | Đã nghiệm thu trên Dev | 60 MIDI đã xác minh nguồn, cải tiến bố cục và luyện trực tiếp. Giữ URL public và xác minh phát tiếng trên Safari iPhone. [Bàn giao Phase 16.1](PHASE16_1_MUSIC_HUB_HANDOFF.md) |

Bàn giao Phase 05 gồm [thiết kế, số đo và rollback](PHASE05_FALLING_NOTES_HANDOFF.md) cùng [ảnh phát MIDI](tests/phase05-playing.png). Người dùng đã xác nhận nghe loa ở 0.4.0. Bản 0.5.0 được kiểm tra trên Edge với âm thanh số.

## Bàn giao Phase 03

- Thư mục ứng dụng: `C:/work/AI-Piano-Studio`. Không có Git. Bản sao trước khi sửa được giữ ở thư mục cha: `AI-Piano-Studio-before-phase03.zip` (để phục hồi, không phải gói phát hành mới).
- Baseline Windows: build/lint/typecheck đạt, 9 frontend + 3 backend + 7 browser test đạt. Cài dependency phát triển theo lockfile vào node_modules và .venv có sẵn.
- Kết quả cuối: 27 frontend + 3 backend + 14 browser test, toàn bộ scripts/check.py đạt. Đo PCM từ engine thật, giải mã đủ 30 MP3; xem TEST_REPORT.md và tests/audio-measurements.json.
- start.cmd giữ nguyên, đã chạy bản 0.3.0 ở cổng 8765; lúc khởi chạy cổng trống, không dừng tiến trình của người dùng. Bộ E2E dùng cổng tạm riêng.
- Phiên bản đồng bộ package.json, package-lock.json, footer và FastAPI; dist đã build lại. Sample, README gốc, manifest nguồn/SHA-256 và attribution có trong dist.

## Ghi chú nghiệm thu ở các mốc trước

Chưa nghe trực tiếp loa laptop và chưa đo độ trễ từ nhấn phím tới loa. Thử C4: A → W → S; hợp âm A+D+G; giữ Space, thả phím rồi nhả Space. Thử kéo volume trong khi giữ nốt. Chất âm, mức âm lượng thực tế và giới hạn nhiều phím cùng lúc của bàn phím laptop cần đánh giá bằng nghe/chơi trực tiếp.

Mục bàn giao Phase 03 ở trên là lịch sử 0.3.0. Phiên Phase 04 hiện đã có bản 0.4.0, baseline44/44 và gate phát hành cuối **95/95** (75frontend +3backend +17browser), build/lint/typecheck đạt. Bằng chứng ở TEST_REPORT.md/PHASE04_MIDI_ENGINE_HANDOFF.md. Cổng8765 ban đầu có studio người dùng nên không can thiệp; sau khi cổng được giải phóng đã smoke chính start.cmd thành công, rồi dừng riêng server do nhiệm vụ mở. E2E dùng server/DB tạm. Chưa nghe trực tiếp loa. Backup trước Phase04: `C:/work/AI-Piano-Studio-before-phase04-20261129-144547.zip`.

Phase 05 tiếp nối checkpoint 0.4.0 theo phản hồi về phím MIDI. Người dùng đã xác nhận phím MIDI hiển thị đúng ở bản 0.5.0.


Mốc 0.6.0 đạt 139/139 test. Đã đo PCM thực và so sánh với lịch độc lập, kiểm tra launcher ở cổng tạm và fixture 6.144 nốt. [Bàn giao Phase 06](PHASE06_GUIDED_LEARNING_HANDOFF.md)

Bản 0.7.0 đạt 172/172 test và smoke bằng start.cmd. [Bàn giao Phase 07](PHASE07_SCORING_PRACTICE_HANDOFF.md)

Bản 0.8.0 đạt 188/188 test. Live smoke phát MIDI Mutopia bằng sampler rồi phát lại offline sau reload. [Bàn giao Phase 08](PHASE08_ONLINE_MUSIC_LIBRARY_HANDOFF.md)


## Phase 15A · Hoàn tất native và HTTPS staging

Ubuntu 24.04 WSL2 chạy `1.1.0-server-preview.3` ở `https://localhost:9443` với Caddy loopback, Unix socket private, cookie Secure riêng và registry staging. Hai owner qua TLS đã kiểm tra thư viện, Range, cache, job, arrangement, lịch sử, export, quota, session và restore. Docker static PASS, runtime UNKNOWN. Preview.2 ở 8767 và ZIP Windows Stable đã đối chiếu. Phase 15B và 15C chờ phê duyệt hạ tầng. [Bàn giao Phase 15A](PHASE15A_DEPLOYMENT_READINESS_HANDOFF.md)

## Phase 15B · Private HTTPS đã qua kiểm thử cô lập

Preview.4 sử dụng origin và cookie riêng, Caddy loopback trong WSL NAT, Unix socket và CA pilot. Chromium desktop viewport và Pixel 7 giả lập đã kiểm Studio, tenant, cảm ứng và AI. Windows Wi-Fi chưa bật forwarding 9444. Firewall Private đang tắt và cần xác nhận mạng, IP thiết bị và phạm vi thay đổi trước nghiệm thu trên điện thoại thật. [Bàn giao Phase 15B](PHASE15B_PRIVATE_NETWORK_HANDOFF.md)

## Phase 15C.1 · Home Lab WSL2

Docker Engine và Compose đã chạy. Piano Studio production build qua Caddy/Unix socket tại `https://localhost:9448` đã kiểm PCM, Basic Pitch CPU, auth, tenant, restart/recreate và restore volume. Portainer CE chạy HTTPS loopback ở `https://localhost:9446`. Admin tồn tại sau khi WSL chạy lại. Nghiệm thu dashboard cần phiên đăng nhập trong Chromium riêng. Wi-Fi Phase 15B hoãn. Tailscale management và Cloudflare demo có kế hoạch riêng. [Bàn giao Phase 15C.1](PHASE15C1_DOCKER_PORTAINER_HANDOFF.md)

## Phase 15C.2 · Bridge Tailscale quản trị đã thử cô lập

Windows Tailscale đang chạy, MagicDNS bật. Candidate `operator.example.invalid:10446`. Portainer local TLS, Docker inventory, bridge xác minh CA/SAN và rollback bridge đã kiểm. Serve, HTTPS cert tailnet, policy và điện thoại thật chờ duyệt. Cloudflare tunnel chưa mở. [Bàn giao 15C.2](PHASE15C2_TAILSCALE_MANAGEMENT_HANDOFF.md)

## Phase 15C.3 · Piano Studio Dev

Stack Docker dev riêng, profile `server-auth-tunnel`, Basic Pitch ONNX CPU, allowlist gateway/backend và volume riêng đã được kiểm thử tại loopback. Windows 220 regression, AI 10/10, Linux Native và Docker dev PASS. Quick Tunnel public đã qua kiểm thử HTTPS, AI, editor và cô lập owner. Chủ dự án xác nhận tiếng đàn trên 4G/5G. [Handoff và kết quả](PHASE15C3_CLOUDFLARE_DEV_HANDOFF.md)

## Phase 15C.4 · Giám sát vận hành

Kuma 2.5.13 đang phục vụ trên loopback 3001. Dashboard có 10 monitor, 8 active, 2 pause. Đã kiểm chứng sự cố/phục hồi, history sau restart và restore bản mã hóa chứa 1 user, 10 monitor, 18 heartbeat. Windows 220/220, AI 10/10, Linux Native, Docker và kiểm thử lại qua Cloudflare đạt. Công việc vận hành đang mở gồm gia hạn bốn chứng chỉ private và chọn lịch downtime backup Piano. Remote Tailscale chờ duyệt. [Bàn giao](HOMELAB_MASTER_HANDOFF.md)
