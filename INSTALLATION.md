# Cài và chạy AI Piano Studio 1.0.0

Dùng Windows x64 và trình duyệt hỗ trợ Web Audio, chẳng hạn Edge hiện có trên Windows 11.

1. Tải ZIP từ nơi dự án cung cấp và đối chiếu tệp SHA-256 đi kèm.
2. Giải nén toàn bộ ZIP vào thư mục người dùng có quyền ghi. Mở thư mục vừa giải nén, sau đó bấm đúp **start.cmd**.
3. Chờ cửa sổ launcher in URL. Trình duyệt mặc định mở sau khi API xác nhận đọc được cơ sở dữ liệu. Nếu mở trình duyệt bị chặn, dùng URL đã in. Giữ cửa sổ launcher trong khi sử dụng.
4. Bấm đúp **stop.cmd** để tắt đúng phiên đang chạy. Mở lại bằng **start.cmd**.

Gói Windows có Python 3.12.10 nhúng, dependency production, Salamander và Basic Pitch ONNX CPU. Node.js, Python cài sẵn và VS Code không cần dùng để chạy gói. Trên máy đã nghiệm thu, chơi piano, MIDI và Basic Pitch hoạt động ngoại tuyến. Khám phá nhạc cần kết nối Internet.

Mặc định ứng dụng dùng loopback và cổng 8765. Nếu cổng đang bận, launcher chọn một cổng còn trống và in URL mới. Thư viện và lịch sử lấy từ cùng thư mục dữ liệu. Cài đặt giao diện trong trình duyệt gắn theo origin, nên một cổng mới có thể mở bằng cài đặt trình duyệt mặc định.

Dữ liệu mặc định nằm ở `%LOCALAPPDATA%\AiPianoStudio`. Nếu đã sử dụng bản cũ, tắt phiên đó trước khi chạy v1.0.0 và sao lưu dữ liệu. Trong Studio, mở **Cài đặt → Sao lưu và khôi phục** để tải ZIP hoặc chuẩn bị khôi phục. Giới hạn dữ liệu giải nén cho một ZIP là 4 GiB. Trình duyệt cần đủ bộ nhớ để tải và máy cần đủ dung lượng cho ZIP, dữ liệu đã giải nén và bản rollback. Sau khi xác nhận ZIP, chạy **stop.cmd** rồi **start.cmd**. Launcher giữ dữ liệu trước đó trong thư mục `backups\before-restore-…` bên trong thư mục dữ liệu. Không thay đổi tệp dữ liệu trong lúc Studio đang chạy.

Người dùng nâng cao có thể đặt `PIANO_STUDIO_DATA`, `UVICORN_PORT`, hoặc `UVICORN_HOST` với `127.0.0.1`, `localhost` hay `::1`. Nếu launcher báo lỗi, mở `launcher-errors.log` trong thư mục dữ liệu. Xem thêm [hướng dẫn sử dụng](USER_GUIDE.md), [ghi chú phát hành](RELEASE_NOTES_1.0.0.md) và `LICENSES/` trong ZIP.

## Nền tảng đã kiểm thử

Bộ cài được thử trong đường dẫn tiếng Việt có dấu và khoảng trắng, với thư mục dữ liệu mới và PATH chỉ chứa thư mục của Windows, trên laptop phát triển. Khả năng chạy lần đầu trên máy Windows sạch còn cần kiểm thử. Browser dùng Web Audio trên loopback. Kiến trúc phát hành là x64. [CPython 3.12.10](https://www.python.org/downloads/release/python-31210/) · [Python Windows embeddable](https://docs.python.org/3.12/using/windows.html) · [Microsoft VC++ Redistributable](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)
