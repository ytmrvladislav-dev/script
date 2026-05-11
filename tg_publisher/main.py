"""Точка входа: CLI-интерфейс для публикации контента в Telegram."""

from __future__ import annotations

import argparse
import asyncio
import glob
import logging
import os
import sys

from tg_publisher.client import create_client, ensure_topic, get_existing_topics, resolve_channel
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
        description="Публикация контента из .md-файлов в Telegram-каналы с топиками",
    )
    parser.add_argument(
        "md_file",
        nargs="?",
        default=None,
        help="Путь к .md-файлу (необязательно — по умолчанию берутся все файлы из папки content/)",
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


def discover_md_files(content_dir: str) -> list[str]:
    """Находит все .md-файлы в папке контента."""
    pattern = os.path.join(content_dir, "**", "*.md")
    files = sorted(glob.glob(pattern, recursive=True))
    return files


async def run(args: argparse.Namespace) -> None:
    logger = logging.getLogger(__name__)

    # 1. Определяем список .md-файлов
    if args.md_file:
        md_files = [args.md_file]
    else:
        # Для dry-run без .env используем дефолтную папку content/
        if args.dry_run:
            content_dir = os.getenv("CONTENT_DIR", "content")
        else:
            content_dir = "content"  # будет перезаписано после загрузки конфига
        md_files = discover_md_files(content_dir)

    # Для dry-run: парсим и выводим без подключения к Telegram
    if args.dry_run:
        if not md_files:
            content_dir = os.getenv("CONTENT_DIR", "content")
            print(f"\n❌ Не найдено .md-файлов в папке '{content_dir}'")
            print(f"   Создайте папку '{content_dir}' и положите туда .md-файлы")
            sys.exit(1)

        print(f"\n🔍 Dry-run режим — найдено файлов: {len(md_files)}")
        for filepath in md_files:
            print(f"\n📄 Файл: {filepath}")
            blocks = parse_md_file(filepath)
            if not blocks:
                print("   ⚠️  Блоки не найдены")
                continue
            for block in blocks:
                print(f"   📂 Блок: {block.name} ({len(block.posts)} постов)")
                for post in block.posts:
                    print(f"      📝 {post.title}")
                    preview = post.text[:100] + "..." if len(post.text) > 100 else post.text
                    print(f"         {preview}")
        return

    # 2. Загрузка конфигурации
    config = Config.from_env(args.env)
    logger.info("📋 Конфигурация загружена")

    # Если md_file не указан, ищем файлы в папке из конфига
    if not args.md_file:
        md_files = discover_md_files(config.content_dir)

    if not md_files:
        logger.error(
            f"❌ Не найдено .md-файлов в папке '{config.content_dir}'\n"
            f"   Создайте папку '{config.content_dir}' и положите туда .md-файлы"
        )
        sys.exit(1)

    logger.info(f"📄 Найдено .md-файлов: {len(md_files)}")
    for f in md_files:
        logger.info(f"   📄 {f}")

    # 3. Подключение к Telegram
    client = await create_client(config)

    try:
        # 4. Обрабатываем каждый канал
        for channel_id in config.channel_ids:
            logger.info(f"\n{'='*50}")
            logger.info(f"📡 Канал ID: {channel_id}")
            logger.info(f"{'='*50}")

            channel = await resolve_channel(client, channel_id)
            existing_topics = await get_existing_topics(client, channel)

            # 5. Обрабатываем каждый .md-файл
            for filepath in md_files:
                logger.info(f"\n📄 Обработка файла: {filepath}")
                blocks = parse_md_file(filepath)
                total_posts = count_total_posts(blocks)

                if not blocks:
                    logger.warning(f"⚠️  В файле '{filepath}' не найдено блоков")
                    continue

                logger.info(f"   Распознано блоков: {len(blocks)}, постов: {total_posts}")

                # Лог-файл уникальный для каждого канала
                log_file = f"{os.path.splitext(config.log_file)[0]}_{abs(channel_id)}.json"

                # 6. Создание/получение топиков
                topics_map: dict[str, int] = {}
                for block in blocks:
                    topic_id = await ensure_topic(client, channel, block.name, existing_topics)
                    topics_map[block.name] = topic_id

                # 7. Публикация постов
                published, skipped = await publish_all(
                    client, channel, blocks, topics_map,
                    log_file, config.publish_delay,
                )
                logger.info(
                    f"📊 Результат: опубликовано={published}, пропущено={skipped}"
                )

                # 8. Финальная верификация
                await verify_and_fix(
                    client, channel, blocks, topics_map,
                    log_file, config.publish_delay,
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
