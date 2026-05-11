"""Финальная верификация: проверка и дополнение недостающих постов."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from telethon import TelegramClient
    from telethon.tl.types import Channel

from tg_publisher.parser import Block, count_total_posts
from tg_publisher.publisher import (
    is_post_published,
    load_publish_log,
    publish_post,
)

logger = logging.getLogger(__name__)


async def verify_and_fix(
    client: "TelegramClient",
    group: "Channel",
    blocks: list[Block],
    topics_map: dict[str, int],
    log_file: str,
    delay: int,
) -> None:
    """Сверяет количество постов и дополняет недостающие."""
    expected = count_total_posts(blocks)
    log_entries = load_publish_log(log_file)
    actual = len(log_entries)

    if actual >= expected:
        logger.info(f"✅ Опубликовано {actual}/{expected} постов — всё на месте")
        print(f"\n✅ Опубликовано {actual}/{expected} постов")
        return

    missing: list[tuple[str, Any]] = []
    for block in blocks:
        for post in block.posts:
            if not is_post_published(log_entries, block.name, post.title):
                missing.append((block.name, post))

    logger.warning(
        f"⚠️  Расхождение: ожидалось {expected}, "
        f"опубликовано {actual}, недостаёт {len(missing)}"
    )

    supplemented = 0
    for block_name, post in missing:
        topic_id = topics_map[block_name]
        log_entries = load_publish_log(log_file)
        was_new = await publish_post(
            client, group, topic_id, block_name, post,
            log_entries, log_file, delay,
        )
        if was_new:
            supplemented += 1

    final_log = load_publish_log(log_file)
    final_count = len(final_log)
    print(
        f"\n⚠️  Дополнено {supplemented} постов, "
        f"итого {final_count}/{expected}"
    )
    logger.info(
        f"⚠️  Дополнено {supplemented} постов, итого {final_count}/{expected}"
    )
