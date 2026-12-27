"""Offline speech recognition for Ogg and WebM recordings."""

import sys
from io import BytesIO
from pathlib import Path
from threading import Lock


_directory = Path(__file__).resolve().parent / ".voice"
_lock = Lock()
_model = None


def transcribe(data: bytes) -> str:
    global _model
    with _lock:
        if _model is None:
            packages = _directory / "packages"
            if packages.is_dir() and str(packages) not in sys.path:
                sys.path.append(str(packages))
            from faster_whisper import WhisperModel

            _model = WhisperModel(
                str(_directory / "base"), device="cpu", compute_type="int8",
                local_files_only=True, cpu_threads=6,
            )
        segments, _ = _model.transcribe(
            BytesIO(data), vad_filter=True, beam_size=1,
            condition_on_previous_text=False,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()
