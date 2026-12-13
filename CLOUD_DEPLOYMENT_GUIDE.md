# Phase 15C · Kế hoạch cloud

Mục tiêu ban đầu là Linux amd64, 2 vCPU, 4 GiB RAM và 20–40 GB SSD, một Uvicorn process, Basic Pitch ONNX CPU một worker, SQLite, proxy TLS. Đây là cấu hình để đo trên VM thử. Capacity được quyết định sau khi đo RSS, CPU, disk và queue với workload thực. Public deployment đang ở trạng thái NOT_STARTED.

## Chuẩn bị

- Chọn Ubuntu 24.04 amd64 trên VPS hoặc EC2. Chọn vùng dựa trên độ trễ và nơi lưu dữ liệu. Dùng volume bền vững cho registry, owner DB và media, chung filesystem cho thao tác atomically. Tách backup đã mã hóa và thử restore sang volume mới.
- Dùng tài khoản dịch vụ non-root và SSH key. Giới hạn SSH theo VPN/bastion hoặc IP operator đã duyệt. Bước đầu dùng loopback staging với SSH tunnel cho operator. Trao quyền ingress công khai chỉ sau khi duyệt domain, chứng chỉ, firewall, account policy và kiểm thử từ bên ngoài.
- Giữ secret, token proxy, mật khẩu và TLS key ngoài Git, image và archive. Truyền qua tệp quyền hạn chế hoặc secret store đã chọn. Phân quyền backup, access audit và thu hồi phiên khi bàn giao.
- Chọn domain sau khi có phê duyệt. Trước public cần profile dành cho domain chính xác và certificate hợp lệ từ CA công khai, tiếp tục đặt Uvicorn sau Unix socket. Duyệt firewall/security group cho TCP 443 và 80 nếu cần ACME HTTP challenge. Giữ dashboard admin và dữ liệu owner sau cookie/CSRF. Nghiệm thu lại mọi boundary khi hostname và ingress thay đổi.

## Đường chạy từ source và Docker

1. **Native.** Xác minh SHA-256 gói Linux, giải nén vào đường dẫn versioned, dùng Python 3.12 và Caddy đã xác minh. Bootstrap runtime và model. Dùng data path trên volume bền vững và operator CLI tạo admin. Khởi động loopback staging, đo trên VM qua tunnel và thực hiện [HTTPS Deployment](HTTPS_DEPLOYMENT.md).
2. **Docker.** Với Engine và Compose đã duyệt, xác minh cấu hình merged, build từ gói, kiểm thử auth, worker CPU, restart, recreate và dữ liệu volume. Giữ Compose publish loopback trong thử nghiệm. Kiểm tra lại quyền UID 10001 và Caddy/UDS. [Docker deployment](DOCKER_DEPLOYMENT.md)
3. Sau khi hostname được duyệt, triển khai proxy với đúng chứng chỉ và profile mới theo checklist. Duy trì archive cũ và registry backup cho rollback. Đo lần lượt 2–5 user đồng thời, queue wait và thời gian file 180 giây. Tinh chỉnh quota, giới hạn upload và theo dõi kích thước backup trước tăng số tài khoản.
4. Giám sát health TLS, hạn leaf, CPU/RAM, SQLite quick check, disk free, queue wait, lỗi upload và tuổi backup. Theo dõi chi phí instance theo giờ, ổ đĩa/snapshot, egress, log, backup, domain và IPv4 công cộng nếu dùng. Chốt ngân sách và cảnh báo trước khi cấp tài nguyên. [AWS EC2 pricing](https://aws.amazon.com/ec2/pricing/) · [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)

Chờ chủ dự án chọn nền tảng, vùng, ngân sách và phương án mạng trước khi thực hiện Phase 15C.
