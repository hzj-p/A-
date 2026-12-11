import json
import time
import uuid
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.db.models import ChatSession, Message, User, utcnow
from app.db.session import SessionLocal
from app.schemas.chat import ChatRequest, SessionCreate, SessionRename
from app.services.chat_orchestrator import (
    execute_chat_plan,
    merge_usage,
    prepare_chat_plan,
)
from app.services.llm import LLMClient
from app.services.quota import release_credits, reserve_credits, settle_credits

router = APIRouter(tags=["chat"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/sessions")
async def create_session(
    payload: SessionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    session = ChatSession(user_id=user.id, title=payload.title or "新会话")
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return {"session_id": session.id, "title": session.title}


@router.get("/sessions")
async def list_sessions(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    sessions = (
        await db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == user.id)
            .order_by(ChatSession.last_active_at.desc())
            .limit(50)
        )
    ).all()
    return {
        "items": [
            {
                "session_id": item.id,
                "title": item.title,
                "created_at": item.created_at.isoformat(),
                "last_active_at": item.last_active_at.isoformat(),
            }
            for item in sessions
        ]
    }


@router.patch("/sessions/{session_id}")
async def rename_session(
    session_id: str,
    payload: SessionRename,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    session = await db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "会话不存在"},
        )
    session.title = payload.title.strip()
    await db.commit()
    return {"session_id": session.id, "title": session.title}


@router.get("/sessions/{session_id}/messages")
async def list_messages(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    session = await db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "会话不存在"},
        )

    rows = (
        await db.scalars(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(Message.id.asc())
        )
    ).all()
    return {
        "session_id": session_id,
        "items": [
            {
                "id": item.id,
                "role": item.role,
                "content": item.content,
                "query_plan": item.query_plan,
                "citations": item.citations,
                "created_at": item.created_at.isoformat(),
            }
            for item in rows
        ],
    }


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    session = await db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=404,
            detail={"code": "no_match", "message": "会话不存在"},
        )
    await db.execute(delete(Message).where(Message.session_id == session_id))
    await db.delete(session)
    await db.commit()
    return {"ok": True}


@router.post("/chat")
async def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    if payload.session_id:
        session = await db.get(ChatSession, payload.session_id)
        if session is None or session.user_id != user.id:
            raise HTTPException(
                status_code=404,
                detail={"code": "no_match", "message": "会话不存在"},
            )
    else:
        session = ChatSession(user_id=user.id, title=payload.message[:30])
        db.add(session)
        await db.flush()

    history_rows = (
        await db.scalars(
            select(Message)
            .where(Message.session_id == session.id)
            .order_by(Message.id.desc())
            .limit(10)
        )
    ).all()
    history: list[dict[str, str]] = []
    for item in reversed(history_rows):
        content = item.content if isinstance(item.content, dict) else {}
        text = content.get("text") if isinstance(content, dict) else None
        if isinstance(text, str) and text:
            history.append({"role": item.role, "content": text})

    session.last_active_at = utcnow()
    db.add(
        Message(
            session_id=session.id,
            role="user",
            content={"type": "text", "text": payload.message},
            trace_id=None,
        )
    )
    await db.commit()

    previous = await db.scalar(
        select(Message)
        .where(
            Message.session_id == session.id,
            Message.role == "assistant",
            Message.query_plan.isnot(None),
        )
        .order_by(Message.id.desc())
        .limit(1)
    )
    previous_plan = previous.query_plan if previous else None

    trace_id = str(uuid.uuid4())
    await reserve_credits(db, user, credits=1, trace_id=trace_id)
    started = time.perf_counter()

    session_id = session.id

    async def event_stream() -> AsyncGenerator[str, None]:
        settled = False
        usage: dict = {}
        answer_parts: list[str] = []

        try:
            yield _sse(
                "meta",
                {"session_id": session_id, "trace_id": trace_id},
            )
            # 先给用户一个可见的状态，避免解析/查库期间空白
            yield _sse("status", {"text": "正在理解你的问题…"})

            async with SessionLocal() as work_db:
                plan, parse_usage = await prepare_chat_plan(
                    work_db,
                    payload.message,
                    previous_plan=previous_plan,
                )
            usage = parse_usage

            # 解析完成就先把 plan 发给前端，再开始查库
            yield _sse("plan", plan)

            if plan.get("intent") in {
                "ranking",
                "screener",
                "stock_detail",
                "quote",
                "market",
                "announcement",
            }:
                yield _sse("status", {"text": "正在查询数据…"})

            async with SessionLocal() as work_db:
                result = await execute_chat_plan(
                    work_db,
                    payload.message,
                    plan,
                    history=history,
                )

            if result.rows:
                yield _sse(
                    "block",
                    {
                        "type": "table",
                        "columns": result.columns,
                        "rows": result.rows,
                        "total": result.total or len(result.rows),
                    },
                )
            if result.citations:
                yield _sse("citations", {"items": result.citations})

            yield _sse("status", {"text": "正在整理回答…"})

            client = LLMClient()
            if client.configured and result.answer_messages:
                try:
                    async for event in client.stream_complete(
                        result.answer_messages,
                        max_tokens=512,
                    ):
                        if event.get("type") == "delta":
                            text = event.get("text") or ""
                            if text:
                                answer_parts.append(text)
                                yield _sse("delta", {"text": text})
                        elif event.get("type") == "usage":
                            usage = merge_usage(usage, event.get("usage") or {})
                except Exception:
                    # 流式中途失败时，下面会使用兜底文本
                    pass

            text = "".join(answer_parts).strip()
            if not text:
                text = result.text
                if text:
                    yield _sse("delta", {"text": text})

            async with SessionLocal() as finish_db:
                await settle_credits(
                    finish_db,
                    user.id,
                    trace_id,
                    tokens_in=int(usage.get("tokens_in", 0)),
                    tokens_out=int(usage.get("tokens_out", 0)),
                    cached_tokens=int(usage.get("cached_tokens", 0)),
                    cost_usd=float(usage.get("cost_usd", 0)),
                )
                finish_db.add(
                    Message(
                        session_id=session_id,
                        role="assistant",
                        content={
                            "type": "text",
                            "text": text,
                            "rows": result.rows,
                            "columns": result.columns,
                            "total": result.total,
                        },
                        query_plan=result.plan,
                        citations=result.citations,
                        trace_id=trace_id,
                    )
                )
                session_row = await finish_db.get(ChatSession, session_id)
                if session_row is not None:
                    session_row.last_active_at = utcnow()
                await finish_db.commit()
            settled = True

            yield _sse(
                "done",
                {
                    "trace_id": trace_id,
                    "elapsed_ms": int(
                        (time.perf_counter() - started) * 1000
                    ),
                    "snapshot_id": result.plan.get("trade_date"),
                },
            )
        except Exception:
            yield _sse(
                "error",
                {
                    "code": "internal_error",
                    "message": "对话失败，请重试",
                },
            )
        finally:
            if not settled:
                async with SessionLocal() as release_db:
                    await release_credits(release_db, user.id, trace_id)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
