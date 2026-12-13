# AI Piano Studio · thiết lập server-local

Bản thử nghiệm `1.1.0-server-preview.1` chạy một người dùng trên Ubuntu 24.04 x86_64 với Python 3.12. Bản Windows Standalone có launcher và ZIP 1.0.0 riêng. Profile `server-public` chưa khả dụng.

## Chạy trên laptop Windows có WSL2

Chạy tại thư mục dự án. Build frontend bằng Node.js đã có trên Windows rồi bootstrap runtime trong Ubuntu. Linux venv dùng đúng wheel theo khóa SHA-256.

```powershell
Set-Location 'C:/work/AI-Piano-Studio'
npm.cmd run build
wsl -d Ubuntu-24.04 -- bash scripts/bootstrap_linux.sh
wsl -d Ubuntu-24.04 -- bash scripts/linux_server.sh start
wsl -d Ubuntu-24.04 -- bash scripts/linux_server.sh status
```

Mở **http://127.0.0.1:8766** trên Windows. Đây là URL đã xác minh trên laptop. Nếu cổng đang bận, đặt cổng riêng, ví dụ `wsl -d Ubuntu-24.04 -- env PIANO_SERVER_PORT=8767 bash scripts/linux_server.sh start`. Uvicorn dùng loopback trong WSL. Browser dùng Web Audio, sampler và MIDI clock, FastAPI lưu SQLite/media và chạy Basic Pitch CPU.

Bootstrap dùng `$XDG_DATA_HOME/ai-piano-studio-phase13` hoặc `~/.local/share/ai-piano-studio-phase13`. Tùy chọn `PIANO_SERVER_HOME` thay đổi nơi chứa venv, wheel và model. Dữ liệu mặc định ở `data/` trong thư mục đó. Có thể đặt `PIANO_STUDIO_DATA` thành một thư mục Linux có quyền ghi riêng. Cấu hình vận hành dùng cùng thư mục dữ liệu giữa các lệnh. Ưu tiên filesystem Linux để dùng SQLite/flock và tránh dùng chung với dữ liệu Windows.

Sau khi wheel và model đã có, bootstrap ngoại tuyến bằng `PIANO_OFFLINE=1 bash scripts/bootstrap_linux.sh` trong Ubuntu. Nếu đang dựng một bản sao đã tải wheel mà chưa có model, có thể cung cấp bản model gốc đã lưu bằng `PIANO_MODEL_FILE=/path/nmp.onnx`. Script đối chiếu SHA-256 model với manifest. Server khởi động với các tệp runtime sẵn có.

Ubuntu native ngoài WSL dùng cùng script trong thư mục dự án, sau khi có `dist` và JS validator từ `npm run build`. Điều kiện ban đầu gồm Python 3.12 có venv và các thư viện hệ điều hành dùng được bởi wheel Linux x64. [Các lệnh vận hành](SERVER_OPERATIONS.md) · [Cấu hình Docker](DOCKER_DEPLOYMENT.md)
