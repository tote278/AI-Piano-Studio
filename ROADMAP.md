# Lộ trình
| Phase | Kết quả cần đạt |
|---|---|
| 01 · Project Architecture | Cấu trúc nguồn, backend loopback, SQLite, pipeline kiểm tra và cách khởi chạy Windows. |
| 02 · UI Foundation | Studio song ngữ, bàn phím trực quan 88 phím, cuộn/zoom, bố cục timeline và công cụ hiển thị. |
| 03 · Piano Engine | Sample piano có giấy phép, cache, đa âm, sustain, volume/velocity, mapping chỉnh được, octave và chống kẹt nốt. |
| 04 · MIDI Engine | Import, tempo map, tracks, channels, velocity, transport, 10–200%, seek, transpose, hợp âm và export bản ghi. |
| 05 · Falling Notes Engine | Canvas dùng chung đồng hồ với MIDI/audio, clipping, hiển thị hai tay và fullscreen. |
| 06 · Guided Learning | Free/Auto/Guided/Wait/Falling, hợp âm, gợi ý phím laptop, nốt sắp tới và chọn tay. |
| 07 · Scoring & Practice | Game/Practice/Record, timing, Perfect/Good/Miss, combo, vòng lặp và đoạn cần luyện. |
| 08 · Online Music Library | Tìm tên/nghệ sĩ từ nguồn được phép, thư viện riêng, nhập MIDI/audio/URL và cache. |
| 09 · AI Audio-to-MIDI | Đã triển khai Basic Pitch ONNX CPU, SoundFile/soxr, hủy tiến trình, cache và thư viện. Chủ dự án chấp nhận giới hạn chất lượng. Basic Pitch Cân bằng là mặc định, Piano Clean phục vụ thử piano solo. |
| 09B · Chất lượng Audio-to-MIDI | Đã khóa và kiểm định Piano Clean. Giữ 0.8.0 vì sai số trường độ và recall quãng tám. [Bàn giao Phase 09B](PHASE09B_TRANSCRIPTION_QUALITY_HANDOFF.md) |
| 09C · Model piano chuyên dụng | Đã chấm ba cấu hình trên cùng MIDI và đánh giá sự khác biệt giữa key release và sounding end. Giữ 0.8.0. [Bàn giao Phase 09C](PHASE09C_SPECIALIZED_PIANO_HANDOFF.md) |
| 10 · Arrangement Studio | 0.10.0 với ba mức phối dựa trên quy tắc, piano roll, quantize, ánh xạ laptop và bản sao trong thư viện. [Bàn giao Phase 10](PHASE10_AI_ARRANGEMENT_HANDOFF.md) |
| 11 · Performance & Server Readiness | 0.11.0. Đã kiểm tra bundle, piano roll, AI worker, System Monitor, Windows và Linux loopback. [Bàn giao Phase 11](PHASE11_PERFORMANCE_HANDOFF.md) |
| 12 · Integration & Release | 1.0.0 Standalone Windows x64. Đóng gói runtime CPU, phát offline, sao lưu/khôi phục và kiểm thử relocation trên laptop. [Bàn giao Phase 12](PHASE12_RELEASE_HANDOFF.md) |
| 13 · Server Architecture & Docker | Server preview 1.1.0-server-preview.1 đã nghiệm thu Ubuntu 24.04 WSL2, Basic Pitch CPU, lifecycle, lưu trữ và restore. Có Dockerfile và Compose, kiểm thử container cần Engine. [Bàn giao Phase 13](PHASE13_SELF_HOSTED_SERVER_HANDOFF.md) |
| 14 · Authentication & Multi-user | 1.1.0-server-preview.2 trên WSL2/loopback. Auth, tenant, guest, admin, quota và restore đã kiểm thử. [Bàn giao Phase 14](PHASE14_MULTI_USER_HANDOFF.md) |
| 15A · Deployment Readiness & HTTPS | TLS loopback, ranh giới Caddy/UDS, cô lập qua proxy, giám sát, backup/restore và gói Linux preview.3. [Bàn giao Phase 15A](PHASE15A_DEPLOYMENT_READINESS_HANDOFF.md) |
| 15B · Điện thoại qua mạng riêng | Profile preview.4, HTTPS cô lập và mobile emulator đã nghiệm thu. Chờ duyệt Wi-Fi/firewall, allowlist thiết bị và kiểm điện thoại thật. [Bàn giao 15B](PHASE15B_PRIVATE_NETWORK_HANDOFF.md) |
| 15C.1 · Home Lab Docker và Portainer | Engine và ứng dụng chạy trên Docker WSL2. Portainer loopback, nghiệm thu authenticated dashboard theo bàn giao. [Phase 15C.1](PHASE15C1_DOCKER_PORTAINER_HANDOFF.md) |
| 15C.2 · Quản trị riêng | Bridge loopback và TLS upstream đã thử. Chờ policy nguồn, thiết bị admin, duyệt CT/Grants và nghiệm thu remote. [Bàn giao](PHASE15C2_TAILSCALE_MANAGEMENT_HANDOFF.md) |
| 15C.3 · Demo có kiểm soát | Profile dev và Compose riêng đã nghiệm thu. Quick Tunnel đã mở sau phê duyệt. Chủ dự án xác nhận tiếng đàn trên điện thoại 4G/5G. [Bàn giao Phase 15C.3](PHASE15C3_CLOUDFLARE_DEV_HANDOFF.md) |
| 15C.4 · Giám sát và bàn giao | Kuma local, 10 monitor, incident/recovery, encrypted restore và regression đã kiểm. Đề xuất nghiệm thu Home Lab 1.0 cho local/demo. Tailscale remote chờ policy và chứng chỉ. [Bàn giao tổng](HOMELAB_MASTER_HANDOFF.md) |

Windows stable là 1.0.0. Server-local có bản preview riêng. [Kế hoạch triển khai](DEPLOYMENT_PLAN.md). Kết quả nghiên cứu Phase 09, 09B và 09C lưu tại các báo cáo tương ứng. [Bàn giao Phase 09](PHASE09_AI_TRANSCRIPTION_HANDOFF.md). [Bàn giao Phase 08](PHASE08_ONLINE_MUSIC_LIBRARY_HANDOFF.md)
