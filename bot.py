# -*- coding: utf-8 -*-

import asyncio
import logging
import os
import time
from collections import deque

from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError, RPCError

# ─── Загрузка переменных окружения ────────────────────────────────────────────
load_dotenv()

API_ID: int = int(os.environ["API_ID"])
API_HASH: str = os.environ["API_HASH"]
TARGET_USERNAME: str = os.environ.get("TARGET_USERNAME", "@aleksandr_dfix")

# ─── Логирование ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ─── Ключевые слова ───────────────────────────────────────────────────────────
KEYWORDS: list[str] = [
    "звукорежиссёр", "звукорежиссер", "звукорежиссура",
    "саунд-дизайн", "саунддизайн", "звуковой дизайн", "композитор",
    "музыка к видео", "озвучка", "дубляж", "закадровый", "чистка звука",
    "шумоподавление", "сведение", "мастеринг", "микширование", "звукомонтаж",
    "постпродакшн", "foley", "синхронизация звука",
]
# Нормализуем один раз при старте, а не при каждом сообщении
KEYWORDS_LOWER: list[str] = [kw.lower() for kw in KEYWORDS]

# ─── Защита от дублей ─────────────────────────────────────────────────────────
# deque с ограничением — не растёт бесконечно в памяти
MAX_HISTORY = 1000
sent_ids: deque[int] = deque(maxlen=MAX_HISTORY)

# ─── Клиент с настройками переподключения ─────────────────────────────────────
client = TelegramClient(
    "session_name",
    API_ID,
    API_HASH,
    connection_retries=10,       # кол-во попыток переподключения
    retry_delay=5,               # задержка между попытками (сек)
    auto_reconnect=True,
)


def build_message_link(chat, message_id: int) -> str:
    """Формирует корректную ссылку на сообщение для любого типа чата."""
    if hasattr(chat, "username") and chat.username:
        return f"https://t.me/{chat.username}/{message_id}"

    chat_id_str = str(chat.id)
    if chat_id_str.startswith("-100"):
        # Супергруппы и каналы
        peer_id = chat_id_str[4:]
    elif chat_id_str.startswith("-"):
        # Обычные группы
        peer_id = chat_id_str[1:]
    else:
        peer_id = chat_id_str

    return f"https://t.me/c/{peer_id}/{message_id}"


@client.on(events.NewMessage(incoming=True))
async def handler(event) -> None:
    message = event.message

    # Проверяем наличие текста
    if not message or not message.text:
        return

    # Игнорируем сообщения старше 5 минут
    if time.time() - message.date.timestamp() > 300:
        return

    # Защита от дублей
    if message.id in sent_ids:
        logger.debug("Сообщение %d уже было обработано, пропускаем.", message.id)
        return

    # Ищем совпадение с ключевыми словами
    text_lower = message.text.lower()
    matched_keyword = next(
        (kw for kw in KEYWORDS_LOWER if kw in text_lower), None
    )
    if matched_keyword is None:
        return

    logger.info("Найдено ключевое слово «%s» в сообщении %d.", matched_keyword, message.id)

    try:
        chat = await event.get_chat()
        link = build_message_link(chat, message.id)

        await client.send_message(
            TARGET_USERNAME,
            f"{message.text}\n\nСсылка на сообщение: {link}",
        )

        sent_ids.append(message.id)
        logger.info("Переслано сообщение %d → %s | %s", message.id, TARGET_USERNAME, link)

    except FloodWaitError as e:
        wait = e.seconds + 5
        logger.warning("FloodWaitError: ждём %d секунд перед повтором.", wait)
        await asyncio.sleep(wait)

    except RPCError as e:
        logger.error("Telegram RPC ошибка для сообщения %d: %s", message.id, e)

    except Exception as e:
        logger.exception("Неожиданная ошибка при обработке сообщения %d: %s", message.id, e)


async def main() -> None:
    logger.info("Запуск клиента...")
    try:
        await client.start()
        logger.info("Бот запущен. Нажмите Ctrl+C для выхода.")
        await client.run_until_disconnected()
    except KeyboardInterrupt:
        logger.info("Прерывание работы бота пользователем.")
    except Exception as e:
        logger.exception("Критическая ошибка: %s", e)
    finally:
        logger.info("Завершение работы бота...")
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
