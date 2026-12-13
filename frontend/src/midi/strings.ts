const vi={
  open:'Mở MIDI',play:'Phát nhạc',pause:'Tạm dừng',resume:'Tiếp tục',stop:'Dừng',speed:'Tốc độ MIDI',transpose:'Chuyển giọng MIDI',seek:'Vị trí MIDI',
  record:'Ghi',stopRecord:'Dừng ghi',export:'Xuất MIDI',empty:'Chưa có bản nhạc',tracks:'track',notes:'nốt',skipped:'nốt bỏ qua',warnings:'cảnh báo',
  chord:'Hợp âm · manual + MIDI (không tính đuôi release)',recordInfo:'Chỉ ghi keyboard/pointer và pedal manual',noChord:'—',
  idle:'Chưa ghi',recording:'Đang ghi',readyRecord:'Bản ghi sẵn sàng',limit:'Bản ghi đạt giới hạn',
  states:{waiting:'Đang chờ bạn đánh',empty:'Chưa có MIDI',ready:'Sẵn sàng',preparing:'Đang nạp sample',playing:'Đang phát',paused:'Đã tạm dừng',ended:'Đã kết thúc',error:'Lỗi âm thanh · thử phát lại'},
  errors:{invalid:'File MIDI không hợp lệ hoặc bị cắt cụt.',format:'Chỉ hỗ trợ SMF format 0 và 1.',smpte:'Chưa hỗ trợ SMPTE time division.',limit:'File vượt giới hạn (8 MiB, 256 track, 200.000 event, 2 giờ).',empty:'File không có nốt nhạc.',extension:'Chọn file .mid hoặc .midi.',audio:'Không thực hiện được. Hãy thử lại sau khi bật âm thanh.'},
  policy:'Piano cho các track giai điệu · bỏ kênh trống 10 và nốt ngoài A0–C8 · seek có thể đánh lại nốt đang ngân.',
}
const en:typeof vi={
  open:'Open MIDI',play:'Play',pause:'Pause',resume:'Resume',stop:'Stop',speed:'MIDI speed',transpose:'MIDI transpose',seek:'MIDI position',
  record:'Record',stopRecord:'Stop recording',export:'Export MIDI',empty:'No score loaded',tracks:'tracks',notes:'notes',skipped:'skipped notes',warnings:'warnings',
  chord:'Chord · manual + MIDI (excluding release tails)',recordInfo:'Records keyboard/pointer and manual pedal only',noChord:'—',
  idle:'No recording',recording:'Recording',readyRecord:'Recording ready',limit:'Recording limit reached',
  states:{waiting:'Waiting for your notes',empty:'No MIDI',ready:'Ready',preparing:'Loading samples',playing:'Playing',paused:'Paused',ended:'Ended',error:'Audio error · retry Play'},
  errors:{invalid:'Invalid or truncated MIDI file.',format:'Only SMF formats 0 and 1 are supported.',smpte:'SMPTE time division is not supported.',limit:'File exceeds limits (8 MiB, 256 tracks, 200,000 events, 2 hours).',empty:'The file contains no notes.',extension:'Choose a .mid or .midi file.',audio:'Action failed. Enable audio and retry.'},
  policy:'Piano for melodic tracks · skips drum channel 10 and notes outside A0–C8 · seek may retrigger active notes.',
}
export const midiCopy={vi,en}
