"""
简历评估 Agent
功能：规则评分 + SimHash查重 + 违禁词检测 + LLM深度分析
"""
import json
import asyncio
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.config import settings
from app.core.llm_gateway import llm_gateway
from app.services.resume_parser import resume_parser
from app.services.duplicate_service import duplicate_checker
from app.services.forbidden_words import forbidden_detector
from app.services.file_service import file_service


# ===== 规则评分引擎 =====
def _rule_score(raw_text: str, sections: Dict[str, str]) -> Dict:
    """5维度规则评分"""
    scores = {}

    # 1. 基本信息完整度 (20%)
    basic = sections.get("basic_info", "") + raw_text[:300]
    basic_score = 60
    if any(k in basic for k in ["@", ".com", ".cn"]):  # 邮箱
        basic_score += 15
    if any(k in basic for k in ["138", "139", "150", "186", "189", "177"]):  # 手机
        basic_score += 15
    if "github" in basic.lower() or "linkedin" in basic.lower():
        basic_score += 10
    scores["basic_info"] = {"score": min(basic_score, 100), "weight": 0.20}

    # 2. 工作/实习经历 (25%)
    work = sections.get("work_experience", "")
    work_score = 40
    if len(work) > 100:
        work_score += 20
    # 量化指标检测（数字+%）
    import re
    quantified = len(re.findall(r'\d+[\%倍个万K次]', work))
    work_score += min(quantified * 10, 30)
    # STAR法则关键词
    star_kws = ["背景", "目标", "行动", "结果", "实现", "完成", "提升", "优化", "减少", "增加", "降低", "主导", "负责", "重构", "效益"]
    work_score += min(sum(1 for k in star_kws if k in work) * 3, 15)
    scores["work_experience"] = {"score": min(work_score, 100), "weight": 0.25}

    # 3. 技能描述 (20%)
    skills = sections.get("skills", "")
    tech_kws = [
        "Python", "Java", "JavaScript", "TypeScript", "React", "Vue", "Node",
        "MySQL", "Redis", "Docker", "Git", "Linux", "Spring", "FastAPI",
        "TensorFlow", "PyTorch", "Go", "Rust", "C++"
    ]
    skill_count = sum(1 for k in tech_kws if k.lower() in skills.lower())
    skill_score = min(40 + skill_count * 8, 100)
    scores["skills"] = {"score": skill_score, "weight": 0.20}

    # 4. 项目经历 (20%)
    projects = sections.get("projects", "")
    proj_score = 40
    if len(projects) > 200:
        proj_score += 20
    # 检测技术栈提及
    tech_in_proj = sum(1 for k in tech_kws if k.lower() in projects.lower())
    proj_score += min(tech_in_proj * 5, 20)
    # 成果量化
    proj_quantified = len(re.findall(r'\d+[\%倍个万K次]', projects))
    proj_score += min(proj_quantified * 5, 20)
    scores["projects"] = {"score": min(proj_score, 100), "weight": 0.20}

    # 5. 格式规范 (15%)
    char_count = len(raw_text)
    format_score = 70
    if 400 <= char_count <= 1500:  # 1-2页理想区间（约400-1500汉字）
        format_score += 20
    elif char_count > 2000:
        format_score -= 10
    if len(sections) >= 4:  # 至少4个章节
        format_score += 10
    scores["format"] = {"score": min(format_score, 100), "weight": 0.15}

    # 计算加权总分
    total = sum(v["score"] * v["weight"] for v in scores.values())
    issues = {}
    for dim, data in scores.items():
        issues[dim] = {"score": data["score"], "issues": _get_issues(dim, data["score"])}

    return {"dimensions": issues, "rule_total": round(total, 1)}


def _get_issues(dim: str, score: int) -> list:
    if score >= 80:
        return []
    issue_map = {
        "basic_info": ["建议补充 GitHub/LinkedIn 链接", "建议确认联系方式齐全"],
        "work_experience": ["建议在经历描述中加入量化数据（如：提升XX%）", "建议使用 STAR 法则描述"],
        "skills": ["建议补充更多技术栈关键词", "建议按熟练度分层列出技能"],
        "projects": ["建议详细描述项目中解决的技术难点", "建议加入项目量化成果"],
        "format": ["建议将简历控制在 1-2 页以内", "建议确保至少包含4个清晰章节"],
    }
    return issue_map.get(dim, [])


def _get_grade(score: float) -> str:
    if score >= 90: return "A+"
    if score >= 85: return "A"
    if score >= 80: return "B+"
    if score >= 75: return "B"
    if score >= 70: return "C+"
    if score >= 60: return "C"
    return "D"


# ===== LLM 深度分析 =====
async def _llm_analyze(raw_text: str) -> Dict:
    """调用 LLM 对简历进行深度分析"""
    prompt = f"""你是一位专业的HR和职业规划师。请对以下简历文本进行深度分析。

简历内容（前2000字）：
{raw_text[:2000]}

请以JSON格式输出分析结果：
{{
  "highlights": ["亮点1", "亮点2"],
  "suggestions": ["改进建议1", "改进建议2", "改进建议3"],
  "llm_comment": "整体评价（100字以内）",
  "target_positions": ["推荐岗位1", "推荐岗位2"],
  "risk_points": ["风险点1"]
}}"""

    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            provider=settings.default_llm_provider
        )
        return json.loads(result)
    except Exception as e:
        logger.error(f"LLM分析失败: {e}")
        return {
            "highlights": ["简历解析完成"],
            "suggestions": ["建议补充更多量化数据"],
            "llm_comment": "AI深度分析暂时不可用，请查看规则评分结果",
            "target_positions": [],
            "risk_points": []
        }


# ===== 主 Agent 入口 =====
async def resume_eval_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """
    简历评估 Agent 主函数
    Returns: 结构化评估报告
    """
    files = state.get("files", [])
    resume_file = next((f for f in files if "resume" in f.get("type", "") or
                        any(f["filename"].endswith(ext) for ext in [".pdf", ".docx", ".doc"])), None)

    if not resume_file:
        return {
            "intent": "resume_eval",
            "final_response": "请上传您的简历文件（支持 PDF / DOCX 格式），我将为您进行全面评估。",
            "agent_output": {}
        }

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "resume_eval", "message": msg, "progress": progress})

    await push("正在读取简历文件...", 10)

    # 1. 读取并解析简历
    try:
        file_data = file_service.get_file(resume_file["path"])
        parse_result = resume_parser.parse(file_data, resume_file["filename"])
        if not parse_result["parse_success"]:
            return {"final_response": f"简历解析失败：{parse_result['error']}", "agent_output": {}}
    except Exception as e:
        return {"final_response": f"文件读取失败：{e}", "agent_output": {}}

    raw_text = parse_result["raw_text"]
    sections = parse_result["sections"]

    await push("正在运行规则评分引擎...", 30)

    await push("正在运行规则引擎、查重及 AI 深度分析...", 40)
    
    # 并行执行所有任务
    rule_task = asyncio.to_thread(_rule_score, raw_text, sections)
    dup_task = asyncio.to_thread(duplicate_checker.check, raw_text)
    forbidden_task = asyncio.to_thread(forbidden_detector.detect, raw_text)
    llm_task = _llm_analyze(raw_text)

    # 聚合结果
    rule_result, dup_result, forbidden_result, llm_result = await asyncio.gather(
        rule_task, dup_task, forbidden_task, llm_task
    )

    await push("正在生成评估报告...", 90)

    # 3. 聚合最终报告
    # LLM分析分 = 规则分×0.6 + LLM调整×0.4（这里用规则分代替，后续可精调）
    rule_total = rule_result["rule_total"]
    # 违禁词扣分
    penalty = min(forbidden_result["total_count"] * 1.5, 15)
    final_score = max(rule_total - penalty, 0)
    grade = _get_grade(final_score)

    report = {
        "overall_score": round(final_score, 1),
        "rule_score": rule_total,
        "grade": grade,
        "duplicate": dup_result,
        "forbidden_words": forbidden_result,
        "dimensions": rule_result["dimensions"],
        "highlights": llm_result.get("highlights", []),
        "suggestions": llm_result.get("suggestions", []),
        "risk_points": llm_result.get("risk_points", []),
        "target_positions": llm_result.get("target_positions", []),
        "llm_comment": llm_result.get("llm_comment", ""),
        "contact_info": parse_result.get("contact_info", {})
    }

    # 4. 生成可读性好的摘要文本（流式推送）
    summary = f"""简历评估完成！

综合评分：{report['overall_score']} / 100  ({grade})
查重率：{dup_result['duplicate_rate']}  风险等级：{dup_result['warning_level']}
违禁词：共检测到 {forbidden_result['total_count']} 处

AI点评：{llm_result.get('llm_comment', '')}

主要亮点：
""" + "\n".join(f"• {h}" for h in report["highlights"]) + "\n\n改进建议：\n" + "\n".join(f"• {s}" for s in report["suggestions"][:3])

    # 检测薄弱维度，附加改进引导
    weak_dims = [dim for dim, data in rule_result["dimensions"].items() if data["score"] < 70]
    improve_hint = ""
    if weak_dims:
        dim_names_map = {
            "basic_info": "基本信息", "work_experience": "工作经历",
            "skills": "技能描述", "projects": "项目经历", "format": "格式规范"
        }
        dim_names = [dim_names_map.get(d, d) for d in weak_dims]
        improve_hint = f"\n\n💡 发现您在 **{'、'.join(dim_names)}** 方面还有提升空间。输入「**改进简历**」我可以逐项帮您补充细节，生成优化版本。"

    if stream_callback:
        # 快速推送摘要
        await stream_callback({"type": "stream", "content": summary + improve_hint})
        # 发送完整报告数据给前端渲染
        await stream_callback({"type": "report", "report_type": "resume", "data": report})

    return {
        "intent": "resume_eval",
        "final_response": summary,
        "agent_output": report
    }
