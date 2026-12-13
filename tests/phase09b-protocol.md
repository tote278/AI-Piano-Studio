# Phase 09B · protocol khóa trước khi tuning

Dùng MIDI Phase 09 và WAV nguyên byte, onset cùng pitch ≤50 ms, matching hai phía tối đa; offset ≤ max(50 ms, 20% độ dài thật). Đo cả release phím và end theo CC64. Decay là tín hiệu quan sát được sau release, không có nhãn thời điểm âm tắt tuyệt đối. Báo toàn bộ đoạn gồm nốt yếu, hợp âm rộng, lặp và pedal. Xuất macro (trung bình các đoạn) và micro (gộp TP/FP/FN).

Ba tập dùng các seed 17101–17104, 28301–28304 và 39401–39404 cho development, validation và frozen holdout. Mỗi seed tạo một bản riêng bằng cùng sampler production. Manifest giữ hash WAV, MIDI, lịch nốt và mã sinh. Tạo trước, chỉ mở tensor/điểm holdout sau khi đã ghi cấu hình, thuật toán và hash ứng viên. Dùng MAESTRO ba bản khác nhau thuộc test split để mô tả khả năng tổng quát sau khi khóa cấu hình, không chọn tham số theo MAESTRO. Chấm hỗn hợp theo phần piano có nhãn.

Tối ưu trên development, tinh chỉnh quanh ứng viên tốt, so validation một lượt. Xếp hạng ưu tiên recall ≥0,95, rồi onset F1 + 0,25 × offset F1 − 0,0002 × duration MAE (ms). Giữ suppressor nếu cải thiện validation và không mất quá 1 điểm phần trăm recall. So với detector gốc trên cùng dữ liệu. Sau khóa chỉ chạy holdout, xuất bằng chứng, benchmark và regression. Thay đổi sau khi xem điểm sẽ cần holdout độc lập mới.

Gate bắt buộc: F1 fixture 30 nốt ≥0,90; duration MAE ≤222,649 ms; F1 onset+offset tăng cho fixture và holdout. Holdout micro onset F1 ≥0,90 và recall ≥0,95. Recall của nhóm octave thực và lặp ≥0,90 và không giảm quá 0,05 so với gốc. MIDI parse đúng, không nốt kẹt, có PCM. Benchmark median 3 lần ở 180 s ≤10 s và peak ≤512 MiB. Test kỹ thuật, upstream, regression, launcher và offline phải đạt trước khi nâng version.
