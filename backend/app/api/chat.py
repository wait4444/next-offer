"""
WebSocket 对话 API
实现：实时双向通信、LangGraph 驱动、流式结果推送
"""
import json
import asyncio
from typing import List, Dict, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
import sqlalchemy
from sqlalchemy import select
from loguru import logger

from app.core.database import get_db, AsyncSessionLocal
from app.core.security import decode_token
from app.core.llm_gateway import llm_gateway
from app.core.config import settings
from app.models.models import Message, Session, File
from app.agents.orchestrator import orchestrator
from langchain_core.messages import HumanMessage, AIMessage

router = APIRouter(tags=["对话"])


class ConnectionManager:
    def __init__(self):
        # 活跃连接: {session_id: websocket}
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, session_id: str):
        await websocket.accept()
        self.active_connections[session_id] = websocket

    def disconnect(self, session_id: str):
        if session_id in self.active_connections:
            del self.active_connections[session_id]

    async def send_json(self, session_id: str, data: Dict[str, Any]):
        if session_id in self.active_connections:
            await self.active_connections[session_id].send_json(data)


manager = ConnectionManager()


@router.websocket("/ws/chat/{session_id}")
async def chat_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
):
    # 1. 鉴权
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
    except Exception:
        await websocket.close(code=1008)
        return

    await manager.connect(websocket, session_id)
    logger.info(f"[WS] 连接成功: Session={session_id}, User={user_id}")

    try:
        while True:
            # 2. 接收消息
            data = await websocket.receive_text()
            msg_data = json.loads(data)
            content = msg_data.get("content", "").strip()
            file_ids = msg_data.get("files", [])
            web_search = msg_data.get("web_search", False)
            mode = msg_data.get("mode", "fast")

            if not content and not file_ids:
                continue

            # 3. 准备数据库和历史记录
            async with AsyncSessionLocal() as db:
                # 获取历史记录 (增加到最近20条，增强上下文记忆)
                hist_res = await db.execute(
                    select(Message)
                    .where(Message.session_id == session_id)
                    .order_by(Message.created_at.desc())
                    .limit(20)
                )
                history = hist_res.scalars().all()
                history.reverse()

                # 如果是新对话（历史消息少于2条），尝试自动命名
                if len(history) <= 1:
                    async def auto_title_task(sid: str, user_text: str):
                        try:
                            title_prompt = f"根据以下用户的第一句话，生成一个4-8个字的简短对话标题：\n\n用户：{user_text}\n\n只输出标题内容。"
                            new_title = await llm_gateway.chat([{"role": "user", "content": title_prompt}], max_tokens=20)
                            new_title = new_title.strip().strip('"').strip("'")
                            if new_title:
                                from app.core.database import AsyncSessionLocal
                                from app.models.models import Session as SessionModel
                                import sqlalchemy
                                async with AsyncSessionLocal() as title_db:
                                    await title_db.execute(
                                        sqlalchemy.update(SessionModel)
                                        .where(SessionModel.id == sid)
                                        .values(title=new_title)
                                    )
                                    await title_db.commit()
                                # 通知前端更新标题
                                await manager.send_json(sid, {
                                    "type": "session_update",
                                    "title": new_title
                                })
                        except Exception as e:
                            logger.warning(f"自动命名失败: {e}")
                    
                    asyncio.create_task(auto_title_task(session_id, content))

                langchain_history = []
                for m in history:
                    if m.role == "user":
                        langchain_history.append(HumanMessage(content=m.content))
                    else:
                        langchain_history.append(AIMessage(content=m.content))
                
                # 获取本次上传的文件详情
                files_info = []
                if file_ids:
                    f_res = await db.execute(select(File).where(File.id.in_(file_ids)))
                    files_info = [{"filename": f.filename, "path": f.storage_path, "id": f.id, "type": f.file_type} for f in f_res.scalars().all()]

                # 自动注入简历档案上下文：如果当前会话属于某个简历档案，自动加载简历内容
                resume_context = None
                session_res = await db.execute(select(Session).where(Session.id == session_id))
                session_obj = session_res.scalar_one_or_none()
                logger.info(f"[WS] 会话信息: id={session_id}, resume_id={session_obj.resume_id if session_obj else 'N/A'}, session_type={session_obj.session_type if session_obj else 'N/A'}")
                if session_obj and session_obj.resume_id:
                    from app.models.models import Resume
                    resume_res = await db.execute(
                        select(Resume).where(Resume.id == session_obj.resume_id, Resume.is_active == True)
                    )
                    resume_obj = resume_res.scalar_one_or_none()
                    if resume_obj:
                        logger.info(f"[WS] 找到简历档案: {resume_obj.title}, raw_text长度={len(resume_obj.raw_text or '')}")
                        if resume_obj.raw_text:
                            resume_context = {
                                "resume_id": resume_obj.id,
                                "title": resume_obj.title,
                                "raw_text": resume_obj.raw_text,
                                "sections": resume_obj.sections or {},
                                "score": float(resume_obj.score) if resume_obj.score else None,
                                "grade": resume_obj.grade,
                            }
                            logger.info(f"[WS] 自动注入简历档案上下文: {resume_obj.title} (session={session_id})")
                        else:
                            logger.warning(f"[WS] 简历档案 {resume_obj.title} 的 raw_text 为空！文件可能未成功解析")
                    else:
                        logger.warning(f"[WS] 未找到简历档案: {session_obj.resume_id}")

                # 保存用户消息到数据库
                user_msg = Message(
                    session_id=session_id,
                    role="user",
                    content=content,
                    metadata={"file_ids": file_ids, "chat_mode": mode}
                )
                db.add(user_msg)
                await db.commit()

                # 4. 定义流式推送回调
                async def stream_callback(payload: Dict[str, Any]):
                    await manager.send_json(session_id, payload)

                # 5. 调用 LangGraph Orchestrator
                import time
                start_time = time.time()
                initial_state = {
                    "messages": langchain_history + [HumanMessage(content=content)],
                    "session_id": session_id,
                    "user_id": user_id,
                    "files": files_info,
                    "stream_callback": stream_callback,
                    "web_search": web_search,
                    "chat_mode": mode,
                    "resume_context": resume_context,
                    "session_type": session_obj.session_type if session_obj else "standalone",
                }

                # 异步运行 Graph
                try:
                    result = await orchestrator.ainvoke(initial_state)
                    status = "success"
                    error_msg = ""
                except Exception as e:
                    error_text = f"抱歉，处理您的请求时遇到错误：{e}"
                    logger.exception(f"[WS] 处理消息异常: {e}")
                    result = {"intent": "general_chat", "final_response": error_text, "agent_output": {}}
                    status = "failed"
                    error_msg = str(e)
                    # 确保错误消息也流式推送到前端，避免用户看到空回复
                    try:
                        await stream_callback({"type": "stream", "content": error_text})
                    except Exception:
                        pass

                duration_ms = int((time.time() - start_time) * 1000)

                final_text = result.get("final_response", "")
                agent_type = result.get("intent", "general_chat")
                agent_output = result.get("agent_output", {})

                # 防御性检查：确保回复不为空
                if not final_text and status == "success":
                    logger.warning(f"[WS] Agent {agent_type} 返回了空的 final_response，使用兜底回复")
                    final_text = "已处理您的请求，但生成回复时遇到问题。请重试或换个方式表达您的需求。"
                    try:
                        await stream_callback({"type": "stream", "content": final_text})
                    except Exception:
                        pass

                # 保存 AgentLog
                from app.models.models import AgentLog, EvaluationReport, Question
                agent_log = AgentLog(
                    session_id=session_id,
                    agent_name=agent_type,
                    model_used=settings.default_llm_provider,
                    duration_ms=duration_ms,
                    status=status,
                    error_msg=error_msg
                )
                db.add(agent_log)

                # 保存 EvaluationReport
                if agent_output and agent_type in ["resume_eval", "resume_improve", "audio_analysis", "quiz_gen", "cover_letter", "career_plan", "resume_format"]:
                    report_type_map = {
                        "resume_eval": "resume",
                        "resume_improve": "improve",
                        "audio_analysis": "audio",
                        "quiz_gen": "quiz",
                        "cover_letter": "cover_letter",
                        "career_plan": "career_plan",
                        "resume_format": "format",
                    }
                    score = agent_output.get("overall_score")
                    report = EvaluationReport(
                        session_id=session_id,
                        report_type=report_type_map[agent_type],
                        content=agent_output,
                        score=score
                    )
                    db.add(report)

                    # 回写简历档案评分（当会话属于某个简历档案时）
                    if session_obj and session_obj.resume_id and agent_type in ["resume_eval", "resume_improve"]:
                        from app.models.models import Resume
                        resume_up = await db.execute(select(Resume).where(Resume.id == session_obj.resume_id))
                        resume_obj = resume_up.scalar_one_or_none()
                        if resume_obj and score is not None:
                            resume_obj.score = score
                            from app.agents.resume_agent import _get_grade
                            resume_obj.grade = _get_grade(score)
                            logger.info(f"简历档案评分已更新: {resume_obj.title} → {score}/{resume_obj.grade}")
                
                # 保存入库的 Questions
                if agent_type == "quiz_gen" and "questions" in agent_output:
                    for q in agent_output["questions"]:
                        db_q = Question(
                            category=q.get("type"),
                            difficulty=q.get("difficulty", 2),
                            question_text=q.get("question"),
                            answer_text=q.get("reference_answer"),
                            source="quiz_agent",
                            from_session_id=session_id
                        )
                        db.add(db_q)
                
                if agent_type == "audio_analysis" and "questions" in agent_output:
                    for q in agent_output["questions"]:
                        db_q = Question(
                            question_text=q.get("question"),
                            answer_text=q.get("answer"),
                            source="audio_agent",
                            from_session_id=session_id
                        )
                        db.add(db_q)

                # 6. 保存 AI 回复到数据库
                msg_metadata = None
                # quiz_agent 和 resume_improve_agent 的多轮状态
                if result.get("metadata") and isinstance(result["metadata"], dict):
                    msg_metadata = result["metadata"]
                elif agent_output and agent_output.get("mode"):
                    msg_metadata = {
                        "mode": agent_output.get("mode"),
                        "round": agent_output.get("round"),
                        "dimension": agent_output.get("dimension"),
                        "dimension_name": agent_output.get("dimension_name"),
                        "question": agent_output.get("question"),
                        "answers_so_far": agent_output.get("answers_so_far", []),
                    }

                ai_msg = Message(
                    session_id=session_id,
                    role="assistant",
                    content=final_text,
                    agent_type=agent_type,
                    metadata_=msg_metadata,
                )
                db.add(ai_msg)
                await db.commit()

                # 7. 发送结束标记
                await manager.send_json(session_id, {
                    "type": "done", 
                    "message_id": ai_msg.id, 
                    "agent": agent_type
                })

    except WebSocketDisconnect:
        manager.disconnect(session_id)
        logger.info(f"[WS] 连接断开: Session={session_id}")
    except Exception as e:
        logger.exception(f"[WS] 异常: {e}")
        try:
            await manager.send_json(session_id, {"type": "error", "message": str(e)})
        except Exception:
            pass
        manager.disconnect(session_id)


# ===== 交互式体验优化：技能项目场景智能提示接口 =====
from pydantic import BaseModel

class SuggestScenariosRequest(BaseModel):
    skill: str
    level: str
    web_search: bool = False

@router.post("/chat/suggest-scenarios")
async def suggest_scenarios(req: SuggestScenariosRequest):
    skill = req.skill.strip()
    level = req.level.strip()
    
    from app.services.search_service import SCENARIO_FALLBACKS
    
    search_context = ""
    if req.web_search:
        try:
            from app.services.search_service import search_web
            query = f"{skill} 企业级项目 使用场景 最佳实践"
            results = await search_web(query, limit=3)
            if results:
                search_context = "\n".join(
                    f"- {r['title']}: {r['snippet']}" for r in results
                )
        except Exception as e:
            logger.error(f"Suggest scenarios search failed: {e}")
            
    prompt = f"""你是一个顶尖的简历优化顾问和大厂资深面试官。
请为技术技能「{skill}」在简历中的描述，生成3个不同维度的【实际项目中的使用场景】。
要求符合用户的熟练程度：「{level}」。

【生成指导原则】：
- 熟练掌握：侧重“主导、重构、底层调优、高并发高可用、难点攻关、性能提升XX%”等体现深度和领导力的词汇。
- 熟悉：侧重“独立负责核心模块设计、功能落地、API对接、组件封装、日常维护”等体现独立工作能力的词汇。
- 了解：侧重“参与常规模块开发、配合联调、阅读相关源码、辅助定位问题”等体现配合工作的词汇。
- 语句精炼，符合 STAR 原则中的 Task/Action/Result 形式，但要融入一行简历文本中。

【网络搜索参考资料】（如有）：
{search_context}

请严格按以下 JSON 格式输出，不要有任何 Markdown 标记或额外文字：
{{
  "scenarios": [
    "使用场景1（包含具体职责、技术手段及量化成果，不超过80字，例如：主导订单模块重构，使用 Redis 分布式锁解决超卖问题，性能提升 40%）",
    "使用场景2（从不同项目角度，不超过80字）",
    "使用场景3（从系统优化或底层架构角度，不超过80字）"
  ]
}}"""

    try:
        res_str = await llm_gateway.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            temperature=0.7
        )
        return json.loads(res_str)
    except Exception as e:
        logger.error(f"Generate suggested scenarios failed: {e}")
        fallback_tech = skill.lower()
        if fallback_tech in SCENARIO_FALLBACKS:
            return {"scenarios": SCENARIO_FALLBACKS[fallback_tech]}
        return {
            "scenarios": [
                f"在企业级项目中，独立负责基于 {skill} 的核心模块研发，确保系统在高并发场景下的稳定运行与高效执行。",
                f"使用 {skill} 技术重构了旧版业务系统，解决了原系统存在的性能瓶颈，使接口平均响应耗时降低约 30%。",
                f"参与基于 {skill} 的中后台系统组件设计与数据流转优化，配合团队完成跨模块联调与性能调优任务。"
            ]
        }

