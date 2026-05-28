"""
后台管理 API
仅限管理员调用，提供系统级数据统计和管理功能
"""
from typing import Optional, List
from datetime import datetime, timedelta, timezone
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


# ===== 内容审计（增强版） =====

class ReportAnnotationRequest(BaseModel):
    admin_notes: Optional[str] = None
    is_flagged: Optional[bool] = None
    flagged_reason: Optional[str] = None


@router.get("/reports", summary="所有评估报告（增强过滤）")
async def list_all_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    report_type: Optional[str] = None,
    user_id: Optional[str] = None,
    score_min: Optional[float] = None,
    score_max: Optional[float] = None,
    is_flagged: Optional[bool] = None,
    keyword: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """内容审计报告列表，支持多维度筛选"""
    from datetime import datetime
    query = select(EvaluationReport)

    # 构建 JOIN 以支持按 user 筛选
    if user_id:
        query = query.join(Session, EvaluationReport.session_id == Session.id).where(Session.user_id == user_id)

    if report_type:
        query = query.where(EvaluationReport.report_type == report_type)
    if score_min is not None:
        query = query.where(EvaluationReport.score >= score_min)
    if score_max is not None:
        query = query.where(EvaluationReport.score <= score_max)
    if is_flagged is not None:
        query = query.where(EvaluationReport.is_flagged == is_flagged)
    if date_from:
        query = query.where(EvaluationReport.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.where(EvaluationReport.created_at <= datetime.fromisoformat(date_to))

    query = query.order_by(desc(EvaluationReport.created_at))

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    reports = (await db.execute(query.offset((page - 1) * page_size).limit(page_size))).scalars().all()

    # 获取每个 report 关联的用户信息
    report_list = []
    for r in reports:
        # 通过 session 获取用户
        sess_result = await db.execute(select(Session).where(Session.id == r.session_id))
        session_obj = sess_result.scalar_one_or_none()
        username = None
        uid = None
        if session_obj:
            uid = session_obj.user_id
            user_result = await db.execute(select(User).where(User.id == session_obj.user_id))
            user_obj = user_result.scalar_one_or_none()
            if user_obj:
                username = user_obj.username

        report_list.append({
            "id": r.id,
            "session_id": r.session_id,
            "user_id": uid,
            "username": username,
            "report_type": r.report_type,
            "score": float(r.score) if r.score else None,
            "is_flagged": r.is_flagged,
            "flagged_reason": r.flagged_reason,
            "has_notes": bool(r.admin_notes),
            "created_at": r.created_at.isoformat(),
        })

    return {"total": total, "page": page, "page_size": page_size, "reports": report_list}


@router.get("/reports/analytics", summary="内容审计分析数据")
async def report_analytics(
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """内容质量分析：评分分布、类型分布、异常检测"""
    # 总览统计
    total = (await db.execute(select(func.count(EvaluationReport.id)))).scalar()
    flagged = (await db.execute(
        select(func.count(EvaluationReport.id)).where(EvaluationReport.is_flagged == True)
    )).scalar()
    avg_score = (await db.execute(
        select(func.avg(EvaluationReport.score)).where(EvaluationReport.score != None)
    )).scalar()

    # 评分分布（0-100 分10档）
    score_distribution = []
    for bucket in range(0, 100, 10):
        count = (await db.execute(
            select(func.count(EvaluationReport.id)).where(
                EvaluationReport.score >= bucket,
                EvaluationReport.score < bucket + 10,
                EvaluationReport.score != None
            )
        )).scalar()
        score_distribution.append({"range": f"{bucket}-{bucket+9}", "count": count})

    # 报告类型分布
    type_rows = (await db.execute(
        select(EvaluationReport.report_type, func.count(EvaluationReport.id).label("count"))
        .group_by(EvaluationReport.report_type)
    )).all()
    type_distribution = [{"type": row.report_type, "count": row.count} for row in type_rows]

    # 异常检测：极低分（<30）和极高分（>95）
    anomalies_low = (await db.execute(
        select(func.count(EvaluationReport.id)).where(
            EvaluationReport.score != None, EvaluationReport.score < 30
        )
    )).scalar()
    anomalies_high = (await db.execute(
        select(func.count(EvaluationReport.id)).where(
            EvaluationReport.score != None, EvaluationReport.score > 95
        )
    )).scalar()

    # 近7天趋势（使用 timezone-aware datetime）
    trend = []
    now = datetime.now(timezone.utc)
    for i in range(6, -1, -1):
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=i)
        day_end = day_start + timedelta(days=1)
        count = (await db.execute(
            select(func.count(EvaluationReport.id)).where(
                EvaluationReport.created_at >= day_start,
                EvaluationReport.created_at < day_end
            )
        )).scalar()
        trend.append({"date": day_start.strftime("%m-%d"), "count": count})

    return {
        "total": total,
        "flagged": flagged,
        "avg_score": round(float(avg_score), 1) if avg_score else 0,
        "score_distribution": score_distribution,
        "type_distribution": type_distribution,
        "anomalies_low": anomalies_low,
        "anomalies_high": anomalies_high,
        "trend": trend,
    }


@router.get("/reports/{report_id}", summary="获取报告详情")
async def get_report_detail(
    report_id: str,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """获取报告完整内容 + 关联的会话消息"""
    result = await db.execute(select(EvaluationReport).where(EvaluationReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(404, "报告不存在")

    # 获取关联会话
    sess_result = await db.execute(select(Session).where(Session.id == report.session_id))
    session_obj = sess_result.scalar_one_or_none()

    username = None
    user_id = None
    session_title = None
    resume_id = None
    if session_obj:
        user_id = session_obj.user_id
        session_title = session_obj.title
        resume_id = session_obj.resume_id
        user_result = await db.execute(select(User).where(User.id == session_obj.user_id))
        user_obj = user_result.scalar_one_or_none()
        if user_obj:
            username = user_obj.username

    # 获取会话消息
    messages = []
    if session_obj:
        msg_result = await db.execute(
            select(Message).where(Message.session_id == report.session_id).order_by(Message.created_at)
        )
        msgs = msg_result.scalars().all()
        messages = [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content[:1000],
                "agent_type": m.agent_type,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ]

    return {
        "id": report.id,
        "session_id": report.session_id,
        "user_id": user_id,
        "username": username,
        "session_title": session_title,
        "resume_id": resume_id,
        "report_type": report.report_type,
        "score": float(report.score) if report.score else None,
        "content": report.content,
        "admin_notes": report.admin_notes,
        "is_flagged": report.is_flagged,
        "flagged_reason": report.flagged_reason,
        "created_at": report.created_at.isoformat(),
        "messages": messages,
    }


@router.patch("/reports/{report_id}/annotate", summary="批注/标记报告")
async def annotate_report(
    report_id: str,
    data: ReportAnnotationRequest,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """管理员对报告进行批注或标记"""
    result = await db.execute(select(EvaluationReport).where(EvaluationReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(404, "报告不存在")

    if data.admin_notes is not None:
        report.admin_notes = data.admin_notes
    if data.is_flagged is not None:
        report.is_flagged = data.is_flagged
    if data.flagged_reason is not None:
        report.flagged_reason = data.flagged_reason

    await db.commit()
    await db.refresh(report)

    return {
        "message": "批注已更新",
        "id": report.id,
        "admin_notes": report.admin_notes,
        "is_flagged": report.is_flagged,
        "flagged_reason": report.flagged_reason,
    }


@router.delete("/reports/{report_id}", summary="删除报告")
async def delete_report(
    report_id: str,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """管理员删除评估报告"""
    result = await db.execute(select(EvaluationReport).where(EvaluationReport.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(404, "报告不存在")
    await db.delete(report)
    await db.commit()
    return {"message": "报告已删除"}


@router.post("/reports/batch", summary="批量操作报告")
async def batch_report_action(
    action: str = Query(..., description="delete | flag | unflag"),
    report_ids: List[str] = None,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """批量操作：删除、标记、取消标记"""
    if not report_ids:
        raise HTTPException(400, "请提供 report_ids")

    result = await db.execute(select(EvaluationReport).where(EvaluationReport.id.in_(report_ids)))
    reports = result.scalars().all()

    if action == "delete":
        for r in reports:
            await db.delete(r)
        msg = f"已删除 {len(reports)} 条报告"
    elif action == "flag":
        for r in reports:
            r.is_flagged = True
        msg = f"已标记 {len(reports)} 条报告"
    elif action == "unflag":
        for r in reports:
            r.is_flagged = False
        msg = f"已取消标记 {len(reports)} 条报告"
    else:
        raise HTTPException(400, f"不支持的操作: {action}")

    await db.commit()
    return {"message": msg, "count": len(reports)}


# ===== 会话详情查看（管理员视角） =====
@router.get("/sessions/{session_id}/detail", summary="管理员查看会话详情")
async def admin_session_detail(
    session_id: str,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """管理员查看任意会话的完整消息、报告、日志"""
    sess_result = await db.execute(select(Session).where(Session.id == session_id))
    session_obj = sess_result.scalar_one_or_none()
    if not session_obj:
        raise HTTPException(404, "会话不存在")

    user_result = await db.execute(select(User).where(User.id == session_obj.user_id))
    user_obj = user_result.scalar_one_or_none()

    msg_result = await db.execute(
        select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    )
    messages = msg_result.scalars().all()

    report_result = await db.execute(
        select(EvaluationReport).where(EvaluationReport.session_id == session_id).order_by(EvaluationReport.created_at)
    )
    reports = report_result.scalars().all()

    log_result = await db.execute(
        select(AgentLog).where(AgentLog.session_id == session_id).order_by(AgentLog.created_at)
    )
    logs = log_result.scalars().all()

    return {
        "session": {
            "id": session_obj.id,
            "title": session_obj.title,
            "session_type": session_obj.session_type,
            "resume_id": session_obj.resume_id,
            "is_pinned": session_obj.is_pinned,
            "created_at": session_obj.created_at.isoformat(),
            "updated_at": session_obj.updated_at.isoformat(),
        },
        "user": {
            "id": user_obj.id if user_obj else None,
            "username": user_obj.username if user_obj else None,
            "email": user_obj.email if user_obj else None,
        } if user_obj else None,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "agent_type": m.agent_type,
                "metadata": m.metadata,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
        "reports": [
            {
                "id": r.id,
                "report_type": r.report_type,
                "score": float(r.score) if r.score else None,
                "content": r.content,
                "is_flagged": r.is_flagged,
                "admin_notes": r.admin_notes,
                "created_at": r.created_at.isoformat(),
            }
            for r in reports
        ],
        "logs": [
            {
                "id": l.id,
                "agent_name": l.agent_name,
                "model_used": l.model_used,
                "duration_ms": l.duration_ms,
                "status": l.status,
                "error_msg": l.error_msg,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }


# ===== 用户报告历史 =====
@router.get("/users/{user_id}/reports", summary="查看用户的所有报告")
async def user_reports(
    user_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """查看指定用户的所有评估报告"""
    # 获取用户所有 session
    sess_result = await db.execute(select(Session.id).where(Session.user_id == user_id))
    session_ids = [row[0] for row in sess_result.all()]

    if not session_ids:
        return {"total": 0, "reports": []}

    query = (
        select(EvaluationReport)
        .where(EvaluationReport.session_id.in_(session_ids))
        .order_by(desc(EvaluationReport.created_at))
    )
    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    reports = (await db.execute(query.offset((page - 1) * page_size).limit(page_size))).scalars().all()

    return {
        "total": total,
        "user_id": user_id,
        "reports": [
            {
                "id": r.id,
                "session_id": r.session_id,
                "report_type": r.report_type,
                "score": float(r.score) if r.score else None,
                "is_flagged": r.is_flagged,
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
