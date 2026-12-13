# Portainer CE quản trị local

Portainer 2.45.4 LTS amd64 dùng digest `sha256:0896b627101b651102f4890968a39f6c245f05bf64f028f4723258cc831e2b3e`. Địa chỉ WSL qua Windows localhost relay là `https://localhost:9446`. Chứng chỉ leaf do CA Home Lab riêng ký. Dùng browser có CA riêng của phiên quản trị hoặc kiểm qua client với CA đã xác nhận. [Portainer TLS](https://docs.portainer.io/advanced/ssl) · [Portainer CE trên Linux](https://docs.portainer.io/start/install-ce/server/docker/linux)

## Thiết lập admin

Chạy trong terminal Ubuntu để hiển thị setup token từ log đúng container.

```bash
bash deploy/homelab/scripts/portainer_setup.sh
```

Script hiển thị giá trị trên terminal, ghi receipt đã che giá trị. Dán token mới nhất vào ô **Setup token**. Đặt mật khẩu của bạn trong trình duyệt, tạo user rồi chọn **Get Started** cho môi trường local. Nếu setup báo hết hạn, restart chỉ container Portainer để sinh token mới. Token của lần start cũ hết hiệu lực. [Setup token từ phiên 2.43](https://github.com/portainer/portainer/issues/13250) · [Timeout cài lần đầu](https://docs.portainer.io/faqs/installing/your-portainer-instance-has-timed-out-for-security-purposes-error-fix)

`InstanceID` trong kết quả `/api/status` chỉ định danh bản cài. Sau khi đăng nhập, kiểm môi trường local qua Unix socket, Containers, Images, Networks, Volumes, logs và stats. Chỉ thử điều khiển container mang tên dùng thử của Home Lab. Cấu hình Compose trong Git là nguồn chính. Dashboard có quyền quản trị daemon nên giữ phiên và tài khoản riêng.

## Tình trạng TLS local và từ xa

Edge có thể báo Not secure nếu kho trust của trình duyệt thiếu CA Home Lab. Kiểm chain và SAN bằng client trust riêng đã nghiệm thu, như Chromium profile riêng. Xác minh HTTPS tailnet là gate khác và cần cert trên đúng tên `.ts.net`. Duyệt trước khi bật HTTPS Certificates vì hostname có thể xuất hiện ở CT. Portainer configuration backup dùng API backup của Portainer qua phiên admin TLS; archive và mật khẩu backup lưu riêng trong filesystem Ubuntu ngoài Git. [Phase 15C.2](PHASE15C2_TAILSCALE_MANAGEMENT_HANDOFF.md)

Với audit hoặc backup online thủ công, chạy `python3 deploy/homelab/scripts/portainer_audit.py` tại Ubuntu. Nhập xác thực trực tiếp trong terminal. Archive và key tìm ở `~/.local/share/ai-piano-studio-phase15c2/portainer-backup`, trong hai thư mục riêng. Lưu key riêng khi sao chép archive ra ngoài máy. Archive này khôi phục cấu hình Portainer, còn dữ liệu Studio dùng backup v5. [Phạm vi backup](https://docs.portainer.io/faqs/getting-started/what-does-portainers-backup-include)
