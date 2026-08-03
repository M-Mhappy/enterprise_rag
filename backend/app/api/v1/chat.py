from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUserDep, SessionDep
from app.repositories.conversations import get_conversation_for_user, list_conversations_for_user
from app.repositories.messages import list_messages_for_conversation
from app.schemas.chat import ChatRequest, ChatResponse, ConversationRead, MessageRead
from app.services.embedding import EmbeddingError
from app.services.llm import LLMError
from app.services.rag_engine import run_chat
from app.services.reranker import RerankerError


router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> ChatResponse:
    try:
        result = await run_chat(
            session,
            user_id=current_user.id,
            question=payload.question,
            conversation_id=payload.conversation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (EmbeddingError, LLMError, RerankerError) as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return ChatResponse(
        answer=result.answer,
        citations=result.citations,
        conversation_id=result.conversation_id,
        tokens_used={"input": result.input_tokens, "output": result.output_tokens},
        retrieval=result.retrieval,
    )


@router.get("/history", response_model=dict[str, list[ConversationRead]])
async def read_history(
    session: SessionDep,
    current_user: CurrentUserDep,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, list[ConversationRead]]:
    conversations = await list_conversations_for_user(
        session,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )
    return {
        "conversations": [
            ConversationRead(
                id=item.id,
                title=item.title,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
            for item in conversations
        ]
    }


@router.get("/history/{conversation_id}", response_model=dict[str, list[MessageRead]])
async def read_history_detail(
    conversation_id: int,
    session: SessionDep,
    current_user: CurrentUserDep,
) -> dict[str, list[MessageRead]]:
    conversation = await get_conversation_for_user(
        session,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    messages = await list_messages_for_conversation(session, conversation_id=conversation_id)
    return {
        "messages": [
            MessageRead(
                id=item.id,
                role=item.role,
                content=item.content,
                citations=item.citations,
                input_tokens=item.input_tokens,
                output_tokens=item.output_tokens,
                created_at=item.created_at,
            )
            for item in messages
        ]
    }
