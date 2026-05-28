<template>
  <div class="chat-layout">
    <!-- ═══════════ Sidebar ═══════════ -->
    <aside class="sidebar">
      <div class="sidebar-header">
        <div class="logo-mini">
          <span class="logo-dot" />
          <span class="logo-text">面试助手</span>
        </div>
        <a-dropdown :trigger="['click']">
          <a-button type="primary" class="new-chat-btn">
            <template #icon><PlusOutlined /></template>
            新建
          </a-button>
          <template #overlay>
            <a-menu @click="handleNewMenuClick">
              <a-menu-item key="standalone"><MessageOutlined /> 自由对话</a-menu-item>
              <a-menu-divider />
              <a-menu-item key="resume_portfolio"><FolderAddOutlined /> 个人简历档案</a-menu-item>
            </a-menu>
          </template>
        </a-dropdown>
      </div>

      <div class="session-list">
        <div class="section-title-bar">
          <FolderOutlined />
          <span>简历档案</span>
        </div>
        <div v-for="res in resumes" :key="res.id" class="resume-folder">
          <div
            :class="['folder-header', { expanded: expandedFolders.includes(res.id) }]"
            @click="toggleFolder(res.id)"
          >
            <RightOutlined class="arrow" />
            <span class="folder-name">{{ res.title }}</span>
            <div class="folder-actions">
              <FileTextOutlined class="view-resume-icon" @click.stop="openResumeViewer(res.id)" title="查看/编辑简历" />
              <a-dropdown :trigger="['click']">
                <PlusCircleOutlined @click.stop />
                <template #overlay>
                  <a-menu @click="(e) => createPortfolioSubSession(res.id, e.key)">
                    <a-menu-item key="resume_eval">📊 简历评估</a-menu-item>
                    <a-menu-item key="cover_letter">💌 求职信生成</a-menu-item>
                    <a-menu-item key="quiz_gen">❓ 面试题练习</a-menu-item>
                    <a-menu-item key="career_plan">🗺️ 职业规划</a-menu-item>
                    <a-menu-item key="audio_analysis">🎙️ 面试录音分析</a-menu-item>
                    <a-menu-item key="resume_format">📄 简历排版导出</a-menu-item>
                  </a-menu>
                </template>
              </a-dropdown>
            </div>
          </div>

          <div v-if="expandedFolders.includes(res.id)" class="folder-content">
            <div
              v-for="s in res.sessions"
              :key="s.id"
              :class="['session-item', 'sub-item', { active: currentSessionId === s.id }]"
              @click="switchSession(s.id)"
            >
              <PushpinFilled v-if="s.is_pinned" class="session-icon pin-icon" style="color: #6366f1; margin-right: 4px;" />
              <span v-else class="type-tag">{{ getSessionTypeIcon(s.session_type) }}</span>
              <span class="session-title">{{ s.title }}</span>

              <div class="session-more" @click.stop>
                <a-dropdown :trigger="['click']">
                  <MoreOutlined class="more-icon" />
                  <template #overlay>
                    <a-menu>
                      <a-menu-item @click="togglePinSession(s)">
                        <template #icon><PushpinOutlined /></template>
                        {{ s.is_pinned ? '取消置顶' : '置顶' }}
                      </a-menu-item>
                      <a-menu-item @click="openRenameModal(s)">
                        <template #icon><EditOutlined /></template>
                        重命名
                      </a-menu-item>
                      <a-menu-divider />
                      <a-menu-item danger @click="showDeleteConfirm(s.id)">
                        <template #icon><DeleteOutlined /></template>
                        删除
                      </a-menu-item>
                    </a-menu>
                  </template>
                </a-dropdown>
              </div>
            </div>
          </div>
        </div>

        <div class="section-title-bar mt-12">
          <MessageOutlined />
          <span>自由对话</span>
        </div>
        <div
          v-for="s in standaloneSessions"
          :key="s.id"
          :class="['session-item', { active: currentSessionId === s.id }]"
          @click="switchSession(s.id)"
        >
          <PushpinFilled v-if="s.is_pinned" class="session-icon pin-icon" style="color: #6366f1" />
          <MessageOutlined v-else class="session-icon" />
          <span class="session-title">{{ s.title }}</span>
          
          <div class="session-more" @click.stop>
            <a-dropdown :trigger="['click']">
              <MoreOutlined class="more-icon" />
              <template #overlay>
                <a-menu>
                  <a-menu-item @click="togglePinSession(s)">
                    <template #icon><PushpinOutlined /></template>
                    {{ s.is_pinned ? '取消置顶' : '置顶' }}
                  </a-menu-item>
                  <a-menu-item @click="openRenameModal(s)">
                    <template #icon><EditOutlined /></template>
                    重命名
                  </a-menu-item>
                  <a-menu-divider />
                  <a-menu-item danger @click="showDeleteConfirm(s.id)">
                    <template #icon><DeleteOutlined /></template>
                    删除
                  </a-menu-item>
                </a-menu>
              </template>
            </a-dropdown>
          </div>
        </div>
      </div>

      <div class="sidebar-footer">
        <div class="user-info" @click="router.push('/settings')">
          <a-avatar :size="32" class="user-avatar">{{ userInitial }}</a-avatar>
          <span class="username">{{ auth.user?.username || '用户' }}</span>
        </div>
        <div class="footer-actions">
          <router-link to="/settings" class="action-btn" title="设置">
            <SettingOutlined />
          </router-link>
          <a-button type="text" class="action-btn logout-btn" @click="handleLogout" title="退出登录">
            <LogoutOutlined />
          </a-button>
        </div>
      </div>
    </aside>

    <!-- ═══════════ Main Chat ═══════════ -->
    <main class="chat-main">
      <!-- Topbar -->
      <div class="chat-topbar">
        <div class="topbar-left">
          <div v-if="currentSession?.resume_id" class="breadcrumb">
            <span class="parent">{{ getResumeTitle(currentSession.resume_id) }}</span>
            <span class="sep">/</span>
          </div>
          <h2 class="session-name">{{ currentSession?.title || '智能面试助手' }}</h2>
          <span class="status-dot" :class="{ connected: wsConnected }" />
        </div>
        <div class="topbar-right">
          <a-tag v-if="currentSession?.session_type" color="blue">{{ currentSession.session_type }}</a-tag>
          <a-tag color="purple">AI Agent</a-tag>
        </div>
      </div>

      <!-- Welcome Screen -->
      <div v-if="messages.length === 0" class="welcome-screen">
        <div class="welcome-glow" />
        <div class="welcome-icon">🤖</div>
        <h2>你好！我是你的智能面试助手</h2>
        <p>我可以帮你评估简历、分析面试录音、生成个性化题目、撰写求职信和规划职业路径</p>
        <div class="quick-actions">
          <div
            v-for="(qa, idx) in quickActions"
            :key="qa.label"
            class="quick-action-card"
            :style="{ animationDelay: `${0.1 + idx * 0.08}s` }"
            @click="sendQuickMessage(qa.message)"
          >
            <span class="qa-icon">{{ qa.icon }}</span>
            <span class="qa-label">{{ qa.label }}</span>
          </div>
        </div>
      </div>

      <!-- Message List -->
      <div ref="msgContainer" class="message-list">
        <div v-for="(msg, idx) in messages" :key="idx" :class="['msg-row', msg.role]">
          <div v-if="msg.role === 'assistant'" class="bot-avatar">🤖</div>
          <div class="msg-bubble" :class="msg.role">

            <!-- Agent Steps -->
            <div v-if="msg.steps && msg.steps.length > 0" class="agent-steps">
              <div v-for="step in msg.steps" :key="step.message" class="step-item">
                <LoadingOutlined v-if="step.progress < 100" spin class="step-loading" />
                <CheckCircleOutlined v-else class="step-done" />
                <span>{{ step.message }}</span>
              </div>
            </div>

            <!-- Typing Indicator -->
            <div v-if="msg.loading && (!msg.steps || msg.steps.length === 0)" class="typing-indicator">
              <span /><span /><span />
            </div>

            <!-- Report Card -->
            <div v-if="msg.type === 'report'" class="report-wrapper">
              <ResumeReportCard v-if="msg.report_type === 'resume'" :report="msg.content" @improve="sendQuickMessage('请帮我改进简历')" />
              <AudioReportCard v-else-if="msg.report_type === 'audio'" :report="msg.content" @seek-audio="handleSeekAudio" />
            </div>

            <!-- Improve Question Card (Interactive Refined Wizard) -->
            <div v-else-if="msg.type === 'improve_question'" class="improve-question-card">
              <div class="iq-header">
                <span class="iq-badge">📝 简历改进</span>
                <span class="iq-dim">{{ msg.improve_dimension_name }}</span>
                <span class="iq-progress">{{ msg.improve_progress }}</span>
              </div>
              
              <!-- 1. Skills Dimension (技能描述) -->
              <div v-if="msg.improve_dimension === 'skills'" class="skills-interactive-wizard">
                <div class="iq-question-text">{{ msg.content }}</div>
                
                <div class="section-divider"></div>
                
                <div class="skills-tag-manager">
                  <div class="wizard-subtitle"><BulbOutlined /> 1. 选择并编辑你的技术栈标签：</div>
                  <div class="skills-pool">
                    <span 
                      v-for="(item, sIdx) in skillsForm" 
                      :key="item.skill" 
                      class="skill-chip active"
                    >
                      {{ item.skill }}
                      <CloseOutlined class="remove-btn" @click="removeSkillTag(sIdx)" />
                    </span>
                  </div>
                  
                  <div class="add-skill-bar">
                    <a-input 
                      v-model:value="newSkillName" 
                      placeholder="输入其他技能，例如 Elasticsearch..." 
                      class="add-skill-input"
                      @pressEnter="addSkillTag"
                    />
                    <a-button type="primary" size="small" class="add-skill-btn" @click="addSkillTag">
                      添加标签
                    </a-button>
                  </div>
                </div>
                
                <div class="skills-detail-editor">
                  <div class="wizard-subtitle"><EditOutlined /> 2. 标记熟练程度并快速自动填充项目场景：</div>
                  
                  <div v-for="(item, sIdx) in skillsForm" :key="item.skill" class="skill-detail-row">
                    <div class="skill-row-header">
                      <span class="skill-row-title">{{ item.skill }}</span>
                      
                      <!-- Proficiency level segmented control -->
                      <div class="prof-selector">
                        <span 
                          :class="['prof-btn', { active: item.level === '熟练掌握' }]" 
                          @click="item.level = '熟练掌握'"
                        >熟练掌握</span>
                        <span 
                          :class="['prof-btn', { active: item.level === '熟悉' }]" 
                          @click="item.level = '熟悉'"
                        >熟悉</span>
                        <span 
                          :class="['prof-btn', { active: item.level === '了解' }]" 
                          @click="item.level = '了解'"
                        >了解</span>
                      </div>
                    </div>
                    
                    <div class="skill-textarea-wrapper">
                      <a-textarea 
                        v-model:value="item.scenario" 
                        placeholder="输入你在这个技术上的实际使用场景，或点击下方 AI/联网搜索按钮自动获取高含金量描述..." 
                        :auto-size="{ minRows: 2, maxRows: 4 }"
                        class="skill-scenario-textarea"
                      />
                      <div class="skill-quick-actions">
                        <a-button 
                          size="small" 
                          type="text" 
                          class="skill-ai-btn" 
                          :loading="item.loading" 
                          @click="fetchSkillSuggestions(sIdx, false)"
                        >
                          <template #icon><ThunderboltOutlined /></template>
                          AI智能生成
                        </a-button>
                        <a-button 
                          size="small" 
                          type="text" 
                          class="skill-search-btn" 
                          :loading="item.loading" 
                          @click="fetchSkillSuggestions(sIdx, true)"
                        >
                          <template #icon><GlobalOutlined /></template>
                          联网搜索方案
                        </a-button>
                      </div>
                    </div>
                    
                    <!-- Suggestions List dropdown -->
                    <div v-if="item.suggestions && item.suggestions.length > 0" class="suggestions-list-box">
                      <div class="suggestions-list-title"><InfoCircleOutlined /> 点击选用以下生成的企业级项目描述：</div>
                      <div 
                        v-for="sug in item.suggestions" 
                        :key="sug" 
                        class="suggestion-item-chip"
                        @click="selectSkillSuggestion(sIdx, sug)"
                      >
                        {{ sug }}
                      </div>
                    </div>
                  </div>
                </div>
                
                <div class="wizard-footer">
                  <a-button type="primary" class="wizard-submit-btn" @click="submitInteractiveForm('skills')">
                    确认并提交技能描述
                  </a-button>
                </div>
              </div>
              
              <!-- 2. Basic Info Dimension (基本信息) -->
              <div v-else-if="msg.improve_dimension === 'basic_info'" class="basic-info-interactive-wizard">
                <div class="iq-question-text">{{ msg.content }}</div>
                <div class="section-divider"></div>
                <div class="interactive-form-grid">
                  <div class="form-item">
                    <label>电子邮箱</label>
                    <a-input v-model:value="basicInfoForm.email" placeholder="例如: name@example.com" />
                  </div>
                  <div class="form-item">
                    <label>手机号码</label>
                    <a-input v-model:value="basicInfoForm.phone" placeholder="例如: 13800138000" />
                  </div>
                  <div class="form-item">
                    <label>GitHub 链接</label>
                    <a-input v-model:value="basicInfoForm.github" placeholder="例如: github.com/username" />
                  </div>
                  <div class="form-item">
                    <label>技术博客/社区</label>
                    <a-input v-model:value="basicInfoForm.blog" placeholder="例如: 掘金/个人博客网址" />
                  </div>
                  <div class="form-item">
                    <label>期望城市</label>
                    <a-input v-model:value="basicInfoForm.city" placeholder="例如: 深圳 / 北京 / 上海" />
                  </div>
                  <div class="form-item">
                    <label>期望薪资</label>
                    <a-input v-model:value="basicInfoForm.salary" placeholder="例如: 15K - 20K" />
                  </div>
                </div>
                <div class="wizard-footer">
                  <a-button type="primary" class="wizard-submit-btn" @click="submitInteractiveForm('basic_info')">
                    提交基本信息补充
                  </a-button>
                </div>
              </div>
              
              <!-- 3. Work Experience Dimension (工作经历) -->
              <div v-else-if="msg.improve_dimension === 'work_experience'" class="work-exp-interactive-wizard">
                <div class="iq-question-text">{{ msg.content }}</div>
                <div class="section-divider"></div>
                <div class="interactive-form-stack">
                  <div class="form-row-2">
                    <div class="form-item">
                      <label>公司名称 <span class="required">*</span></label>
                      <a-input v-model:value="workExpForm.company" placeholder="输入公司/实习单位名称..." />
                    </div>
                    <div class="form-item">
                      <label>担任职位 <span class="required">*</span></label>
                      <a-input v-model:value="workExpForm.role" placeholder="例如: 后端开发实习生..." />
                    </div>
                  </div>
                  <div class="form-item">
                    <label>起止时间</label>
                    <a-input v-model:value="workExpForm.duration" placeholder="例如: 2025.07 - 2025.12" />
                  </div>
                  <div class="form-item">
                    <label>核心职责与工作成果</label>
                    <a-textarea v-model:value="workExpForm.highlights" :auto-size="{ minRows: 2, maxRows: 4 }" placeholder="描述你负责的模块和量化产出。比如: 负责用户模块研发，减少了 30% 慢查询..." />
                  </div>
                  <div class="form-item">
                    <label>遇到的主要技术挑战及解决手段</label>
                    <div class="textarea-ai-action-wrapper">
                      <a-textarea v-model:value="workExpForm.challenge" :auto-size="{ minRows: 2, maxRows: 4 }" placeholder="你是如何解决该经历中的瓶颈或难题的？使用右侧 AI 助手获取灵感..." />
                      <div class="textarea-floating-actions">
                        <a-button size="small" type="text" :loading="workExpForm.loading" @click="fetchWorkSuggestions(false)">
                          <ThunderboltOutlined /> AI 润色
                        </a-button>
                        <a-button size="small" type="text" :loading="workExpForm.loading" @click="fetchWorkSuggestions(true)">
                          <GlobalOutlined /> 联网参考
                        </a-button>
                      </div>
                    </div>
                    <!-- Work suggestions display -->
                    <div v-if="workExpForm.suggestions && workExpForm.suggestions.length > 0" class="suggestions-list-box mt-8">
                      <div class="suggestions-list-title"><InfoCircleOutlined /> 点击选用 AI 生成的挑战解决场景描述：</div>
                      <div v-for="sug in workExpForm.suggestions" :key="sug" class="suggestion-item-chip" @click="workExpForm.challenge = sug">
                        {{ sug }}
                      </div>
                    </div>
                  </div>
                </div>
                <div class="wizard-footer">
                  <a-button type="primary" class="wizard-submit-btn" @click="submitInteractiveForm('work_experience')">
                    提交工作经历补充
                  </a-button>
                </div>
              </div>
              
              <!-- 4. Projects Dimension (项目经历) -->
              <div v-else-if="msg.improve_dimension === 'projects'" class="project-interactive-wizard">
                <div class="iq-question-text">{{ msg.content }}</div>
                <div class="section-divider"></div>
                <div class="interactive-form-stack">
                  <div class="form-row-2">
                    <div class="form-item">
                      <label>项目名称 <span class="required">*</span></label>
                      <a-input v-model:value="projectForm.name" placeholder="输入项目名称，例如: 智能秒杀系统..." />
                    </div>
                    <div class="form-item">
                      <label>你的角色 <span class="required">*</span></label>
                      <a-input v-model:value="projectForm.role" placeholder="例如: 独立负责人 / 后端开发..." />
                    </div>
                  </div>
                  <div class="form-item">
                    <label>所用核心技术栈</label>
                    <a-input v-model:value="projectForm.techStack" placeholder="例如: Spring Boot, Redis, MySQL..." />
                  </div>
                  <div class="form-item">
                    <label>项目背景、职责与量化成果</label>
                    <a-textarea v-model:value="projectForm.details" :auto-size="{ minRows: 2, maxRows: 4 }" placeholder="使用 STAR 法则描述。例如: 主导商品模块重构，引入分布式锁防超卖，抗住万级 QPS 流量..." />
                  </div>
                  <div class="form-item">
                    <label>项目中解决的技术难点</label>
                    <div class="textarea-ai-action-wrapper">
                      <a-textarea v-model:value="projectForm.challenge" :auto-size="{ minRows: 2, maxRows: 4 }" placeholder="请详细描述项目中攻克的技术难点，支持一键联网智能生成企业级方案..." />
                      <div class="textarea-floating-actions">
                        <a-button size="small" type="text" :loading="projectForm.loading" @click="fetchProjectSuggestions(false)">
                          <ThunderboltOutlined /> AI 生成
                        </a-button>
                        <a-button size="small" type="text" :loading="projectForm.loading" @click="fetchProjectSuggestions(true)">
                          <GlobalOutlined /> 联网搜索方案
                        </a-button>
                      </div>
                    </div>
                    <!-- Project suggestions display -->
                    <div v-if="projectForm.suggestions && projectForm.suggestions.length > 0" class="suggestions-list-box mt-8">
                      <div class="suggestions-list-title"><InfoCircleOutlined /> 点击选用高质量企业级落地描述：</div>
                      <div v-for="sug in projectForm.suggestions" :key="sug" class="suggestion-item-chip" @click="projectForm.challenge = sug">
                        {{ sug }}
                      </div>
                    </div>
                  </div>
                </div>
                <div class="wizard-footer">
                  <a-button type="primary" class="wizard-submit-btn" @click="submitInteractiveForm('projects')">
                    提交项目经历补充
                  </a-button>
                </div>
              </div>
              
              <!-- 5. Format & Direction Dimension (格式与求职目标) -->
              <div v-else class="format-interactive-wizard">
                <div class="iq-question-text">{{ msg.content }}</div>
                <div class="section-divider"></div>
                <div class="interactive-form-stack">
                  <div class="form-item">
                    <label>求职目标岗位 / 技术方向</label>
                    <a-input v-model:value="formatForm.targetJob" placeholder="例如: 后端开发工程师、前端开发、算法工程师..." />
                  </div>
                  <div class="form-item">
                    <label>补充其他需要展示的信息（如语言能力、核心证书、获奖荣誉）</label>
                    <a-textarea v-model:value="formatForm.extraInfo" :auto-size="{ minRows: 3, maxRows: 5 }" placeholder="例如: 英语六级(CET-6) 580分，全国大学生电子设计大赛一等奖，软考中级设计师..." />
                  </div>
                </div>
                <div class="wizard-footer">
                  <a-button type="primary" class="wizard-submit-btn" @click="submitInteractiveForm('format')">
                    提交补充信息
                  </a-button>
                </div>
              </div>
            </div>

            <!-- Improve Complete Card -->
            <div v-else-if="msg.type === 'improve_complete'" class="improve-complete-card">
              <div class="ic-header">
                <CheckCircleOutlined class="ic-icon" />
                <span>简历改进完成！已收集 {{ msg.answers_count }} 条补充信息</span>
              </div>
              <div class="ic-content" v-html="renderMarkdown(msg.content)" />
              <a-button type="primary" class="ic-download-btn" @click="sendQuickMessage('导出 PDF')">
                <template #icon><DownloadOutlined /></template>
                导出 PDF 简历
              </a-button>
            </div>

            <!-- Markdown Content -->
            <div v-else-if="msg.content" class="msg-content" v-html="renderMarkdown(cleanMessageContent(msg.content, msg.files))" />

            <!-- File Attachments (Glassmorphic Card) -->
            <div v-if="msg.files && msg.files.length > 0" class="msg-files">
              <div 
                v-for="file in msg.files" 
                :key="file.id" 
                class="msg-file-card"
                @click="downloadFile(file.id, file.filename)"
                title="点击下载文件"
              >
                <div class="file-icon">
                  <span v-if="file.file_type === 'audio'">🎙️</span>
                  <span v-else-if="file.filename?.endsWith('.pdf')">📄</span>
                  <span v-else>📝</span>
                </div>
                <div class="file-details">
                  <div class="file-name">{{ file.filename }}</div>
                  <div class="file-meta">
                    <span class="file-size">{{ formatBytes(file.file_size) }}</span>
                    <span class="file-action-btn"><DownloadOutlined /> 下载</span>
                  </div>
                </div>
              </div>
            </div>

            <div class="msg-time">{{ formatTime(msg.created_at) }}</div>
          </div>
          <div v-if="msg.role === 'user'" class="user-avatar">
            <a-avatar :size="32" class="user-avatar-icon">{{ userInitial }}</a-avatar>
          </div>
        </div>
      </div>

      <!-- Input Area -->
      <div class="input-area">
        <!-- New chat mode selector (glowing capsule segmented tab) -->
        <div class="chat-mode-selector">
          <div 
            v-for="m in modeOptions" 
            :key="m.value" 
            :class="['mode-tab', m.value, { active: chatMode === m.value }]"
            @click="selectMode(m.value as any)"
          >
            <span class="mode-icon">{{ m.icon }}</span>
            <span class="mode-label">{{ m.label }}</span>
            <span class="mode-desc">{{ m.desc }}</span>
          </div>
        </div>

        <div v-if="uploadedFile" class="file-badge">
          <span>📎 {{ uploadedFile.filename }}</span>
          <CloseOutlined @click="uploadedFile = null" />
        </div>

        <div class="input-row" :class="{ focused: inputFocused }">
          <a-upload
            :show-upload-list="false"
            :before-upload="handleUpload"
            accept=".pdf,.docx,.doc,.mp3,.wav,.m4a,.ogg,.flac,.webm"
          >
            <a-button type="text" class="tool-btn" :loading="uploading">
              <template #icon><PaperClipOutlined /></template>
            </a-button>
          </a-upload>

          <a-dropdown :trigger="['click']">
            <a-button type="text" class="tool-btn mic-select-btn" :title="'当前麦克风: ' + (audioDevices.find(d => d.deviceId === selectedDeviceId)?.label || '未知')">
              <template #icon><DownOutlined style="font-size: 10px;" /></template>
            </a-button>
            <template #overlay>
              <a-menu :selectedKeys="[selectedDeviceId]" @click="(e: any) => selectedDeviceId = e.key">
                <a-menu-item v-for="d in audioDevices" :key="d.deviceId">
                  {{ d.label || `麦克风 ${audioDevices.indexOf(d) + 1}` }}
                </a-menu-item>
              </a-menu>
            </template>
          </a-dropdown>

          <a-button
            type="text"
            :class="['tool-btn', 'voice-btn', { recording: isRecording }]"
            :loading="transcribing"
            :title="isRecording ? '点击停止录音' : '点击开始录音'"
            :disabled="transcribing"
            @click="toggleRecording"
          >
            <template #icon><AudioOutlined /></template>
          </a-button>

          <div v-if="isRecording" class="audio-meter">
            <div
              v-for="i in 8"
              :key="i"
              class="meter-bar"
              :style="{ height: `${Math.min(100, audioLevel * (1 + (i - 1) * 0.15) * 100)}%` }"
            />
          </div>

          <template v-if="audioPreviewUrl && !isRecording">
            <audio ref="audioPlayer" :src="audioPreviewUrl" controls class="audio-preview" />
            <a-button type="text" size="small" class="download-audio-btn" title="下载录音文件" @click="downloadRecording">
              <template #icon><DownloadOutlined /></template>
            </a-button>
          </template>

          <a-button
            type="text"
            :class="['tool-btn', 'web-search-toggle', { active: webSearch }]"
            :title="webSearch ? '关闭联网搜索' : '开启联网搜索'"
            @click="webSearch = !webSearch"
          >
            <template #icon>
              <GlobalOutlined v-if="webSearch" class="glow-icon" />
              <SearchOutlined v-else />
            </template>
            <span class="web-search-label" v-if="webSearch">联网已开</span>
          </a-button>

          <a-textarea
            v-model:value="inputText"
            :auto-size="{ minRows: 1, maxRows: 5 }"
            placeholder="输入消息，或上传简历/录音文件..."
            class="chat-input"
            @pressEnter.prevent="handleSend"
            @focus="inputFocused = true"
            @blur="inputFocused = false"
          />

          <a-button
            type="primary"
            class="send-btn"
            :disabled="!inputText.trim() && !uploadedFile"
            @click="handleSend"
          >
            <SendOutlined />
          </a-button>
        </div>
        <div class="input-hint">Enter 发送 · Shift+Enter 换行 · 支持 PDF/DOCX/MP3/WAV</div>
      </div>
    </main>

    <!-- Resume Modal -->
    <a-modal v-model:open="resumeModalVisible" title="创建个人简历档案" @ok="handleCreateResume" :confirmLoading="creatingResume">
      <a-form layout="vertical">
        <a-form-item label="档案名称" required>
          <a-input v-model:value="newResumeTitle" placeholder="如：唐攀的后端简历" />
        </a-form-item>
        <a-form-item label="上传简历文件" required>
          <a-upload-dragger
            :max-count="1"
            :before-upload="() => false"
            @change="handleResumeFileChange"
          >
            <p class="ant-upload-drag-icon"><InboxOutlined /></p>
            <p class="ant-upload-text">点击或拖拽文件到此处上传</p>
          </a-upload-dragger>
        </a-form-item>
      </a-form>
    </a-modal>

    <!-- Rename Modal -->
    <a-modal v-model:open="renameModalVisible" title="重命名对话" @ok="handleRename" :confirmLoading="renaming">
      <a-input v-model:value="renameTitle" placeholder="输入新名称" @pressEnter="handleRename" />
    </a-modal>

    <!-- Resume Viewer / Editor Drawer -->
    <a-drawer
      v-model:open="resumeViewerVisible"
      :title="resumeViewerTitle || '简历内容'"
      placement="right"
      :width="700"
    >
      <template v-if="resumeViewerLoading">
        <div style="text-align: center; padding: 80px 0;"><a-spin size="large" /></div>
      </template>
      <template v-else>
        <div style="margin-bottom: 16px; display: flex; gap: 8px; align-items: center;">
          <a-tag v-if="resumeViewerSections && Object.keys(resumeViewerSections).length > 0" color="blue">
            {{ Object.keys(resumeViewerSections).length }} 个章节
          </a-tag>
          <div style="flex: 1" />
          <a-button v-if="!resumeViewerEditing" type="primary" @click="resumeViewerEditing = true">
            <template #icon><EditOutlined /></template>
            编辑
          </a-button>
          <template v-else>
            <a-button @click="resumeViewerEditing = false">取消</a-button>
            <a-button type="primary" :loading="resumeViewerSaving" @click="saveResumeContent">
              <template #icon><CheckCircleOutlined /></template>
              保存
            </a-button>
          </template>
        </div>

        <!-- Sections sidebar -->
        <div v-if="!resumeViewerEditing && resumeViewerSections && Object.keys(resumeViewerSections).length > 0" style="margin-bottom: 16px;">
          <div style="font-size: 13px; font-weight: 600; color: var(--text-secondary); margin-bottom: 8px;">简历章节</div>
          <div style="display: flex; flex-wrap: wrap; gap: 6px;">
            <a-tag v-for="(content, name) in resumeViewerSections" :key="name" :color="sectionColor(name)" style="cursor: default;">
              {{ sectionName(name) }}
            </a-tag>
          </div>
        </div>

        <a-divider style="margin: 12px 0;" />

        <!-- View mode -->
        <div v-if="!resumeViewerEditing" class="resume-preview-box">
          <pre class="resume-preview-text">{{ resumeViewerText }}</pre>
        </div>

        <!-- Edit mode -->
        <div v-else>
          <a-textarea
            v-model:value="resumeViewerText"
            :auto-size="{ minRows: 20, maxRows: 40 }"
            placeholder="在此编辑简历内容..."
            style="font-size: 14px; line-height: 1.8; font-family: monospace;"
          />
          <div style="margin-top: 12px; color: var(--text-muted); font-size: 12px;">
            提示：编辑后点击保存，下次评估时将使用更新后的内容。结构化章节将在保存时自动重新解析。
          </div>
        </div>
      </template>
    </a-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { message as antMsg, Modal } from 'ant-design-vue'
import {
  PlusOutlined, MessageOutlined, DeleteOutlined, LogoutOutlined,
  PaperClipOutlined, SendOutlined, CloseOutlined,
  LoadingOutlined, CheckCircleOutlined, SettingOutlined,
  FolderOutlined, FolderAddOutlined, RightOutlined, PlusCircleOutlined,
  InboxOutlined, DownloadOutlined,
  PushpinFilled, PushpinOutlined, MoreOutlined, EditOutlined,
  AudioOutlined, DownOutlined, GlobalOutlined, SearchOutlined,
  BulbOutlined, ThunderboltOutlined, InfoCircleOutlined, FileTextOutlined
} from '@ant-design/icons-vue'
import { useAuthStore } from '../stores'
import { sessionApi, fileApi, createChatWS, resumeApi, audioApi } from '../api'
import ResumeReportCard from '../components/ResumeReportCard.vue'
import AudioReportCard from '../components/AudioReportCard.vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const sessions = ref<any[]>([])
const resumes = ref<any[]>([])
const expandedFolders = ref<string[]>([])
const currentSessionId = ref<string>('')
const messages = ref<any[]>([])
const inputText = ref('')
const uploading = ref(false)
const uploadedFile = ref<any>(null)
const wsConnected = ref(false)
const inputFocused = ref(false)
const msgContainer = ref<HTMLElement | null>(null)
let ws: WebSocket | null = null
const wsQueue: any[] = []

const webSearch = ref(false)

const chatMode = ref<'fast' | 'thinking' | 'expert'>('fast')

const modeOptions = [
  { value: 'fast', icon: '⚡', label: '快速回答', desc: '极速、直奔要点' },
  { value: 'thinking', icon: '🧠', label: '深度思考', desc: '拆解、推理路径' },
  { value: 'expert', icon: '👑', label: '专家模式', desc: '联网、大厂标准' }
]

function selectMode(value: 'fast' | 'thinking' | 'expert') {
  chatMode.value = value
  if (value === 'expert') {
    webSearch.value = true
  }
}

// 简历改进交互式表单状态
const skillsForm = ref<Array<{ skill: string; level: string; scenario: string; suggestions: string[]; loading: boolean }>>([])
const newSkillName = ref('')

const basicInfoForm = ref({
  email: '',
  phone: '',
  github: '',
  blog: '',
  city: '',
  salary: ''
})

const workExpForm = ref({
  company: '',
  role: '',
  duration: '',
  highlights: '',
  challenge: '',
  loading: false,
  suggestions: [] as string[]
})

const projectForm = ref({
  name: '',
  role: '',
  techStack: '',
  details: '',
  challenge: '',
  loading: false,
  suggestions: [] as string[]
})

const formatForm = ref({
  targetJob: '',
  extraInfo: ''
})

async function fetchSkillSuggestions(index: number, useSearch: boolean) {
  const item = skillsForm.value[index]
  if (!item.skill.trim()) {
    antMsg.warn('请先输入技能名称')
    return
  }
  item.loading = true
  item.suggestions = []
  try {
    const res = await sessionApi.suggestScenarios(item.skill, item.level, useSearch)
    item.suggestions = res.scenarios || []
    if (item.suggestions.length === 0) {
      antMsg.warning('未能生成合理建议，请稍后重试')
    } else {
      antMsg.success('推荐场景已生成')
    }
  } catch (e) {
    antMsg.error('推荐场景生成失败')
  } finally {
    item.loading = false
  }
}

function selectSkillSuggestion(index: number, suggestion: string) {
  skillsForm.value[index].scenario = suggestion
}

function addSkillTag() {
  const name = newSkillName.value.trim()
  if (!name) return
  if (skillsForm.value.some(s => s.skill.toLowerCase() === name.toLowerCase())) {
    antMsg.warn('该技能已存在于列表中')
    return
  }
  skillsForm.value.push({
    skill: name,
    level: '熟悉',
    scenario: '',
    suggestions: [],
    loading: false
  })
  newSkillName.value = ''
}

function removeSkillTag(index: number) {
  skillsForm.value.splice(index, 1)
}

async function fetchProjectSuggestions(useSearch: boolean) {
  if (!projectForm.value.techStack.trim()) {
    antMsg.warn('请先填写技术栈，例如: Redis, MySQL')
    return
  }
  projectForm.value.loading = true
  projectForm.value.suggestions = []
  try {
    const tech = projectForm.value.techStack.split(',')[0].trim() || '通用技术'
    const res = await sessionApi.suggestScenarios(tech + ' 性能优化', '熟练掌握', useSearch)
    projectForm.value.suggestions = res.scenarios || []
    antMsg.success('智能场景已生成')
  } catch {
    antMsg.error('智能场景生成失败')
  } finally {
    projectForm.value.loading = false
  }
}

async function fetchWorkSuggestions(useSearch: boolean) {
  if (!workExpForm.value.role.trim()) {
    antMsg.warn('请先填写担任职位，例如: 后端开发')
    return
  }
  workExpForm.value.loading = true
  workExpForm.value.suggestions = []
  try {
    const res = await sessionApi.suggestScenarios(workExpForm.value.role + ' 核心业务落地', '熟悉', useSearch)
    workExpForm.value.suggestions = res.scenarios || []
    antMsg.success('智能工作场景已生成')
  } catch {
    antMsg.error('智能工作场景生成失败')
  } finally {
    workExpForm.value.loading = false
  }
}

async function submitInteractiveForm(dimension: string) {
  let answerText = ''
  
  if (dimension === 'skills') {
    if (skillsForm.value.length === 0) {
      antMsg.warn('请至少保留或添加一项专业技能')
      return
    }
    answerText = '这是我补充掌握的技术栈与使用场景：\n' + skillsForm.value.map(s => {
      const scenarioPart = s.scenario ? `，在实际项目中：${s.scenario}` : ''
      return `- 【${s.level}】${s.skill}${scenarioPart}`
    }).join('\n')
    
  } else if (dimension === 'basic_info') {
    const f = basicInfoForm.value
    const parts = []
    if (f.email) parts.push(`- 邮箱：${f.email}`)
    if (f.phone) parts.push(`- 手机：${f.phone}`)
    if (f.github) parts.push(`- GitHub：${f.github}`)
    if (f.blog) parts.push(`- 个人博客/社区：${f.blog}`)
    if (f.city) parts.push(`- 期望城市：${f.city}`)
    if (f.salary) parts.push(`- 期望薪资：${f.salary}`)
    
    if (parts.length === 0) {
      antMsg.warn('请至少填写一项基本信息')
      return
    }
    answerText = '这是我补充的个人基本信息：\n' + parts.join('\n')
    
  } else if (dimension === 'work_experience') {
    const f = workExpForm.value
    if (!f.company || !f.role) {
      antMsg.warn('公司名称与担任职位为必填项')
      return
    }
    answerText = `这是我补充的工作实习经历：
- **公司名称**：${f.company}
- **担任职位**：${f.role}
- **起止时间**：${f.duration || '暂未提供'}
- **核心职责与工作成果**：${f.highlights || '暂未提供'}
- **核心挑战与解决手段**：${f.challenge || '暂未提供'}`
    
  } else if (dimension === 'projects') {
    const f = projectForm.value
    if (!f.name || !f.role) {
      antMsg.warn('项目名称与担任角色为必填项')
      return
    }
    answerText = `这是我补充的项目经历：
- **项目名称**：${f.name}
- **担任角色**：${f.role}
- **技术栈**：${f.techStack || '暂未提供'}
- **项目贡献与业务落地**：${f.details || '暂未提供'}
- **解决的技术难点**：${f.challenge || '暂未提供'}`
    
  } else if (dimension === 'format') {
    const f = formatForm.value
    const parts = []
    if (f.targetJob) parts.push(`- **求职目标岗位/方向**：${f.targetJob}`)
    if (f.extraInfo) parts.push(`- **补充信息（证书/语言/荣誉）**：${f.extraInfo}`)
    
    if (parts.length === 0) {
      antMsg.warn('请填写内容后提交')
      return
    }
    answerText = '这是我补充的格式与定位信息：\n' + parts.join('\n')
  }
  
  if (!answerText) return
  
  // 模拟用户消息并显示
  messages.value.push({
    role: 'user',
    content: answerText,
    created_at: new Date().toISOString()
  })
  messages.value.push({ role: 'assistant', content: '', loading: true, created_at: new Date().toISOString() })
  
  // 通过 WebSocket 传送给后端
  const payload = { content: answerText, files: [], web_search: webSearch.value, mode: chatMode.value }
  if (ws?.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(payload))
  } else {
    wsQueue.push(payload)
    connectWs(currentSessionId.value)
  }
}

const resumeModalVisible = ref(false)
const newResumeTitle = ref('')
const newResumeFile = ref<any>(null)
const creatingResume = ref(false)

const renameModalVisible = ref(false)
const renameSessionId = ref('')
const renameTitle = ref('')
const renaming = ref(false)

// 简历查看/编辑器
const resumeViewerVisible = ref(false)
const resumeViewerId = ref('')
const resumeViewerTitle = ref('')
const resumeViewerText = ref('')
const resumeViewerSections = ref<Record<string, string>>({})
const resumeViewerEditing = ref(false)
const resumeViewerSaving = ref(false)
const resumeViewerLoading = ref(false)

// 语音录音相关
const isRecording = ref(false)
const mediaRecorder = ref<MediaRecorder | null>(null)
const audioChunks = ref<Blob[]>([])
const currentMimeType = ref('')
const transcribing = ref(false)
const audioDevices = ref<MediaDeviceInfo[]>([])
const selectedDeviceId = ref('')
const audioPreviewUrl = ref('')
const audioLevel = ref(0) // 0-1 实时音量
const audioPlayer = ref<HTMLAudioElement | null>(null)

function handleSeekAudio(seconds: number) {
  if (audioPlayer.value) {
    audioPlayer.value.currentTime = seconds
    audioPlayer.value.play().catch(() => {})
  }
}


let audioContext: AudioContext | null = null
let analyser: AnalyserNode | null = null
let meterAnimationId: number | null = null

function startMeter(stream: MediaStream) {
  try {
    audioContext = new AudioContext()
    analyser = audioContext.createAnalyser()
    analyser.fftSize = 256
    const source = audioContext.createMediaStreamSource(stream)
    source.connect(analyser)

    const dataArray = new Uint8Array(analyser.frequencyBinCount)
    const update = () => {
      if (!analyser) return
      analyser.getByteFrequencyData(dataArray)
      const avg = dataArray.reduce((a, b) => a + b, 0) / dataArray.length
      audioLevel.value = Math.min(1, avg / 128)
      meterAnimationId = requestAnimationFrame(update)
    }
    update()
  } catch {
    // Web Audio API 不可用，忽略
  }
}

function stopMeter() {
  if (meterAnimationId) { cancelAnimationFrame(meterAnimationId); meterAnimationId = null }
  if (audioContext) { audioContext.close(); audioContext = null }
  analyser = null
  audioLevel.value = 0
}

function downloadRecording() {
  if (!audioPreviewUrl.value) return
  const a = document.createElement('a')
  a.href = audioPreviewUrl.value
  a.download = `recording.${mimeTypeToExtension(currentMimeType.value)}`
  a.click()
}

async function enumerateAudioDevices() {
  try {
    await navigator.mediaDevices.getUserMedia({ audio: true }).then(s => s.getTracks().forEach(t => t.stop()))
    const devices = await navigator.mediaDevices.enumerateDevices()
    audioDevices.value = devices.filter(d => d.kind === 'audioinput')
    if (audioDevices.value.length > 0 && !selectedDeviceId.value) {
      selectedDeviceId.value = audioDevices.value[0].deviceId
    }
  } catch {
    // 权限被拒时静默处理
  }
}

async function toggleRecording() {
  if (isRecording.value) {
    stopRecording()
  } else {
    await enumerateAudioDevices()
    await startRecording()
  }
}

function getSupportedMimeType(): string {
  const types = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/ogg',
    'audio/wav',
    'audio/mp4',
  ]
  for (const t of types) {
    if (MediaRecorder.isTypeSupported(t)) {
      return t
    }
  }
  return ''
}

function mimeTypeToExtension(mimeType: string): string {
  if (mimeType.startsWith('audio/webm')) return 'webm'
  if (mimeType.startsWith('audio/ogg')) return 'ogg'
  if (mimeType.startsWith('audio/wav')) return 'wav'
  if (mimeType.startsWith('audio/mp4')) return 'm4a'
  return 'webm'
}

async function startRecording() {
  try {
    // 释放旧预览
    if (audioPreviewUrl.value) {
      URL.revokeObjectURL(audioPreviewUrl.value)
      audioPreviewUrl.value = ''
    }

    const audioConstraints: MediaTrackConstraints = {
      echoCancellation: true,
      noiseSuppression: true,
    }
    if (selectedDeviceId.value) {
      audioConstraints.deviceId = { exact: selectedDeviceId.value }
    }

    const stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints })
    const mimeType = getSupportedMimeType()
    if (!mimeType) {
      antMsg.error('当前浏览器不支持录音功能，请使用 Chrome 或 Edge')
      return
    }
    currentMimeType.value = mimeType

    // 启动实时音量表
    startMeter(stream)

    mediaRecorder.value = new MediaRecorder(stream, { mimeType })
    audioChunks.value = []

    mediaRecorder.value.ondataavailable = (event) => {
      if (event.data.size > 0) {
        audioChunks.value.push(event.data)
      }
    }

    mediaRecorder.value.onstop = async () => {
      stopMeter()

      if (audioChunks.value.length === 0) {
        antMsg.error('未能捕获到有效音频，请检查麦克风是否正常')
        stream.getTracks().forEach(track => track.stop())
        return
      }

      const audioBlob = new Blob(audioChunks.value, { type: currentMimeType.value })
      const ext = mimeTypeToExtension(currentMimeType.value)
      const audioFile = new File([audioBlob], `recording.${ext}`, { type: currentMimeType.value })

      // 保存 Blob 供下载
      audioPreviewUrl.value = URL.createObjectURL(audioBlob)

      transcribing.value = true
      try {
        const res = await audioApi.transcribe(audioFile)
        if (res.text) {
          inputText.value = (inputText.value + ' ' + res.text).trim()
          antMsg.success(`语音转文字完成 (音量: ${(res as any).rms_db ?? '?'} dB)`)
        } else {
          const rmsInfo = (res as any).rms_db !== undefined ? ` (检测音量: ${(res as any).rms_db} dB)` : ''
          const hint = (res as any).hint || '未识别出有效文字'
          antMsg.warning(hint + rmsInfo + '。若录音为静音，请切换麦克风设备后重试')
        }
      } catch (err) {
        antMsg.error('语音转录失败，请检查后端服务是否正常运行')
      } finally {
        transcribing.value = false
      }

      stream.getTracks().forEach(track => track.stop())
    }

    mediaRecorder.value.start(1000)
    isRecording.value = true
    antMsg.info('正在录音，注意观察音量条...')
  } catch (err: any) {
    if (err.name === 'NotAllowedError') {
      antMsg.error('麦克风权限被拒绝，请在浏览器设置中允许访问麦克风')
    } else {
      antMsg.error('无法访问麦克风，请检查设备连接')
    }
  }
}

function stopRecording() {
  if (mediaRecorder.value && isRecording.value) {
    isRecording.value = false
    if (mediaRecorder.value.state === 'recording') {
      mediaRecorder.value.requestData()
    }
    setTimeout(() => {
      if (mediaRecorder.value && mediaRecorder.value.state === 'recording') {
        mediaRecorder.value.stop()
      }
    }, 100)
  }
}

const userInitial = computed(() => (auth.user?.username || 'U')[0].toUpperCase())

const currentSession = computed(() => {
  let s = sessions.value.find(x => x.id === currentSessionId.value)
  if (!s) {
    for (const res of resumes.value) {
      const found = res.sessions?.find((x: any) => x.id === currentSessionId.value)
      if (found) { s = { ...found, resume_id: res.id }; break }
    }
  }
  return s
})

const standaloneSessions = computed(() => sessions.value.filter(s => !s.resume_id))

function getSessionTypeIcon(type: string) {
  const icons: any = {
    resume_eval: '📊', cover_letter: '💌', quiz_gen: '❓',
    career_plan: '🗺️', audio_analysis: '🎤', resume_format: '📄', standalone: '💬'
  }
  return icons[type] || '💬'
}

function getResumeTitle(id: string) {
  return resumes.value.find(r => r.id === id)?.title || '档案'
}

function toggleFolder(id: string) {
  if (expandedFolders.value.includes(id)) {
    expandedFolders.value = expandedFolders.value.filter(x => x !== id)
  } else {
    expandedFolders.value.push(id)
    loadResumeDetails(id)
  }
}

async function loadResumeDetails(id: string) {
  const data = await resumeApi.get(id)
  const idx = resumes.value.findIndex(r => r.id === id)
  if (idx > -1) resumes.value[idx].sessions = data.sessions
}

const quickActions = [
  { icon: '📄', label: '评估我的简历', message: '请帮我评估简历' },
  { icon: '🎤', label: '分析面试录音', message: '请帮我分析面试录音' },
  { icon: '❓', label: '生成面试题', message: '请根据我的简历生成面试题' },
  { icon: '✉️', label: '撰写求职信', message: '请帮我撰写一封求职信' },
  { icon: '🗺️', label: '制定职业规划', message: '请帮我规划职业发展路径' },
]

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#x27;')
}

function renderMarkdownCore(safeText: string): string {
  return safeText
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/`(.*?)`/g, '<code>$1</code>')
    .replace(/^### (.*?)$/gm, '<h3>$1</h3>')
    .replace(/^## (.*?)$/gm, '<h2>$1</h2>')
    .replace(/^# (.*?)$/gm, '<h1>$1</h1>')
    .replace(/^[-*] (.*?)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>)/gs, '<ul>$1</ul>')
    .replace(/\n\n/g, '</p><p>')
    .replace(/\n/g, '<br>')
    .replace(/^(.+)$/gm, (m) => m.startsWith('<') ? m : `<p>${m}</p>`)
}

function renderMarkdown(text: string): string {
  if (!text) return ''
  
  const thinkPattern = /\*\*思考过程\*\*[:：]/
  const answerPattern = /正式回答[:：]/
  
  let hasThinking = false
  let thinkingHtml = ''
  let remainingText = text
  
  const thinkMatch = text.match(thinkPattern)
  if (thinkMatch && thinkMatch.index !== undefined) {
    hasThinking = true
    const startIndex = thinkMatch.index + thinkMatch[0].length
    const rest = text.substring(startIndex)
    const answerMatch = rest.match(answerPattern)
    if (answerMatch && answerMatch.index !== undefined) {
      thinkingHtml = rest.substring(0, answerMatch.index).trim()
      remainingText = rest.substring(answerMatch.index + answerMatch[0].length).trim()
    } else {
      thinkingHtml = rest.trim()
      remainingText = ''
    }
  }

  let finalHtml = ''
  if (hasThinking) {
    const safeThinking = escapeHtml(thinkingHtml)
    const renderedThinking = renderMarkdownCore(safeThinking)
    finalHtml += `<div class="thinking-box">
      <div class="thinking-header">
        <span class="thinking-icon">🧠</span>
        <span class="thinking-title">深度思考路径</span>
      </div>
      <div class="thinking-content">${renderedThinking}</div>
    </div>`
  }
  
  if (remainingText) {
    const safeRemaining = escapeHtml(remainingText)
    finalHtml += renderMarkdownCore(safeRemaining)
  } else if (!hasThinking) {
    const safeAll = escapeHtml(text)
    finalHtml += renderMarkdownCore(safeAll)
  }
  
  return finalHtml
}

function formatTime(ts: string) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}

function formatBytes(bytes: number, decimals = 2) {
  if (!bytes) return '0 Bytes'
  const k = 1024
  const dm = decimals < 0 ? 0 : decimals
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i]
}

async function downloadFile(fileId: string, filename: string) {
  try {
    const res = await fileApi.getUrl(fileId)
    if (res && res.url) {
      const a = document.createElement('a')
      a.href = res.url
      a.download = filename
      a.target = '_blank'
      a.click()
      antMsg.success('开始下载文件...')
    } else {
      antMsg.error('无法获取下载链接')
    }
  } catch (err) {
    antMsg.error('获取下载链接失败')
  }
}

function cleanMessageContent(content: string, files?: any[]) {
  if (!content) return ''
  let cleaned = content
  if (files && files.length > 0) {
    for (const file of files) {
      if (file.filename) {
        const escName = file.filename.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')
        const regexes = [
          new RegExp(`\\[文件\\]\\s*${escName}`, 'gi'),
          new RegExp(`^${escName}$`, 'gm')
        ]
        for (const rx of regexes) {
          cleaned = cleaned.replace(rx, '')
        }
      }
    }
  }
  return cleaned.trim()
}

async function init() {
  resumes.value = await resumeApi.list()
  sessions.value = await sessionApi.list()

  const sid = route.params.sessionId as string
  if (sid) {
    let foundResumeId = ''
    for (const r of resumes.value) {
      const details = await resumeApi.get(r.id)
      if (details.sessions.some((s: any) => s.id === sid)) {
        foundResumeId = r.id
        r.sessions = details.sessions
        break
      }
    }
    if (foundResumeId) expandedFolders.value.push(foundResumeId)
    await switchSession(sid)
  } else if (sessions.value.length > 0) {
    await switchSession(sessions.value[0].id)
  }
}

async function switchSession(id: string) {
  currentSessionId.value = id
  messages.value = []
  disconnectWs()
  try {
    const msgs = await sessionApi.messages(id)
    messages.value = msgs || []
    await nextTick(); scrollBottom()
  } catch {}
  connectWs(id)
  router.replace(`/chat/${id}`)
}

function handleNewMenuClick({ key }: any) {
  if (key === 'standalone') createSession()
  else if (key === 'resume_portfolio') resumeModalVisible.value = true
}

async function createSession() {
  const s = await sessionApi.create()
  sessions.value.unshift(s)
  await switchSession(s.id)
}

async function handleCreateResume() {
  if (!newResumeTitle.value || !newResumeFile.value) return antMsg.warn('请填写完整信息')
  creatingResume.value = true
  try {
    const res = await resumeApi.create(newResumeTitle.value, newResumeFile.value)
    resumes.value.unshift({ ...res, sessions: [] })
    resumeModalVisible.value = false
    antMsg.success('档案创建成功')
    toggleFolder(res.id)
  } finally { creatingResume.value = false }
}

function handleResumeFileChange(info: any) {
  newResumeFile.value = info.fileList[0]?.originFileObj
}

async function createPortfolioSubSession(resumeId: string, type: string) {
  const s = await resumeApi.createSession(resumeId, type)
  const res = resumes.value.find(r => r.id === resumeId)
  if (res) {
    if (!res.sessions) res.sessions = []
    res.sessions.unshift(s)
  }
  await switchSession(s.id)
}

async function deleteSession(id: string) {
  try {
    await sessionApi.delete(id)
    sessions.value = sessions.value.filter(s => s.id !== id)
    resumes.value.forEach(r => {
      if (r.sessions) r.sessions = r.sessions.filter((s: any) => s.id !== id)
    })

    if (currentSessionId.value === id) {
      if (sessions.value.length > 0) {
        await switchSession(sessions.value[0].id)
      } else {
        currentSessionId.value = ''
        messages.value = []
      }
    }
    antMsg.success('删除成功')
  } catch (e) {
    // 错误已经在 http.ts 的响应拦截器中统一通过 antMsg 弹窗提示，这里只需捕获以消除控制台 Uncaught 警告
    console.warn('Delete session failed:', e)
  }
}

function showDeleteConfirm(id: string) {
  Modal.confirm({
    title: '确认删除此对话？',
    content: '删除后对话内容及关联的文件分析将无法恢复。',
    okText: '确认',
    cancelText: '取消',
    okButtonProps: { danger: true },
    async onOk() {
      await deleteSession(id)
    }
  })
}

function openRenameModal(s: any) {
  renameSessionId.value = s.id
  renameTitle.value = s.title
  renameModalVisible.value = true
}

async function handleRename() {
  if (!renameTitle.value.trim()) return
  renaming.value = true
  try {
    const s = await sessionApi.update(renameSessionId.value, { title: renameTitle.value })
    const stand = sessions.value.find(x => x.id === renameSessionId.value)
    if (stand) stand.title = s.title
    resumes.value.forEach(r => {
      const sub = r.sessions?.find((x: any) => x.id === renameSessionId.value)
      if (sub) sub.title = s.title
    })
    renameModalVisible.value = false
    antMsg.success('重命名成功')
  } catch (e) {
    antMsg.error('重命名失败')
  } finally {
    renaming.value = false
  }
}

async function openResumeViewer(resumeId: string) {
  resumeViewerId.value = resumeId
  resumeViewerVisible.value = true
  resumeViewerEditing.value = false
  resumeViewerLoading.value = true
  try {
    const data = await resumeApi.getContent(resumeId)
    resumeViewerTitle.value = data.title || ''
    resumeViewerText.value = data.raw_text || ''
    resumeViewerSections.value = data.sections || {}
  } catch {
    antMsg.error('加载简历内容失败')
    resumeViewerVisible.value = false
  } finally {
    resumeViewerLoading.value = false
  }
}

async function saveResumeContent() {
  if (!resumeViewerText.value.trim()) {
    antMsg.warning('简历内容不能为空')
    return
  }
  resumeViewerSaving.value = true
  try {
    await resumeApi.updateContent(resumeViewerId.value, { raw_text: resumeViewerText.value })
    antMsg.success('简历内容已保存，解析将在下次评估时更新')
    resumeViewerEditing.value = false
  } catch {
    antMsg.error('保存失败')
  } finally {
    resumeViewerSaving.value = false
  }
}

function sectionName(key: string): string {
  const map: Record<string, string> = {
    basic_info: '基本信息', education: '教育背景', work_experience: '工作经历',
    projects: '项目经历', skills: '专业技能', awards: '获奖荣誉',
    self_intro: '自我评价', other: '其他',
  }
  return map[key] || key
}

function sectionColor(key: string): string {
  const map: Record<string, string> = {
    basic_info: 'blue', education: 'green', work_experience: 'purple',
    projects: 'orange', skills: 'cyan', awards: 'gold',
    self_intro: 'magenta',
  }
  return map[key] || 'default'
}

async function togglePinSession(s: any) {
  try {
    const updated = await sessionApi.update(s.id, { is_pinned: !s.is_pinned })
    s.is_pinned = updated.is_pinned
    
    // re-sort local
    const stand = sessions.value.find(x => x.id === s.id)
    if (stand) {
      sessions.value.sort((a, b) => {
        if (a.is_pinned && !b.is_pinned) return -1
        if (!a.is_pinned && b.is_pinned) return 1
        return new Date(b.updated_at || b.created_at).getTime() - new Date(a.updated_at || a.created_at).getTime()
      })
    }
    resumes.value.forEach(r => {
      if (r.sessions?.find((x: any) => x.id === s.id)) {
        r.sessions.sort((a: any, b: any) => {
          if (a.is_pinned && !b.is_pinned) return -1
          if (!a.is_pinned && b.is_pinned) return 1
          return new Date(b.updated_at || b.created_at).getTime() - new Date(a.updated_at || a.created_at).getTime()
        })
      }
    })
  } catch (e) {
    antMsg.error('操作失败')
  }
}

function clearLoading() {
  const last = messages.value[messages.value.length - 1]
  if (last?.role === 'assistant' && last.loading) {
    last.loading = false
    if (last.steps) last.steps.forEach((s: any) => s.progress = 100)
  }
}

function connectWs(sessionId: string) {
  if (!auth.token) return
  ws = createChatWS(sessionId, auth.token)
  ws.onopen = () => {
    wsConnected.value = true
    while (wsQueue.length > 0 && ws?.readyState === WebSocket.OPEN) {
      const msg = wsQueue.shift()
      if (msg) {
        ws.send(JSON.stringify(msg))
      }
    }
  }
  ws.onclose = () => { wsConnected.value = false; clearLoading() }
  ws.onerror = () => { wsConnected.value = false; clearLoading() }
  ws.onmessage = (e) => {
    const data = JSON.parse(e.data)
    if (data.type === 'session_update') {
      const stand = sessions.value.find(s => s.id === currentSessionId.value)
      if (stand) stand.title = data.title
      resumes.value.forEach(r => {
        const sub = r.sessions?.find((x: any) => x.id === currentSessionId.value)
        if (sub) sub.title = data.title
      })
    } else if (data.type === 'agent_start') {
      messages.value.push({
        role: 'assistant', content: '', loading: true,
        steps: [{ message: data.message, progress: 10 }],
        created_at: new Date().toISOString()
      })
    } else if (data.type === 'step') {
      const last = messages.value[messages.value.length - 1]
      if (last?.role === 'assistant') {
        if (!last.steps) last.steps = []
        const existing = last.steps.find((s: any) => s.message === data.message)
        if (existing) { existing.progress = data.progress }
        else { last.steps.push({ message: data.message, progress: data.progress }) }
      }
    } else if (data.type === 'stream') {
      const last = messages.value[messages.value.length - 1]
      if (last?.role === 'assistant') {
        last.loading = false
        last.content += data.content
      } else {
        messages.value.push({ role: 'assistant', content: data.content, created_at: new Date().toISOString() })
      }
    } else if (data.type === 'report') {
      messages.value.push({
        role: 'assistant', type: 'report',
        report_type: data.report_type, content: data.data,
        created_at: new Date().toISOString()
      })
    } else if (data.type === 'improve_question') {
      // 简历改进问答：显示交互式问题卡片
      const last = messages.value[messages.value.length - 1]
      if (last?.role === 'assistant') last.loading = false
      messages.value.push({
        role: 'assistant',
        type: 'improve_question',
        content: data.question,
        improve_dimension: data.dimension,
        improve_dimension_name: data.dimension_name,
        improve_progress: data.progress,
        created_at: new Date().toISOString(),
      })
      
      // 初始化对应的交互表单数据
      if (data.dimension === 'skills') {
        skillsForm.value = [
          { skill: 'Java', level: '熟练掌握', scenario: '', suggestions: [], loading: false },
          { skill: 'MySQL', level: '熟悉', scenario: '', suggestions: [], loading: false },
          { skill: 'Redis', level: '熟悉', scenario: '', suggestions: [], loading: false },
          { skill: 'Vue', level: '熟悉', scenario: '', suggestions: [], loading: false }
        ]
      } else if (data.dimension === 'basic_info') {
        basicInfoForm.value = {
          email: '',
          phone: '',
          github: '',
          blog: '',
          city: '',
          salary: ''
        }
      } else if (data.dimension === 'work_experience') {
        workExpForm.value = {
          company: '',
          role: '',
          duration: '',
          highlights: '',
          challenge: '',
          loading: false,
          suggestions: []
        }
      } else if (data.dimension === 'projects') {
        projectForm.value = {
          name: '',
          role: '',
          techStack: '',
          details: '',
          challenge: '',
          loading: false,
          suggestions: []
        }
      } else if (data.dimension === 'format') {
        formatForm.value = {
          targetJob: '',
          extraInfo: ''
        }
      }
    } else if (data.type === 'improve_complete') {
      // 简历改进完成：显示最终成果
      const last = messages.value[messages.value.length - 1]
      if (last?.role === 'assistant') last.loading = false
      messages.value.push({
        role: 'assistant',
        type: 'improve_complete',
        content: data.improved_resume || '简历改进完成！',
        answers_count: data.answers_count,
        created_at: new Date().toISOString(),
      })
    } else if (data.type === 'done') {
      const last = messages.value[messages.value.length - 1]
      if (last?.role === 'assistant') {
        last.loading = false
        if (last.steps) last.steps.forEach((s: any) => s.progress = 100)
      }
    } else if (data.type === 'error') {
      antMsg.error(data.message)
      const last = messages.value[messages.value.length - 1]
      if (last?.role === 'assistant' && last.loading) messages.value.pop()
    }
    nextTick(scrollBottom)
  }
}

function disconnectWs() {
  if (ws) { ws.close(); ws = null }
  wsConnected.value = false
  wsQueue.length = 0
}

async function handleSend() {
  const text = inputText.value.trim()
  if (!text && !uploadedFile.value) return
  if (!currentSessionId.value) await createSession()

  const fileLabel = uploadedFile.value ? `[文件] ${uploadedFile.value.filename}` : ''
  const displayContent = [text, fileLabel].filter(Boolean).join('\n')
  
  // 即时装载本地文件对象至消息队列实现前端秒开渲染
  const filesList = []
  if (uploadedFile.value) {
    filesList.push({
      id: uploadedFile.value.file_id,
      filename: uploadedFile.value.filename,
      file_type: uploadedFile.value.file_type || uploadedFile.value.type,
      file_size: uploadedFile.value.file_size || uploadedFile.value.size || 0,
      created_at: new Date().toISOString()
    })
  }

  messages.value.push({
    role: 'user',
    content: displayContent,
    created_at: new Date().toISOString(),
    files: filesList,
  })
  messages.value.push({ role: 'assistant', content: '', loading: true, created_at: new Date().toISOString() })
  inputText.value = ''
  const fileId = uploadedFile.value?.file_id
  uploadedFile.value = null
  await nextTick(); scrollBottom()

  const payload = { content: text, files: fileId ? [fileId] : [], web_search: webSearch.value, mode: chatMode.value }
  if (ws?.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(payload))
  } else if (ws?.readyState === WebSocket.CONNECTING) {
    wsQueue.push(payload)
  } else {
    wsQueue.push(payload)
    connectWs(currentSessionId.value)
  }
}

function sendQuickMessage(msg: string) {
  inputText.value = msg
  handleSend()
}

async function handleUpload(file: File) {
  uploading.value = true
  try {
    const res = await fileApi.upload(file, currentSessionId.value)
    uploadedFile.value = res
    antMsg.success(`文件 "${file.name}" 上传成功`)
  } catch {} finally { uploading.value = false }
  return false
}

function scrollBottom() {
  if (msgContainer.value) {
    msgContainer.value.scrollTop = msgContainer.value.scrollHeight
  }
}

async function downloadPDF() {
  if (!currentSessionId.value) return
  try {
    const http = (await import('../api/http')).default
    const res = await http.post('/api/v1/files/generate-resume-pdf', null, {
      params: { session_id: currentSessionId.value }
    })
    window.open(res.data.url, '_blank')
    antMsg.success('PDF 简历已生成')
  } catch (e: any) {
    antMsg.error(e?.response?.data?.detail || 'PDF 生成失败')
  }
}

function handleLogout() {
  auth.logout()
  router.push('/login')
}

onMounted(async () => {
  await auth.fetchMe()
  await init()
})

onUnmounted(disconnectWs)

watch(() => route.params.sessionId, (id) => {
  if (id && id !== currentSessionId.value) switchSession(id as string)
})
</script>

<style scoped>
.chat-layout {
  display: flex;
  height: 100vh;
  background: var(--bg-deep);
  font-family: 'Inter', 'PingFang SC', sans-serif;
  overflow: hidden;
}

/* ═══════════ Sidebar ═══════════ */
.sidebar {
  width: 280px;
  flex-shrink: 0;
  background: var(--bg-raised);
  border-right: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
}

.sidebar-header {
  padding: 20px 16px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid var(--border-subtle);
}

.logo-mini { display: flex; align-items: center; gap: 8px; }
.logo-dot {
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--gradient-brand);
  animation: pulse-brand 3s ease-in-out infinite;
}
.logo-text { color: white; font-weight: 700; font-size: 15px; }

.new-chat-btn {
  background: var(--gradient-brand) !important;
  border: none !important;
  border-radius: var(--radius-sm) !important;
  font-weight: 600 !important;
  box-shadow: 0 4px 12px rgba(99,102,241,0.3) !important;
  transition: all 0.3s var(--ease-out-expo) !important;
}
.new-chat-btn:hover {
  box-shadow: 0 6px 20px rgba(99,102,241,0.45) !important;
  transform: translateY(-1px) !important;
}

.session-list {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}

.section-title-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  color: var(--text-muted);
  padding: 12px 8px 8px;
  font-weight: 700;
  letter-spacing: 1px;
  text-transform: uppercase;
}
.mt-12 { margin-top: 12px; }

.resume-folder { margin-bottom: 4px; }
.folder-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.25s var(--ease-out-expo);
}
.folder-header:hover {
  background: var(--bg-hover);
  color: white;
}
.folder-header .arrow {
  font-size: 10px;
  transition: transform 0.35s var(--ease-out-expo);
  color: var(--text-muted);
}
.folder-header.expanded .arrow { transform: rotate(90deg); }
.folder-name { flex: 1; font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.folder-actions { opacity: 0; color: var(--brand-400); transition: opacity 0.2s; display: flex; align-items: center; gap: 6px; }
.folder-header:hover .folder-actions { opacity: 1; }
.view-resume-icon {
  font-size: 14px;
  color: var(--text-muted);
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  transition: all 0.2s;
}
.view-resume-icon:hover { color: var(--text-brand); background: rgba(99,102,241,0.1); }

.folder-content {
  padding-left: 14px;
  margin-top: 2px;
  border-left: 1px solid var(--border-subtle);
  margin-left: 16px;
  animation: fade-up 0.25s var(--ease-out-expo);
}

.session-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  cursor: pointer;
  color: var(--text-secondary);
  font-size: 13px;
  transition: all 0.25s var(--ease-out-expo);
  margin-bottom: 2px;
}
.session-item:hover {
  background: var(--bg-hover);
  color: white;
}
.session-item.active {
  background: rgba(99,102,241,0.12);
  color: var(--text-brand);
  border: 1px solid rgba(99,102,241,0.2);
  box-shadow: 0 0 12px rgba(99,102,241,0.08);
}
.sub-item { padding: 8px 12px; }
.type-tag { font-size: 14px; flex-shrink: 0; opacity: 0.8; }
.session-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.session-icon { font-size: 14px; opacity: 0.65; }
.session-delete { display: none; }
.session-more {
  opacity: 0;
  color: var(--text-muted);
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 4px;
}
.session-item:hover .session-more { opacity: 1; }
.session-more:hover { color: white; background: rgba(255,255,255,0.1); }
.more-icon { font-size: 14px; }
.pin-icon { color: var(--brand-400) !important; opacity: 1 !important; }

.sidebar-footer {
  padding: 12px 16px;
  border-top: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  gap: 8px;
}
.user-info { display: flex; align-items: center; gap: 8px; cursor: pointer; flex: 1; }
.user-avatar { background: var(--gradient-brand) !important; }
.username { color: var(--text-secondary); font-size: 13px; font-weight: 500; }
.footer-actions { display: flex; align-items: center; gap: 4px; }
.action-btn {
  display: flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; border-radius: var(--radius-sm);
  color: var(--text-muted); text-decoration: none; transition: all 0.2s;
}
.action-btn:hover { background: var(--bg-hover); color: white; }
.tool-btn { color: var(--text-muted); font-size: 18px; padding: 4px 8px; transition: all 0.2s; }
.tool-btn:hover { color: white; background: var(--bg-hover); }

.voice-btn.recording {
  color: #ff4d4f;
  background: rgba(255, 77, 79, 0.1);
  animation: pulse-red 1.5s ease-in-out infinite;
  border-radius: 50%;
}

.mic-select-btn {
  color: var(--text-muted) !important;
  padding: 2px 4px !important;
  min-width: 24px !important;
}

.audio-preview {
  height: 32px;
  width: 180px;
  border-radius: 6px;
  background: rgba(255,255,255,0.04);
  filter: invert(0.9);
}

.download-audio-btn {
  color: var(--text-muted) !important;
  padding: 2px 6px !important;
  min-width: 24px !important;
  flex-shrink: 0;
}

.audio-meter {
  display: flex;
  align-items: flex-end;
  gap: 2px;
  height: 24px;
  padding: 0 4px;
}

.meter-bar {
  width: 4px;
  background: linear-gradient(to top, #22d3ee, #6366f1);
  border-radius: 2px;
  transition: height 0.1s ease;
  min-height: 2px;
}

@keyframes pulse-red {
  0% { box-shadow: 0 0 0 0 rgba(255, 77, 79, 0.4); }
  70% { box-shadow: 0 0 0 10px rgba(255, 77, 79, 0); }
  100% { box-shadow: 0 0 0 0 rgba(255, 77, 79, 0); }
}

/* ═══════════ Main Chat ═══════════ */
.chat-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  position: relative;
}

.chat-topbar {
  padding: 16px 24px;
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(255,255,255,0.015);
  backdrop-filter: blur(8px);
}
.topbar-left { display: flex; align-items: center; gap: 12px; }
.breadcrumb { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-muted); }
.breadcrumb .parent { max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.breadcrumb .sep { opacity: 0.3; }
.session-name { color: white; font-size: 16px; font-weight: 600; margin: 0; }

.status-dot {
  width: 9px; height: 9px; border-radius: 50%;
  background: #ef4444;
  transition: all 0.3s;
}
.status-dot.connected {
  background: #10b981;
  animation: pulse-glow 2.5s ease-in-out infinite;
}

.topbar-right { display: flex; gap: 8px; }

/* ═══════════ Welcome Screen ═══════════ */
.welcome-screen {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 48px 24px;
  position: relative;
  overflow: hidden;
}
.welcome-glow {
  position: absolute;
  width: 500px; height: 500px;
  background: var(--gradient-glow);
  top: 50%; left: 50%;
  transform: translate(-50%, -50%);
  pointer-events: none;
}

.welcome-icon {
  font-size: 64px;
  animation: float-slow 4s ease-in-out infinite;
  filter: drop-shadow(0 0 24px rgba(99,102,241,0.3));
}
.welcome-screen h2 {
  font-size: 24px;
  font-weight: 700;
  margin: 20px 0 10px;
  animation: fade-up 0.6s var(--ease-out-expo) backwards;
  animation-delay: 0.15s;
}
.welcome-screen p {
  color: var(--text-muted);
  max-width: 450px;
  line-height: 1.6;
  animation: fade-up 0.6s var(--ease-out-expo) backwards;
  animation-delay: 0.25s;
}

.quick-actions {
  display: flex;
  gap: 14px;
  margin-top: 36px;
  flex-wrap: wrap;
  justify-content: center;
}
.quick-action-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px 18px;
  background: rgba(255,255,255,0.03);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: all 0.35s var(--ease-out-expo);
  animation: scale-in 0.5s var(--ease-out-back) backwards;
  min-width: 100px;
}
.quick-action-card:hover {
  background: rgba(99,102,241,0.1);
  border-color: rgba(99,102,241,0.3);
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(99,102,241,0.15);
}
.quick-action-card:hover .qa-icon {
  transform: scale(1.15);
}
.qa-icon {
  font-size: 28px;
  transition: transform 0.3s var(--ease-out-back);
}
.qa-label {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: 500;
}

/* ═══════════ Messages ═══════════ */
.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  scroll-behavior: smooth;
}

.msg-row {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  animation: fade-up 0.35s var(--ease-out-expo) backwards;
}
.msg-row.user {
  flex-direction: row-reverse;
  animation-name: slide-in-right;
}

.msg-bubble {
  max-width: 75%;
  padding: 16px;
  border-radius: 18px;
  font-size: 14px;
  line-height: 1.6;
  transition: box-shadow 0.3s;
}

.msg-bubble.assistant {
  background: rgba(255,255,255,0.035);
  border: 1px solid var(--border-subtle);
  color: rgba(255,255,255,0.9);
  border-bottom-left-radius: 4px;
  animation: slide-in-left 0.35s var(--ease-out-expo) backwards;
}
.msg-bubble.assistant:hover {
  border-color: var(--border-default);
}

.msg-bubble.user {
  background: var(--gradient-brand);
  color: white;
  border-bottom-right-radius: 4px;
  box-shadow: 0 4px 16px rgba(99,102,241,0.25);
}

.bot-avatar {
  font-size: 28px;
  flex-shrink: 0;
  align-self: flex-start;
  margin-top: 4px;
}

.user-avatar-icon { background: var(--gradient-brand) !important; flex-shrink: 0; }

/* ═══════════ Agent Steps ═══════════ */
.agent-steps {
  margin-bottom: 12px;
  padding: 12px;
  background: rgba(0,0,0,0.25);
  border-radius: 10px;
  font-size: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.step-item {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-secondary);
  animation: fade-up 0.3s var(--ease-out-expo) backwards;
}

.step-loading { color: var(--brand-400); font-size: 12px; }
.step-done { color: #10b981; font-size: 12px; }

/* ═══════════ Typing Indicator ═══════════ */
.typing-indicator {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 8px 0;
}

.typing-indicator span {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--brand-400);
  animation: typing-dot 1.4s ease-in-out infinite;
  box-shadow: 0 0 8px rgba(99,102,241,0.4);
}
.typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
.typing-indicator span:nth-child(3) { animation-delay: 0.4s; }

/* ═══════════ Report Wrapper ═══════════ */
.report-wrapper {
  animation: scale-in 0.4s var(--ease-out-back);
}

.msg-content { word-break: break-word; }
.msg-content :deep(code) {
  background: rgba(99,102,241,0.15);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 13px;
  color: var(--text-brand);
}
.msg-content :deep(strong) { color: white; }
.msg-content :deep(h1), .msg-content :deep(h2), .msg-content :deep(h3) {
  color: white;
  margin: 12px 0 6px;
}
.msg-content :deep(li) { margin: 4px 0; }

.msg-time {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 6px;
  text-align: right;
}

/* ═══════════ Input Area ═══════════ */
.input-area {
  padding: 20px 24px;
  background: rgba(255,255,255,0.01);
  border-top: 1px solid var(--border-subtle);
}

.file-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  margin-bottom: 12px;
  background: rgba(99,102,241,0.12);
  border: 1px solid rgba(99,102,241,0.2);
  border-radius: 8px;
  font-size: 13px;
  color: var(--text-brand);
  cursor: default;
  animation: fade-up 0.25s var(--ease-out-expo);
}

.input-row {
  display: flex;
  align-items: flex-end;
  gap: 12px;
  background: rgba(255,255,255,0.04);
  border: 1px solid var(--border-default);
  border-radius: 16px;
  padding: 10px 16px;
  transition: all 0.3s var(--ease-out-expo);
}
.input-row.focused {
  border-color: rgba(99,102,241,0.5);
  box-shadow: 0 0 0 3px rgba(99,102,241,0.08), 0 0 20px rgba(99,102,241,0.06);
  background: rgba(255,255,255,0.06);
}

:deep(.chat-input) {
  background: transparent !important;
  border: none !important;
  color: white !important;
  resize: none;
  font-size: 14px;
}

.tool-btn {
  color: var(--text-muted) !important;
  transition: all 0.2s !important;
}
.tool-btn:hover { color: var(--brand-400) !important; }

.send-btn {
  background: var(--gradient-brand) !important;
  border: none !important;
  border-radius: 10px !important;
  width: 40px !important;
  height: 40px !important;
  display: flex !important;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(99,102,241,0.3) !important;
  transition: all 0.3s var(--ease-out-expo) !important;
}
.send-btn:not(:disabled):hover {
  transform: scale(1.05) !important;
  box-shadow: 0 6px 20px rgba(99,102,241,0.45) !important;
}
.send-btn:disabled {
  opacity: 0.4 !important;
  box-shadow: none !important;
}

.input-hint {
  text-align: center;
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 8px;
}

/* ═══════════ Improve Question Card ═══════════ */
.improve-question-card {
  background: linear-gradient(135deg, rgba(99,102,241,0.08), rgba(139,92,246,0.04));
  border: 1px solid rgba(99,102,241,0.2);
  border-radius: var(--radius-lg);
  padding: 20px;
  animation: scale-in 0.35s var(--ease-out-back);
}

.iq-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.iq-badge {
  font-size: 12px;
  font-weight: 600;
  background: rgba(99,102,241,0.15);
  color: var(--text-brand);
  padding: 4px 10px;
  border-radius: 6px;
}

.iq-dim {
  font-size: 13px;
  color: var(--text-secondary);
  font-weight: 500;
}

.iq-progress {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-brand);
  font-weight: 600;
}

.iq-question {
  font-size: 15px;
  color: white;
  line-height: 1.7;
  font-weight: 500;
}

.iq-hint {
  margin-top: 14px;
  font-size: 12px;
  color: var(--text-muted);
  font-style: italic;
}

/* ═══════════ Improve Complete Card ═══════════ */
.improve-complete-card {
  background: linear-gradient(135deg, rgba(16,185,129,0.06), rgba(99,102,241,0.04));
  border: 1px solid rgba(16,185,129,0.2);
  border-radius: var(--radius-lg);
  padding: 24px;
  animation: scale-in 0.4s var(--ease-out-back);
}

.ic-header {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
  color: #10b981;
  margin-bottom: 20px;
  padding-bottom: 14px;
  border-bottom: 1px solid rgba(16,185,129,0.1);
}

.ic-icon {
  font-size: 22px;
  color: #10b981;
}

.ic-content {
  max-height: 400px;
  overflow-y: auto;
  margin-bottom: 20px;
  font-size: 13px;
  line-height: 1.7;
}

.ic-content :deep(h1), .ic-content :deep(h2), .ic-content :deep(h3) {
  color: white;
  margin: 10px 0 6px;
}

.ic-download-btn {
  background: linear-gradient(135deg, #10b981, #059669) !important;
  border: none !important;
  border-radius: 10px !important;
  font-weight: 600 !important;
  box-shadow: 0 4px 16px rgba(16,185,129,0.3) !important;
  transition: all 0.3s var(--ease-out-expo) !important;
}

.ic-download-btn:hover {
  transform: translateY(-2px) !important;
  box-shadow: 0 8px 24px rgba(16,185,129,0.45) !important;
}

/* ═══════════ Interactive Wizard Styles ═══════════ */
.skills-interactive-wizard,
.basic-info-interactive-wizard,
.work-exp-interactive-wizard,
.project-interactive-wizard,
.format-interactive-wizard {
  margin-top: 12px;
  animation: fade-up 0.4s var(--ease-out-expo) backwards;
  text-align: left;
}

.iq-question-text {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.95);
  line-height: 1.6;
  margin-bottom: 12px;
  font-weight: 500;
}

.section-divider {
  height: 1px;
  background: rgba(255, 255, 255, 0.08);
  margin: 16px 0;
}

.wizard-subtitle {
  font-size: 13px;
  font-weight: 600;
  color: #a78bfa;
  margin-bottom: 10px;
  display: flex;
  align-items: center;
  gap: 6px;
}

/* Skills Chips */
.skills-tag-manager {
  background: rgba(0, 0, 0, 0.15);
  padding: 14px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.04);
  margin-bottom: 16px;
}

.skills-pool {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
  min-height: 36px;
  align-items: center;
}

.skill-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid var(--border-subtle);
  border-radius: 20px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.25s var(--ease-out-expo);
}
.skill-chip.active {
  background: rgba(139, 92, 246, 0.12);
  border-color: rgba(139, 92, 246, 0.3);
  color: #c084fc;
}
.skill-chip .remove-btn {
  font-size: 10px;
  color: rgba(255, 255, 255, 0.55);
  transition: color 0.2s;
}
.skill-chip .remove-btn:hover {
  color: #ef4444;
}

.add-skill-bar {
  display: flex;
  gap: 8px;
}
.add-skill-input {
  background: rgba(0, 0, 0, 0.2) !important;
  border: 1px solid var(--border-subtle) !important;
  color: white !important;
  border-radius: 8px !important;
  font-size: 12px !important;
}
.add-skill-btn {
  background: rgba(255, 255, 255, 0.08) !important;
  border: 1px solid rgba(255, 255, 255, 0.1) !important;
  color: white !important;
  font-weight: 500 !important;
  border-radius: 8px !important;
  transition: all 0.2s !important;
}
.add-skill-btn:hover {
  background: #6366f1 !important;
  border-color: #6366f1 !important;
  box-shadow: 0 0 10px rgba(99, 102, 241, 0.25) !important;
}

/* Skills Edit Rows */
.skill-detail-row {
  background: rgba(255, 255, 255, 0.015);
  border: 1px solid rgba(255, 255, 255, 0.05);
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 12px;
  transition: all 0.3s;
}
.skill-detail-row:hover {
  border-color: rgba(139, 92, 246, 0.2);
  background: rgba(255, 255, 255, 0.025);
}

.skill-row-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.skill-row-title {
  font-size: 14px;
  font-weight: 700;
  color: white;
}

.prof-selector {
  display: flex;
  background: rgba(0, 0, 0, 0.25);
  padding: 3px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.04);
}
.prof-btn {
  font-size: 11px;
  padding: 4px 10px;
  border-radius: 6px;
  color: var(--text-muted);
  cursor: pointer;
  transition: all 0.2s;
  font-weight: 600;
}
.prof-btn:hover {
  color: white;
}
.prof-btn.active {
  background: rgba(139, 92, 246, 0.25);
  color: #c084fc;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
}

/* Textarea with floating actions */
.skill-textarea-wrapper,
.textarea-ai-action-wrapper {
  position: relative;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid var(--border-subtle);
  background: rgba(0, 0, 0, 0.2);
}
.skill-scenario-textarea,
.textarea-ai-action-wrapper textarea {
  background: transparent !important;
  border: none !important;
  color: white !important;
  resize: none !important;
  font-size: 13px !important;
  padding: 10px 10px 36px 10px !important;
  box-shadow: none !important;
}

.skill-quick-actions,
.textarea-floating-actions {
  position: absolute;
  bottom: 6px;
  right: 6px;
  display: flex;
  gap: 6px;
}
.skill-ai-btn,
.skill-search-btn,
.textarea-floating-actions button {
  background: rgba(255, 255, 255, 0.04) !important;
  border: 1px solid rgba(255, 255, 255, 0.06) !important;
  color: var(--text-secondary) !important;
  font-size: 11px !important;
  height: 24px !important;
  padding: 0 8px !important;
  border-radius: 6px !important;
  transition: all 0.2s !important;
}
.skill-ai-btn:hover,
.textarea-floating-actions button:first-child:hover {
  color: #c084fc !important;
  background: rgba(139, 92, 246, 0.15) !important;
  border-color: rgba(139, 92, 246, 0.25) !important;
}
.skill-search-btn:hover,
.textarea-floating-actions button:nth-child(2):hover {
  color: #22d3ee !important;
  background: rgba(34, 211, 238, 0.1) !important;
  border-color: rgba(34, 211, 238, 0.2) !important;
}

/* AI Suggestions dropdown box */
.suggestions-list-box {
  margin-top: 12px;
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid rgba(139, 92, 246, 0.15);
  border-radius: 8px;
  padding: 12px;
  animation: fade-up 0.3s var(--ease-out-expo);
}
.suggestions-list-title {
  font-size: 11px;
  color: #c084fc;
  margin-bottom: 8px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 4px;
}
.suggestion-item-chip {
  padding: 8px 10px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.04);
  border-radius: 6px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  transition: all 0.2s;
  margin-bottom: 6px;
  line-height: 1.5;
}
.suggestion-item-chip:last-child {
  margin-bottom: 0;
}
.suggestion-item-chip:hover {
  background: rgba(139, 92, 246, 0.08);
  border-color: rgba(139, 92, 246, 0.2);
  color: white;
  transform: translateX(2px);
}

/* Form layouts */
.interactive-form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.interactive-form-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.form-row-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.form-item label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}
.form-item label .required {
  color: #ef4444;
}
.form-item input {
  background: rgba(0, 0, 0, 0.2) !important;
  border: 1px solid var(--border-subtle) !important;
  color: white !important;
  border-radius: 8px !important;
  font-size: 13px !important;
}
.form-item textarea {
  background: rgba(0, 0, 0, 0.2) !important;
  border: 1px solid var(--border-subtle) !important;
  color: white !important;
  border-radius: 8px !important;
  font-size: 13px !important;
}

/* Wizard footer */
.wizard-footer {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
.wizard-submit-btn {
  background: var(--gradient-brand) !important;
  border: none !important;
  border-radius: 8px !important;
  font-weight: 600 !important;
  box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3) !important;
  transition: all 0.3s var(--ease-out-expo) !important;
}
.wizard-submit-btn:hover {
  transform: translateY(-1px) !important;
  box-shadow: 0 6px 18px rgba(99, 102, 241, 0.45) !important;
}

.web-search-toggle {
  transition: all 0.3s var(--ease-out-expo);
  border-radius: 8px;
  padding: 4px 10px !important;
  display: flex !important;
  align-items: center !important;
  gap: 6px;
  font-size: 13px;
  color: var(--text-muted) !important;
}
.web-search-toggle:hover {
  color: white !important;
  background: var(--bg-hover) !important;
}
.web-search-toggle.active {
  color: #a78bfa !important;
  background: rgba(139, 92, 246, 0.15) !important;
  border: 1px solid rgba(139, 92, 246, 0.3);
  box-shadow: 0 0 10px rgba(139, 92, 246, 0.2);
}
.web-search-toggle.active .glow-icon {
  animation: pulse-glow 2s ease-in-out infinite;
}
.web-search-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.5px;
}

.mt-8 { margin-top: 8px; }

/* ═══════════ Chat Mode Selector ═══════════ */
.chat-mode-selector {
  display: flex;
  gap: 8px;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid var(--border-subtle);
  border-radius: 12px;
  padding: 4px;
  margin-bottom: 12px;
  backdrop-filter: blur(10px);
  position: relative;
  box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.05), 0 4px 12px rgba(0, 0, 0, 0.2);
}
.mode-tab {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.3s var(--ease-out-expo);
  border: 1px solid transparent;
}
.mode-icon {
  font-size: 16px;
  transition: transform 0.25s var(--ease-out-back);
}
.mode-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  transition: color 0.2s;
}
.mode-desc {
  font-size: 10px;
  color: var(--text-muted);
  opacity: 0.7;
  display: inline-block;
  white-space: nowrap;
}
.mode-tab:hover {
  background: rgba(255, 255, 255, 0.03);
}
.mode-tab:hover .mode-icon {
  transform: scale(1.15);
}
.mode-tab.active {
  background: rgba(255, 255, 255, 0.06);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}
.mode-tab.fast.active {
  background: rgba(34, 211, 238, 0.08);
  border-color: rgba(34, 211, 238, 0.25);
  box-shadow: 0 0 10px rgba(34, 211, 238, 0.1);
}
.mode-tab.fast.active .mode-label {
  color: #22d3ee;
}
.mode-tab.thinking.active {
  background: rgba(167, 139, 250, 0.08);
  border-color: rgba(167, 139, 250, 0.25);
  box-shadow: 0 0 10px rgba(167, 139, 250, 0.1);
}
.mode-tab.thinking.active .mode-label {
  color: #c084fc;
}
.mode-tab.expert.active {
  background: rgba(245, 158, 11, 0.08);
  border-color: rgba(245, 158, 11, 0.25);
  box-shadow: 0 0 10px rgba(245, 158, 11, 0.1);
}
.mode-tab.expert.active .mode-label {
  color: #fbbf24;
}

@media (max-width: 640px) {
  .mode-desc {
    display: none;
  }
}

/* ═══════════ Thinking Box Styles ═══════════ */
.thinking-box {
  background: rgba(255, 255, 255, 0.015) !important;
  border: 1px dashed rgba(99, 102, 241, 0.25) !important;
  border-left: 3px solid rgba(99, 102, 241, 0.6) !important;
  border-radius: 8px !important;
  padding: 12px 16px;
  margin-bottom: 16px;
  font-size: 13px !important;
  color: var(--text-muted) !important;
  animation: fade-up 0.3s var(--ease-out-expo);
  text-align: left;
}
.thinking-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-weight: 600;
  color: var(--brand-400);
}
.thinking-icon {
  font-size: 14px;
}
.thinking-title {
  font-size: 12px;
  letter-spacing: 0.5px;
}
.thinking-content {
  line-height: 1.6;
  opacity: 0.85;
}
.thinking-content :deep(p) {
  margin-bottom: 8px;
}
.thinking-content :deep(p:last-child) {
  margin-bottom: 0;
}

/* ═══════════ Glassmorphic File Card Styles ═══════════ */
.msg-files {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.msg-file-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: all 0.3s var(--ease-out-expo);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
}

.msg-file-card:hover {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(99, 102, 241, 0.3);
  transform: translateY(-2px) scale(1.01);
  box-shadow: 0 6px 16px rgba(99, 102, 241, 0.15);
}

.msg-file-card .file-icon {
  font-size: 24px;
  background: rgba(255, 255, 255, 0.04);
  width: 42px;
  height: 42px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.05);
  transition: transform 0.3s var(--ease-out-back);
}

.msg-file-card:hover .file-icon {
  transform: scale(1.1);
  background: rgba(99, 102, 241, 0.1);
}

.msg-file-card .file-details {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  text-align: left;
}

.msg-file-card .file-name {
  font-size: 13px;
  font-weight: 600;
  color: white;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.msg-file-card .file-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  color: var(--text-muted);
}

.msg-file-card .file-action-btn {
  color: var(--brand-400);
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 4px;
  opacity: 0.8;
  transition: opacity 0.2s, color 0.2s;
}

.msg-file-card:hover .file-action-btn {
  opacity: 1;
  color: var(--text-brand);
}

/* Resume Viewer / Editor */
.resume-preview-box {
  background: rgba(0, 0, 0, 0.2);
  border: 1px solid var(--border-subtle);
  border-radius: 8px;
  padding: 20px;
  max-height: 60vh;
  overflow-y: auto;
}
.resume-preview-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 14px;
  line-height: 1.8;
  color: var(--text-primary);
  font-family: 'Inter', 'PingFang SC', system-ui, sans-serif;
  margin: 0;
}
</style>
