"""Read-back by VieNeu-TTS (alune/tts.py), with a fake model: the real one needs ~600 MB."""

import io
import sys
import wave

import pytest

from alune import tts
from alune.config import get_settings
from tests.test_api_session_actions import client, login  # noqa: F401


class FakeVieneu:
    calls = 0

    def infer(self, text: str, **kwargs: object) -> list[float]:
        FakeVieneu.calls += 1
        return [0.0, 0.5, -0.5, 2.0] * 600  # 0.1 s; 2.0 must be clipped


@pytest.fixture
def vieneu(monkeypatch):
    monkeypatch.setenv("TTS_ENGINE", "vieneu")
    get_settings.cache_clear()
    FakeVieneu.calls = 0
    monkeypatch.setattr(tts, "_model", FakeVieneu())
    monkeypatch.setattr(tts, "_failed", False)
    monkeypatch.setattr(tts, "_cache", tts.OrderedDict())
    yield
    get_settings.cache_clear()


def test_off_by_default() -> None:
    get_settings.cache_clear()
    assert not tts.enabled()
    assert tts.speak("Chuyển 150 nghìn cho Khoa.") is None


def test_speaks_a_wav_and_caches_it(vieneu) -> None:
    audio = tts.speak("Chuyển 150 nghìn cho Khoa.")
    assert audio is not None
    with wave.open(io.BytesIO(audio)) as wav:
        assert (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 24_000)
        assert wav.getnframes() == 2400
    assert tts.speak("Chuyển 150 nghìn cho Khoa.") == audio
    assert FakeVieneu.calls == 1


def test_a_model_that_cannot_load_falls_back(monkeypatch) -> None:
    monkeypatch.setenv("TTS_ENGINE", "vieneu")
    get_settings.cache_clear()
    monkeypatch.setattr(tts, "_model", None)
    monkeypatch.setattr(tts, "_failed", False)
    monkeypatch.setitem(sys.modules, "vieneu", None)  # import fails
    try:
        assert tts.speak("Xin chào") is None
        assert not tts.enabled()
    finally:
        get_settings.cache_clear()


def test_api_without_vieneu_tells_the_browser_to_read(client) -> None:  # noqa: F811
    headers = login(client)
    assert client.get("/api/voice/speech", headers=headers).json() == {"engine": "browser"}
    res = client.post("/api/voice/speech", headers=headers, json={"text": "Xin chào"})
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "tts_unavailable"


def test_api_with_vieneu_returns_audio(client, vieneu) -> None:  # noqa: F811
    headers = login(client)
    assert client.get("/api/voice/speech", headers=headers).json() == {"engine": "vieneu"}
    res = client.post("/api/voice/speech", headers=headers, json={"text": "Xin chào"})
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/wav"
    assert res.content[:4] == b"RIFF"


def test_api_needs_a_session(client) -> None:  # noqa: F811
    assert client.post("/api/voice/speech", json={"text": "Xin chào"}).status_code == 401
