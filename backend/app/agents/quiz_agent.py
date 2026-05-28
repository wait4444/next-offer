"""
面试题练习 Agent（交互式）
AI 一次问一题 → 用户回答 → AI 点评 + 参考答案 → 下一题
使用 Message.metadata_ 存储多轮状态
"""
import json
from typing import Dict, Any, Optional, Callable, List
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.services.rag_service import rag_service
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service
from app.core.database import AsyncSessionLocal
from app.models.models import Message
from sqlalchemy import select, desc


async def _extract_resume_keywords(raw_text: str) -> Dict:
    """提取简历关键信息用于出题"""
    prompt = f"""从以下简历文本中提取关键信息，用于生成个性化面试题。

简历内容：
{raw_text[:2000]}

以JSON格式输出：
{{
  "tech_stack": ["技术1", "技术2"],
  "project_names": ["项目1"],
  "project_highlights": ["项目亮点1"],
  "experience_level": "应届/初级/中级/高级",
  "target_role": "推测目标岗位"
}}"""
    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True
        )
        return json.loads(result)
    except Exception as e:
        logger.error(f"简历关键词提取失败: {e}")
        return {"tech_stack": [], "project_names": [],
                "experience_level": "应届", "target_role": "软件工程师"}


async def _generate_one_question(
    keywords: Dict, difficulty: int, round_num: int,
    history: List[Dict], user_request: str = ""
) -> Dict:
    """生成单道面试题，自适应难度"""
    tech_list = "、".join(keywords.get("tech_stack", ["通用技术"])[:5])
    project_list = "、".join(keywords.get("project_names", [])[:2])

    asked = [h["question"] for h in history] if history else []
    asked_text = "\n".join(f"- {q}" for q in asked[-5:]) if asked else "无"

    type_rotation = ["技术基础", "技术基础", "项目深挖", "行为面试",
                     "技术基础", "项目深挖", "开放拓展", "行为面试",
                     "压力测试", "技术基础"]
    q_type = type_rotation[(round_num - 1) % len(type_rotation)]

    prompt = f"""你是一位资深面试官。请生成1道面试题。

候选人信息：技术栈={tech_list}，项目={project_list or '暂无'}，级别={keywords.get('experience_level', '应届')}
题目类型：{q_type}，难度：{difficulty}/5
{f'特殊要求：{user_request}' if user_request else ''}

已出过的题目（不要重复）：
{asked_text}

严格以JSON输出：
{{"type": "{q_type}", "difficulty": {difficulty}, "question": "题目内容", "key_points": ["考察点1", "考察点2"], "reference_answer": "参考答案要点（200字内）"}}"""

    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True, max_tokens=500
        )
        return json.loads(result)
    except Exception as e:
        logger.error(f"生成面试题失败: {e}")
        return {"type": q_type, "difficulty": difficulty,
                "question": "请描述你最有挑战性的一个项目经历。",
                "key_points": ["项目复杂度", "个人贡献"],
                "reference_answer": "结合具体项目，使用STAR法则描述。"}


async def _evaluate_answer(question: Dict, user_answer: str, keywords: Dict) -> Dict:
    """评估用户回答"""
    prompt = f"""你是资深面试官，请评估候选人的回答。

面试题：{question['question']}
考察点：{', '.join(question.get('key_points', []))}
参考答案：{question.get('reference_answer', '')}

候选人回答：{user_answer}

请以JSON输出评估结果：
{{"score": 0-100整数, "feedback": "简要点评（100字内，指出优缺点）", "missing_points": ["未覆盖的关键点"], "suggestion": "改进建议（50字内）"}}"""

    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True, max_tokens=400
        )
        return json.loads(result)
    except Exception as e:
        logger.error(f"答案评估失败: {e}")
        return {"score": 60, "feedback": "回答基本合理，建议补充更多细节。",
                "missing_points": [], "suggestion": "尝试用具体数据和案例支撑。"}


async def _load_quiz_state(session_id: str) -> Optional[Dict]:
    """从最近的消息中加载面试练习状态"""
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            select(Message)
            .where(Message.session_id == session_id, Message.role == "assistant")
            .order_by(desc(Message.created_at))
            .limit(5)
        )
        messages = res.scalars().all()
        for msg in messages:
            meta = msg.metadata_
            if meta and isinstance(meta, dict) and meta.get("mode", "").startswith("quiz"):
                return meta
    return None


async def quiz_gen_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """交互式面试题练习 Agent"""

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "quiz_gen", "message": msg, "progress": progress})

    files = state.get("files", [])
    resume_ctx = state.get("resume_context")
    last_msg = state["messages"][-1].content if state.get("messages") else ""
    session_id = state.get("session_id", "")
    total_questions = 10

    # 加载之前的练习状态
    quiz_state = await _load_quiz_state(session_id)

    # === 继续已有练习：用户在回答问题 ===
    if quiz_state and quiz_state.get("mode") == "quiz_active":
        current_q = quiz_state.get("current_question", {})
        history = quiz_state.get("history", [])
        round_num = quiz_state.get("round", 1)
        keywords = quiz_state.get("keywords", {})
        difficulty = quiz_state.get("difficulty", 2)

        await push(f"正在评估您的回答（第{round_num}题）...", 30)

        # 评估用户回答
        evaluation = await _evaluate_answer(current_q, last_msg, keywords)
        score = int(evaluation.get("score", 60))

        # 流式输出反馈
        feedback_text = f"\n\n### 📝 第 {round_num} 题评估\n\n"
        feedback_text += f"**得分：{score}/100** "
        if score >= 80:
            feedback_text += "✅ 优秀\n\n"
        elif score >= 60:
            feedback_text += "🔶 良好\n\n"
        else:
            feedback_text += "❌ 需改进\n\n"
        feedback_text += f"**点评**：{evaluation.get('feedback', '')}\n\n"
        missing = evaluation.get("missing_points", [])
        if missing:
            feedback_text += f"**未覆盖要点**：{'、'.join(missing)}\n\n"
        feedback_text += f"**参考答案**：{current_q.get('reference_answer', '')}\n\n"
        if evaluation.get("suggestion"):
            feedback_text += f"💡 *{evaluation['suggestion']}*\n"

        if stream_callback:
            await stream_callback({"type": "stream", "content": feedback_text})

        # 更新历史
        history.append({
            "question": current_q.get("question", ""),
            "user_answer": last_msg[:500],
            "score": score,
            "feedback": evaluation.get("feedback", ""),
            "reference": current_q.get("reference_answer", ""),
        })

        # 自适应难度
        recent_scores = [h["score"] for h in history[-2:]]
        if len(recent_scores) >= 2:
            if all(s >= 80 for s in recent_scores):
                difficulty = min(difficulty + 1, 5)
            elif all(s < 60 for s in recent_scores):
                difficulty = max(difficulty - 1, 1)

        # 检查是否完成所有题目
        if round_num >= total_questions:
            return await _finish_quiz(history, keywords, stream_callback, state)

        # 生成下一题
        await push(f"正在生成第 {round_num + 1} 题...", 70)
        next_q = await _generate_one_question(
            keywords, difficulty, round_num + 1, history
        )

        next_text = f"\n\n---\n\n### ❓ 第 {round_num + 1}/{total_questions} 题"
        next_text += f"（{next_q.get('type', '')}｜难度 {'⭐' * next_q.get('difficulty', 2)}）\n\n"
        next_text += f"**{next_q['question']}**\n\n"
        next_text += "_请在下方输入您的回答。_\n"

        if stream_callback:
            await stream_callback({"type": "stream", "content": next_text})

        # 保存状态
        new_meta = {
            "mode": "quiz_active",
            "round": round_num + 1,
            "total": total_questions,
            "difficulty": difficulty,
            "current_question": next_q,
            "history": history,
            "keywords": keywords,
        }

        full_response = feedback_text + next_text
        return {
            "intent": "quiz_gen",
            "final_response": full_response,
            "agent_output": {},
            "metadata": new_meta,
        }

    # === 首次进入：开始新的练习 ===
    raw_text = ""
    if resume_ctx and resume_ctx.get("raw_text"):
        raw_text = resume_ctx["raw_text"]
        await push(f"已从简历档案加载内容，正在提取技术关键词...", 20)
    else:
        resume_file = next(
            (f for f in files if any(f["filename"].endswith(ext) for ext in [".pdf", ".docx", ".doc"])),
            None
        )
        if resume_file:
            try:
                file_data = file_service.get_file(resume_file["path"])
                parse_result = resume_parser.parse(file_data, resume_file["filename"])
                if parse_result["parse_success"]:
                    raw_text = parse_result["raw_text"]
            except Exception as e:
                logger.error(f"简历读取失败: {e}")

    if not raw_text:
        msg = "请先上传简历文件或创建个人简历档案，我才能基于您的真实技术栈生成针对性面试题。"
        if stream_callback:
            await stream_callback({"type": "stream", "content": msg})
        return {"intent": "quiz_gen", "final_response": msg, "agent_output": {}}

    keywords = await _extract_resume_keywords(raw_text)
    await push("正在生成第 1 题...", 50)

    difficulty = 2
    first_q = await _generate_one_question(keywords, difficulty, 1, [], last_msg)

    # 开场白 + 第一题
    intro = f"## 🎯 面试模拟练习\n\n"
    intro += f"基于您的技术栈（{', '.join(keywords.get('tech_stack', [])[:4])}），"
    intro += f"我将为您进行 **{total_questions} 道**个性化面试题练习。\n\n"
    intro += "规则：我问一题，您回答后我会给出评分、点评和参考答案，然后进入下一题。难度会根据您的表现自动调整。\n\n"
    intro += "---\n\n"
    intro += f"### ❓ 第 1/{total_questions} 题"
    intro += f"（{first_q.get('type', '')}｜难度 {'⭐' * first_q.get('difficulty', 2)}）\n\n"
    intro += f"**{first_q['question']}**\n\n"
    intro += "_请在下方输入您的回答。_\n"

    if stream_callback:
        await stream_callback({"type": "stream", "content": intro})

    new_meta = {
        "mode": "quiz_active",
        "round": 1,
        "total": total_questions,
        "difficulty": difficulty,
        "current_question": first_q,
        "history": [],
        "keywords": keywords,
    }

    return {
        "intent": "quiz_gen",
        "final_response": intro,
        "agent_output": {},
        "metadata": new_meta,
    }


async def _finish_quiz(
    history: List[Dict], keywords: Dict,
    stream_callback: Optional[Callable], state: Dict
) -> Dict[str, Any]:
    """完成所有题目，生成总结报告"""
    scores = [h["score"] for h in history]
    avg_score = sum(scores) / len(scores) if scores else 0
    high_count = sum(1 for s in scores if s >= 80)
    low_count = sum(1 for s in scores if s < 60)

    summary = f"\n\n---\n\n## 🏆 面试练习总结\n\n"
    summary += f"**总题数**：{len(history)} 题\n"
    summary += f"**平均得分**：{avg_score:.0f}/100\n"
    summary += f"**优秀（≥80）**：{high_count} 题 | **需改进（<60）**：{low_count} 题\n\n"

    summary += "### 各题得分\n\n"
    for i, h in enumerate(history, 1):
        icon = "✅" if h["score"] >= 80 else ("🔶" if h["score"] >= 60 else "❌")
        summary += f"{icon} 第{i}题：{h['score']}分 — {h['question'][:30]}...\n"

    summary += f"\n### 建议\n\n"
    if avg_score >= 80:
        summary += "表现优秀！建议挑战更高难度的系统设计和架构类问题。\n"
    elif avg_score >= 60:
        summary += "整体良好，建议针对薄弱环节（低分题目涉及的知识点）进行专项复习。\n"
    else:
        summary += "基础需要加强，建议系统复习核心技术栈的基础知识，多做项目实践。\n"

    if stream_callback:
        await stream_callback({"type": "stream", "content": summary})

    report = {
        "total": len(history),
        "avg_score": round(avg_score, 1),
        "history": history,
        "keywords": keywords,
    }

    if stream_callback:
        await stream_callback({"type": "report", "report_type": "quiz", "data": report})

    new_meta = {"mode": "quiz_complete", "history": history, "avg_score": avg_score}

    return {
        "intent": "quiz_gen",
        "final_response": summary,
        "agent_output": report,
        "metadata": new_meta,
    }

