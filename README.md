# 🎯 智能面试助手 · 传智杯国赛参赛项目

[![Python](https://img.shields.io/badge/Python-3.11+-blue)](https://python.org)
[![Vue](https://img.shields.io/badge/Vue-3.4+-brightgreen)](https://vuejs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-MultiAgent-orange)](https://langchain-ai.github.io/langgraph)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

> **一站式智能求职助手**：基于多 Agent 协同架构，为大学生提供简历评估、面试录音分析、面试题生成、求职信撰写、职业规划五大核心服务。

---

## 📑 目录

- [✨ 功能一览](#-功能一览)
- [🏗️ 系统架构](#-系统架构)
- [🚀 快速启动（零基础版）](#-快速启动零基础版)
- [⚙️ 环境变量配置](#️-环境变量配置)
- [📡 API 接口文档](#-api-接口文档)
- [🧠 Agent 设计详解](#-agent-设计详解)
- [🗃️ 数据库结构](#️-数据库结构)
- [🔧 开发者指南](#-开发者指南)
- [❓ 常见问题](#-常见问题)

---

## ✨ 功能一览

### 对用户的价值

| 功能模块 | 输入 | 输出 | 特色亮点 |
|----------|------|------|----------|
| 📄 **简历评估** | PDF / DOCX 简历文件 | 多维评分报告 + 可视化雷达图 | 违禁词精准定位 + SimHash模板查重 |
| 🎙️ **录音分析** | MP3 / WAV 面试录音 | 说话人对照面板 + 逐题评分 | LLM说话人角色分离 + 真题自动收录题库 |
| ❓ **面试题生成** | 输入目标岗位/简历 | 15道分级题目卡片 | 按技术栈个性化匹配，5大类型覆盖 |
| ✉️ **求职信生成** | 岗位JD + 简历内容 | 中英双语Cover Letter | 关键词匹配优化，提升投递命中率 |
| 🗺️ **职业规划** | 当前技能 + 目标方向 | 3/5/10年发展路线图 | 配套薪资区间参考 + 技能缺口分析 |
| 📂 **多简历档案** | 多份简历文件 | 独立管理的档案文件夹 | 每份简历独立维护会话/报告/面试记录 |
| 👨‍💼 **管理后台** | 管理员操作 | 系统配置界面 | LLM网关热切换、题库CRUD、操作日志审计 |

### 核心技术亮点

- 🔀 **双路意图识别**：关键词快速路由（毫秒级）+ LLM语义兜底（覆盖模糊表达）
- ⚡ **流式响应**：WebSocket 实时推送 Agent 执行步骤与 Markdown 内容，无需等待
- 🛡️ **多层降级保障**：LLM不可用时自动切换备用模型；ASR失败时返回内置演示数据
- 🔄 **真题闭环**：录音分析 → 提取面试题 → SimHash去重 → 自动写入题库 → 下次生成可复用

---

## 🏗️ 系统架构

### 整体架构图

```
┌──────────────────────────────────────────────────────────┐
│                前端  Vue 3 + TypeScript (Port 5173)       │
│  ┌──────────┐ ┌───────────┐ ┌──────────────┐ ┌────────┐  │
│  │ ChatView │ │ AdminView │ │DashboardView │ │Reports │  │
│  └────┬─────┘ └─────┬─────┘ └──────────────┘ └────────┘  │
└───────┼─────────────┼────────────────────────────────────┘
        │ REST (JWT)  │ REST (JWT)        
        │ WebSocket   │
┌───────▼─────────────▼────────────────────────────────────┐
│                后端  FastAPI (Port 8000)                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────┐  │
│  │JWT 鉴权  │ │文件上传  │ │会话管理  │ │管理员接口   │  │
│  └──────────┘ └────┬─────┘ └────┬─────┘ └─────────────┘  │
│                    │            │ WebSocket                │
│               ┌────▼────────────▼──────────────────────┐  │
│               │      LangGraph 多 Agent 编排引擎        │  │
│               │  Orchestrator（意图识别 + 双路路由）    │  │
│               │   ├─ resume_eval    (简历评估)          │  │
│               │   ├─ audio_analysis (录音分析)          │  │
│               │   ├─ quiz_gen       (面试题生成)        │  │
│               │   ├─ cover_letter   (求职信)            │  │
│               │   ├─ career_plan    (职业规划)          │  │
│               │   ├─ resume_improve (简历改进)          │  │
│               │   └─ general_chat   (通用对话)          │  │
│               └────┬──────────┬──────────┬─────────────┘  │
└────────────────────┼──────────┼──────────┼────────────────┘
                     │          │          │
        ┌────────────┼──────────┼──────────┼────────────┐
        │            │          │          │            │
  ┌─────▼──────┐ ┌───▼────┐ ┌──▼───┐ ┌────▼────┐ ┌────▼───┐
  │ PostgreSQL │ │ChromaDB│ │MinIO │ │  Redis  │ │LLM API │
  │  Port 5432 │ │Port8001│ │  9000│ │Port 6379│ │(外部)  │
  │ 业务主数据 │ │向量检索│ │文件  │ │会话缓存 │ │DeepSeek│
  └────────────┘ └────────┘ └──────┘ └─────────┘ └────────┘
```

### 关键数据流：一次完整的简历评估

```
① 用户在 ChatView 输入 "评估简历" + 上传 resume.pdf
② 前端 HTTP POST /api/v1/files/upload → 文件存入 MinIO
③ 前端建立 WebSocket ws://localhost:8000/ws/v1/chat/{session_id}
④ 前端发送 {type:"chat", content:"评估简历", files:[{path:"..."}]}
⑤ 后端 Orchestrator 识别意图 "resume_eval"，推送 agent_start
⑥ resume_eval_agent 并行执行：
   ├─ MinIO 读取文件 → pdfplumber / python-docx 解析文本
   ├─ 规则评分引擎（5维度）
   ├─ SimHash 64bit 指纹 → 与模板库比对
   ├─ 违禁词检测（水分词/夸大词/敏感词）
   └─ LLM 深度分析（DeepSeek API）
⑦ 后端逐步推送 {type:"step", progress:40} 等进度消息
⑧ 后端推送 {type:"report", report_type:"resume", data:{...}}
⑨ 同时推送评估报告写入 PostgreSQL evaluation_reports 表
⑩ 前端渲染 ResumeReportCard 组件，展示雷达图 + 分维度卡片
```

### 技术栈详情

| 层级 | 技术 | 版本 | 用途 |
|------|------|------|------|
| **前端框架** | Vue 3 | 3.4+ | 响应式 UI |
| **前端语言** | TypeScript | 5.x | 类型安全 |
| **构建工具** | Vite | 5.x | 极速开发服务器 |
| **UI组件** | Ant Design Vue | 4.x | 企业级组件库 |
| **状态管理** | Pinia | 2.x | Vue官方推荐 |
| **HTTP客户端** | axios | 1.x | REST请求封装 |
| **后端框架** | FastAPI | 0.111 | 异步高性能API |
| **ASGI服务器** | Uvicorn | 0.29 | 生产级部署 |
| **ORM** | SQLAlchemy | 2.0 | 异步数据库操作 |
| **迁移工具** | Alembic | 1.13 | 数据库版本管理 |
| **AI编排** | LangGraph | 0.1 | 有状态Agent工作流 |
| **LLM SDK** | LangChain + OpenAI | - | 多模型统一接口 |
| **语音转写** | faster-whisper | 1.0 | 本地离线ASR |
| **向量数据库** | ChromaDB | 1.5 | 嵌入式向量检索 |
| **嵌入模型** | sentence-transformers | 3.0 | 文本向量化 |
| **关系型DB** | PostgreSQL | 16 | 主业务数据 |
| **缓存** | Redis | 7 | 会话状态缓存 |
| **对象存储** | MinIO | latest | 文件持久化 |
| **部署** | Docker Compose | - | 一键环境拉起 |

---

## 🚀 快速启动（零基础版）

### 第一步：安装必要工具

| 工具 | 用途 | 下载地址 | 验证命令 |
|------|------|----------|----------|
| Docker Desktop | 运行数据库等后台服务 | https://www.docker.com/products/docker-desktop | `docker --version` |
| Python 3.11+ | 运行后端代码 | https://www.python.org/downloads | `python --version` |
| Node.js 18+ | 运行前端代码 | https://nodejs.org | `node --version` |

> ✅ **验证全部工具正常：** 打开命令行逐条输入上方「验证命令」，每条都显示版本号（如 `Python 3.11.9`）则安装成功。

> ⚠️ **Windows 用户注意：** 安装 Python 时务必勾选 **「Add Python to PATH」**；安装 Docker Desktop 后需重启电脑才能生效。

---

### 第二步：获取项目代码

```bash
# 方式一：Git 克隆（推荐）
git clone https://github.com/your-org/interview-assistant.git
cd interview-assistant

# 方式二：直接下载 ZIP 解压后进入目录
```

> 💡 项目根目录包含 `start.bat`、`docker-compose.yml`、`backend/`、`frontend/` 四个核心部分。

---

### 第三步：配置 API Key（必填）

```bash
cd backend
copy .env.example .env
```

用记事本打开 `backend/.env`，找到以下部分并填入你的 DeepSeek API Key：

```env
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx    # 必填，去 platform.deepseek.com 获取
DEFAULT_LLM_PROVIDER=deepseek           # 默认使用 DeepSeek
```

> 💡 只需要填 `DEEPSEEK_API_KEY` 即可正常运行，其他 LLM 配置可选。

---

### 第四步：一键启动（Windows 推荐）

双击项目根目录的 **`start.bat`** 文件，脚本会自动完成：

1. 启动 Docker 容器（数据库、缓存、文件存储）
2. 安装 Python 依赖包
3. 执行数据库建表迁移
4. 启动后端 API 服务（端口 8000）
5. 安装前端依赖并启动页面（端口 5173）

> ⏱️ 首次启动约需 3-5 分钟（主要是下载 Docker 镜像）。

---

### 第五步：访问系统

| 地址 | 说明 |
|------|------|
| http://localhost:5173 | 🌐 主界面（学生/用户端） |
| http://localhost:8000/docs | 📡 API 文档（Swagger UI） |
| http://localhost:9001 | 🗃️ MinIO 控制台（文件管理） |

**默认管理员账号：**
```
用户名：admin
密  码：admin
```

> ⚠️ 请登录后进入「设置」页面修改默认密码！

---

### 手动分步启动（Mac/Linux）

```bash
# 1. 启动基础设施
docker compose up -d

# 2. 后端
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head               # 建表
python init_rag.py                 # 初始化面试题RAG向量库（可选）
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 3. 前端（新开终端）
cd frontend
npm install
npm run dev
```

---

## ⚙️ 环境变量配置

完整配置项说明（`backend/.env`）：

```env
# ── 应用基础 ──────────────────────────────────────
APP_ENV=development          # 环境: development | production
SECRET_KEY=change-me-32chars # JWT签名密钥（生产环境必须修改！）
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7

# ── 数据库（Docker默认值，无需修改） ──────────────
DATABASE_URL=postgresql+asyncpg://interview:interview123@localhost:5432/interview_db
REDIS_URL=redis://localhost:6379/0

# ── 文件存储 MinIO（Docker默认值） ────────────────
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin123

# ── 向量数据库 ─────────────────────────────────────
CHROMA_HOST=localhost
CHROMA_PORT=8001

# ── LLM 大模型配置 ─────────────────────────────────
# 推荐：DeepSeek（性价比最高）
DEEPSEEK_API_KEY=sk-xxx
DEEPSEEK_MODEL=deepseek-chat

# 可选：Claude
CLAUDE_API_KEY=sk-ant-xxx
CLAUDE_MODEL=claude-3-5-sonnet-20241022

# 可选：OpenAI
OPENAI_API_KEY=sk-xxx
OPENAI_MODEL=gpt-4o

# 默认使用哪个LLM
DEFAULT_LLM_PROVIDER=deepseek   # deepseek | claude | openai | volcengine

# ── 语音识别（ASR） ────────────────────────────────
# local = 使用本地Whisper（无需联网，首次加载慢）
# 如果 faster-whisper 未安装，系统会自动使用内置高保真演示数据
ASR_PROVIDER=local
WHISPER_MODEL_SIZE=medium       # tiny|base|small|medium|large
WHISPER_DEVICE=cpu              # cpu | cuda（有GPU时改为cuda）
WHISPER_COMPUTE_TYPE=int8       # int8（CPU推荐）| float16（GPU推荐）

# ── 文件上传限制 ────────────────────────────────────
MAX_RESUME_SIZE_MB=10
MAX_AUDIO_SIZE_MB=200
```

---

## 📡 API 接口文档

启动后端后访问 `http://localhost:8000/docs` 查看完整交互式文档。

### 主要接口分组

| 路由前缀 | 功能 |
|----------|------|
| `POST /api/v1/auth/login` | 用户登录，获取 JWT Token |
| `POST /api/v1/auth/register` | 用户注册 |
| `GET/POST /api/v1/sessions/` | 会话列表与创建 |
| `POST /api/v1/files/upload` | 上传简历/录音文件 |
| `GET/POST /api/v1/resumes/` | 简历档案管理 |
| `GET/PUT /api/v1/user_settings/` | 用户偏好设置 |
| `GET /api/v1/admin/questions` | 题库管理（管理员） |
| `GET /api/v1/admin/llm-providers` | LLM网关配置（管理员） |
| `WS /ws/v1/chat/{session_id}` | **WebSocket 实时对话通道** |

### WebSocket 消息协议

**客户端发送：**
```json
{
  "type": "chat",
  "content": "请帮我评估这份简历",
  "files": [{ "path": "resumes/xxx.pdf", "filename": "my_resume.pdf" }]
}
```

**服务端推送类型：**
```json
{ "type": "agent_start", "agent": "resume_eval", "message": "正在调用简历评估助手..." }
{ "type": "step", "message": "正在运行规则评分引擎...", "progress": 40 }
{ "type": "stream", "content": "## 评估结果\n综合评分：85..." }
{ "type": "report", "report_type": "resume", "data": { ...完整报告JSON... } }
{ "type": "done" }
```

---

## 🧠 Agent 设计详解

### 主控 Orchestrator（意图路由）

文件：`backend/app/agents/orchestrator.py`

工作流程：
1. **关键词快速匹配**：对"简历/评估/录音/题目"等高频词直接路由，响应最快
2. **LLM语义分类**：对模糊意图调用大模型做 JSON 输出的意图分类
3. **LangGraph状态机**：路由到对应 Agent 节点后执行，结束后流式返回

```
用户消息 → intent_classifier_node
  → resume_eval    → ResumeEvalAgent
  → audio_analysis → AudioAnalysisAgent
  → quiz_gen       → QuizGenAgent
  → cover_letter   → CoverLetterAgent
  → career_plan    → CareerPlanAgent
  → resume_improve → ResumeImproveAgent
  → general_chat   → 通用LLM对话
```

---

### 简历评估 Agent

文件：`backend/app/agents/resume_agent.py`

**5维度规则评分（满分100）：**

| 维度 | 权重 | 评分逻辑 |
|------|------|----------|
| 基本信息 | 20% | 检测邮箱、手机、GitHub/LinkedIn |
| 工作经历 | 25% | 量化指标检测（数字+%/倍）、STAR法则关键词 |
| 技能描述 | 20% | 技术栈关键词数量（Python/Java/Vue等） |
| 项目经历 | 20% | 描述长度、技术词汇、量化成果 |
| 格式规范 | 15% | 字符数（400-1500理想）、章节完整性 |

**三任务并行执行（`asyncio.gather`）：**

| 任务 | 执行内容 | 输出 |
|------|----------|------|
| 规则评分 | 5维度加权计算 | rule_total (0-100) |
| SimHash查重 | 64bit指纹与模板库比对汉明距离 | duplicate_rate, warning_level |
| 违禁词检测 | 4类词库扫描 | watery/exaggerated/vague/sensitive |
| LLM深度分析 | DeepSeek/Claude 深度阅读 | highlights, suggestions, risk_points |

**违禁词4大类别：**

| 类型 | 典型词 | 问题 | 建议改法 |
|------|--------|------|----------|
| 水分词 | 负责、参与、协助 | 无主体无成果 | "主导XX功能，耗时缩短30%" |
| 夸大词 | 精通、顶尖、最强 | 易被追问露馅 | "熟练掌握"或"X年实战经验" |
| 模糊词 | 熟悉、了解、略懂 | 无法量化能力 | 列具体项目或证书 |
| 敏感词 | 政治、宗教、种族 | 合规风险 | 直接删除 |

**综合评分公式：**
```
加权总分 = Σ(维度分 × 维度权重)
违禁词扣分 = min(违禁词数量 × 1.5, 15)
最终得分 = max(加权总分 - 违禁词扣分, 0)
```
等级：A+(≥90) / A(≥85) / B+(≥80) / B(≥75) / C+(≥70) / C(≥60) / D(<60)


---

### 录音分析 Agent（国赛核心亮点）

文件：`backend/app/agents/audio_agent.py`

**完整处理流程：**

```
音频文件（MP3/WAV/M4A）
  └→ ① ASR转写
        ├─ 本地 faster-whisper（离线，精度高）
        └─ 内置高保真演示数据（faster-whisper未安装时自动降级）
  └→ ② LLM说话人角色分离（Speaker Diarization）
        输出 dialogue[] 和 qa_pairs[]
  └→ ③ 并行评估（最多6道，asyncio.gather）
        ├─ ChromaDB RAG 检索面试宝典参考答案
        └─ LLM 双源融合评分
  └→ ④ SimHash去重 → 新题自动写入 PostgreSQL questions 表
```

**LLM 说话人分离输出 JSON 格式：**
```json
{
  "dialogue": [
    {"speaker": "面试官", "time_label": "00:01", "text": "请介绍一下你的项目经历"},
    {"speaker": "候选人", "time_label": "00:08", "text": "我在实习期间主导了..."}
  ],
  "qa_pairs": [
    {"question": "请介绍一下你的项目经历", "answer": "我在实习期间主导了..."}
  ]
}
```

**逐题评分 JSON 输出格式：**
```json
{
  "score": 85,
  "accuracy": "回答准确，覆盖了Redisson Watchdog续期机制",
  "completeness": "缺少对锁超时边界情况的讨论",
  "expression": "表达流畅，术语使用规范",
  "missing_points": ["锁续期失败的降级策略", "CAP理论与一致性权衡"],
  "suggestion": "建议补充异常场景下的降级策略（约30字）"
}
```

**真题自动入库流程：**

1. 从 `questions` 表读取所有已有的 `simhash` 字段
2. 对新题计算 SimHash 64bit 指纹，与全部已有指纹逐一计算汉明距离
3. 相似度 < 0.75 才认为是新题（阈值可在代码中调整）
4. 调用 LLM 自动打标签：大类 / 子类 / 难度(1-5星) / tags
5. 写入数据库，`source = "recording_harvest"` 标记来源
6. 管理员后台「题库管理」可立即查看并人工审核

**前端讲师审核对照面板（`components/AudioReportCard.vue`）：**

| 元素 | 样式 | 交互 |
|------|------|------|
| 面试官气泡 | 左对齐，红色左边框 | 点击 → 音频跳转至对应秒数 |
| 候选人气泡 | 右对齐，紫色右边框 | 点击 → 音频跳转至对应秒数 |
| 时间戳标签 | monospace字体灰色 | 格式：`⏱️ 分:秒` |
| 滚动区域 | 最大高度220px | 自定义霓虹蓝滚动条 |

点击气泡触发链路：`jumpToTime(timeLabel)` → `emit('seek-audio', seconds)` → `ChatView.handleSeekAudio()` → `audioPlayer.currentTime = seconds; audioPlayer.play()`



---

### 面试题生成 Agent

文件：`backend/app/agents/quiz_agent.py`

- 解析用户简历中的技术栈（Java/Python/Vue等）
- 从 ChromaDB 向量库检索匹配题目
- LLM补充生成不足数量的题目
- 按5类型分组：基础理论、代码实战、系统设计、场景问题、HR面试

---

## 🗃️ 数据库结构

### 核心数据表（PostgreSQL）

```sql
users          -- 用户账号（id, username, email, is_admin）
sessions       -- 对话会话（关联user和resume）
messages       -- 消息记录（role: user/assistant, content）
files          -- 上传文件（filename, storage_path, file_type）
resumes        -- 简历档案（user_id, title, raw_text, score）
evaluation_reports -- 评估报告（session_id, report_type, content JSON）
questions      -- 题库（category, difficulty, question_text, simhash）
agent_logs     -- Agent调用日志（agent_name, duration_ms, status）
llm_providers  -- LLM网关配置（name, api_key, base_url, model）
user_settings  -- 用户偏好（preferred_llm, theme, language）
```

### 执行数据库迁移

```bash
cd backend
# 查看当前版本
alembic current

# 升级到最新
alembic upgrade head

# 回滚一个版本
alembic downgrade -1

# 生成新迁移文件（修改模型后）
alembic revision --autogenerate -m "描述改动"
```

---

## 🔧 开发者指南

### 项目目录结构

```
interview-assistant/
├── README.md
├── docker-compose.yml          # 基础设施容器编排
├── start.bat                   # Windows一键启动脚本
│
├── backend/
│   ├── .env                    # 环境变量（本地配置，不提交Git）
│   ├── .env.example            # 配置模板
│   ├── requirements.txt        # Python依赖
│   ├── alembic/                # 数据库迁移脚本
│   ├── init_rag.py             # 初始化ChromaDB面试题库
│   ├── populate_questions.py   # 批量导入题目数据
│   └── app/
│       ├── main.py             # FastAPI 应用入口
│       ├── core/
│       │   ├── config.py       # 配置加载（pydantic-settings）
│       │   ├── database.py     # 异步数据库连接
│       │   └── llm_gateway.py  # 多模型LLM路由网关
│       ├── agents/
│       │   ├── orchestrator.py # 主控调度（LangGraph）
│       │   ├── resume_agent.py # 简历评估
│       │   ├── audio_agent.py  # 录音分析
│       │   ├── quiz_agent.py   # 面试题生成
│       │   ├── cover_letter_agent.py
│       │   ├── career_plan_agent.py
│       │   └── resume_improve_agent.py
│       ├── api/                # FastAPI 路由（auth/files/sessions/admin）
│       ├── models/             # SQLAlchemy 数据库模型
│       └── services/
│           ├── duplicate_service.py  # SimHash去重
│           ├── forbidden_words.py    # 违禁词检测
│           ├── resume_parser.py      # PDF/DOCX解析
│           ├── rag_service.py        # ChromaDB向量检索
│           └── file_service.py       # MinIO文件读写
│
└── frontend/
    ├── src/
    │   ├── main.ts             # Vue应用入口
    │   ├── router/             # 路由配置
    │   ├── stores/             # Pinia状态管理
    │   ├── api/                # 后端接口封装
    │   ├── views/
    │   │   ├── ChatView.vue    # 核心对话界面
    │   │   ├── AdminView.vue   # 管理员后台
    │   │   ├── DashboardView.vue
    │   │   ├── LoginView.vue
    │   │   └── SettingsView.vue
    │   └── components/
    │       ├── ResumeReportCard.vue  # 简历评估可视化卡片
    │       └── AudioReportCard.vue   # 录音分析+讲师审核面板
    └── package.json
```

### 新增一个 Agent

1. 在 `backend/app/agents/` 下新建 `my_agent.py`
2. 实现异步主函数：`async def my_agent(state: Dict, stream_callback=None) -> Dict`
3. 在 `orchestrator.py` 中注册节点和路由：
   ```python
   workflow.add_node("my_agent", my_agent_node)
   # 在 route_to_agent 函数的 intent_map 中添加
   "my_intent": "my_agent"
   ```
4. 在意图分类提示词中加入新意图描述

### 向量题库维护

```bash
# 初始化/重建题库
cd backend
python init_rag.py

# 批量导入题目（支持JSON格式）
python populate_questions.py
```

### 运行测试

```bash
cd backend
# 测试LLM网关连通性
python test_llm_gateway.py

# 测试SimHash去重
python test_dup.py

# 测试Agent端到端
python test_agents.py
```

---

## ❓ 常见问题

**Q: 启动后访问 5173 白屏怎么办？**
A: 等待 Vite 编译完成（约30秒），或查看前端终端是否报错。

**Q: 后端报 `database connection failed`？**
A: 确认 Docker 容器已启动：`docker compose ps`，确保 postgres 显示 healthy。

**Q: LLM 调用失败，显示 API 错误？**
A: 检查 `backend/.env` 中 `DEEPSEEK_API_KEY` 是否正确填写，密钥不能有多余空格。

**Q: 上传文件失败？**
A: MinIO 需要正常运行。检查 `docker compose ps` 中 minio 状态，访问 http://localhost:9001 确认存储桶已创建。

**Q: 录音分析没有显示说话人分离？**
A: 当LLM调用成功时会有完整分离结果；如LLM不可用，系统会返回内置的高保真演示数据，前端讲师面板仍正常显示。

**Q: 如何切换到 Claude 或 GPT-4o？**
A: 修改 `.env` 中 `DEFAULT_LLM_PROVIDER=claude`，填写对应 `CLAUDE_API_KEY` 并重启后端。也可以在管理员后台 → LLM网关 动态切换，无需重启。

**Q: Whisper 语音转写很慢？**
A: CPU模式下 medium 模型约需 30-60秒/分钟音频。可改为 `WHISPER_MODEL_SIZE=small` 提速，或安装 CUDA 并设置 `WHISPER_DEVICE=cuda`。

---

## 📄 许可证

MIT License © 2025 Interview Assistant Team
