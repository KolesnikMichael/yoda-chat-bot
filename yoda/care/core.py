import re

from yoda.care.data import (
    DEFAULT_CARE_COOLDOWN_SECONDS,
    AlertKey,
    CareSettings,
    CareState,
)

CRITICAL_HTTP_STATUS_CODES: frozenset[int] = frozenset(
    {400, 401, 402, 403, 404, 410, 422, 432, 433}
)

_SIGNED_DECIMAL = re.compile(r"[+-]?[0-9]+$")


class CareCore:
    @staticmethod
    def parse_settings(settings: dict) -> CareSettings:
        care = settings.get("care")
        if not isinstance(care, dict):
            raise ValueError("Invalid care")
        return CareSettings(
            admin_chat_id=_parse_admin_chat_id(care.get("admin_chat_id", _MISSING)),
            cooldown_seconds=_parse_cooldown_seconds(care),
        )

    @staticmethod
    def is_critical_status(status_code: int) -> bool:
        if isinstance(status_code, bool) or not isinstance(status_code, int):
            return False
        return status_code in CRITICAL_HTTP_STATUS_CODES

    @staticmethod
    def should_send_alert(
        last_sent_at: dict[AlertKey, float],
        key: AlertKey,
        *,
        now_monotonic: float,
        cooldown_seconds: int,
    ) -> bool:
        previous = last_sent_at.get(key)
        if previous is None:
            return True
        return (now_monotonic - previous) >= cooldown_seconds

    @staticmethod
    def format_critical_http_alert(
        provider: str,
        locator: str,
        status_code: int,
    ) -> str:
        return (
            f"Critical provider HTTP {status_code}: "
            f"provider={provider}, target={locator}"
        )

    @staticmethod
    def prepare_http_error_alert(
        state: CareState,
        settings: CareSettings,
        *,
        provider: str,
        locator: str,
        status_code: int,
        now_monotonic: float,
    ) -> str | None:
        if not CareCore.is_critical_status(status_code):
            return None
        key: AlertKey = (provider, locator, status_code)
        if not CareCore.should_send_alert(
            state.last_sent_at,
            key,
            now_monotonic=now_monotonic,
            cooldown_seconds=settings.cooldown_seconds,
        ):
            return None
        state.last_sent_at[key] = now_monotonic
        return CareCore.format_critical_http_alert(provider, locator, status_code)


class _Missing:
    pass


_MISSING = _Missing()


def _parse_admin_chat_id(raw: object) -> int:
    if isinstance(raw, bool) or isinstance(raw, _Missing) or raw is None:
        raise ValueError("Invalid care.admin_chat_id")
    if isinstance(raw, int):
        value = raw
    elif isinstance(raw, str):
        text = raw.strip()
        if _SIGNED_DECIMAL.fullmatch(text) is None:
            raise ValueError("Invalid care.admin_chat_id")
        value = int(text, 10)
    else:
        raise ValueError("Invalid care.admin_chat_id")
    if value == 0:
        raise ValueError("Invalid care.admin_chat_id")
    return value


def _parse_cooldown_seconds(care: dict) -> int:
    if "cooldown_seconds" not in care:
        return DEFAULT_CARE_COOLDOWN_SECONDS
    raw = care["cooldown_seconds"]
    if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
        raise ValueError("Invalid care.cooldown_seconds")
    return raw
