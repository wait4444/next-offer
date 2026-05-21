"""
后台管理 API
仅限管理员调用，提供系统级数据统计和管理功能
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from pydantic import BaseModel
from loguru import logger

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.models.models import User, Session, Message, AgentLog, EvaluationReport, LLMProvider, Resume, UserSettings

router = APIRouter(prefix="/admin", tags=["后台管理"])


async def require_admin(user_id: str = Depends(get_current_user_id), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or not user.is_admin:
        raise HTTPException(403, "权限不足，需要管理员权限")
    return user_id


# ===== 数据概览 =====
@router.get("/stats", summary="系统数据概览")
async def get_stats(
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_users = (await db.execute(select(func.count(User.id)))).scalar()
    active_today = (await db.execute(
        select(func.count(func.distinct(Session.user_id))).where(Session.updated_at >= today_start)
    )).scalar() or 0
    total_sessions = (await db.execute(select(func.count(Session.id)))).scalar()
    total_messages = (await db.execute(select(func.count(Message.id)))).scalar()
    total_resumes = (await db.execute(select(func.count(Resume.id)))).scalar()

    # 平均评分
    avg_score = (await db.execute(
        select(func.avg(EvaluationReport.score)).where(EvaluationReport.score != None)
    )).scalar()

    # Agent 调用分布（近7天）
    week_ago = now - timedelta(days=7)
    agent_rows = (await db.execute(
        select(AgentLog.agent_name, func.count(AgentLog.id).label("count"))
        .where(AgentLog.created_at >= week_ago)
        .group_by(AgentLog.agent_name)
    )).all()
    agent_stats = [{"agent": row.agent_name, "count": row.count} for row in agent_rows]

    # 注册趋势（近7天，按天）
    trend = []
    for i in range(6, -1, -1):
        day_start = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        count = (await db.execute(
            select(func.count(User.id)).where(User.created_at >= day_start, User.created_at < day_end)
        )).scalar()
        trend.append({"date": day_start.strftime("%m-%d"), "count": count})

    # 最近操作日志
    recent_logs = (await db.execute(
        select(AgentLog).order_by(desc(AgentLog.created_at)).limit(10)
    )).scalars().all()

    return {
        "total_users": total_users,
        "active_today": active_today,
        "total_sessions": total_sessions,
        "total_messages": total_messages,
        "total_resumes": total_resumes,
        "avg_score": round(float(avg_score), 1) if avg_score else 0,
        "agent_stats": agent_stats,
        "register_trend": trend,
        "recent_logs": [
            {
                "id": log.id,
                "agent": log.agent_name,
                "status": log.status,
                "duration_ms": log.duration_ms,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ],
    }


# ===== 用户管理 =====
@router.get("/users", summary="用户列表")
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(User).order_by(desc(User.created_at))
    if search:
        query = query.where(
            (User.username.ilike(f"%{search}%")) | (User.email.ilike(f"%{search}%"))
        )

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    users = (await db.execute(query.offset((page - 1) * page_size).limit(page_size))).scalars().all()

    result = []
    for u in users:
        session_count = (await db.execute(
            select(func.count(Session.id)).where(Session.user_id == u.id)
        )).scalar()
        resume_count = (await db.execute(
            select(func.count(Resume.id)).where(Resume.user_id == u.id)
        )).scalar()
        result.append({
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "is_admin": u.is_admin,
            "is_active": u.is_active,
            "session_count": session_count,
            "resume_count": resume_count,
            "created_at": u.created_at.isoformat(),
        })

    return {"total": total, "page": page, "page_size": page_size, "users": result}


@router.patch("/users/{user_id}", summary="修改用户状态")
async def update_user(
    user_id: str,
    is_active: Optional[bool] = None,
    is_admin: Optional[bool] = None,
    admin_id: str = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if user_id == admin_id and is_active is False:
        raise HTTPException(400, "不能禁用自己")
    if user_id == admin_id and is_admin is False:
        raise HTTPException(400, "不能取消自己的管理员权限")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "用户不存在")
    if is_active is not None:
        user.is_active = is_active
    if is_admin is not None:
        user.is_admin = is_admin
    await db.commit()
    return {"message": "更新成功"}


class CreateUserRequest(BaseModel):
    username: str
    email: str
    password: str
    is_admin: bool = False


@router.post("/users", summary="管理员创建用户")
async def create_user(
    req: CreateUserRequest,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.core.security import hash_password

    existing = (await db.execute(select(User).where(
        (User.username == req.username) | (User.email == req.email)
    ))).scalar_one_or_none()
    if existing:
        raise HTTPException(400, "用户名或邮箱已存在")

    user = User(
        username=req.username,
        email=req.email,
        password_hash=hash_password(req.password),
        is_admin=req.is_admin,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return {"id": user.id, "username": user.username, "email": user.email, "is_admin": user.is_admin, "message": "创建成功"}


class ResetPasswordRequest(BaseModel):
    new_password: str


@router.post("/users/{user_id}/reset-password", summary="重置用户密码")
async def reset_password(
    user_id: str,
    req: ResetPasswordRequest,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.core.security import hash_password
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "用户不存在")
    user.password_hash = hash_password(req.new_password)
    await db.commit()
    return {"message": "密码已重置"}


@router.delete("/users/{user_id}", summary="删除用户")
async def delete_user(
    user_id: str,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "用户不存在")
    user.is_active = False
    await db.commit()
    return {"message": "用户已停用"}


# ===== LLM 提供商管理 =====
@router.get("/llm-providers", summary="LLM提供商配置列表")
async def list_llm_providers(
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(LLMProvider).order_by(LLMProvider.priority))
    providers = result.scalars().all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "api_key": ("*" * 8 + p.api_key[-4:]) if p.api_key and len(p.api_key) > 4 else "",
            "base_url": p.base_url,
            "default_model": p.default_model,
            "enabled": p.enabled,
            "priority": p.priority,
        }
        for p in providers
    ]


class LLMProviderUpdate(BaseModel):
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    default_model: Optional[str] = None
    enabled: Optional[bool] = None
    priority: Optional[int] = None


@router.patch("/llm-providers/{provider_id}", summary="更新LLM提供商配置")
async def update_llm_provider(
    provider_id: str,
    data: LLMProviderUpdate,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(LLMProvider).where(LLMProvider.id == provider_id))
    provider = result.scalar_one_or_none()
    if not provider:
        raise HTTPException(404, "提供商不存在")
    if data.api_key is not None:
        provider.api_key = data.api_key
    if data.base_url is not None:
        provider.base_url = data.base_url
    if data.default_model is not None:
        provider.default_model = data.default_model
    if data.enabled is not None:
        provider.enabled = data.enabled
    if data.priority is not None:
        provider.priority = data.priority
    await db.commit()
    return {"message": "更新成功"}


# ===== 内容审计 =====
@router.get("/reports", summary="所有评估报告")
async def list_all_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    report_type: Optional[str] = None,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(EvaluationReport).order_by(desc(EvaluationReport.created_at))
    if report_type:
        query = query.where(EvaluationReport.report_type == report_type)

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    reports = (await db.execute(query.offset((page - 1) * page_size).limit(page_size))).scalars().all()

    return {
        "total": total,
        "reports": [
            {
                "id": r.id,
                "session_id": r.session_id,
                "report_type": r.report_type,
                "score": float(r.score) if r.score else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
    }


# ===== 题库管理 =====
@router.get("/questions", summary="题库列表")
async def list_questions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Optional[str] = None,
    sub_category: Optional[str] = None,
    difficulty: Optional[int] = None,
    search: Optional[str] = None,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Question
    query = select(Question).order_by(desc(Question.created_at))
    if category:
        query = query.where(Question.category == category)
    if sub_category:
        query = query.where(Question.sub_category == sub_category)
    if difficulty:
        query = query.where(Question.difficulty == difficulty)
    if search:
        query = query.where(Question.question_text.ilike(f"%{search}%"))

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    questions = (await db.execute(query.offset((page - 1) * page_size).limit(page_size))).scalars().all()

    return {
        "total": total,
        "questions": [
            {
                "id": q.id,
                "category": q.category,
                "sub_category": q.sub_category,
                "difficulty": q.difficulty,
                "question_text": q.question_text[:200],
                "answer_text": (q.answer_text or "")[:200],
                "source": q.source,
                "tags": q.tags,
                "use_count": q.use_count,
                "created_at": q.created_at.isoformat(),
            }
            for q in questions
        ],
    }


class CreateQuestionRequest(BaseModel):
    category: str = ""
    sub_category: str = ""
    difficulty: int = 2
    question_text: str
    answer_text: str = ""
    tags: Optional[List[str]] = None


@router.post("/questions", summary="添加题目")
async def create_question(
    req: CreateQuestionRequest,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Question
    q = Question(
        category=req.category,
        sub_category=req.sub_category,
        difficulty=req.difficulty,
        question_text=req.question_text,
        answer_text=req.answer_text,
        source="manual",
        tags=req.tags or [],
    )
    db.add(q)
    await db.commit()
    return {"id": q.id, "message": "题目已添加"}


@router.patch("/questions/{question_id}", summary="编辑题目")
async def update_question(
    question_id: str,
    req: CreateQuestionRequest,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Question
    result = await db.execute(select(Question).where(Question.id == question_id))
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(404, "题目不存在")
    q.category = req.category
    q.sub_category = req.sub_category
    q.difficulty = req.difficulty
    q.question_text = req.question_text
    q.answer_text = req.answer_text
    q.tags = req.tags or []
    await db.commit()
    return {"message": "题目已更新"}


@router.delete("/questions/{question_id}", summary="删除题目")
async def delete_question(
    question_id: str,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Question
    result = await db.execute(select(Question).where(Question.id == question_id))
    q = result.scalar_one_or_none()
    if not q:
        raise HTTPException(404, "题目不存在")
    await db.delete(q)
    await db.commit()
    return {"message": "题目已删除"}
