"""
简历改进 Agent
功能：基于评估报告的薄弱维度，进行多轮交互问答补全经历，生成改进后的简历
Token 节省策略：不重复读取完整简历，使用评估报告中的结构化数据作为上下文
"""
import json
from typing import Dict, Any, Optional, Callable
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.core.database import AsyncSessionLocal
from app.models.models import EvaluationReport, Message
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession


# 维度中文名映射
DIM_NAMES = {
    "basic_info": "基本信息",
    "work_experience": "工作经历",
    "skills": "技能描述",
    "projects": "项目经历",
    "format": "格式规范",
}

# 每个维度的针对性提问模板
DIM_QUESTIONS = {
    "basic_info": [
        "请补充你的联系方式（邮箱、手机号），是否有 GitHub 或个人技术博客链接？",
        "你的期望工作城市和薪资范围是什么？",
    ],
    "work_experience": [
        "请详细描述一段你最引以为豪的工作/实习经历，包括：项目背景、你的角色、具体做了什么、取得了什么成果（最好有数据）？",
        "在这段经历中，你遇到的最大技术挑战是什么？你是如何解决的？",
        "你是否主导或参与过跨部门协作？请描述具体场景。",
    ],
    "skills": [
        "除了简历中已列出的技能，你还掌握哪些技术栈（语言/框架/工具）？请按熟练程度分类。",
        "你对自己哪个技术领域最有信心？请描述一个能证明你该技术深度的项目场景。",
    ],
    "projects": [
        "请详细描述一个你参与过的最具代表性的项目：项目背景、技术选型、你的贡献、最终成果（量化数据最好）。",
        "在这个项目中你遇到了什么技术难点？是如何解决的？使用了什么技术方案？",
        "你是否有开源贡献或个人项目？请提供链接并简述。",
    ],
    "format": [
        "你是否希望针对特定岗位（如后端开发、前端开发、算法工程师）调整简历的侧重点？",
        "你是否有其他需要补充的信息，如证书、语言能力、获奖经历？",
    ],
}


async def _load_report(session_id: str, resume_id: str = None) -> Optional[Dict]:
    """加载最近的评估报告作为上下文（如当前会话无报告，则从同档案的其他会话查找）"""
    async with AsyncSessionLocal() as db:
        # 1. 先查当前会话
        res = await db.execute(
            select(EvaluationReport)
            .where(EvaluationReport.session_id == session_id)
            .order_by(desc(EvaluationReport.created_at))
            .limit(1)
        )
        report = res.scalar_one_or_none()
        if report:
            return report.content if isinstance(report.content, dict) else json.loads(report.content)

    # 2. 如果当前会话没有，且有 resume_id，查找同档案下其他会话的报告
    if resume_id:
        async with AsyncSessionLocal() as db:
            from app.models.models import Session as SessionModel
            sibling_res = await db.execute(
                select(SessionModel.id)
                .where(SessionModel.resume_id == resume_id, SessionModel.id != session_id)
            )
            sibling_ids = [row[0] for row in sibling_res.all()]
            if sibling_ids:
                res = await db.execute(
                    select(EvaluationReport)
                    .where(EvaluationReport.session_id.in_(sibling_ids))
                    .order_by(desc(EvaluationReport.created_at))
                    .limit(1)
                )
                report = res.scalar_one_or_none()
                if report:
                    logger.info(f"从档案兄弟会话 {report.session_id} 找到评估报告")
                    return report.content if isinstance(report.content, dict) else json.loads(report.content)

    return None


async def _load_conversation_history(session_id: str, limit: int = 15) -> list:
    """加载最近的消息（用于判断当前问答轮次）"""
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(desc(Message.created_at))
            .limit(limit)
        )
        messages = res.scalars().all()
        messages.reverse()
    return messages


def _find_weak_dimensions(report: Dict, threshold: int = 85) -> list:
    """从评估报告中找出可改进维度（分数 < threshold）"""
    weak = []
    dimensions = report.get("dimensions", {})
    for dim_key, dim_data in dimensions.items():
        score = float(dim_data.get("score", 100) or 100)
        if score < threshold:
            weak.append({
                "key": dim_key,
                "name": DIM_NAMES.get(dim_key, dim_key),
                "score": int(score),
                "issues": dim_data.get("issues", []),
            })
    # 按分数升序排列（最弱的在前）
    weak.sort(key=lambda x: x["score"])
    return weak


def _count_improve_rounds(messages: list) -> int:
    """统计已经完成了几轮改进问答（通过数问答对数）"""
    rounds = 0
    for m in messages:
        if m.role == "assistant" and m.metadata and isinstance(m.metadata, dict):
            if m.metadata.get("msg_type") == "improve_question":
                rounds += 1
    return rounds


async def _generate_questions(weak_dims: list, already_asked: int) -> list:
    """用 LLM 为薄弱维度生成个性化追问"""
    if not weak_dims:
        return []

    dim = weak_dims[0] if already_asked < len(weak_dims) else None
    if not dim:
        return []

    # 使用预定义模板 + LLM 个性化
    templates = DIM_QUESTIONS.get(dim["key"], [f"请补充关于{dim['name']}的更多细节。"])
    question_idx = min(already_asked // max(len(weak_dims), 1), len(templates) - 1)

    # 让 LLM 根据上下文个性化问题
    prompt = f"""你是专业的简历优化顾问。用户的简历在「{dim['name']}」维度得分较低（{dim['score']}分），存在以下问题：{'; '.join(dim['issues'][:3])}

请根据这个参考问题，生成1个更具体、更个性化的追问，帮助用户补充细节。问题要具体、引导性强。
参考问题：「{templates[min(question_idx, len(templates)-1)]}」

只输出问题本身，不要加引号或其他前缀。"""

    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            max_tokens=120,
            temperature=0.7,
        )
        return [{"dimension": dim["key"], "dimension_name": dim["name"], "question": result.strip(), "score": dim["score"]}]
    except Exception as e:
        logger.error(f"生成个性化问题失败: {e}")
        return [{"dimension": dim["key"], "dimension_name": dim["name"], "question": templates[question_idx], "score": dim["score"]}]


async def _build_improved_sections(report: Dict, answers: list) -> str:
    """根据用户回答生成改进后的简历内容"""
    improvements_text = "\n".join(
        f"[{a['dimension']}] 用户补充：{a['answer']}" for a in answers[-6:]
    )

    prompt = f"""你是专业的简历撰写顾问。基于以下信息，为用户生成改进后的简历内容。

原始评估摘要：
- 总分：{report.get('overall_score', 'N/A')}
- 等级：{report.get('grade', 'N/A')}

用户补充的信息：
{improvements_text}

请生成一份结构清晰、专业的改进简历文本。包含以下章节：
1. 个人信息（如有补充）
2. 专业技能（按熟练度分类）
3. 工作/实习经历（STAR法则，量化成果）
4. 项目经历（技术栈+量化成果）
5. 教育背景（如适用）
6. 其他（证书/语言/开源）

注意：保留原有合理的部分，用用户的补充信息填充薄弱环节。输出 Markdown 格式。"""

    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            max_tokens=2000,
            temperature=0.5,
        )
        return result.strip()
    except Exception as e:
        logger.error(f"生成改进内容失败: {e}")
        return "## 改进简历\n\n生成失败，请稍后重试。"


# ===== 主 Agent 入口 =====
async def resume_improve_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    简历改进 Agent 主函数
    支持多轮对话：识别薄弱维度 → 提问 → 收集答案 → 生成改进内容
    """
    session_id = state.get("session_id", "")
    messages = state.get("messages", [])
    last_user_msg = messages[-1].content if messages else ""
    user_id = state.get("user_id", "")
    resume_ctx = state.get("resume_context")  # 简历档案自动注入的上下文
    resume_id = resume_ctx.get("resume_id") if resume_ctx else None

    if not session_id:
        return {"final_response": "会话ID缺失，无法进行改进。", "agent_output": {}}

    async def push(msg_type: str, data: Dict):
        if stream_callback:
            await stream_callback({"type": msg_type, **data})

    # 1. 加载评估报告（支持跨会话查找）
    report = await _load_report(session_id, resume_id)
    if not report:
        # 如果没有评估报告但简历已存在，建议先评估
        if resume_ctx and resume_ctx.get("raw_text"):
            return {
                "final_response": "已检测到您的简历档案，但尚未进行过评估。请先输入「评估简历」进行深度分析，之后我可以根据评估结果帮您针对性改进薄弱环节。",
                "agent_output": {"mode": "idle"},
            }
        return {
            "final_response": "请先完成简历评估，我才能根据评估结果帮您针对性改进。上传简历并输入「评估简历」开始。",
            "agent_output": {},
        }

    # 2. 找出可改进维度（阈值 85，确保总有提升空间）
    weak_dims = _find_weak_dimensions(report)
    if not weak_dims:
        # 所有维度都 >= 85，直接基于简历生成优化版本
        await push("agent_start", {"agent": "resume_improve", "message": "您的简历整体优秀，正在生成精修版本..."})
        raw_text = resume_ctx.get("raw_text", "") if resume_ctx else ""
        improved_content = await _build_improved_sections(report, [{"dimension": "overall", "dimension_name": "整体优化", "answer": raw_text[:1000]}])
        await push("stream", {"content": improved_content})

        pdf_hint = "\n\n---\n\n✅ **简历精修完成！**\n\n"
        pdf_hint += "您可以输入「导出 PDF」选择排版风格后下载专业简历。\n"
        await push("stream", {"content": pdf_hint})
        await push("improve_complete", {"improved_resume": improved_content, "answers_count": 0})

        return {
            "final_response": improved_content + pdf_hint,
            "agent_output": {
                "mode": "improve_complete",
                "improved_resume": improved_content,
                "answers": [],
            },
        }

    # 3. 加载对话历史，判断当前轮次
    history = await _load_conversation_history(session_id)
    rounds = _count_improve_rounds(history)

    # 4. 判断用户意图
    is_start = any(k in last_user_msg for k in ["改进", "完善", "补充", "优化简历", "改进简历", "提升", "润色"])
    is_answer = not is_start and len(last_user_msg) > 5 and rounds > 0

    if is_start and rounds == 0:
        # 首次进入改进模式
        weak_names = ", ".join(f"{d['name']}({d['score']}分)" for d in weak_dims[:3])
        await push("stream", {
            "content": f"我发现了 {len(weak_dims)} 个可以提升的维度：{weak_names}。\n\n让我来帮您逐个优化！\n\n",
        })

        # 生成第一个问题
        questions = await _generate_questions(weak_dims, 0)
        if questions:
            q = questions[0]
            await push("improve_question", {
                "question": q["question"],
                "dimension": q["dimension"],
                "dimension_name": q["dimension_name"],
                "progress": f"1/{min(len(weak_dims) * 2, 5)}",
                "total_dims": len(weak_dims),
            })

            return {
                "final_response": f"💬 **{q['dimension_name']}**（当前得分 {q['score']}分）\n\n{q['question']}",
                "agent_output": {
                    "mode": "improve_qa",
                    "round": 1,
                    "dimension": q["dimension"],
                    "question": q["question"],
                    "answers_so_far": [],
                },
            }

    elif is_answer and rounds > 0:
        # 用户在回答上一轮的提问
        # 收集用户答案
        prev_output = {}
        for m in history:
            if m.role == "assistant" and m.metadata and isinstance(m.metadata, dict):
                prev_output = m.metadata
                break

        answers = prev_output.get("answers_so_far", [])
        answers.append({
            "dimension": prev_output.get("dimension", ""),
            "dimension_name": prev_output.get("dimension_name", ""),
            "answer": last_user_msg,
        })

        # 是否还有需要提问的维度
        max_rounds = min(len(weak_dims) * 2, 5)
        if rounds >= max_rounds:
            # 所有问题完成，生成改进内容
            await push("agent_start", {"agent": "resume_improve", "message": "正在生成改进简历..."})
            improved_content = await _build_improved_sections(report, answers)
            await push("stream", {"content": improved_content})

            # 提供 PDF 导出提示
            pdf_hint = "\n\n---\n\n✅ **简历改进完成！**\n\n"
            pdf_hint += "您可以：\n"
            pdf_hint += "- 输入「导出 PDF」或在档案下创建「📄 简历排版导出」子会话，选择排版风格后下载专业 PDF\n"
            pdf_hint += "- 输入「继续优化」对其他方面进一步改进\n"
            await push("stream", {"content": pdf_hint})

            await push("improve_complete", {
                "improved_resume": improved_content,
                "answers_count": len(answers),
            })

            return {
                "final_response": improved_content + pdf_hint,
                "agent_output": {
                    "mode": "improve_complete",
                    "improved_resume": improved_content,
                    "answers": answers,
                },
            }
        else:
            # 继续提问
            next_dim_idx = rounds % len(weak_dims)
            questions = await _generate_questions(weak_dims, rounds)
            if questions:
                q = questions[0]
                await push("improve_question", {
                    "question": q["question"],
                    "dimension": q["dimension"],
                    "dimension_name": q["dimension_name"],
                    "progress": f"{rounds + 1}/{max_rounds}",
                    "total_dims": len(weak_dims),
                })

                return {
                    "final_response": f"💬 很好！接下来我们看看 **{q['dimension_name']}** 方面：\n\n{q['question']}",
                    "agent_output": {
                        "mode": "improve_qa",
                        "round": rounds + 1,
                        "dimension": q["dimension"],
                        "dimension_name": q["dimension_name"],
                        "question": q["question"],
                        "answers_so_far": answers,
                    },
                }

    # 默认：引导用户进入改进模式
    weak_names = "、".join(d["name"] for d in weak_dims[:3])
    hint = f"您的简历在以下方面还有提升空间：**{weak_names}**。\n\n输入「改进简历」我可以逐项帮您优化。"
    return {"final_response": hint, "agent_output": {"mode": "idle"}}
