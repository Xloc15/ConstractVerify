import threading
from dataclasses import dataclass, field


@dataclass
class ReadingCache:
    entries: dict = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
    closed: bool = False

    def close(self):
        with self.lock:
            self.closed = True
            self.entries.clear()
