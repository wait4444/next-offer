import asyncio
import uuid
from app.services.rag_service import rag_service
from loguru import logger

# 模拟面试宝典数据 (10条示例，实际可扩展至100条)
INTERVIEW_BIBLE_DATA = [
    {
        "q": "智能面试助手系统有哪些核心功能？",
        "a": "本系统提供全方位的面试辅助，包括：1. 简历档案管理与多维度评估；2. 面试录音本地自动化转写与深度分析；3. 基于简历内容的求职信个性化生成；4. 针对性面试题目练习；5. 职业路径长短期规划建议。",
        "category": "系统概览"
    },
    {
        "q": "如何使用“面试录音分析”功能？",
        "a": "在侧边栏的‘个人简历档案’中，点击档案旁边的‘+’号，选择‘🎙️ 面试录音分析’新建会话。您可以上传已有的录音文件（支持 mp3, wav, webm 等），系统将利用本地部署的 faster-whisper 引擎进行转写，并由分析 Agent 评估您的面试表现，指出回答中的亮点与不足。",
        "category": "面试录音分析"
    },
    {
        "q": "简历评估 Agent 的打分维度有哪些？",
        "a": "简历评估 Agent 会从以下维度进行深度解析：1. 核心竞争力（技能匹配度）；2. 项目深度（技术难点与产出）；3. 逻辑表达（描述的清晰度）；4. 行业竞争力（同级别候选人对比）。最终给出一个综合得分和具体的改进建议。",
        "category": "简历评估"
    },
    {
        "q": "如何利用系统生成高质量的求职信？",
        "a": "新建‘✉️ 求职信生成’会话，在对话框中贴入您心仪岗位的 JD（职位描述）。求职信 Agent 会自动提取您简历中的亮点，并与岗位需求进行精准匹配，生成一份既体现专业性又具有针对性的 Cover Letter。",
        "category": "求职信生成"
    },
    {
        "q": "系统的语音录入功能是如何工作的？",
        "a": "在任何对话框的输入区域，点击麦克风图标即可开始实时录音。本系统采用本地化转写引擎，录音结束后自动将语音转换为文字填充到输入框。这确保了您的语音数据在本地处理，隐私安全性极高。",
        "category": "语音输入"
    },
    {
        "q": "职业规划 Agent 能提供什么样的建议？",
        "a": "职业规划 Agent 会分析您的项目经历和技能树，结合当前行业趋势，为您提供：1. 短期提升建议（如需要补充学习的技术栈）；2. 长期职业路径（如架构师、管理岗或专家路线）；3. 适合的行业赛道推荐。",
        "category": "职业规划"
    },
    {
        "q": "面试题练习功能是如何生成题目的？",
        "a": "‘❓ 面试题练习’ Agent 会扫描您的简历内容，识别出您最擅长的技术领域和项目关键点，从而模拟面试官生成具有挑战性的真实面试问题。它不仅会问基础知识，还会针对项目细节进行连环追问。",
        "category": "面试题练习"
    },
    {
        "q": "本系统的 RAG 知识库有什么作用？",
        "a": "RAG（检索增强生成）技术允许 AI 助手在回答时参考本系统的官方使用手册和面试宝典。当您询问关于系统功能的操作方法或具体的面试技巧时，助手会先检索知识库，确保给出的建议既准确又符合系统实际功能。",
        "category": "系统技术"
    }
]

async def init_knowledge_base():
    logger.info("开始初始化 RAG 知识库...")
    
    texts = [f"问题：{item['q']}\n答案：{item['a']}" for item in INTERVIEW_BIBLE_DATA]
    metadatas = [{"category": item["category"], "source": "interview_bible"} for item in INTERVIEW_BIBLE_DATA]
    ids = [str(uuid.uuid4()) for _ in range(len(INTERVIEW_BIBLE_DATA))]
    
    rag_service.add_documents(
        texts=texts,
        metadatas=metadatas,
        ids=ids,
        collection_name="interview_bible"
    )
    
    logger.info("RAG 知识库初始化完成")

if __name__ == "__main__":
    asyncio.run(init_knowledge_base())
