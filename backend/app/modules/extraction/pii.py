import re


def redact(value, patterns: dict[str, str]):
    if isinstance(value, str):
        for replacement, pattern in patterns.items():
            value = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
        return value
    if isinstance(value, list):
        return [redact(item, patterns) for item in value]
    if isinstance(value, dict):
        return {key: redact(item, patterns) for key, item in value.items()}
    return value
