# AI Piano Studio · vận hành server-local

Chạy từ thư mục dự án trong Ubuntu. Trên Windows, thêm `wsl -d Ubuntu-24.04 --` trước lệnh `bash` bên dưới.

```bash
bash scripts/linux_server.sh start
bash scripts/linux_server.sh status
bash scripts/linux_server.sh logs
bash scripts/linux_server.sh stop
bash scripts/linux_server.sh restart
```

`run` chạy foreground. `start` chạy nền và ghi log vào `server.log` trong thư mục dữ liệu. Stop ghi một yêu cầu có token của phiên giữ khóa. Uvicorn ngừng nhận kết nối, đóng tải nền và thu hồi worker. Nếu đổi cấu hình, dừng phiên đang chạy rồi start lại với giá trị mới.

| Biến | Mặc định và ý nghĩa |
|---|---|
| `PIANO_SERVER_PORT` | `8766`, cổng loopback. |
| `PIANO_SERVER_HOME` | Thư mục runtime dưới XDG hoặc home của Ubuntu. |
| `PIANO_STUDIO_DATA` | `data/` dưới thư mục runtime. Một tiến trình Uvicorn cho mỗi thư mục. |
| `PIANO_LOG_LEVEL` | `info`. Log request tắt mặc định. |
| `PIANO_WORKER_CPU_SECONDS` | 180 giây CPU mềm, cứng sau đó 5 giây. Wall timeout 900 giây ở queue. |
| `PIANO_WORKER_AS_MIB` | 2.048 MiB địa chỉ ảo của worker. RSS ở Hệ thống là số đo khác. |

## Sao lưu, chuyển và phục hồi

Cài đặt → Sao lưu và khôi phục xuất SQLite v4, media, kết quả AI và cài đặt trình duyệt. Chọn ZIP, xác nhận và restart để áp dụng. Dữ liệu trước restore được chuyển vào `backups/before-restore-…` trong data. SQLite, media và thư mục AI đi theo cùng một bản sao. Hãy chờ hoặc hủy tác vụ AI đang chạy trước khi sao lưu hoặc lên lịch khôi phục.

Có thể xuất và nhập ZIP từ CLI. CLI export thu dữ liệu backend. Dùng UI để kèm preferences trong trình duyệt.

```bash
bash scripts/linux_server.sh backup studio-backup.zip
bash scripts/linux_server.sh restore studio-backup.zip
bash scripts/linux_server.sh restart
```

Để thử restore, đặt `PIANO_STUDIO_DATA` sang một thư mục riêng và dùng cổng còn trống cho toàn bộ chuỗi start/restore/restart. Kiểm lại bài, lịch sử và media rồi tắt phiên thử. Restore cũ giữ CRC/schema/SHA và từ chối path traversal. Khi rollback, dừng server trước, giữ lại bộ dữ liệu hiện tại và phục hồi đồng bộ database, sidecar SQLite nếu có và các thư mục media từ bản trước lần restore.

## Theo dõi và sự cố

Cài đặt → Hệ thống hiển thị profile, OS/WSL/container, Python, backend RSS, worker RSS, queue, SQLite và dung lượng thư viện. Từ Windows có thể kiểm health bằng `curl.exe --noproxy "*" http://127.0.0.1:8766/api/health`. Với cổng khác hãy dùng URL do `status` in.

Nếu health lỗi, đọc log trong thư mục dữ liệu, kiểm tra quyền ghi và tên cổng. Nếu inference báo không sẵn sàng, chạy bootstrap để kiểm lại runtime và model. Sau crash, phiên mới chờ worker cũ nhả lease, dọn đầu ra tạm và đánh dấu job chưa hoàn thành với `server_restart`. Có thể gửi lại job từ cùng nguồn audio. [Thiết lập native](SERVER_SETUP.md) · [Docker](DOCKER_DEPLOYMENT.md)
