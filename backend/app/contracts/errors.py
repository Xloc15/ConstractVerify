class AppError(Exception):
    def __init__(self, code: str, message_vi: str, detail: dict | None = None):
        super().__init__(code)
        self.code = code
        self.message_vi = message_vi
        self.detail = detail or {}
