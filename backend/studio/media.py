import base64
import json
import wave
from pathlib import Path
from typing import Any

import quickjs  # type: ignore[import-untyped]

from .provider import LibraryError

MIB = 1024 * 1024
LIMIT = 64 * MIB
MIDI_LIMIT = 8 * MIB
MIME = {"midi": "audio/midi", "wav": "audio/wav", "mp3": "audio/mpeg"}


def mp3_duration(data: bytes) -> float:
    pos = 0
    if data.startswith(b"ID3") and len(data) >= 10:
        sizes = data[6:10]
        if any(i >= 128 for i in sizes):
            raise LibraryError("invalid_audio")
        pos = 10 + sum(v << (7 * (3 - i)) for i, v in enumerate(sizes)) + (10 if data[5] & 16 else 0)
    end = len(data)
    if data[-128:-125] == b"TAG":
        end -= 128
    duration = 0.0
    frames = 0
    while pos + 4 <= end:
        h = int.from_bytes(data[pos : pos + 4], "big")
        version = (h >> 19) & 3
        bitrate = (h >> 12) & 15
        rate = (h >> 10) & 3
        if h >> 21 != 2047 or version == 1 or (h >> 17) & 3 != 1 or bitrate in (0, 15) or rate == 3:
            break
        sample = (44100, 48000, 32000)[rate] // ({3: 1, 2: 2, 0: 4}[version])
        kbps = (
            (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
            if version == 3
            else (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
        )[bitrate]
        pos += (144000 if version == 3 else 72000) * kbps // sample + ((h >> 9) & 1)
        duration += (1152 if version == 3 else 576) / sample
        frames += 1
    if frames < 2 or pos > end or end - pos > 2048 or any(data[pos:end]):
        raise LibraryError("invalid_audio")
    return duration


def inspect(path: Path, name: str) -> dict[str, Any]:
    size = path.stat().st_size
    suffix = Path(name).suffix.lower()
    if size > LIMIT or (suffix in (".mid", ".midi") and size > MIDI_LIMIT):
        raise LibraryError("size", 413)
    if suffix in (".mid", ".midi"):
        data = path.read_bytes()
        if not data.startswith(b"MThd"):
            raise LibraryError("invalid_midi")
        ctx = quickjs.Context()
        ctx.set_memory_limit(160 * MIB)
        ctx.set_time_limit(10)
        ctx.eval((Path(__file__).parent / "generated/validate-midi.js").read_text("utf-8"))
        ctx.set("payload", base64.b64encode(data).decode("ascii"))
        try:
            info = json.loads(ctx.eval("StudioMidi.inspect(payload)"))
        except quickjs.JSException as exc:
            raise LibraryError("invalid_midi") from exc
        return {**info, "format": "midi"}
    if suffix == ".wav":
        try:
            with wave.open(str(path), "rb") as audio:
                frames, rate = audio.getnframes(), audio.getframerate()
                width = audio.getnchannels() * audio.getsampwidth()
                if not 0 < frames * width <= size or not 0 < rate <= 384000:
                    raise LibraryError("invalid_audio")
                audio.setpos(frames - 1)
                if len(audio.readframes(1)) != width:
                    raise LibraryError("invalid_audio")
                duration = frames / rate
        except (wave.Error, EOFError, ValueError) as exc:
            raise LibraryError("invalid_audio") from exc
        return {"format": "wav", "duration": duration}
    if suffix == ".mp3":
        return {"format": "mp3", "duration": mp3_duration(path.read_bytes())}
    raise LibraryError("format")
