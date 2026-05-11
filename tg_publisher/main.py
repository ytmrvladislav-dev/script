"""Точка входа: CLI-интерфейс для публикации контента в Telegram."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from tg_publisher.client import create_client, ensure_topic, get_existing_topics, resolve_group
from tg_publisher.config import Config
from tg_publisher.parser import count_total_posts, parse_md_file
from tg_publisher.publisher import publish_all
from tg_publisher.verifier import verify_and_fix


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Публикация контента из .md-файла в Telegram-группу с топиками",
    )
    parser.add_argument(
        "md_file",
        help="Путь к .md-файлу с контентом",
    )
    parser.add_argument(
        "--env",
        default=".env",
        help="Путь к .env файлу (по умолчанию: .env)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Только парсинг и вывод структуры, без публикации",
    )
    return parser.parse_args()


async def run(args: argparse.Namespace) -> None:
    logger = logging.getLogger(__name__)

    # 1. Парсинг .md-файла (до загрузки конфига, чтобы dry-run работал без .env)
    blocks = parse_md_file(args.md_file)
    total_posts = count_total_posts(blocks)

    if not blocks:
        logger.error("❌ В файле не найдено ни одного блока")
        sys.exit(1)

    logger.info(f"📄 Распознано блоков: {len(blocks)}, постов: {total_posts}")
    for block in blocks:
        logger.info(f"   📂 {block.name}: {len(block.posts)} постов")
        for post in block.posts:
            logger.info(f"      📝 {post.title}")

    if args.dry_run:
        print("\n🔍 Dry-run режим — публикация не выполняется")
        for block in blocks:
            print(f"\n📂 Блок: {block.name}")
            for post in block.posts:
                print(f"   📝 {post.title}")
                preview = post.text[:100] + "..." if len(post.text) > 100 else post.text
                print(f"      {preview}")
        return

    # 2. Загрузка конфигурации (только для реальной публикации)
    config = Config.from_env(args.env)
    logger.info("📋 Конфигурация загружена")

    # 3. Подключение к Telegram
    client = await create_client(config)

    try:
        # 4. Получение группы
        group = await resolve_group(client, config.group_username)

        # 5. Создание/получение топиков
        existing_topics = await get_existing_topics(client, group)
        topics_map: dict[str, int] = {}

        for block in blocks:
            topic_id = await ensure_topic(client, group, block.name, existing_topics)
            topics_map[block.name] = topic_id

        logger.info(f"📋 Маппинг топиков: {topics_map}")

        # 6. Публикация постов
        published, skipped = await publish_all(
            client, group, blocks, topics_map,
            config.log_file, config.publish_delay,
        )
        logger.info(
            f"📊 Результат первого прохода: "
            f"опубликовано={published}, пропущено={skipped}"
        )

        # 7. Финальная верификация
        await verify_and_fix(
            client, group, blocks, topics_map,
            config.log_file, config.publish_delay,
        )

    finally:
        await client.disconnect()
        logger.info("🔌 Отключение от Telegram")


def main() -> None:
    setup_logging()
    args = parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
