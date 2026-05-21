"""
主控 Agent (Orchestrator) - 基于 LangGraph
职责：意图识别、智能路由、会话状态管理
"""
import json
import time
import uuid
from typing import List, Dict, Any, TypedDict, Optional, Callable
from loguru import logger

from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

from app.core.llm_gateway import llm_gateway


async def _log_agent_call(session_id: str, agent_name: str, model: str, duration_ms: int, status: str, error_msg: str = None):
    """异步写入 agent_logs 表"""
    try:
        from app.core.database import AsyncSessionLocal
        from app.models.models import AgentLog
        async with AsyncSessionLocal() as db:
            log = AgentLog(
                id=str(uuid.uuid4()),
                session_id=session_id,
                agent_name=agent_name,
                model_used=model,
                duration_ms=duration_ms,
                status=status,
                error_msg=error_msg,
            )
            db.add(log)
            await db.commit()
    except Exception as e:
        logger.warning(f"写入 AgentLog 失败: {e}")


# ===== 1. 状态定义 =====
class InterviewState(TypedDict):
    messages: List[BaseMessage]
    intent: str
    sub_intent: str
    session_id: str
    user_id: str
    files: List[Dict[str, Any]]
    agent_output: Dict[str, Any]
    final_response: str
    stream_callback: Optional[Callable]


# ===== 2. 意图识别节点 =====
async def intent_classifier_node(state: InterviewState) -> Dict[str, Any]:
    last_message = state["messages"][-1].content
    file_info = ""
    if state.get("files"):
        names = [f.get("filename", "") for f in state["files"]]
        file_info = "上传的文件: " + ", ".join(names)

    # 1. 关键词快速匹配 (Speed up obvious requests)
    text = last_message.lower()
    fast_intent = None
    if any(k in text for k in ["简历", "评估", "打分", "优化"]) and state.get("files"):
        fast_intent = "resume_eval"
    elif any(k in text for k in ["录音", "音频", "分析面试", "录音分析"]) and state.get("files"):
        fast_intent = "audio_analysis"
    elif any(k in text for k in ["题", "面试题", "题目", "练习"]):
        fast_intent = "quiz_gen"
    elif any(k in text for k in ["求职信", "自荐信", "cover letter"]):
        fast_intent = "cover_letter"
    elif any(k in text for k in ["规划", "路径", "发展"]):
        fast_intent = "career_plan"
    elif any(k in text for k in ["改进", "完善", "补充", "润色", "优化简历", "改进简历", "提升简历"]):
        fast_intent = "resume_improve"

    if fast_intent:
        logger.info(f"[Orchestrator] 快速匹配意图: {fast_intent}")
        if state.get("stream_callback"):
            agent_labels = {
                "resume_eval": "简历评估助手",
                "audio_analysis": "录音分析助手",
                "quiz_gen": "面试题生成助手",
                "cover_letter": "求职信写作助手",
                "career_plan": "职业规划助手",
                "resume_improve": "简历改进助手",
            }
            await state["stream_callback"]({
                "type": "agent_start",
                "agent": fast_intent,
                "message": f"正在为您调用{agent_labels.get(fast_intent, '助手')}..."
            })
        return {"intent": fast_intent, "sub_intent": "fast_match", "agent_output": {}}

    prompt = f"""你是面试助手的意图分类器。根据用户消息和上传文件，识别用户的真实需求。
严格按照JSON格式输出，不要有其他文字。

可选意图（只能选其中一个）：
- resume_eval: 上传了简历，希望评估/打分/优化
- resume_improve: 希望改进/完善/补充简历内容
- audio_analysis: 上传了音频，希望分析面试表现
- quiz_gen: 希望生成面试练习题
- cover_letter: 希望生成求职信/自荐信
- career_plan: 希望获得职业规划建议
- general_chat: 其他对话、求职咨询

输出格式：{{"intent": "意图类型", "sub_intent": "子意图", "confidence": 0.9}}

用户消息: {last_message}
{file_info}"""

    try:
        response_str = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            temperature=0.1
        )
        res = json.loads(response_str)
        intent = res.get("intent", "general_chat")
        logger.info(f"[Orchestrator] 意图识别: {intent} | 会话: {state.get('session_id', '')}")

        if state.get("stream_callback"):
            agent_labels = {
                "resume_eval": "简历评估助手",
                "audio_analysis": "录音分析助手",
                "quiz_gen": "面试题生成助手",
                "cover_letter": "求职信写作助手",
                "career_plan": "职业规划助手",
                "general_chat": "面试助手",
                "resume_improve": "简历改进助手",
            }
            await state["stream_callback"]({
                "type": "agent_start",
                "agent": intent,
                "message": f"正在为您调用{agent_labels.get(intent, '助手')}..."
            })

        return {
            "intent": intent,
            "sub_intent": res.get("sub_intent", ""),
            "agent_output": {}
        }
    except Exception as e:
        logger.error(f"意图识别失败: {e}")
        return {"intent": "general_chat", "sub_intent": "", "agent_output": {}}


# ===== 3. 各 Agent 节点封装 =====
async def resume_eval_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.resume_agent import resume_eval_agent
    return await resume_eval_agent(state, stream_callback=state.get("stream_callback"))


async def audio_analysis_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.audio_agent import audio_analysis_agent
    return await audio_analysis_agent(state, stream_callback=state.get("stream_callback"))


async def quiz_gen_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.quiz_agent import quiz_gen_agent
    return await quiz_gen_agent(state, stream_callback=state.get("stream_callback"))


async def cover_letter_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.cover_letter_agent import cover_letter_agent
    return await cover_letter_agent(state, stream_callback=state.get("stream_callback"))


async def career_plan_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.career_plan_agent import career_plan_agent
    return await career_plan_agent(state, stream_callback=state.get("stream_callback"))


async def resume_improve_node(state: InterviewState) -> Dict[str, Any]:
    from app.agents.resume_improve_agent import resume_improve_agent
    return await resume_improve_agent(state, stream_callback=state.get("stream_callback"))


async def general_chat_node(state: InterviewState) -> Dict[str, Any]:
    messages = []
    for m in state["messages"][-6:]:
        role = "user" if isinstance(m, HumanMessage) else "assistant"
        messages.append({"role": role, "content": m.content})

    messages.insert(0, {
        "role": "system",
        "content": (
            "你是一个专业的求职面试助手，帮助大学生解决求职过程中的各种问题。"
            "你的核心功能包括：简历评估、面试录音分析、面试题生成、求职信生成、职业规划。"
            "如涉及以上功能，请引导用户上传相关文件。回答专业、亲切、有条理。"
        )
    })

    full_response = ""
    async for delta in llm_gateway.stream_chat(messages):
        full_response += delta
        if state.get("stream_callback"):
            await state["stream_callback"]({"type": "stream", "content": delta})

    return {"final_response": full_response, "agent_output": {}}


# ===== 4. 路由函数 =====
def route_to_agent(state: InterviewState) -> str:
    intent_map = {
        "resume_eval": "resume_eval",
        "resume_improve": "resume_improve",
        "audio_analysis": "audio_analysis",
        "quiz_gen": "quiz_gen",
        "cover_letter": "cover_letter",
        "career_plan": "career_plan",
    }
    return intent_map.get(state.get("intent", ""), "general_chat")


# ===== 5. 构建 LangGraph 图 =====
def create_orchestrator_graph():
    workflow = StateGraph(InterviewState)

    workflow.add_node("intent_classifier", intent_classifier_node)
    workflow.add_node("resume_eval", resume_eval_node)
    workflow.add_node("audio_analysis", audio_analysis_node)
    workflow.add_node("quiz_gen", quiz_gen_node)
    workflow.add_node("cover_letter", cover_letter_node)
    workflow.add_node("career_plan", career_plan_node)
    workflow.add_node("resume_improve", resume_improve_node)
    workflow.add_node("general_chat", general_chat_node)

    workflow.set_entry_point("intent_classifier")

    workflow.add_conditional_edges(
        "intent_classifier",
        route_to_agent,
        {
            "resume_eval": "resume_eval",
            "resume_improve": "resume_improve",
            "audio_analysis": "audio_analysis",
            "quiz_gen": "quiz_gen",
            "cover_letter": "cover_letter",
            "career_plan": "career_plan",
            "general_chat": "general_chat",
        }
    )

    for node in ["resume_eval", "resume_improve", "audio_analysis", "quiz_gen", "cover_letter", "career_plan", "general_chat"]:
        workflow.add_edge(node, END)

    return workflow.compile()


# 全局单例
orchestrator = create_orchestrator_graph()
