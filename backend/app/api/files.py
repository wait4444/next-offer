"""
文件上传 API
"""
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from app.core.database import get_db
from app.core.security import get_current_user_id
from app.core.config import settings
from app.services.file_service import file_service
from app.services.resume_parser import resume_parser
from app.models.models import File as FileModel

router = APIRouter(prefix="/files", tags=["文件"])

RESUME_TYPES = {"application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
AUDIO_TYPES = {"audio/mpeg", "audio/wav", "audio/mp4", "audio/x-m4a", "audio/ogg", "audio/flac", "audio/webm"}
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".mp3", ".wav", ".m4a", ".flac", ".ogg", ".webm"}


class FileUploadResponse(BaseModel):
    file_id: str
    filename: str
    file_type: str
    storage_path: str
    size_bytes: int
    parsed_text: str | None = None  # 简历立即返回解析文本


@router.post("/upload", response_model=FileUploadResponse, summary="上传文件")
async def upload_file(
    session_id: str,
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    # 文件名后缀检查
    from pathlib import Path
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"不支持的文件格式: {ext}，支持: {', '.join(ALLOWED_EXTENSIONS)}")

    file_data = await file.read()
    size_mb = len(file_data) / (1024 * 1024)

    # 文件类型和大小校验
    if ext in {".pdf", ".docx", ".doc"}:
        file_type = "resume"
        bucket = settings.minio_bucket_resumes
        if size_mb > settings.max_resume_size_mb:
            raise HTTPException(400, f"简历文件过大，最大{settings.max_resume_size_mb}MB")
    else:
        file_type = "audio"
        bucket = settings.minio_bucket_audios
        if size_mb > settings.max_audio_size_mb:
            raise HTTPException(400, f"音频文件过大，最大{settings.max_audio_size_mb}MB")

    # 上传到MinIO
    content_type = file.content_type or "application/octet-stream"
    storage_path = file_service.upload_file(
        file_data=file_data,
        filename=file.filename,
        content_type=content_type,
        bucket=bucket,
        folder=user_id,
    )

    # 存入数据库
    file_record = FileModel(
        id=str(uuid.uuid4()),
        session_id=session_id,
        user_id=user_id,
        filename=file.filename,
        file_type=file_type,
        storage_path=storage_path,
        file_size=len(file_data),
        mime_type=content_type,
    )
    db.add(file_record)
    await db.flush()

    # 如果是简历，立即解析文本
    parsed_text = None
    if file_type == "resume":
        parse_result = resume_parser.parse(file_data, file.filename)
        if parse_result["parse_success"]:
            parsed_text = parse_result["raw_text"][:500]  # 返回摘要

    return FileUploadResponse(
        file_id=file_record.id,
        filename=file.filename,
        file_type=file_type,
        storage_path=storage_path,
        size_bytes=len(file_data),
        parsed_text=parsed_text,
    )


@router.post("/generate-resume-pdf", summary="生成改进后的简历PDF")
async def generate_resume_pdf(
    session_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    """根据改进后的简历内容生成专业PDF文件，上传到MinIO并返回下载URL"""
    from sqlalchemy import select, desc
    from app.models.models import EvaluationReport, Message

    # 查找最新的评估报告或简历改进内容
    msg_res = await db.execute(
        select(Message)
        .where(Message.session_id == session_id, Message.role == "assistant")
        .order_by(desc(Message.created_at))
        .limit(5)
    )
    recent_msgs = msg_res.scalars().all()

    # 收集改进后的内容
    resume_content = ""
    for m in reversed(recent_msgs):
        if m.content and len(m.content) > 200:
            resume_content = m.content
            if "改进" in m.content or "技能" in m.content:
                break

    if not resume_content:
        raise HTTPException(400, "未找到简历改进内容，请先完成简历评估和改进流程。")

    # 生成PDF
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.lib.colors import HexColor
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
    except ImportError:
        raise HTTPException(500, "reportlab 未安装，请先安装: pip install reportlab")

    import io, uuid, re

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2*cm, bottomMargin=2*cm,
                           leftMargin=2*cm, rightMargin=2*cm)
    styles = getSampleStyleSheet()

    # 尝试注册中文字体
    chinese_font = "Helvetica"
    chinese_fonts_to_try = [
        ("C:/Windows/Fonts/simhei.ttf", "SimHei"),
        ("C:/Windows/Fonts/msyh.ttf", "MicrosoftYaHei"),
        ("C:/Windows/Fonts/simsun.ttc", "SimSun"),
    ]
    for font_path, font_name in chinese_fonts_to_try:
        try:
            pdfmetrics.registerFont(TTFont(font_name, font_path))
            chinese_font = font_name
            break
        except Exception:
            continue

    title_style = ParagraphStyle("CNTitle", parent=styles["Title"], fontName=chinese_font,
                                 fontSize=18, textColor=HexColor("#1a1a2e"), spaceAfter=12)
    heading_style = ParagraphStyle("CNHeading", parent=styles["Heading2"], fontName=chinese_font,
                                   fontSize=13, textColor=HexColor("#6366f1"), spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle("CNBody", parent=styles["Normal"], fontName=chinese_font,
                                fontSize=10, leading=16, textColor=HexColor("#333333"))

    story = []
    story.append(Paragraph("个人简历", title_style))
    story.append(HRFlowable(width="100%", thickness=1, color=HexColor("#6366f1")))
    story.append(Spacer(1, 0.5*cm))

    # 解析 Markdown 内容转为 PDF 段落
    lines = resume_content.split("\n")
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 标题处理
        if line.startswith("## "):
            text = re.sub(r'^#+\s*', '', line)
            story.append(Paragraph(text, heading_style))
        elif line.startswith("# "):
            text = re.sub(r'^#+\s*', '', line)
            story.append(Paragraph(text, heading_style))
        elif line.startswith("- ") or line.startswith("* "):
            text = re.sub(r'^[-*]\s+', '• ', line)
            # 清理 markdown 格式
            text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
            story.append(Paragraph(text, body_style))
        elif line.startswith("---"):
            story.append(HRFlowable(width="100%", thickness=0.5, color=HexColor("#ddd")))
        else:
            text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', line)
            story.append(Paragraph(text, body_style))

    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=HexColor("#ddd")))
    story.append(Paragraph("本简历由智能面试助手自动生成", ParagraphStyle(
        "Footer", parent=styles["Normal"], fontName=chinese_font,
        fontSize=8, textColor=HexColor("#999"), alignment=TA_CENTER)))

    doc.build(story)
    pdf_data = buf.getvalue()

    # 上传到 MinIO
    import uuid as uuid_mod
    storage_path = file_service.upload_file(
        file_data=pdf_data,
        filename=f"improved_resume_{session_id[:8]}.pdf",
        content_type="application/pdf",
        bucket=settings.minio_bucket_resumes,
        folder=user_id,
    )

    # 保存文件记录到数据库
    file_record = FileModel(
        id=str(uuid_mod.uuid4()),
        session_id=session_id,
        user_id=user_id,
        filename=f"改进简历_{session_id[:8]}.pdf",
        file_type="resume",
        storage_path=storage_path,
        file_size=len(pdf_data),
        mime_type="application/pdf",
    )
    db.add(file_record)
    await db.commit()

    # 返回预签名下载URL
    download_url = file_service.get_presigned_url(storage_path, expires_hours=24)
    return {"url": download_url, "filename": file_record.filename, "expires_in": "24小时"}


@router.get("/{file_id}/url", summary="获取文件预签名下载URL")
async def get_file_url(
    file_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select
    result = await db.execute(
        select(FileModel).where(FileModel.id == file_id, FileModel.user_id == user_id)
    )
    f = result.scalar_one_or_none()
    if not f:
        raise HTTPException(404, "文件不存在")
    url = file_service.get_presigned_url(f.storage_path)
    return {"url": url, "expires_in": "2小时"}
