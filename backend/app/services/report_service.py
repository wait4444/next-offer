"""
共享报告加载服务
供 cover_letter_agent、career_plan_agent、resume_format_agent 等复用
"""
import json
from typing import Dict, Optional
from loguru import logger

from app.core.database import AsyncSessionLocal
from app.models.models import EvaluationReport
from sqlalchemy import select, desc


async def load_latest_report(
    session_id: str,
    resume_id: str = None,
    report_type: str = None,
) -> Optional[Dict]:
    """
    加载最近的评估报告。
    优先查当前会话，若无则查同档案下兄弟会话。
    report_type: 可选过滤，如 "resume"、"improve"、"audio" 等
    """
    async with AsyncSessionLocal() as db:
        query = (
            select(EvaluationReport)
            .where(EvaluationReport.session_id == session_id)
        )
        if report_type:
            query = query.where(EvaluationReport.report_type == report_type)
        query = query.order_by(desc(EvaluationReport.created_at)).limit(1)

        res = await db.execute(query)
        report = res.scalar_one_or_none()
        if report:
            content = report.content
            return content if isinstance(content, dict) else json.loads(content)

    if resume_id:
        async with AsyncSessionLocal() as db:
            from app.models.models import Session as SessionModel
            sibling_res = await db.execute(
                select(SessionModel.id)
                .where(SessionModel.resume_id == resume_id, SessionModel.id != session_id)
            )
            sibling_ids = [row[0] for row in sibling_res.all()]
            if sibling_ids:
                query = (
                    select(EvaluationReport)
                    .where(EvaluationReport.session_id.in_(sibling_ids))
                )
                if report_type:
                    query = query.where(EvaluationReport.report_type == report_type)
                query = query.order_by(desc(EvaluationReport.created_at)).limit(1)

                res = await db.execute(query)
                report = res.scalar_one_or_none()
                if report:
                    logger.info(f"从档案兄弟会话 {report.session_id} 找到报告 (type={report_type})")
                    content = report.content
                    return content if isinstance(content, dict) else json.loads(content)

    return None


def extract_strengths(report: Dict) -> str:
    """从评估报告中提取高分维度的优势描述"""
    if not report:
        return ""

    dim_names = {
        "basic_info": "基本信息",
        "work_experience": "工作经历",
        "skills": "技能描述",
        "projects": "项目经历",
        "format": "格式规范",
    }

    dimensions = report.get("dimensions", {})
    strong = []
    for dim, data in dimensions.items():
        score = float(data.get("score", 0) or 0)
        if score >= 70:
            strong.append(f"- {dim_names.get(dim, dim)}（{int(score)}分）")

    highlights = report.get("highlights", [])
    if highlights:
        strong.extend([f"- {h}" for h in highlights[:5]])

    return "\n".join(strong) if strong else ""


def extract_weaknesses(report: Dict) -> str:
    """从评估报告中提取薄弱维度"""
    if not report:
        return ""

    dim_names = {
        "basic_info": "基本信息",
        "work_experience": "工作经历",
        "skills": "技能描述",
        "projects": "项目经历",
        "format": "格式规范",
    }

    dimensions = report.get("dimensions", {})
    weak = []
    for dim, data in dimensions.items():
        score = float(data.get("score", 0) or 0)
        if score < 70:
            issues = data.get("issues", [])
            issue_text = "；".join(issues[:2]) if issues else "需要加强"
            weak.append(f"- {dim_names.get(dim, dim)}（{int(score)}分）：{issue_text}")

    return "\n".join(weak) if weak else ""
