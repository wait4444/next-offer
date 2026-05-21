from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
import base64
import hashlib

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.models.models import UserSettings, User
from app.core.config import settings

router = APIRouter(prefix="/settings", tags=["用户设置"])


def _encrypt_key(raw_key: str) -> str:
    """XOR + base64 简单混淆加密（生产环境建议用 Fernet）"""
    seed = hashlib.sha256(settings.secret_key.encode()).digest()[:16]
    encrypted = bytes(c ^ seed[i % len(seed)] for i, c in enumerate(raw_key.encode()))
    return base64.b64encode(encrypted).decode()


def _decrypt_key(enc_key: str) -> str:
    """解密 API Key"""
    seed = hashlib.sha256(settings.secret_key.encode()).digest()[:16]
    encrypted = base64.b64decode(enc_key.encode())
    return bytes(c ^ seed[i % len(seed)] for i, c in enumerate(encrypted)).decode()


class SettingsUpdate(BaseModel):
    preferred_llm: Optional[str] = None
    custom_api_key: Optional[str] = None
    custom_base_url: Optional[str] = None
    ui_language: Optional[str] = None
    theme: Optional[str] = None
    notification_enabled: Optional[bool] = None


class ProfileUpdate(BaseModel):
    username: Optional[str] = None
    avatar_url: Optional[str] = None


@router.get("/", summary="获取用户设置")
async def get_settings(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserSettings).where(UserSettings.user_id == user_id)
    )
    settings_obj = result.scalar_one_or_none()

    if not settings_obj:
        # 自动创建默认设置
        settings_obj = UserSettings(user_id=user_id)
        db.add(settings_obj)
        await db.commit()
        await db.refresh(settings_obj)

    return {
        "preferred_llm": settings_obj.preferred_llm,
        "has_custom_api_key": bool(settings_obj.custom_api_key),
        "custom_base_url": settings_obj.custom_base_url,
        "ui_language": settings_obj.ui_language,
        "theme": settings_obj.theme,
        "notification_enabled": settings_obj.notification_enabled,
    }


@router.patch("/", summary="更新用户设置")
async def update_settings(
    data: SettingsUpdate,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserSettings).where(UserSettings.user_id == user_id)
    )
    settings_obj = result.scalar_one_or_none()

    if not settings_obj:
        settings_obj = UserSettings(user_id=user_id)
        db.add(settings_obj)

    if data.preferred_llm is not None:
        settings_obj.preferred_llm = data.preferred_llm
    if data.custom_api_key is not None:
        # 加密存储 API Key
        settings_obj.custom_api_key = _encrypt_key(data.custom_api_key) if data.custom_api_key else None
    if data.custom_base_url is not None:
        settings_obj.custom_base_url = data.custom_base_url
    if data.ui_language is not None:
        settings_obj.ui_language = data.ui_language
    if data.theme is not None:
        settings_obj.theme = data.theme
    if data.notification_enabled is not None:
        settings_obj.notification_enabled = data.notification_enabled

    await db.commit()
    return {"message": "设置已保存"}


@router.patch("/profile", summary="更新个人信息")
async def update_profile(
    data: ProfileUpdate,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(404, "用户不存在")

    if data.username:
        # 检查用户名是否重复
        existing = await db.execute(
            select(User).where(User.username == data.username, User.id != user_id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(400, "该用户名已被使用")
        user.username = data.username

    if data.avatar_url is not None:
        user.avatar_url = data.avatar_url

    await db.commit()
    return {"message": "个人信息已更新"}


@router.get("/history", summary="历史对话记录")
async def get_history(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    from app.models.models import Session
    from sqlalchemy import desc
    result = await db.execute(
        select(Session)
        .where(Session.user_id == user_id)
        .order_by(desc(Session.updated_at))
        .limit(50)
    )
    sessions = result.scalars().all()
    return [
        {
            "id": s.id,
            "title": s.title or "新对话",
            "session_type": s.session_type,
            "resume_id": s.resume_id,
            "created_at": s.created_at.isoformat(),
            "updated_at": s.updated_at.isoformat(),
        }
        for s in sessions
    ]
