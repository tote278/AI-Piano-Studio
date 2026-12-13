# AI Piano Studio · Hướng dẫn quản trị

Server-auth thử nghiệm trên laptop dùng **http://127.0.0.1:8767** với dữ liệu riêng, mặc định ở `~/.local/share/ai-piano-studio-phase14/data` trong Ubuntu. Các lệnh bên dưới chạy với đúng checkout Phase 14 có `dist` đã build. Bản 8766 và Windows Stable có thao tác vận hành riêng.

## Tạo admin đầu tiên

Từ PowerShell tại workspace, dùng bản dựng đã kiểm thử. Lệnh tạo account yêu cầu terminal tương tác, nhập mật khẩu bằng getpass, mật khẩu từ 12 đến 128 ký tự.

```powershell
$preview = Join-Path (Get-Location) '.release-build\phase14-work'
wsl -d Ubuntu-24.04 --cd "$preview" -- env PIANO_PROFILE=server-auth bash scripts/linux_server.sh stop
wsl -d Ubuntu-24.04 --cd "$preview" -- bash scripts/auth_admin.sh create-admin
wsl -d Ubuntu-24.04 --cd "$preview" -- env PIANO_PROFILE=server-auth bash scripts/linux_server.sh start
```

Nếu server đã dừng, bắt đầu từ lệnh tạo admin. Đăng nhập và mở **Quản trị**. Dashboard có tổng tài khoản, tài khoản có phiên, queue, lưu trữ, RSS, tình trạng SQLite và phiên bản. Admin có thể tạo tài khoản thường, khóa/mở, thu hồi phiên, chỉnh quota, hủy job và đọc nhật ký giới hạn. Bản thử không có tài khoản mặc định. Dùng admin riêng cho tác vụ vận hành.

## Cấu hình

| Biến | Mặc định |
|---|---|
| `PIANO_PROFILE` | Đặt `server-auth` cho phiên này. |
| `PIANO_SERVER_PORT` | `8767`. |
| `PIANO_AUTH_REGISTER` | `0`. Đặt `1` khi muốn mở tự đăng ký. |
| `PIANO_ACCOUNT_QUOTA_MIB` | `500` cho tài khoản mới. |
| `PIANO_AUTH_QUEUE` / `PIANO_AUTH_USER_WAITING` | `12` tổng active + queued, `3` queued mỗi người. |
| `PIANO_SESSION_SECONDS` | `28800`. |
| `PIANO_MAX_ACCOUNTS` | `50`. |
| `PIANO_AUTH_LOGIN_PER_MIN` | `16` theo IP loopback. Mỗi username có tối đa 6 lần/phút. |
| `PIANO_AUTH_REGISTER_PER_10MIN` | `6` đăng ký theo IP trong 10 phút. |
| `PIANO_AUTH_UPLOAD_PER_MIN` / `PIANO_AUTH_AI_PER_MIN` | `20` lần upload và `15` lần gửi AI trong một phút theo tài khoản. |

Các profile dùng `bash scripts/linux_server.sh status`, `logs`, `start`, `stop`, `restart` với cùng biến môi trường và data. Đổi biến rồi restart đúng phiên. Dùng `PIANO_SERVER_HOME` riêng cho Linux auth runtime khi cần. [Vận hành Linux](SERVER_OPERATIONS.md)

## Sao lưu máy chủ và chuyển v4

Sau đây là lệnh trong Ubuntu, với `export PIANO_PROFILE=server-auth` và `PIANO_STUDIO_DATA` của phiên auth. Dừng đúng phiên và giữ file ZIP ngoài thư mục dữ liệu. Backup gồm database tài khoản và các DB/media theo owner. ZIP chứa password hash, cần filesystem riêng hoặc lưu trữ được mã hóa khi sao chép.

```bash
bash scripts/linux_server.sh stop
bash scripts/auth_admin.sh backup --archive "$HOME/studio-auth-v5.zip"
bash scripts/auth_admin.sh restore --archive "$HOME/studio-auth-v5.zip" --target "$HOME/studio-auth-restored"
```

Restore hỏi gõ `RESTORE` và chỉ nhận thư mục đích mới. Chạy với `PIANO_STUDIO_DATA` trỏ tới đích để kiểm tra. Giữ thư mục gốc trong quá trình chuyển cấu hình và dùng lại nó nếu cần rollback. Các phiên trong bản backup được loại khỏi bản phục hồi.

Để nhập backup Phase 12/13 schema v4, tạo một tài khoản đích chưa mở dữ liệu Studio, dừng server-auth và chỉ rõ username trong CLI. Nhập đúng owner và cần xác nhận `MIGRATE`. Workspace Windows và database nguồn giữ nguyên.

```bash
bash scripts/auth_admin.sh migrate-v4 --archive "$HOME/studio-v4.zip" --owner nguoidung
```

ZIP user export mang dữ liệu của riêng tài khoản, phù hợp quy trình nhập v4 khi được operator chỉ định. [Hướng dẫn người dùng](USER_MANAGEMENT.md) · [Kiến trúc bảo mật](SECURITY_ARCHITECTURE.md)
