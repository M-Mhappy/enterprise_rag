from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_prompt import SystemPromptConfig


async def get_system_prompt(session: AsyncSession) -> SystemPromptConfig:
    result = await session.execute(select(SystemPromptConfig).where(SystemPromptConfig.id == 1))
    prompt = result.scalar_one_or_none()
    if prompt is None:
        raise RuntimeError("System prompt config is missing")
    return prompt


async def update_system_prompt(
    session: AsyncSession,
    *,
    prompt_text: str,
    updated_by: int,
) -> SystemPromptConfig:
    prompt = await get_system_prompt(session)
    prompt.prompt_text = prompt_text
    prompt.version += 1
    prompt.updated_by = updated_by
    prompt.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(prompt)
    return prompt
