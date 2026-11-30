import logging
import time
from collections.abc import Callable

from yoda.care.core import CareCore
from yoda.care.data import CareSettings, CareState
from yoda.care.portal import CarePortal

logger = logging.getLogger(__name__)


class Care:
    def __init__(
        self,
        *,
        settings: CareSettings,
        portal: CarePortal,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._portal = portal
        self._clock = clock
        self._state = CareState()

    async def notify_http_error(
        self,
        provider: str,
        locator: str,
        status_code: int,
    ) -> None:
        try:
            message = CareCore.prepare_http_error_alert(
                self._state,
                self._settings,
                provider=provider,
                locator=locator,
                status_code=status_code,
                now_monotonic=self._clock(),
            )
            if message is None:
                return
            await self._portal.send_alert(message)
        except Exception as exc:
            logger.warning(
                "Failed to dispatch critical provider HTTP alert "
                "(provider=%s, locator=%s, status=%s): %s",
                provider,
                locator,
                status_code,
                exc,
            )
