"""Парсер .md-файлов со структурой блоков и постов."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Post:
    title: str
    text: str


@dataclass
class Block:
    name: str
    posts: list[Post] = field(default_factory=list)


def parse_md_file(filepath: str) -> list[Block]:
    """Читает .md-файл и разбивает на блоки с постами.

    Ожидаемая структура:
        # Блок: Название блока
        ## Пост 1: Название поста
        Текст поста...
    """
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    blocks: list[Block] = []
    current_block: Block | None = None
    current_post: Post | None = None
    text_lines: list[str] = []

    for line in content.splitlines():
        block_match = re.match(r"^#\s+Блок:\s*(.+)$", line.strip())
        post_match = re.match(r"^##\s+Пост\s+\d+:\s*(.+)$", line.strip())

        if block_match:
            # Сохраняем текущий пост перед началом нового блока
            if current_post is not None and current_block is not None:
                current_post.text = "\n".join(text_lines).strip()
                current_block.posts.append(current_post)
                current_post = None
                text_lines = []

            block_name = block_match.group(1).strip()
            current_block = Block(name=block_name)
            blocks.append(current_block)

        elif post_match:
            # Сохраняем предыдущий пост
            if current_post is not None and current_block is not None:
                current_post.text = "\n".join(text_lines).strip()
                current_block.posts.append(current_post)
                text_lines = []

            post_title = post_match.group(1).strip()
            current_post = Post(title=post_title, text="")

        else:
            text_lines.append(line)

    # Сохраняем последний пост
    if current_post is not None and current_block is not None:
        current_post.text = "\n".join(text_lines).strip()
        current_block.posts.append(current_post)

    return blocks


def count_total_posts(blocks: list[Block]) -> int:
    return sum(len(b.posts) for b in blocks)
