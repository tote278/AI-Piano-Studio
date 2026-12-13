# Phase 15C.2 · Quản trị qua Tailscale

Đã thấy adapter Tailscale phía Windows. Ubuntu 24.04 cũng có snap Tailscale và `snap.tailscale.tailscaled` đang active. Cần chủ dự án chọn một điểm quản trị ingress và xác nhận thiết bị/nhóm admin đang dùng. Giữ tailnet và chính sách đang có trong Phase 15C.1.

Ưu tiên ingress chỉ dành cho tailnet từ một listener loopback Portainer, có xác minh TLS end-to-end hoặc upstream localhost với policy cụ thể đã duyệt. Với Serve, xác nhận nơi tiến trình chạy có thể truy cập listener qua localhost, chứng chỉ tailnet và tên DNS mong muốn. Dùng Grants/ACL giới hạn thiết bị admin; kiểm tra cả tài khoản được phép lẫn tài khoản ngoài group. Nếu cần SSH, lập cổng/phạm vi riêng và kiểm ssh key hoặc Tailscale SSH phù hợp nền tảng.

Giữ Docker API bên trong Unix socket. Funnel, route subnet và exit node nằm ngoài phạm vi. Rollback tắt riêng Serve mapping của pilot và hoàn nguyên change bộ lọc đã duyệt. Xác minh Portainer loopback vẫn hoạt động. [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) · [Grants](https://tailscale.com/docs/features/access-control/grants)
