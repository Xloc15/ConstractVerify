import hashlib
import json


def hash_payload(data: dict) -> str:
    data = {key: value for key, value in data.items() if key not in {"hash", "version"}}
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()
