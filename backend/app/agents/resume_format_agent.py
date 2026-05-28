"""
简历排版导出 Agent
多轮交互：选择风格 → 确认配置 → 生成 PDF 并返回下载链接
"""
import json
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.core.database import AsyncSessionLocal
from app.models.models import Message
from app.services.report_service import load_latest_report
from app.services.file_service import file_service
from sqlalchemy import select, desc


async def _load_format_state(session_id: str) -> Optional[Dict]:
    """加载排版配置状态"""
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Message)
            .where(Message.session_id == session_id, Message.role == "assistant")
            .order_by(desc(Message.created_at))
            .limit(3)
        )
        messages = res.scalars().all()
        for msg in messages:
            meta = msg.metadata_
            if meta and isinstance(meta, dict) and meta.get("mode", "").startswith("format"):
                return meta
    return None


async def _get_resume_content(session_id: str, resume_ctx: Dict) -> str:
    """获取改进后的简历内容，优先从 improve 报告加载"""
    resume_id = resume_ctx.get("resume_id") if resume_ctx else None
    report = await load_latest_report(session_id, resume_id, report_type="improve")
    if report and report.get("improved_resume"):
        return report["improved_resume"]
    if resume_ctx and resume_ctx.get("raw_text"):
        return resume_ctx["raw_text"]
    return ""


LAYOUT_OPTIONS = {
    "1": ("professional", "专业风格", "深色标题 + 紫色强调，适合互联网/科技公司"),
    "2": ("modern", "现代风格", "简洁蓝色调，适合外企/新兴行业"),
    "3": ("minimal", "简约风格", "黑白灰极简设计，适合学术/咨询"),
    "4": ("academic", "学术风格", "暗红强调色，适合研究/教育机构"),
}


async def resume_format_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """简历排版导出 Agent"""

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "resume_format", "message": msg, "progress": progress})

    last_msg = state["messages"][-1].content if state.get("messages") else ""
    session_id = state.get("session_id", "")
    resume_ctx = state.get("resume_context")

    format_state = await _load_format_state(session_id)

    # === Round 2: 用户选择了风格，生成 PDF ===
    if format_state and format_state.get("mode") == "format_choosing":
        resume_content = format_state.get("resume_content", "")
        choice = last_msg.strip()

        layout_key = "professional"
        for key, (code, name, _) in LAYOUT_OPTIONS.items():
            if key in choice or name in choice or code in choice:
                layout_key = code
                break

        await push(f"正在使用「{layout_key}」风格生成 PDF...", 50)

        try:
            from app.services.pdf_service import generate_resume_pdf
            pdf_data = generate_resume_pdf(resume_content, layout=layout_key)

            filename = f"resume_{layout_key}_{session_id[:8]}.pdf"
            storage_path = file_service.upload_file(
                file_data=pdf_data,
                filename=filename,
                content_type="application/pdf",
                bucket="resumes",
            )
            download_url = file_service.get_presigned_url(storage_path)

            result_text = f"## ✅ 简历 PDF 已生成\n\n"
            result_text += f"**排版风格**：{layout_key}\n"
            result_text += f"**文件大小**：{len(pdf_data) / 1024:.1f} KB\n\n"
            result_text += f"📥 [点击下载简历 PDF]({download_url})\n\n"
            result_text += "_提示：链接有效期 7 天。如需其他风格，请直接告诉我。_"

            if stream_callback:
                await stream_callback({"type": "stream", "content": result_text})

            new_meta = {"mode": "format_complete", "layout": layout_key, "url": download_url}
            return {
                "intent": "resume_format",
                "final_response": result_text,
                "agent_output": {"pdf_url": download_url, "layout": layout_key},
                "metadata": new_meta,
            }
        except Exception as e:
            logger.error(f"PDF 生成失败: {type(e).__name__}: {e}")
            err_msg = f"PDF 生成遇到问题：{type(e).__name__}: {e}\n\n"
            err_msg += "可能原因：\n- MinIO 存储服务未启动\n- reportlab 未安装（pip install reportlab）\n"
            err_msg += "- 简历内容为空\n\n请检查后重试。"
            if stream_callback:
                await stream_callback({"type": "stream", "content": err_msg})
            return {"intent": "resume_format", "final_response": err_msg, "agent_output": {}}

    # === Round 1: 首次进入，展示风格选项 ===
    resume_content = await _get_resume_content(session_id, resume_ctx)

    if not resume_content:
        msg = ("请先完成简历评估和改进流程，或确保已上传简历档案。\n"
               "排版导出功能需要有简历内容才能生成 PDF。")
        if stream_callback:
            await stream_callback({"type": "stream", "content": msg})
        return {"intent": "resume_format", "final_response": msg, "agent_output": {}}

    await push("已加载简历内容，准备排版选项...", 30)

    intro = "## 📄 简历排版导出\n\n"
    intro += f"已加载您的简历内容（{len(resume_content)} 字），请选择排版风格：\n\n"
    for key, (code, name, desc) in LAYOUT_OPTIONS.items():
        intro += f"**{key}. {name}** — {desc}\n"
    intro += "\n请输入编号（1-4）或风格名称来选择。"

    if stream_callback:
        await stream_callback({"type": "stream", "content": intro})

    new_meta = {
        "mode": "format_choosing",
        "resume_content": resume_content[:8000],
    }

    return {
        "intent": "resume_format",
        "final_response": intro,
        "agent_output": {},
        "metadata": new_meta,
    }

