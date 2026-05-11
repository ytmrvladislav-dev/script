"""Логика публикации постов с идемпотентностью и логированием."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from telethon.errors import FloodWaitError

if TYPE_CHECKING:
    from telethon import TelegramClient
    from telethon.tl.types import Channel

from tg_publisher.formatter import md_to_telegram_html
from tg_publisher.parser import Block, Post

logger = logging.getLogger(__name__)


def load_publish_log(log_file: str) -> list[dict[str, Any]]:
    """Загружает лог публикаций из JSON-файла."""
    if not os.path.exists(log_file):
        return []
    with open(log_file, "r", encoding="utf-8") as f:
        return json.load(f)


def save_publish_log(log_file: str, log_entries: list[dict[str, Any]]) -> None:
    """Сохраняет лог публикаций в JSON-файл."""
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(log_entries, f, ensure_ascii=False, indent=2)


def is_post_published(
    log_entries: list[dict[str, Any]], block_name: str, post_title: str
) -> bool:
    """Проверяет, был ли пост уже опубликован (идемпотентность)."""
    return any(
        entry["block"] == block_name and entry["post_title"] == post_title
        for entry in log_entries
    )


async def publish_post(
    client: "TelegramClient",
    group: "Channel",
    topic_id: int,
    block_name: str,
    post: Post,
    log_entries: list[dict[str, Any]],
    log_file: str,
    delay: int,
) -> bool:
    """Публикует один пост в топик с обработкой FloodWait.

    Возвращает True, если пост был опубликован (или уже существовал).
    """
    if is_post_published(log_entries, block_name, post.title):
        logger.info(f"⏭️  Пост '{post.title}' в блоке '{block_name}' уже опубликован")
        return False

    formatted_title = f"<b>📌 {_escape_html(post.title)}</b>"
    formatted_text = md_to_telegram_html(post.text)
    message_text = f"{formatted_title}\n\n{formatted_text}"

    # Telegram ограничивает длину сообщения 4096 символами
    if len(message_text) > 4096:
        message_text = message_text[:4090] + "\n..."

    max_retries = 5
    for attempt in range(max_retries):
        try:
            msg = await client.send_message(
                group,
                message_text,
                reply_to=topic_id,
                parse_mode="html",
            )

            entry = {
                "block": block_name,
                "post_title": post.title,
                "topic_id": topic_id,
                "message_id": msg.id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            log_entries.append(entry)
            save_publish_log(log_file, log_entries)

            logger.info(
                f"✅ Опубликован пост '{post.title}' "
                f"в блок '{block_name}' (msg_id={msg.id})"
            )
            await asyncio.sleep(delay)
            return True

        except FloodWaitError as e:
            logger.warning(
                f"⏳ FloodWait: ожидание {e.seconds} сек "
                f"(попытка {attempt + 1}/{max_retries})"
            )
            await asyncio.sleep(e.seconds)

        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(
                    f"⚠️  Ошибка публикации (попытка {attempt + 1}): {e}"
                )
                await asyncio.sleep(5)
            else:
                logger.error(f"❌ Не удалось опубликовать пост '{post.title}': {e}")
                raise

    return False


async def publish_all(
    client: "TelegramClient",
    group: "Channel",
    blocks: list[Block],
    topics_map: dict[str, int],
    log_file: str,
    delay: int,
) -> tuple[int, int]:
    """Публикует все посты из блоков.

    Возвращает (опубликовано_новых, пропущено_существующих).
    """
    log_entries = load_publish_log(log_file)
    published = 0
    skipped = 0

    for block in blocks:
        topic_id = topics_map[block.name]
        logger.info(f"📂 Публикация блока '{block.name}' (topic_id={topic_id})")

        for post in block.posts:
            was_new = await publish_post(
                client, group, topic_id, block.name, post,
                log_entries, log_file, delay,
            )
            if was_new:
                published += 1
            else:
                skipped += 1

    return published, skipped


def _escape_html(text: str) -> str:
    """Экранирует HTML-спецсимволы для заголовка."""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    return text
