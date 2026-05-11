"""Управление Telegram-клиентом и топиками группы."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.tl.functions.messages import (
    CreateForumTopicRequest,
    GetForumTopicsRequest,
)

if TYPE_CHECKING:
    from telethon.tl.types import Channel

from tg_publisher.config import Config

logger = logging.getLogger(__name__)


async def create_client(config: Config) -> TelegramClient:
    """Создаёт и авторизует Telegram-клиент."""
    client = TelegramClient(config.session_name, config.api_id, config.api_hash)
    await client.start(phone=config.phone)
    logger.info("✅ Авторизация в Telegram выполнена")
    return client


async def resolve_group(client: TelegramClient, group_username: str) -> "Channel":
    """Получает объект группы по username или invite-ссылке."""
    entity = await client.get_entity(group_username)
    logger.info(f"✅ Группа найдена: {entity.title} (id={entity.id})")
    return entity


async def get_existing_topics(
    client: TelegramClient, group: "Channel"
) -> dict[str, int]:
    """Получает список существующих топиков в группе.

    Возвращает маппинг {название_топика: topic_id}.
    """
    topics_map: dict[str, int] = {}
    offset_date = None
    offset_id = 0
    offset_topic = 0

    while True:
        try:
            result = await client(
                GetForumTopicsRequest(
                    peer=group,
                    offset_date=offset_date,
                    offset_id=offset_id,
                    offset_topic=offset_topic,
                    limit=100,
                )
            )
        except FloodWaitError as e:
            logger.warning(f"⏳ FloodWait: ожидание {e.seconds} сек...")
            await asyncio.sleep(e.seconds)
            continue

        if not result.topics:
            break

        for topic in result.topics:
            topics_map[topic.title] = topic.id

        if len(result.topics) < 100:
            break

        last = result.topics[-1]
        offset_id = last.id
        offset_topic = last.id

    logger.info(f"📋 Найдено существующих топиков: {len(topics_map)}")
    return topics_map


async def ensure_topic(
    client: TelegramClient,
    group: "Channel",
    topic_name: str,
    existing_topics: dict[str, int],
) -> int:
    """Создаёт топик или возвращает ID существующего."""
    if topic_name in existing_topics:
        topic_id = existing_topics[topic_name]
        logger.info(f"♻️  Топик '{topic_name}' уже существует (id={topic_id})")
        return topic_id

    max_retries = 5
    for attempt in range(max_retries):
        try:
            result = await client(
                CreateForumTopicRequest(
                    peer=group,
                    title=topic_name,
                    icon_color=0x6FB9F0,
                )
            )
            # Извлекаем topic_id из ответа
            topic_id = None
            for update in result.updates:
                if hasattr(update, "message") and hasattr(update.message, "reply_to"):
                    reply_to = update.message.reply_to
                    if hasattr(reply_to, "reply_to_top_id") and reply_to.reply_to_top_id:
                        topic_id = reply_to.reply_to_top_id
                        break
                    if hasattr(reply_to, "reply_to_msg_id"):
                        topic_id = reply_to.reply_to_msg_id
                        break
            if topic_id is None:
                raise RuntimeError(
                    f"Не удалось извлечь topic_id из ответа: {result}"
                )
            existing_topics[topic_name] = topic_id
            logger.info(f"✅ Создан топик '{topic_name}' (id={topic_id})")
            return topic_id
        except FloodWaitError as e:
            logger.warning(
                f"⏳ FloodWait при создании топика: ожидание {e.seconds} сек..."
            )
            await asyncio.sleep(e.seconds)
        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(
                    f"⚠️  Ошибка создания топика (попытка {attempt + 1}): {e}"
                )
                await asyncio.sleep(3)
            else:
                raise

    raise RuntimeError(f"Не удалось создать топик '{topic_name}' после {max_retries} попыток")
