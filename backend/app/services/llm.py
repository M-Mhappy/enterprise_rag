from dataclasses import dataclass

import httpx

from app.core.config import settings


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class LLMResult:
    answer: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    model_name: str


async def generate_answer(messages: list[dict[str, str]]) -> LLMResult:
    if not settings.deepseek_api_key:
        if settings.environment == "development":
            return LLMResult(
                answer="根据现有知识库，我无法回答这个问题，请联系HR或管理员。",
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                model_name=settings.deepseek_model,
            )
        raise LLMError("DEEPSEEK_API_KEY is required outside development")

    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(settings.deepseek_timeout_seconds)
    async with httpx.AsyncClient(base_url=settings.deepseek_base_url, timeout=timeout) as client:
        try:
            response = await client.post(
                "/chat/completions",
                headers=headers,
                json={
                    "model": settings.deepseek_model,
                    "messages": messages,
                    "temperature": 0.2,
                },
            )
        except httpx.RequestError as exc:
            raise LLMError(f"DeepSeek API request failed: {exc.__class__.__name__}") from exc
    if response.status_code >= 400:
        raise LLMError(f"DeepSeek API failed: {response.status_code} {response.text}")

    payload = response.json()
    choices = payload.get("choices") or []
    if not choices:
        raise LLMError("DeepSeek API returned no choices")
    answer = choices[0]["message"]["content"]
    usage = payload.get("usage") or {}
    return LLMResult(
        answer=answer,
        input_tokens=int(usage.get("prompt_tokens") or 0),
        output_tokens=int(usage.get("completion_tokens") or 0),
        total_tokens=int(usage.get("total_tokens") or 0),
        model_name=payload.get("model") or settings.deepseek_model,
    )
