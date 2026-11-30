from yoda.api.telegram_api import TelegramApi


class CarePortal:
    def __init__(self, *, telegram_api: TelegramApi, bot: object, admin_chat_id: int) -> None:
        self._telegram_api = telegram_api
        self._bot = bot
        self._admin_chat_id = admin_chat_id

    async def send_alert(self, message: str) -> None:
        await self._telegram_api.send_message(
            self._bot,
            chat_id=self._admin_chat_id,
            message=message,
            parse_mode=None,
        )
