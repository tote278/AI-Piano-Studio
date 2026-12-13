# Kế hoạch sau bản Windows 1.0.0

| Profile | Hiện trạng và bước tiếp theo |
|---|---|
| Standalone Windows | Python nhúng, dependency khóa hash, cùng origin, SQLite/Basic Pitch CPU, launcher loopback và sao lưu ZIP. |
| Self-hosted laptop/VM | Xác minh chính sách mạng và HTTPS trong VM cô lập; kiểm thử tài nguyên, đường dẫn, truy cập reverse proxy và backup volume. |
| Linux/cloud | Ubuntu 24.04 WSL đã chạy API, dist, SQLite và MIDI. Worker Basic Pitch Linux và bảo mật server cần nghiệm thu riêng. |

Browser tiếp tục chạy Salamander, AudioContext, MIDI transport và clock. Server phục vụ API, database, media, library, queue và worker. Web Crypto để tạo fingerprint cần HTTPS hoặc loopback.

## Kết quả Phase 13

Ubuntu 24.04 WSL2 đã chạy Basic Pitch CPU với khóa Linux, controller worker, restore và browser Windows tại loopback. Dockerfile, Compose và proxy sẵn để thử với Docker Engine. Khâu nghiệm thu container còn chờ Engine và Compose. [Bàn giao Phase 13](PHASE13_SELF_HOSTED_SERVER_HANDOFF.md)

## Kết quả Phase 14

Server-auth preview chạy loopback với Argon2id, tenant khác thư mục, quota, phiên và admin. Backup v5 của operator giữ riêng. Docker và HTTPS public còn chờ nghiệm thu. [Bàn giao Phase 14](PHASE14_MULTI_USER_HANDOFF.md) · [Kiến trúc bảo mật](SECURITY_ARCHITECTURE.md)

## Phạm vi ban đầu của Phase 13

1. Khóa wheel CPU Linux theo kiến trúc, Python và hash, gồm ONNX Runtime, NumPy, SciPy, SoundFile, libsndfile, soxr và QuickJS.
2. Kiểm chứng process group, quyền owner, reaping, cancellation, giới hạn CPU/RAM, timeout, server crash và orphan recovery.
3. Xây Dockerfile nhiều stage và Compose, chạy với user dịch vụ, volume riêng cho model/data, khôi phục thử bằng volume và truy vấn health.
4. Thử reverse proxy trong môi trường cô lập trước khi triển khai. Kiểm chứng HTTPS, Host/Origin/Fetch Metadata, upload lớn, timeouts và đường dẫn tĩnh.
5. Phase 14 xử lý xác thực, multi-user, phân quyền, quota và tách dữ liệu. Phase 15 hoàn thiện vận hành cloud, sao lưu, quan sát và triển khai.

[Đối chiếu server](SERVER_READINESS.md)
