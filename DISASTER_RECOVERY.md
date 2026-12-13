# Sao lưu và khôi phục server v5

Backup chứa password hash, registry và dữ liệu riêng của người dùng. Thực hiện trên filesystem Linux, trong thư mục thuộc operator, mode 0700. Khi đưa archive khỏi máy, dùng đích mã hóa và giới hạn quyền đọc. Giữ khóa giải mã ở nơi có thể phục hồi độc lập. User export là bản sao riêng của owner, dành cho chủ tài khoản.

## Sao lưu native

```bash
export PIANO_PROFILE=server-auth-https
# Nếu chạy instance tùy chỉnh, export PIANO_SERVER_HOME, PIANO_STUDIO_DATA,
# PIANO_TLS_BUNDLE và PIANO_TLS_ORIGIN giống lúc start.
backup="$HOME/private-piano-backups"
mkdir -m 700 -p -- "$backup"
bash scripts/https_staging.sh stop
bash scripts/backup_staging.sh "$backup"
bash scripts/https_staging.sh start
```

Script ghi ZIP v5 và file `.sha256`. Chọn một backup đã hoàn thành rồi chạy `sha256sum -c <tên-file.zip.sha256>` từ thư mục backup. Registry và DB từng owner dùng SQLite Backup API. Lease buộc backup offline. Operator kiểm lại status sau khi khởi động. Admin Monitor đọc thời điểm backup gần nhất từ marker bên trong instance.

Gợi ý retention cho dữ liệu ít biến động là 7 bản ngày và 4 bản tuần. Theo dõi dung lượng thực và xác minh checksum của bản mới trước khi dọn bản cũ. Chụp thêm một bản trước thay đổi phiên bản hoặc di trú. Lịch vận hành cần được chủ dự án phê duyệt.

## Khôi phục độc lập

```bash
export PIANO_PROFILE=server-auth-https
archive="/path/to/verified/studio-v5-YYYYMMDDThhmmssZ.zip"
target="$HOME/.local/share/ai-piano-studio-phase15a/restore-drill"
bash scripts/auth_admin.sh restore --archive "$archive" --target "$target"
# Nhập RESTORE. Target phải là đường dẫn chưa tồn tại trong thư mục cha đã có.
export PIANO_STUDIO_DATA="$target"
export PIANO_TLS_ORIGIN=https://localhost:9445
bash scripts/https_staging.sh start
bash scripts/https_staging.sh status
```

Sau restore, xác minh login của các owner mẫu, SHA-256 media/MIDI, bản phối và Game History. Dùng cookie đã có trước backup để xác minh backend yêu cầu login lại. Kiểm tenant thứ hai bị từ chối asset/Range, job và lịch sử đứng tên tenant thứ nhất. Sau diễn tập, dừng đúng instance restore bằng cùng cổng và data. Khi cutover được duyệt, giữ thư mục gốc và dừng hai instance trước khi cấu hình đổi data. Rollback dùng thư mục gốc với lệnh start của operator. Ghi lại thời điểm downtime và bản backup đã dùng.

Với Docker staging, dừng cả hai service trước maintenance. Dùng một container operator từ chính image `studio` với `--no-deps` và cùng volume nguồn, mount thư mục backup UID 10001 riêng, chạy `python -m backend.studio.auth_ops backup --archive /backup/<tên>.zip`. Xác minh SHA-256 trên host. Restore vào thư mục mới trên volume độc lập (ví dụ `--target /restore/data`), rồi chuyển mount dữ liệu trong Compose sau khi duyệt. Quy trình container cần rehearsal trên Engine. [Docker deployment](DOCKER_DEPLOYMENT.md)
