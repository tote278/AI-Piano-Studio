# Tiêu chí nghiệm thu Phase 09 · 30/11/2026

Tiêu chí đặt trước lần chạy mô hình đầu tiên. Fixture cuối dùng Salamander qua PianoEngine OfflineAudioContext, lịch phát đã biết. Toàn bộ nốt trong danh sách final bên dưới đều tham gia tính điểm. Fixture kỹ thuật và đoạn thử preset riêng, giữ preset mặc định 0.5 / 0.3 / 127.7 ms cho acceptance.

- PASS chất lượng piano sạch khi onset F1 ≥ 0,90 trên toàn bộ fixture final WAV, matching một-một cùng pitch trong 50 ms. Báo riêng MP3 và onset+offset (sai số offset ≤ max(50 ms, 20% trường độ thật)). Offset và mixed là chỉ số mô tả.
- Final gồm đơn âm nhiều quãng, giai điệu, hợp âm trưởng/thứ, nốt lặp, trường độ chồng và nốt dài qua biên cửa sổ. Không bỏ nốt có lỗi. Báo FP/FN, MAE onset/trường độ, histogram và bản MIDI GT/output.
- Silence phải trả 0 nốt. Suy luận và playback ngoại tuyến, kiểm parser và cancel tiến trình thật phải đạt. Mốc tốc độ 10/30/60/180 giây là phép đo, không phải cam kết.
