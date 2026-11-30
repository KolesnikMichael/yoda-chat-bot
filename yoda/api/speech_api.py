import asyncio
import urllib.error
from collections.abc import Awaitable, Callable
from pathlib import Path


class SpeechApi:
    def __init__(
        self,
        *,
        on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None,
    ) -> None:
        self._on_http_error = on_http_error

    async def speech_to_text(self, audio_file_path: str | Path, language: str) -> str:
        text, status_code = await asyncio.to_thread(
            self._speech_to_text_sync, Path(audio_file_path), language,
        )
        if status_code is not None and self._on_http_error is not None:
            await self._on_http_error("google_speech", "speech_to_text", status_code)
        return text

    def _speech_to_text_sync(
        self, audio_file_path: Path, language: str,
    ) -> tuple[str, int | None]:
        import speech_recognition

        recognizer = speech_recognition.Recognizer()

        try:
            with speech_recognition.AudioFile(f"{audio_file_path}") as source:
                audio_data = recognizer.record(source)
                text = recognizer.recognize_google(audio_data, language=language)
        except speech_recognition.UnknownValueError:
            return "", None
        except speech_recognition.RequestError as exc:
            return "", _http_status_code(exc)
        except urllib.error.HTTPError as exc:
            return "", _http_status_code(exc)

        return text, None


def _http_status_code(exc: BaseException) -> int | None:
    if isinstance(exc, urllib.error.HTTPError):
        return _status_value(exc)
    linked = exc.__cause__ if exc.__cause__ is not None else exc.__context__
    if isinstance(linked, urllib.error.HTTPError):
        return _status_value(linked)
    return None


def _status_value(exc: urllib.error.HTTPError) -> int | None:
    code = exc.code
    if isinstance(code, bool) or not isinstance(code, int):
        return None
    return code
