"""
简历档案 API
功能：创建档案、管理子对话、简历更新
"""
import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from loguru import logger

from app.core.database import get_db
from app.core.security import get_current_user_id
from app.models.models import Resume, Session, File as FileModel
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service
from app.core.config import settings

router = APIRouter(prefix="/resumes", tags=["简历档案"])


class ResumeCreate(BaseModel):
    title: str


class ResumeResponse(BaseModel):
    id: str
    title: str
    score: Optional[float] = None
    grade: Optional[str] = None
    session_count: int = 0
    created_at: str
    updated_at: str


class SessionBrief(BaseModel):
    id: str
    title: Optional[str]
    session_type: str
    created_at: str


@router.post("/", response_model=ResumeResponse, summary="创建简历档案（上传简历文件）")
async def create_resume(
    title: str,
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    from pathlib import Path
    ext = Path(file.filename).suffix.lower()
    if ext not in {".pdf", ".docx", ".doc"}:
        raise HTTPException(400, "简历格式不支持，请上传 PDF 或 DOCX 文件")

    file_data = await file.read()

    # 上传到 MinIO
    storage_path = file_service.upload_file(
        file_data=file_data,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        bucket=settings.minio_bucket_resumes,
        folder=user_id,
    )

    # 解析简历文本
    parse_result = resume_parser.parse(file_data, file.filename)
    raw_text = parse_result.get("raw_text", "") if parse_result.get("parse_success") else ""
    sections = parse_result.get("sections", {}) if parse_result.get("parse_success") else {}

    # 保存文件记录（不关联session，直接隶属简历档案）
    file_record = FileModel(
        id=str(uuid.uuid4()),
        session_id=None,
        user_id=user_id,
        filename=file.filename,
        file_type="resume",
        storage_path=storage_path,
        file_size=len(file_data),
        mime_type=file.content_type or "application/octet-stream",
    )
    db.add(file_record)
    await db.flush()

    # 创建简历档案
    resume = Resume(
        id=str(uuid.uuid4()),
        user_id=user_id,
        title=title,
        file_id=file_record.id,
        raw_text=raw_text,
        sections=sections,
        parsed_data=parse_result if parse_result.get("parse_success") else {},
    )
    db.add(resume)
    await db.commit()
    await db.refresh(resume)

    return ResumeResponse(
        id=resume.id,
        title=resume.title,
        score=None,
        grade=None,
        session_count=0,
        created_at=resume.created_at.isoformat(),
        updated_at=resume.updated_at.isoformat(),
    )


@router.get("/", response_model=List[ResumeResponse], summary="获取我的简历档案列表")
async def list_resumes(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume)
        .where(Resume.user_id == user_id, Resume.is_active == True)
        .order_by(Resume.updated_at.desc())
    )
    resumes = result.scalars().all()

    responses = []
    for r in resumes:
        # 统计子对话数量
        sess_result = await db.execute(
            select(Session).where(Session.resume_id == r.id)
        )
        session_count = len(sess_result.scalars().all())
        responses.append(ResumeResponse(
            id=r.id,
            title=r.title,
            score=float(r.score) if r.score else None,
            grade=r.grade,
            session_count=session_count,
            created_at=r.created_at.isoformat(),
            updated_at=r.updated_at.isoformat(),
        ))
    return responses


@router.get("/{resume_id}", summary="获取档案详情（含子对话列表）")
async def get_resume(
    resume_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "档案不存在")

    sess_result = await db.execute(
        select(Session)
        .where(Session.resume_id == resume_id)
        .order_by(Session.is_pinned.desc(), Session.created_at.desc())
    )
    sessions = sess_result.scalars().all()

    return {
        "id": resume.id,
        "title": resume.title,
        "score": float(resume.score) if resume.score else None,
        "grade": resume.grade,
        "raw_text_preview": (resume.raw_text or "")[:300],
        "sections": resume.sections or {},
        "created_at": resume.created_at.isoformat(),
        "updated_at": resume.updated_at.isoformat(),
        "sessions": [
            {
                "id": s.id,
                "title": s.title or "新对话",
                "session_type": s.session_type,
                "is_pinned": s.is_pinned,
                "created_at": s.created_at.isoformat(),
            }
            for s in sessions
        ],
    }


class ResumeContentUpdate(BaseModel):
    raw_text: Optional[str] = None
    sections: Optional[dict] = None

@router.get("/{resume_id}/content", summary="获取简历完整内容（用于查看和编辑）")
async def get_resume_content(
    resume_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "档案不存在")
    return {
        "id": resume.id,
        "title": resume.title,
        "raw_text": resume.raw_text or "",
        "sections": resume.sections or {},
        "score": float(resume.score) if resume.score else None,
        "grade": resume.grade,
    }


@router.patch("/{resume_id}/content", summary="在线编辑简历文本内容")
async def update_resume_content(
    resume_id: str,
    req: ResumeContentUpdate,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "档案不存在")

    if req.raw_text is not None:
        resume.raw_text = req.raw_text
        # 重新解析 sections
        resume.sections = resume_parser._split_sections(req.raw_text)
    elif req.sections is not None:
        resume.sections = req.sections

    await db.commit()
    await db.refresh(resume)

    logger.info(f"简历内容已更新: {resume.title}")
    return {"message": "简历内容已更新", "id": resume.id}


@router.post("/{resume_id}/sessions", summary="在档案下创建新对话")
async def create_portfolio_session(
    resume_id: str,
    session_type: str = "standalone",
    title: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "档案不存在")

    type_titles = {
        "resume_eval": "简历评估",
        "cover_letter": "求职信生成",
        "quiz_gen": "面试题练习",
        "career_plan": "职业规划",
        "audio_analysis": "面试录音分析",
        "standalone": "自由对话",
    }
    auto_title = title or type_titles.get(session_type, "新对话")

    session = Session(
        id=str(uuid.uuid4()),
        user_id=user_id,
        resume_id=resume_id,
        title=auto_title,
        session_type=session_type,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return {
        "id": session.id,
        "title": session.title,
        "session_type": session.session_type,
        "resume_id": resume_id,
        "created_at": session.created_at.isoformat(),
    }


@router.patch("/{resume_id}/update-file", summary="更新档案简历文件")
async def update_resume_file(
    resume_id: str,
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "档案不存在")

    file_data = await file.read()
    storage_path = file_service.upload_file(
        file_data=file_data,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        bucket=settings.minio_bucket_resumes,
        folder=user_id,
    )

    parse_result = resume_parser.parse(file_data, file.filename)
    if parse_result.get("parse_success"):
        resume.raw_text = parse_result["raw_text"]
        resume.sections = parse_result["sections"]
        resume.parsed_data = parse_result

    file_record = FileModel(
        id=str(uuid.uuid4()),
        session_id=None,
        user_id=user_id,
        filename=file.filename,
        file_type="resume",
        storage_path=storage_path,
        file_size=len(file_data),
        mime_type=file.content_type or "application/octet-stream",
    )
    db.add(file_record)
    await db.flush()
    resume.file_id = file_record.id
    await db.commit()

    return {"message": "简历档案已更新", "resume_id": resume_id}


@router.delete("/{resume_id}", summary="删除档案")
async def delete_resume(
    resume_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = result.scalar_one_or_none()
    if not resume:
        raise HTTPException(404, "档案不存在")
    resume.is_active = False
    await db.commit()
    return {"message": "档案已删除"}
