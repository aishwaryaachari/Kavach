from __future__ import annotations

import importlib.util
import io
import json
import math
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_TRANSCRIPT_BYTES = 2 * 1024 * 1024

AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".webm", ".flac", ".aac", ".amr", ".3gp"}
TRANSCRIPT_EXTENSIONS = {".txt", ".srt", ".vtt"}

TIMECODE_RE = re.compile(
    r"(\d{1,2}:)?\d{2}:\d{2}[,.]\d{3}\s*-->\s*(\d{1,2}:)?\d{2}:\d{2}[,.]\d{3}"
)


def _extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def _seconds_from_timecode(raw: str) -> float:
    clean = raw.strip().replace(",", ".")
    parts = [float(p) for p in clean.split(":")]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    return parts[0] if parts else 0.0


def parse_transcript_file(data: bytes, filename: str) -> tuple[str, list[dict[str, Any]]]:
    """Decode a UTF-8 transcript or SRT/VTT subtitle sidecar; return text and timed cues."""
    text = data.decode("utf-8", errors="replace").strip()
    ext = _extension(filename)
    if ext not in {".srt", ".vtt"}:
        return text, []

    lines = text.splitlines()
    cues: list[dict[str, Any]] = []
    i = 0
    while i < len(lines):
        match = TIMECODE_RE.search(lines[i])
        if match:
            start_raw, end_raw = match.group(0).split("-->")
            i += 1
            body: list[str] = []
            while i < len(lines) and lines[i].strip() and not TIMECODE_RE.search(lines[i]):
                body.append(lines[i].strip())
                i += 1
            cues.append({
                "start": _seconds_from_timecode(start_raw),
                "end": _seconds_from_timecode(end_raw),
                "text": " ".join(body),
            })
        else:
            i += 1

    combined = " ".join(c["text"] for c in cues).strip() or text
    return combined, cues


def _probe_with_ffprobe(data: bytes, extension: str) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "format=duration:stream=sample_rate,channels", "-of", "json",
                "-f", extension.lstrip("."), "pipe:0",
            ],
            input=data,
            capture_output=True,
            timeout=6,
            check=False,
        )
        if proc.returncode != 0:
            return {}
        info = json.loads(proc.stdout.decode("utf-8", errors="replace"))
        streams = info.get("streams") or []
        return {
            "duration_seconds": round(float(info.get("format", {}).get("duration", 0)), 2) or None,
            "sample_rate": int(streams[0]["sample_rate"]) if streams and streams[0].get("sample_rate") else None,
            "channels": int(streams[0]["channels"]) if streams and streams[0].get("channels") else None,
        }
    except Exception:
        return {}


def inspect_audio(data: bytes, filename: str) -> dict[str, Any]:
    """Inspect uploaded audio bytes and return genuine acoustic metadata."""
    ext = _extension(filename)
    meta: dict[str, Any] = {
        "filename": filename,
        "extension": ext or None,
        "size_bytes": len(data),
        "format": ext.lstrip(".").upper() or "unknown",
        "audio_valid": bool(data),
        "note": "Waveform metrics extracted locally; phrase analysis uses the provided transcript.",
    }
    if not data:
        meta["audio_valid"] = False
        meta["note"] = "Empty file uploaded."
        return meta

    if ext == ".wav":
        try:
            with wave.open(io.BytesIO(data), "rb") as wf:
                channels = wf.getnchannels()
                sample_rate = wf.getframerate()
                sample_width = wf.getsampwidth()
                frames = wf.readframes(wf.getnframes())
                duration = round(wf.getnframes() / sample_rate, 2) if sample_rate else None
            import audioop

            window = max(1, sample_width * channels * int(sample_rate * 0.05)) if sample_rate else len(frames)
            rms_values = [
                audioop.rms(frames[i:i + window], sample_width)
                for i in range(0, len(frames), window)
            ]
            rms_values = [v for v in rms_values if v > 0]
            peak = max(rms_values) if rms_values else 0
            active = sum(1 for v in rms_values if peak > 0 and v >= peak * 0.08)
            speech_ratio = round(active / len(rms_values), 3) if rms_values else 0.0
            meta.update({
                "duration_seconds": duration,
                "sample_rate": sample_rate,
                "channels": channels,
                "sample_width_bytes": sample_width,
                "rms_peak": peak,
                "speech_activity_ratio": speech_ratio,
                "clipped": peak >= (2 ** (8 * sample_width - 1)) * 0.95,
            })
        except Exception as exc:
            meta["audio_valid"] = False
            meta["note"] = f"WAV header could not be parsed: {exc}"
        return meta

    probed = _probe_with_ffprobe(data, ext or ".mp3")
    if probed:
        meta.update(probed)
        meta["note"] = "Container metadata extracted via ffprobe; phrase analysis uses the provided transcript."
    else:
        meta["note"] = (
            "Compressed audio accepted without local decoding; attach a transcript or SRT/VTT sidecar "
            "for phrase-level fraud analysis."
        )
    return meta


def asr_status() -> dict[str, Any]:
    available = importlib.util.find_spec("faster_whisper") is not None
    return {
        "offline_asr_available": available,
        "engine": "faster-whisper" if available else None,
        "guidance": (
            "Transcripts can be provided as pasted text, a .txt/.srt/.vtt upload, or an optional "
            "offline faster-whisper installation."
        ),
    }


def transcribe_audio(data: bytes, filename: str) -> tuple[str | None, str | None]:
    """Optional offline ASR hook. Returns (transcript, error_reason)."""
    if importlib.util.find_spec("faster_whisper") is None:
        return None, (
            "No local speech-to-text engine is installed. Paste the call transcript or upload a "
            ".txt/.srt/.vtt sidecar to analyse the audio's statements."
        )
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel("base", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(io.BytesIO(data), language="en")
        text = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
        return text or None, None
    except Exception as exc:
        return None, f"Offline transcription failed: {exc}"


def make_demo_audio(duration_seconds: float = 8.0) -> bytes:
    """Generate a short synthetic WAV demo clip (clearly not a real phone recording)."""
    sample_rate = 8000
    total = int(sample_rate * duration_seconds)
    syllables = [220, 260, 310, 240, 290, 210, 330, 250]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total):
            t = i / sample_rate
            syllable = int(t * 4) % len(syllables)
            envelope = 0.5 + 0.5 * math.sin(2 * math.pi * 2.5 * t)
            tone = math.sin(2 * math.pi * syllables[syllable] * t) * 0.25 * envelope
            frames.extend(struct.pack("<h", int(tone * 32767)))
        wf.writeframes(bytes(frames))
    return buf.getvalue()
