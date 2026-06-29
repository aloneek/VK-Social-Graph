import os
import time
from collections.abc import Generator

import requests


class VKClient:
    """Базовый HTTP-клиент для VK API с автоматическим rate-limiting."""

    BASE_URL = "https://api.vk.com/method/"
    API_VERSION = "5.131"
    REQUEST_DELAY = 0.34  # лимит VK: ~3 запроса/сек

    def __init__(self, token: str | None = None):
        """Инициализирует клиент. Токен берётся из аргумента или переменной VK_TOKEN."""
        self.token = token or os.environ.get("VK_TOKEN")
        if not self.token:
            raise ValueError("VK_TOKEN не задан. Передай token= или установи переменную VK_TOKEN.")
        self._last_request = 0.0

    def _call(self, method: str, **params) -> dict:
        """Выполняет запрос к VK API с соблюдением задержки между вызовами."""
        params.update({"access_token": self.token, "v": self.API_VERSION})

        elapsed = time.monotonic() - self._last_request
        if elapsed < self.REQUEST_DELAY:
            time.sleep(self.REQUEST_DELAY - elapsed)

        response = requests.get(self.BASE_URL + method, params=params, timeout=10)
        response.raise_for_status()
        self._last_request = time.monotonic()

        data = response.json()
        if "error" in data:
            err = data["error"]
            raise RuntimeError(
                f"Ошибка VK API {err['error_code']}: {err['error_msg']}"
            )
        return data["response"]


class VKUser(VKClient):
    """Методы VK API для работы с пользователями и друзьями."""

    def get_user_info(self, user_id: int | str, fields: str = "screen_name") -> dict:
        """Возвращает информацию о пользователе по ID или screen_name."""
        users = self._call("users.get", user_ids=user_id, fields=fields)
        if not users:
            raise ValueError(f"Пользователь {user_id!r} не найден.")
        return users[0]

    def get_friends(self, user_id: int | str, fields: str = "first_name,last_name,screen_name") -> list[dict]:
        """Возвращает список друзей пользователя с именами."""
        result = self._call(
            "friends.get",
            user_id=user_id,
            fields=fields,
            order="hints",
        )
        return result.get("items", [])

    def get_mutual_friends(
        self, source_uid: int | str, target_uid: int | str
    ) -> list[int]:
        """Возвращает список ID общих друзей двух пользователей."""
        result = self._call(
            "friends.getMutual",
            source_uid=source_uid,
            target_uid=target_uid,
        )
        return result if isinstance(result, list) else []

    def get_friends_of_friends(
        self, user_id: int | str, delay: float = 0.34
    ) -> Generator[tuple[dict, list[dict]], None, None]:
        """Генератор: выдаёт (друг, список_его_друзей) для каждого активного друга.

        Дополнительный sleep(delay) между запросами поверх встроенного
        rate-limiting — защита от бана при массовом обходе второго уровня.
        """
        level1 = self.get_friends(user_id)
        for friend in level1:
            if friend.get("deactivated"):
                continue
            try:
                their_friends = self.get_friends(friend["id"])
            except RuntimeError:
                their_friends = []
            yield friend, their_friends
            time.sleep(delay)
