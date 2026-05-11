"""Загрузка конфигурации из .env файла."""

import os
import sys
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    api_id: int
    api_hash: str
    phone: str
    group_username: str
    session_name: str = "session"
    publish_delay: int = 10
    log_file: str = "published_log.json"

    @classmethod
    def from_env(cls, env_path: str = ".env") -> "Config":
        load_dotenv(env_path)

        api_id_raw = os.getenv("API_ID")
        api_hash = os.getenv("API_HASH")
        phone = os.getenv("PHONE")
        group_username = os.getenv("GROUP_USERNAME")

        missing = []
        if not api_id_raw:
            missing.append("API_ID")
        if not api_hash:
            missing.append("API_HASH")
        if not phone:
            missing.append("PHONE")
        if not group_username:
            missing.append("GROUP_USERNAME")

        if missing:
            print(f"❌ Отсутствуют переменные окружения: {', '.join(missing)}")
            print("   Заполните файл .env по примеру .env.example")
            sys.exit(1)

        session_name = os.getenv("SESSION_NAME", "session")
        publish_delay = int(os.getenv("PUBLISH_DELAY", "10"))
        log_file = os.getenv("LOG_FILE", "published_log.json")

        return cls(
            api_id=int(api_id_raw),
            api_hash=api_hash,
            phone=phone,
            group_username=group_username,
            session_name=session_name,
            publish_delay=publish_delay,
            log_file=log_file,
        )
