from dataclasses import dataclass
import re
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.conversation import Conversation
from app.models.message import MessageRole
from app.repositories.conversations import create_conversation, get_conversation_for_user, touch_conversation
from app.repositories.messages import create_message, list_messages_for_conversation
from app.repositories.rag_logs import create_retrieval_log
from app.repositories.token_usage import create_token_usage_log
from app.services.conversation_memory import (
    build_history_context,
    format_history_for_planning,
)
from app.services.llm import LLMResult, generate_answer
from app.services.prompt_config import get_cached_system_prompt
from app.services.retrieval import RetrievalResult, retrieve_relevant_chunks


NO_KNOWLEDGE_ANSWER = "知识库无相关内容，请咨询有关人员。"
NO_SOURCE_IN_ANSWER_RULE = """

最终回答展示规则：
- 不要在最终回答中展示文档名、章节名、chunk 编号、召回排名或任何来源/引用信息。
- 不要输出“来源：”“参考：”“出处：”“引用：”等来源说明。
- 只输出面向员工的答案正文。
"""
SOURCE_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:\[?来源|参考来源|文档来源|出处|引用|参考)[:：\]】].*$", re.IGNORECASE)
INLINE_SOURCE_RE = re.compile(r"[（(【\[]\s*(?:来源|参考来源|文档来源|出处|引用|参考)[:：][^）)】\]]*[）)】\]]")


@dataclass(frozen=True)
class ChatResult:
    answer: str
    citations: list[dict[str, Any]]
    conversation_id: int
    input_tokens: int
    output_tokens: int
    retrieval: dict[str, Any]


class RagState(TypedDict, total=False):
    session: AsyncSession
    user_id: int
    question: str
    conversation_id: int | None
    conversation_id_out: int
    conversation: Conversation
    history: list[dict[str, str]]
    history_summary_result: LLMResult | None
    system_prompt: str
    retrieval: RetrievalResult
    answer: str
    citations: list[dict[str, Any]]
    llm_result: LLMResult
    input_tokens: int
    output_tokens: int


async def run_chat(
    session: AsyncSession,
    *,
    user_id: int,
    question: str,
    conversation_id: int | None,
) -> ChatResult:
    graph = build_rag_graph()
    state = await graph.ainvoke(
        {
            "session": session,
            "user_id": user_id,
            "question": question.strip(),
            "conversation_id": conversation_id,
        }
    )
    retrieval = state["retrieval"]
    return ChatResult(
        answer=state["answer"],
        citations=state["citations"],
        conversation_id=state["conversation_id_out"],
        input_tokens=state.get("input_tokens", 0),
        output_tokens=state.get("output_tokens", 0),
        retrieval={
            "hit_count": retrieval.hit_count,
            "candidate_count": retrieval.candidate_count,
            "context_chunk_count": retrieval.context_chunk_count,
            "top1_score": retrieval.top1_score,
            "avg_score": retrieval.avg_score,
            "is_zero_hit": retrieval.is_zero_hit,
            "needs_retrieval": retrieval.needs_retrieval,
            "standalone_question": retrieval.standalone_question,
            "query_variants": retrieval.query_variants,
            "route_reason": retrieval.route_reason,
            "score_threshold": settings.final_score_threshold,
            "embedding_latency_ms": retrieval.embedding_latency_ms,
            "retrieval_latency_ms": retrieval.retrieval_latency_ms,
            "embedding_provider": retrieval.embedding_provider,
        },
    )


def build_rag_graph():
    graph = StateGraph(RagState)
    graph.add_node("prepare", prepare)
    graph.add_node("retrieve", retrieve)
    graph.add_node("respond_directly", respond_directly)
    graph.add_node("generate", generate)
    graph.add_node("no_knowledge", no_knowledge)
    graph.add_node("log_metrics", log_metrics)
    graph.set_entry_point("prepare")
    graph.add_edge("prepare", "retrieve")
    graph.add_conditional_edges(
        "retrieve",
        route_after_retrieval,
        {
            "respond_directly": "respond_directly",
            "generate": "generate",
            "no_knowledge": "no_knowledge",
        },
    )
    graph.add_edge("respond_directly", "log_metrics")
    graph.add_edge("generate", "log_metrics")
    graph.add_edge("no_knowledge", "log_metrics")
    graph.add_edge("log_metrics", END)
    return graph.compile()


async def prepare(state: RagState) -> RagState:
    session = state["session"]
    user_id = state["user_id"]
    conversation_id = state.get("conversation_id")

    if conversation_id is None:
        conversation = await create_conversation(
            session,
            user_id=user_id,
            title=state["question"][:40] or "新对话",
        )
    else:
        conversation = await get_conversation_for_user(
            session,
            conversation_id=conversation_id,
            user_id=user_id,
        )
        if conversation is None:
            raise ValueError("Conversation not found")

    messages = await list_messages_for_conversation(session, conversation_id=conversation.id)
    history_context = await build_history_context(
        session,
        conversation=conversation,
        messages=messages,
        current_question=state["question"],
    )
    system_prompt = await get_cached_system_prompt(session)
    return {
        **state,
        "conversation_id_out": conversation.id,
        "conversation": conversation,
        "history": history_context.history,
        "history_summary_result": history_context.summary_result,
        "system_prompt": system_prompt,
    }


async def retrieve(state: RagState) -> RagState:
    history_text = format_history_for_planning(state["history"])
    retrieval = await retrieve_relevant_chunks(state["question"], history_text=history_text)
    return {**state, "retrieval": retrieval}


def route_after_retrieval(state: RagState) -> str:
    if not state["retrieval"].needs_retrieval:
        return "respond_directly"
    return "no_knowledge" if state["retrieval"].is_zero_hit else "generate"


async def respond_directly(state: RagState) -> RagState:
    return {
        **state,
        "answer": state["retrieval"].direct_answer,
        "citations": [],
        "input_tokens": 0,
        "output_tokens": 0,
    }


async def generate(state: RagState) -> RagState:
    retrieval = state["retrieval"]
    messages = build_llm_messages(
        system_prompt=state["system_prompt"],
        question=state["question"],
        chunks=retrieval.context_chunks,
        history=state["history"],
    )
    llm_result = await generate_answer(messages)
    citations = citations_from_chunks(retrieval.context_chunks)
    answer = strip_citation_markers(llm_result.answer)
    return {
        **state,
        "llm_result": llm_result,
        "answer": answer,
        "citations": citations,
        "input_tokens": llm_result.input_tokens,
        "output_tokens": llm_result.output_tokens,
    }


async def no_knowledge(state: RagState) -> RagState:
    return {
        **state,
        "answer": NO_KNOWLEDGE_ANSWER,
        "citations": [],
        "input_tokens": 0,
        "output_tokens": 0,
    }


async def log_metrics(state: RagState) -> RagState:
    session = state["session"]
    retrieval = state["retrieval"]
    conversation_id = state["conversation_id_out"]

    user_message = await create_message(
        session,
        conversation_id=conversation_id,
        role=MessageRole.USER,
        content=state["question"],
    )
    assistant_message = await create_message(
        session,
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT,
        content=state["answer"],
        citations=state["citations"],
        input_tokens=state.get("input_tokens", 0),
        output_tokens=state.get("output_tokens", 0),
    )
    await create_retrieval_log(
        session,
        conversation_id=conversation_id,
        message_id=assistant_message.id,
        user_id=state["user_id"],
        query_text=state["question"],
        retrieved_chunks=retrieval.chunks,
        hit_count=retrieval.hit_count,
        top1_score=retrieval.top1_score,
        avg_score=retrieval.avg_score,
        score_threshold=settings.final_score_threshold,
        is_zero_hit=retrieval.is_zero_hit,
        embedding_latency_ms=retrieval.embedding_latency_ms,
        retrieval_latency_ms=retrieval.retrieval_latency_ms,
    )
    if retrieval.planner_input_tokens or retrieval.planner_output_tokens:
        await create_token_usage_log(
            session,
            user_id=state["user_id"],
            conversation_id=conversation_id,
            message_id=assistant_message.id,
            provider="deepseek",
            model_name=retrieval.planner_model_name,
            call_type="query_planning",
            input_tokens=retrieval.planner_input_tokens,
            output_tokens=retrieval.planner_output_tokens,
            metadata={
                "user_message_id": user_message.id,
                "needs_retrieval": retrieval.needs_retrieval,
                "standalone_question": retrieval.standalone_question,
                "query_variants": retrieval.query_variants,
            },
        )
    summary_result = state.get("history_summary_result")
    conversation = state.get("conversation")
    if summary_result is not None and (summary_result.input_tokens or summary_result.output_tokens):
        await create_token_usage_log(
            session,
            user_id=state["user_id"],
            conversation_id=conversation_id,
            message_id=assistant_message.id,
            provider="deepseek",
            model_name=summary_result.model_name,
            call_type="conversation_summary",
            input_tokens=summary_result.input_tokens,
            output_tokens=summary_result.output_tokens,
            metadata={
                "user_message_id": user_message.id,
                "summary_message_id": getattr(conversation, "summary_message_id", None),
            },
        )
    if state.get("input_tokens", 0) or state.get("output_tokens", 0):
        await create_token_usage_log(
            session,
            user_id=state["user_id"],
            conversation_id=conversation_id,
            message_id=assistant_message.id,
            provider="deepseek",
            model_name=state.get("llm_result", LLMResult("", 0, 0, 0, settings.deepseek_model)).model_name,
            call_type="chat_completion",
            input_tokens=state.get("input_tokens", 0),
            output_tokens=state.get("output_tokens", 0),
            metadata={"user_message_id": user_message.id},
        )
    await touch_conversation(session, conversation_id=conversation_id)
    await session.commit()
    return state


def build_llm_messages(
    *,
    system_prompt: str,
    question: str,
    chunks: list[dict],
    history: list[dict[str, str]],
) -> list[dict[str, str]]:
    chunk_text = "\n\n".join(
        f"[{index}] 文档: {chunk['doc_name']}\n章节: {chunk['section_path']}\nchunk #{chunk['chunk_index']}\n内容: {chunk_content(chunk)}"
        for index, chunk in enumerate(chunks, start=1)
    )
    prompt = (
        system_prompt.replace("{retrieved_chunks}", chunk_text)
        .replace("{chat_history}", format_history(history))
        .replace("{user_query}", question)
        + NO_SOURCE_IN_ANSWER_RULE
    )
    return [{"role": "system", "content": prompt}, {"role": "user", "content": question}]


def chunk_content(chunk: dict) -> str:
    return chunk.get("matched_passage_text") or chunk.get("chunk_text") or ""


def format_history(history: list[dict[str, str]]) -> str:
    if not history:
        return "无"
    return "\n".join(f"{item['role']}: {item['content']}" for item in history)


def citations_from_chunks(chunks: list[dict]) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    seen: set[tuple[Any, Any]] = set()
    for chunk in chunks:
        key = (chunk.get("doc_id"), chunk.get("chunk_index"))
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            {
                "doc_id": chunk.get("doc_id"),
                "doc_name": chunk.get("doc_name"),
                "section_path": chunk.get("section_path"),
                "chunk_index": chunk.get("chunk_index"),
            }
        )
    return citations


def strip_citation_markers(answer: str) -> str:
    cleaned_lines: list[str] = []
    for line in answer.splitlines():
        stripped = line.strip()
        if stripped.startswith("[来源:") or stripped.startswith("[来源："):
            continue
        if SOURCE_LINE_RE.match(stripped):
            continue
        cleaned = INLINE_SOURCE_RE.sub("", line).rstrip()
        if cleaned.strip():
            cleaned_lines.append(cleaned)
    return "\n".join(cleaned_lines).strip()
