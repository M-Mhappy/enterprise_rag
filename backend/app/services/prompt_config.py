from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis_client import redis_client
from app.repositories.system_prompt import get_system_prompt, update_system_prompt


PROMPT_CACHE_KEY = "system_prompt:v1"


async def get_cached_system_prompt(session: AsyncSession) -> str:
    cached = await redis_client.get(PROMPT_CACHE_KEY)
    if cached:
        return cached
    prompt = await get_system_prompt(session)
    await redis_client.set(PROMPT_CACHE_KEY, prompt.prompt_text, ex=settings.redis_prompt_ttl)
    return prompt.prompt_text


async def update_cached_system_prompt(session: AsyncSession, *, prompt_text: str, updated_by: int):
    prompt = await update_system_prompt(session, prompt_text=prompt_text, updated_by=updated_by)
    await redis_client.delete(PROMPT_CACHE_KEY)
    return prompt
