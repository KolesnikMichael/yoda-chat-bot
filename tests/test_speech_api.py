import asyncio
import threading
import urllib.error
from email.message import Message

import pytest

from yoda.api.speech_api import SpeechApi


def _http_error(status_code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "https://www.google.com/speech-api/v2/recognize",
        status_code,
        "error",
        Message(),
        None,
    )


def _patch_recognizer(monkeypatch: pytest.MonkeyPatch, recognize) -> None:
    import speech_recognition

    class FakeAudioFile:
        def __init__(self, path: object) -> None:
            self.path = path

        def __enter__(self) -> object:
            return object()

        def __exit__(self, *args: object) -> bool:
            return False

    monkeypatch.setattr(speech_recognition, "AudioFile", FakeAudioFile)
    monkeypatch.setattr(speech_recognition.Recognizer, "record", lambda self, source: object())
    monkeypatch.setattr(speech_recognition.Recognizer, "recognize_google", recognize)


@pytest.mark.asyncio
async def test_speech_to_text_on_http_error_reports_on_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import speech_recognition

    worker_ident: list[int] = []

    def recognize(self, audio_data: object, language: str) -> str:
        worker_ident.append(threading.get_ident())
        try:
            raise _http_error(403)
        except urllib.error.HTTPError:
            raise speech_recognition.RequestError("recognition request failed: Forbidden")

    _patch_recognizer(monkeypatch, recognize)
    loop = asyncio.get_running_loop()
    reported: list[tuple[str, str, int]] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        assert asyncio.get_running_loop() is loop
        assert threading.get_ident() != worker_ident[0]
        reported.append((provider, locator, status_code))

    api = SpeechApi(on_http_error=on_http_error)
    assert await api.speech_to_text("missing.wav", "ru-RU") == ""
    assert reported == [("google_speech", "speech_to_text", 403)]


@pytest.mark.asyncio
async def test_speech_to_text_on_http_error_reads_direct_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def recognize(self, audio_data: object, language: str) -> str:
        raise _http_error(401)

    _patch_recognizer(monkeypatch, recognize)
    reported: list[tuple[str, str, int]] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    api = SpeechApi(on_http_error=on_http_error)
    assert await api.speech_to_text("missing.wav", "ru-RU") == ""
    assert reported == [("google_speech", "speech_to_text", 401)]


@pytest.mark.asyncio
async def test_speech_to_text_on_http_error_reads_explicit_cause(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import speech_recognition

    def recognize(self, audio_data: object, language: str) -> str:
        raise speech_recognition.RequestError("recognition request failed") from _http_error(422)

    _patch_recognizer(monkeypatch, recognize)
    reported: list[int] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append(status_code)

    api = SpeechApi(on_http_error=on_http_error)
    assert await api.speech_to_text("missing.wav", "en-US") == ""
    assert reported == [422]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["unknown", "urlerror"])
async def test_speech_to_text_skips_non_http_failures(
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    import speech_recognition

    def recognize(self, audio_data: object, language: str) -> str:
        if kind == "unknown":
            raise speech_recognition.UnknownValueError()
        try:
            raise urllib.error.URLError("timed out")
        except urllib.error.URLError:
            raise speech_recognition.RequestError("recognition connection failed: timed out")

    _patch_recognizer(monkeypatch, recognize)
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    api = SpeechApi(on_http_error=on_http_error)
    assert await api.speech_to_text("missing.wav", "ru-RU") == ""
    assert reported == []


@pytest.mark.asyncio
async def test_speech_to_text_returns_transcript(monkeypatch: pytest.MonkeyPatch) -> None:
    def recognize(self, audio_data: object, language: str) -> str:
        assert language == "ru-RU"
        return "hello there"

    _patch_recognizer(monkeypatch, recognize)
    api = SpeechApi()
    assert api._on_http_error is None
    assert await api.speech_to_text("clip.wav", "ru-RU") == "hello there"
