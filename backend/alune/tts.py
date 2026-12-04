"""
Read-back sentences spoken by VieNeu-TTS (github.com/pnnbao97/VieNeu-TTS), when enabled.

On by default. VieNeu v3 Nano needs about 600 MB of RAM on its own: the Docker image installs
it for a 2 GB instance. Without the package (a plain local install) or on any error the app
uses the browser's own voice; `pip install vieneu` locally, or TTS_ENGINE=browser to turn off.
Any failure here falls back to the browser voice; it never blocks a transfer.
"""

import io
import logging
import threading
import wave
from collections import OrderedDict
from typing import Any

from alune.config import get_settings

log = logging.getLogger(__name__)

SAMPLE_RATE = 24_000  # VieNeu v3 output
_CACHE_SIZE = 64  # read-backs repeat a lot ("Mình chưa nghe rõ số tiền...")

_lock = threading.Lock()  # one synthesis at a time: it uses every CPU core it gets
_model: Any = None
_failed = False
_cache: OrderedDict[str, bytes] = OrderedDict()


def enabled() -> bool:
    return get_settings().tts_engine == "vieneu" and not _failed


def _load() -> Any:
    """The model, loaded on first use. Caller holds _lock."""
    global _model, _failed
    if _model is None and not _failed:
        try:
            from vieneu import Vieneu  # optional dependency, not in requirements.txt

            _model = Vieneu(mode="v3nano")
            log.info("tts.vieneu_loaded")
        except Exception:  # missing package, no model files, out of memory...
            _failed = True
            log.exception("tts.vieneu_unavailable")
    return _model


def warm_up() -> None:
    """Load the model in the background so the first read-back is not slow."""

    def load() -> None:
        with _lock:
            _load()

    if enabled():
        threading.Thread(target=load, daemon=True).start()


def speak(text: str) -> bytes | None:
    """A WAV file of `text`, or None when VieNeu is off or failed."""
    if not enabled():
        return None
    with _lock:
        if text in _cache:
            _cache.move_to_end(text)
            return _cache[text]
        model = _load()
        if model is None:
            return None
        settings = get_settings()
        extra = {"sway": -1} if settings.tts_steps <= 8 else {}
        try:
            audio = model.infer(text, voice=settings.tts_voice, steps=settings.tts_steps, **extra)
        except Exception:
            log.exception("tts.vieneu_infer_failed")
            return None
        data = to_wav(audio)
        _cache[text] = data
        if len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
        return data


def to_wav(samples: Any) -> bytes:
    """Float samples in [-1, 1] -> 16-bit mono WAV bytes."""
    import numpy as np

    pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0) * 32767).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()
