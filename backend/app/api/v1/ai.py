from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permission
from app.core.permissions import Permission
from app.db.models import AIConversation, AIMessage, User
from app.db.session import get_db
from app.services.ai_assistant import answer_operations_query
from app.services.audit import record_audit

router = APIRouter(prefix="/ai", tags=["AI Operations Assistant"])


class AskAIRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    conversation_id: str | None = None


@router.get("/conversations")
async def list_conversations(
    user: User = Depends(require_permission(Permission.AI_READ)),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    rows = (
        await db.execute(
            select(AIConversation)
            .where(AIConversation.tenant_id == user.tenant_id, AIConversation.user_id == user.id)
            .order_by(AIConversation.updated_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "created_at": c.created_at.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in rows
    ]


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    user: User = Depends(require_permission(Permission.AI_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    conv = (
        await db.execute(
            select(AIConversation).where(
                AIConversation.id == conversation_id,
                AIConversation.tenant_id == user.tenant_id,
                AIConversation.user_id == user.id,
            )
        )
    ).scalars().first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = (
        await db.execute(
            select(AIMessage)
            .where(AIMessage.conversation_id == conv.id, AIMessage.tenant_id == user.tenant_id)
            .order_by(AIMessage.created_at.asc())
        )
    ).scalars().all()
    return {
        "id": conv.id,
        "title": conv.title,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "sources": m.sources,
                "mode": m.mode,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.post("/ask")
async def ask_ai(
    payload: AskAIRequest,
    user: User = Depends(require_permission(Permission.AI_READ)),
    db: AsyncSession = Depends(get_db),
) -> dict:
    if payload.conversation_id:
        conv = (
            await db.execute(
                select(AIConversation).where(
                    AIConversation.id == payload.conversation_id,
                    AIConversation.tenant_id == user.tenant_id,
                    AIConversation.user_id == user.id,
                )
            )
        ).scalars().first()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    else:
        conv = AIConversation(
            tenant_id=user.tenant_id,
            user_id=user.id,
            title=payload.question[:60].strip(),
        )
        db.add(conv)
        await db.flush()

    db.add(
        AIMessage(
            tenant_id=user.tenant_id,
            conversation_id=conv.id,
            role="user",
            content=payload.question,
            sources=[],
            mode="user",
        )
    )

    answer, sources, mode = await answer_operations_query(
        db, tenant_id=user.tenant_id, user_role=user.role, question=payload.question
    )

    assistant_msg = AIMessage(
        tenant_id=user.tenant_id,
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        sources=sources,
        mode=mode,
    )
    db.add(assistant_msg)
    await record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        action="ai.query",
        resource_type="ai_conversation",
        resource_id=conv.id,
        details={"mode": mode, "source_count": len(sources)},
    )
    await db.commit()
    return {
        "conversation_id": conv.id,
        "message_id": assistant_msg.id,
        "answer": answer,
        "sources": sources,
        "mode": mode,
        "read_only": True,
    }
