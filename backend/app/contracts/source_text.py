"""Shared source checks; matching never repairs/rephrases the source."""

import re
import unicodedata


def meaningful(text: str | None) -> bool:
    return bool(text and sum(c.isalpha() for c in text) >= 3)


def has_placeholder(text: str) -> bool:
    # Ellipses in prose and inside an option label are not empty fields.
    if re.match(r"^\s*\[Lựa chọn", text, re.I):
        return False
    return bool(
        re.search(
            r"\[[.\s…_]*\]|_{3,}|:\s*(?:\.{3,}|…)|"
            r"(?:\.{3,}|…)\s*(?:tháng|năm)|(?:ngày|tháng|năm)\s*(?:\.{3,}|…)",
            text,
            re.I,
        )
    )


def fold(text: str) -> str:
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
            if not unicodedata.combining(c)
        ).split()
    )
