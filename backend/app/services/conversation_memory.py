from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.conversations import update_conversation_summary
from app.services.llm import LLMResult, generate_answer


SUMMARY_SYSTEM_PROMPT = """你是企业智能助手的会话历史压缩器。
请把较早的多轮对话压缩成简洁摘要，保留：
- 用户正在咨询的主题
- 已经确认过的制度、流程、条件、时间、金额、材料等关键信息
- 尚未解决的问题或指代关系

不要加入新事实。不要输出寒暄。只输出摘要正文。
"""


@dataclass(frozen=True)
class HistoryContext:
    history: list[dict[str, str]]
    summary_result: LLMResult | None


async def build_history_context(
    session: AsyncSession,
    *,
    conversation: Conversation,
    messages: list[Message],
    current_question: str,
) -> HistoryContext:
    history = history_from_summary_and_messages(conversation, messages)
    if context_length(history, current_question) <= settings.history_context_limit:
        return HistoryContext(history=history, summary_result=None)

    keep_count = max(2, settings.max_history_rounds * 2)
    messages_to_summarize = unsummarized_messages_before_recent(conversation, messages, keep_count=keep_count)
    if messages_to_summarize:
        summary_result = await summarize_history(conversation.history_summary or "", messages_to_summarize)
        await update_conversation_summary(
            session,
            conversation_id=conversation.id,
            history_summary=summary_result.answer.strip(),
            summary_message_id=messages_to_summarize[-1].id,
        )
        conversation.history_summary = summary_result.answer.strip()
        conversation.summary_message_id = messages_to_summarize[-1].id
        history = history_from_summary_and_messages(conversation, messages)
    else:
        summary_result = None

    return HistoryContext(
        history=trim_history_to_limit(history, current_question, settings.history_context_limit),
        summary_result=summary_result,
    )


def history_from_summary_and_messages(conversation: Conversation, messages: list[Message]) -> list[dict[str, str]]:
    history: list[dict[str, str]] = []
    summary = (conversation.history_summary or "").strip()
    if summary:
        history.append({"role": "system", "content": f"较早对话摘要：{summary}"})

    summary_message_id = conversation.summary_message_id or 0
    for message in messages:
        if message.id <= summary_message_id:
            continue
        history.append({"role": message.role.value, "content": message.content})
    return history


def unsummarized_messages_before_recent(
    conversation: Conversation,
    messages: list[Message],
    *,
    keep_count: int,
) -> list[Message]:
    summary_message_id = conversation.summary_message_id or 0
    unsummarized = [message for message in messages if message.id > summary_message_id]
    if len(unsummarized) <= keep_count:
        return []
    return unsummarized[:-keep_count]


async def summarize_history(existing_summary: str, messages: list[Message]) -> LLMResult:
    text = "\n".join(f"{message.role.value}: {message.content}" for message in messages)
    prompt = "已有摘要：\n" + (existing_summary.strip() or "无") + "\n\n需要追加压缩的较早对话：\n" + text
    return await generate_answer(
        [
            {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]
    )


def trim_history_to_limit(
    history: list[dict[str, str]],
    current_question: str,
    limit: int,
) -> list[dict[str, str]]:
    trimmed = list(history)
    while context_length(trimmed, current_question) > limit and len(trimmed) > 1:
        remove_index = 1 if trimmed[0]["role"] == "system" else 0
        trimmed.pop(remove_index)
    return trimmed


def context_length(history: list[dict[str, str]], current_question: str) -> int:
    return len(format_history_for_planning(history)) + len(current_question)


def format_history_for_planning(history: list[dict[str, str]]) -> str:
    if not history:
        return "无"
    return "\n".join(f"{item['role']}: {item['content']}" for item in history)
