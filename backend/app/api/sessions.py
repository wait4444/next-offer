"""
会话管理 API
"""
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel
from typing import List, Optional
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.models.models import Session, Message

router = APIRouter(prefix="/sessions", tags=["会话"])


class SessionCreate(BaseModel):
    title: Optional[str] = "新对话"


class SessionOut(BaseModel):
    id: str
    title: Optional[str]
    is_pinned: bool
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    agent_type: Optional[str]
    created_at: str


@router.post("", summary="创建新会话")
async def create_session(
    req: SessionCreate,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    session = Session(
        id=str(uuid.uuid4()),
        user_id=user_id,
        title=req.title,
    )
    db.add(session)
    await db.flush()
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at.isoformat(),
    }


@router.get("", summary="获取会话列表")
async def list_sessions(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Session)
        .where(Session.user_id == user_id)
        .order_by(desc(Session.is_pinned), desc(Session.updated_at))
        .limit(50)
    )
    sessions = result.scalars().all()
    return [
        {
            "id": s.id,
            "title": s.title,
            "is_pinned": s.is_pinned,
            "created_at": s.created_at.isoformat(),
            "updated_at": s.updated_at.isoformat(),
        }
        for s in sessions
    ]


@router.get("/stats", summary="获取统计数据")
async def get_stats(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import func, distinct, cast, Date
    session_count = await db.scalar(select(func.count(Session.id)).where(Session.user_id == user_id))
    msg_count = await db.scalar(
        select(func.count(Message.id))
        .join(Session, Message.session_id == Session.id)
        .where(Session.user_id == user_id)
    )
    # 计算活跃天数：基于会话创建日期去重计数
    active_days = await db.scalar(
        select(func.count(distinct(cast(Session.created_at, Date))))
        .where(Session.user_id == user_id)
    )
    return {
        "total_sessions": session_count or 0,
        "total_messages": msg_count or 0,
        "active_days": active_days or 0,
    }


@router.get("/{session_id}/messages", summary="获取会话消息历史")
async def get_messages(
    session_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    # 验证会话所属权
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == user_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "会话不存在")

    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at)
    )
    messages = result.scalars().all()

    # 查询当前会话下的所有文件
    from app.models.models import File
    result_files = await db.execute(
        select(File).where(File.session_id == session_id)
    )
    files = result_files.scalars().all()
    files_map = {
        f.id: {
            "id": f.id,
            "filename": f.filename,
            "file_type": f.file_type,
            "file_size": f.file_size,
            "created_at": f.created_at.isoformat() if f.created_at else None,
        }
        for f in files
    }

    messages_with_files = []
    for m in messages:
        meta = m.metadata_ or {}
        msg_file_ids = meta.get("file_ids", [])
        msg_files = []
        for fid in msg_file_ids:
            if fid in files_map:
                msg_files.append(files_map[fid])
        messages_with_files.append({
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "agent_type": m.agent_type,
            "created_at": m.created_at.isoformat(),
            "files": msg_files
        })

    return messages_with_files


@router.delete("/{session_id}", summary="删除会话")
async def delete_session(
    session_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == user_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "会话不存在")
        
    from sqlalchemy import delete, update
    from app.models.models import Message, EvaluationReport, AgentLog, File
    
    await db.execute(delete(Message).where(Message.session_id == session_id))
    await db.execute(delete(EvaluationReport).where(EvaluationReport.session_id == session_id))
    await db.execute(delete(AgentLog).where(AgentLog.session_id == session_id))
    await db.execute(update(File).where(File.session_id == session_id).values(session_id=None))
    
    await db.delete(session)
    await db.commit()
    return {"message": "删除成功"}


class SessionUpdate(BaseModel):
    title: Optional[str] = None
    is_pinned: Optional[bool] = None


@router.patch("/{session_id}", summary="更新会话")
async def update_session(
    session_id: str,
    req: SessionUpdate,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == user_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(404, "会话不存在")

    if req.title is not None:
        session.title = req.title
    if req.is_pinned is not None:
        session.is_pinned = req.is_pinned

    await db.commit()
    await db.refresh(session)
    return {
        "id": session.id,
        "title": session.title,
        "is_pinned": session.is_pinned,
        "updated_at": session.updated_at.isoformat(),
    }
