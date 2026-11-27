import base64
from pathlib import Path

from openai import APIError, OpenAI

from app.contracts.errors import AppError


class OpenAIVisionClient:
    """Construct at composition root. No environment reads or logging of image/response."""

    def __init__(self, *, api_key: str, model: str, timeout: float = 25, client=None):
        if not api_key or not model:
            raise AppError("VISION_NOT_CONFIGURED", "Chưa cấu hình API key/model Vision.")
        self.model = model
        self.client = client or OpenAI(api_key=api_key, timeout=timeout, max_retries=0)

    def complete(self, *, prompt, images, response_model, feedback=None):
        content = [{"type": "input_text", "text": prompt + ("\n" + feedback if feedback else "")}]
        for path in images:
            encoded = base64.b64encode(Path(path).read_bytes()).decode("ascii")
            content.append(
                {
                    "type": "input_image",
                    "image_url": f"data:image/jpeg;base64,{encoded}",
                    "detail": "high",
                }
            )
        try:
            response = self.client.responses.parse(
                model=self.model,
                input=[{"role": "user", "content": content}],
                text_format=response_model,
                store=False,
            )
        except APIError:
            raise AppError(
                "VISION_API_ERROR", "Dịch vụ đọc ảnh chưa phản hồi. Vui lòng thử lại."
            ) from None
        if response.output_parsed is None:
            raise AppError(
                "VISION_NO_OUTPUT", "Dịch vụ đọc ảnh không trả dữ liệu. Hãy kiểm tra ảnh."
            )
        return response.output_parsed
