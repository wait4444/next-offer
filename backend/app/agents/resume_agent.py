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
    total = sum(float(v["score"] or 0) * v["weight"] for v in scores.values())
    issues = {}
    for dim, data in scores.items():
        issues[dim] = {"score": data["score"], "issues": _get_issues(dim, data["score"])}

    return {"dimensions": issues, "rule_total": round(total, 1)}


def _get_issues(dim: str, score) -> list:
    score = float(score or 0)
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


def _get_grade(score) -> str:
    score = float(score or 0)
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
    prompt = f"""你是一位资深的大厂HR总监和技术面试官。请对以下简历进行深度专业分析，给出有洞察力的评价。

简历内容（前2500字）：
{raw_text[:2500]}

请以JSON格式输出分析结果：
{{
  "highlights": ["至少3个具体亮点，每个描述要包含具体的技术/项目细节和为什么这是亮点"],
  "suggestions": ["至少4条具体、可操作的改进建议，每条说明问题是什么、为什么重要、怎么改"],
  "llm_comment": "整体深度点评（150-250字），从HR视角评价简历的整体竞争力、市场定位、最大短板",
  "target_positions": ["推荐岗位1（含级别如初级/高级）", "推荐岗位2"],
  "risk_points": ["风险点1：可能被面试官挑战的薄弱环节"],
  "keyword_optimization": ["建议补充的关键词1", "建议补充的关键词2"],
  "salary_reference": "基于该简历水平的市场薪资参考范围（如适用）"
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
    resume_ctx = state.get("resume_context")  # 简历档案自动注入的上下文
    files = state.get("files", [])
    resume_file = next((f for f in files if "resume" in f.get("type", "") or
                        any(f["filename"].endswith(ext) for ext in [".pdf", ".docx", ".doc"])), None)

    if not resume_file and not resume_ctx:
        return {
            "intent": "resume_eval",
            "final_response": "请上传您的简历文件（支持 PDF / DOCX 格式），我将为您进行全面评估。",
            "agent_output": {}
        }

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "resume_eval", "message": msg, "progress": progress})

    # 优先从档案上下文直接获取简历文本（无需重复读取文件）
    contact_info = {}
    if resume_ctx and resume_ctx.get("raw_text"):
        raw_text = resume_ctx["raw_text"]
        sections = resume_ctx.get("sections", {})
        await push("已从档案加载简历内容，正在分析...", 15)
        logger.info(f"从简历档案上下文加载: {resume_ctx.get('title', '')} ({len(raw_text)} 字符)")
    else:
        await push("正在读取简历文件...", 10)
        try:
            file_data = file_service.get_file(resume_file["path"])
            parse_result = resume_parser.parse(file_data, resume_file["filename"])
            if not parse_result["parse_success"]:
                return {"final_response": f"简历解析失败：{parse_result['error']}", "agent_output": {}}
        except Exception as e:
            return {"final_response": f"文件读取失败：{e}", "agent_output": {}}
        raw_text = parse_result["raw_text"]
        sections = parse_result["sections"]
        contact_info = parse_result.get("contact_info", {})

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
    rule_total = float(rule_result["rule_total"] or 0)
    # 违禁词扣分
    penalty = min(float(forbidden_result["total_count"] or 0) * 1.5, 15)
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
        "contact_info": contact_info
    }

    # 4. 生成可读性好的摘要文本（流式推送）
    # 维度中文映射
    dim_names_map = {
        "basic_info": "基本信息", "work_experience": "工作经历",
        "skills": "技能描述", "projects": "项目经历", "format": "格式规范"
    }

    # 按分数排序维度
    sorted_dims = sorted(rule_result["dimensions"].items(), key=lambda x: float(x[1]["score"] or 0), reverse=True)
    dim_lines = []
    for dim, data in sorted_dims:
        dname = dim_names_map.get(dim, dim)
        score = float(data["score"] or 0)
        bar = "█" * int(score / 10) + "░" * (10 - int(score / 10))
        dim_lines.append(f"  {dname}：{bar} {int(score)}分")

    # 薄弱维度详细改进建议
    weak_dims = [(dim, data) for dim, data in rule_result["dimensions"].items() if float(data["score"] or 0) < 70]
    improve_section = ""
    if weak_dims:
        dim_specific_advice = {
            "basic_info": "建议补充完整的联系方式（邮箱、手机）并添加 GitHub/LinkedIn/个人博客链接，增加可信度和专业度。",
            "work_experience": "建议使用 STAR 法则重构每段经历：用「在XX背景下，负责XX任务，采取XX行动，取得XX量化成果」的格式。每个要点都要有可衡量的数字。",
            "skills": "建议按「精通/熟练/了解」三层分级列出技能，技术栈名称要与招聘 JD 中的关键词对齐（便于 ATS 系统筛选）。",
            "projects": "建议用「一句话概括项目价值 + 技术方案亮点 + 个人贡献 + 业务/技术成果」的四段式结构描述每个项目。",
            "format": "建议将简历控制在1-2页，使用清晰的小标题分隔各部分，字体统一、留白适当，导出为PDF格式投递。",
        }
        improve_section = "\n\n📌 **重点改进方向**：\n"
        for dim, data in weak_dims:
            dname = dim_names_map.get(dim, dim)
            advice = dim_specific_advice.get(dim, "")
            improve_section += f"\n**{dname}**（当前 {data['score']} 分）：{advice}"

    # 违禁词详情
    forbidden_detail = ""
    if int(forbidden_result.get("total_count", 0) or 0) > 0:
        by_cat = forbidden_result.get("by_category", {})
        cat_names = {"watery": "空洞词汇", "exaggerated": "夸张词汇", "vague": "模糊词汇", "sensitive": "敏感词汇"}
        forbidden_detail = "\n\n⚠️ **检测到的待优化词汇**：\n"
        for cat, words in by_cat.items():
            if words:
                cname = cat_names.get(cat, cat)
                forbidden_detail += f"  - {cname}：{'、'.join(words[:5])}\n"
        forbidden_detail += f"  这些词汇会降低简历的专业度和可信度，建议替换为具体的、可量化的描述。"

    # 查重详情
    dup_section = ""
    dup_similarity = float(dup_result.get("max_similarity", 0) or 0) * 100
    if dup_similarity > 5:
        dup_section = f"\n\n🔍 **查重分析**：简历内容与模板库的相似度为 {dup_result['duplicate_rate']}。"
        if dup_result.get("matched_template"):
            dup_section += f" 发现与「{dup_result['matched_template']}」模板有较高重叠，建议使用更个性化的表达方式。"

    summary = f"""## 📊 简历深度诊断报告

**综合评分**：{report['overall_score']} / 100  （等级：{grade}）
{dup_section}

**五维评分详情**：
{"".join(dim_lines)}

**核心亮点**：
""" + "\n".join(f"  ✅ {h}" for h in report["highlights"]) + f"""

**改进建议**：
""" + "\n".join(f"  📝 {s}" for s in report["suggestions"]) + f"""

**AI深度点评**：{llm_result.get('llm_comment', '')}
{improve_section}{forbidden_detail}

"""
    if report.get("target_positions"):
        summary += "\n🎯 **推荐关注岗位方向**：" + "、".join(report["target_positions"])

    if report.get("risk_points"):
        summary += "\n\n🚨 **风险预警**：\n" + "\n".join(f"  ⚡ {r}" for r in report["risk_points"])

    # 附加改进引导
    improve_hint = ""
    if weak_dims:
        dim_names = [dim_names_map.get(d, d) for d, _ in weak_dims]
        improve_hint = f"\n\n---\n💡 发现您在 **{'、'.join(dim_names)}** 方面还有提升空间。\n输入「**改进简历**」我可以逐项帮您补充细节，生成优化版本。"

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
