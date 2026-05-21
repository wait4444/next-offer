"""
面试题生成 Agent
输入：简历 + 目标岗位 → 基于 RAG 检索 + LLM 生成个性化题目
"""
import json
from typing import Dict, Any, Optional, Callable, List
from loguru import logger

from app.core.llm_gateway import llm_gateway
from app.services.rag_service import rag_service
from app.services.resume_parser import resume_parser
from app.services.file_service import file_service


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
  "target_role": "推测目标岗位",
  "education": "最高学历"
}}"""
    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True
        )
        return json.loads(result)
    except Exception as e:
        logger.error(f"简历关键词提取失败: {e}")
        return {"tech_stack": [], "project_names": [], "experience_level": "应届", "target_role": "软件工程师"}


async def _generate_quiz(keywords: Dict, reference_context: str, user_request: str = "") -> List[Dict]:
    """LLM 生成个性化面试题"""
    tech_list = "、".join(keywords.get("tech_stack", ["通用技术"])[:5])
    project_list = "、".join(keywords.get("project_names", [])[:2])

    prompt = f"""你是一位资深面试官。请根据候选人的简历信息，生成一套针对性的面试练习题。

候选人信息：
- 技术栈：{tech_list}
- 项目经历：{project_list or '暂无'}
- 经验级别：{keywords.get('experience_level', '应届')}
- 目标岗位：{keywords.get('target_role', '软件工程师')}
{f'- 特殊要求：{user_request}' if user_request else ''}

参考题库（来自真实面试）：
{reference_context if reference_context else '无参考题库'}

请生成15道面试题，按以下JSON格式输出（确保JSON合法）：
{{
  "questions": [
    {{
      "id": 1,
      "type": "技术基础",
      "difficulty": 2,
      "question": "题目内容",
      "key_points": ["考察点1", "考察点2"],
      "reference_answer": "参考答案要点"
    }}
  ]
}}

题型分配：技术基础题5道(difficulty:2)、项目深挖题3道(difficulty:3)、
行为面试题3道(difficulty:2)、开放拓展题2道(difficulty:3)、压力测试题2道(difficulty:4)"""

    try:
        result = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            max_tokens=3000
        )
        data = json.loads(result)
        return data.get("questions", [])
    except Exception as e:
        logger.error(f"题目生成失败: {e}")
        return []


async def quiz_gen_agent(
    state: Dict[str, Any],
    stream_callback: Optional[Callable] = None
) -> Dict[str, Any]:
    """面试题生成 Agent 主函数"""

    async def push(msg: str, progress: int = 0):
        if stream_callback:
            await stream_callback({"type": "step", "agent": "quiz_gen", "message": msg, "progress": progress})

    files = state.get("files", [])
    last_msg = state["messages"][-1].content if state.get("messages") else ""
    resume_file = next(
        (f for f in files if any(f["filename"].endswith(ext) for ext in [".pdf", ".docx", ".doc"])),
        None
    )

    raw_text = ""
    keywords = {"tech_stack": [], "project_names": [], "experience_level": "应届", "target_role": "软件工程师"}

    if resume_file:
        await push("正在解析简历内容...", 15)
        try:
            file_data = file_service.get_file(resume_file["path"])
            parse_result = resume_parser.parse(file_data, resume_file["filename"])
            if parse_result["parse_success"]:
                raw_text = parse_result["raw_text"]
                await push("正在提取技术关键词...", 30)
                keywords = await _extract_resume_keywords(raw_text)
        except Exception as e:
            logger.error(f"简历读取失败: {e}")
    else:
        await push("未检测到简历，将生成通用面试题...", 20)

    await push(f"正在从题库检索相关真题（技术栈：{', '.join(keywords.get('tech_stack', ['通用'])[:3])}）...", 45)

    # RAG 检索相关题目
    query = " ".join(keywords.get("tech_stack", []) + [keywords.get("target_role", "")])
    ref_docs = rag_service.search(query=query, collection_name="questions_pool", n_results=8)
    reference_context = rag_service.format_context(ref_docs, max_length=1500)

    await push("正在生成个性化面试题...", 65)

    questions = await _generate_quiz(keywords, reference_context, last_msg)

    await push("正在整理题目...", 90)

    # 按类型分组
    type_groups: Dict[str, List] = {}
    for q in questions:
        t = q.get("type", "其他")
        if t not in type_groups:
            type_groups[t] = []
        type_groups[t].append(q)

    report = {
        "total": len(questions),
        "questions": questions,
        "type_groups": type_groups,
        "keywords": keywords,
        "has_resume": bool(resume_file)
    }

    # 生成摘要文本
    summary = f"""面试题生成完成！共生成 {len(questions)} 道个性化面试题。

"""
    type_icons = {"技术基础": "💻", "项目深挖": "🔍", "行为面试": "🎯", "开放拓展": "🌐", "压力测试": "⚡"}
    for t, qs in type_groups.items():
        icon = type_icons.get(t, "📝")
        summary += f"{icon} {t}（{len(qs)}道）\n"
        for q in qs[:2]:
            summary += f"  Q{q['id']}. {q['question']}\n"
        if len(qs) > 2:
            summary += f"  ...更多题目请查看完整报告\n"
        summary += "\n"

    if stream_callback:
        for char in summary:
            await stream_callback({"type": "stream", "content": char})
        await stream_callback({"type": "report", "report_type": "quiz", "data": report})

    return {
        "intent": "quiz_gen",
        "final_response": summary,
        "agent_output": report
    }
