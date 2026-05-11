"""Загрузка конфигурации из .env файла."""

import os
import sys
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    api_id: int
    api_hash: str
    phone: str
    channel_ids: list[int] = field(default_factory=list)
    content_dir: str = "content"
    session_name: str = "session"
    publish_delay: int = 10
    log_file: str = "published_log.json"

    @classmethod
    def from_env(cls, env_path: str = ".env") -> "Config":
        load_dotenv(env_path)

        api_id_raw = os.getenv("API_ID")
        api_hash = os.getenv("API_HASH")
        phone = os.getenv("PHONE")
        channel_ids_raw = os.getenv("CHANNEL_IDS")

        missing = []
        if not api_id_raw:
            missing.append("API_ID")
        if not api_hash:
            missing.append("API_HASH")
        if not phone:
            missing.append("PHONE")
        if not channel_ids_raw:
            missing.append("CHANNEL_IDS")

        if missing:
            print(f"❌ Отсутствуют переменные окружения: {', '.join(missing)}")
            print("   Заполните файл .env по примеру .env.example")
            sys.exit(1)

        # Парсим ID каналов: поддержка через запятую и пробелы
        channel_ids = []
        for raw_id in channel_ids_raw.split(","):
            raw_id = raw_id.strip()
            if raw_id:
                try:
                    channel_ids.append(int(raw_id))
                except ValueError:
                    print(f"❌ Некорректный ID канала: {raw_id}")
                    print("   ID должен быть числом с минусом, например: -1001234567890")
                    sys.exit(1)

        if not channel_ids:
            print("❌ Не указано ни одного ID канала в CHANNEL_IDS")
            sys.exit(1)

        content_dir = os.getenv("CONTENT_DIR", "content")
        session_name = os.getenv("SESSION_NAME", "session")
        publish_delay = int(os.getenv("PUBLISH_DELAY", "10"))
        log_file = os.getenv("LOG_FILE", "published_log.json")

        return cls(
            api_id=int(api_id_raw),
            api_hash=api_hash,
            phone=phone,
            channel_ids=channel_ids,
            content_dir=content_dir,
            session_name=session_name,
            publish_delay=publish_delay,
            log_file=log_file,
        )
