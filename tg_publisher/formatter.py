"""Конвертер Markdown → Telegram HTML-формат."""

from __future__ import annotations

import re


def md_to_telegram_html(text: str) -> str:
    """Конвертирует Markdown-текст в Telegram-совместимый HTML.

    Поддерживаемые элементы:
    - **жирный** → <b>жирный</b>
    - *курсив* / _курсив_ → <i>курсив</i>
    - `код` → <code>код</code>
    - ```блок кода``` → <pre>блок кода</pre>
    - ~~зачёркнутый~~ → <s>зачёркнутый</s>
    - [ссылка](url) → <a href="url">ссылка</a>
    - Маркированные списки (- / *) → • элемент
    """
    if not text:
        return ""

    # Экранируем HTML-спецсимволы
    text = _escape_html(text)

    # Блоки кода (``` ... ```)
    text = re.sub(
        r"```(?:\w+)?\n(.*?)```",
        lambda m: f"<pre>{m.group(1).strip()}</pre>",
        text,
        flags=re.DOTALL,
    )

    # Инлайн-код (`...`)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

    # Жирный (**...**)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)

    # Жирный (__..__) 
    text = re.sub(r"__(.+?)__", r"<b>\1</b>", text)

    # Курсив (*...*)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", text)

    # Курсив (_..._)
    text = re.sub(r"(?<!_)_(?!_)(.+?)(?<!_)_(?!_)", r"<i>\1</i>", text)

    # Зачёркнутый (~~...~~)
    text = re.sub(r"~~(.+?)~~", r"<s>\1</s>", text)

    # Ссылки [текст](url)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)

    # Маркированные списки (- элемент или * элемент)
    text = re.sub(r"^[\-\*]\s+", "• ", text, flags=re.MULTILINE)

    # Нумерованные списки оставляем как есть (Telegram их отображает нормально)

    return text.strip()


def _escape_html(text: str) -> str:
    """Экранирует HTML-спецсимволы, кроме Markdown-разметки."""
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    return text
