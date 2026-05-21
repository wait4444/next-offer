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
              <a-dropdown :trigger="['click']">
                <PlusCircleOutlined @click.stop />
                <template #overlay>
                  <a-menu @click="(e) => createPortfolioSubSession(res.id, e.key)">
                    <a-menu-item key="resume_eval">📈 简历评估</a-menu-item>
                    <a-menu-item key="cover_letter">✉️ 求职信生成</a-menu-item>
                    <a-menu-item key="quiz_gen">❓ 面试题练习</a-menu-item>
                    <a-menu-item key="career_plan">🗺️ 职业规划</a-menu-item>
                    <a-menu-item key="audio_analysis">🎙️ 面试录音分析</a-menu-item>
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
                      <a-menu-item danger>
                        <a-popconfirm title="确认删除此对话？" @confirm="deleteSession(s.id)">
                          <template #icon><DeleteOutlined /></template>
                          删除
                        </a-popconfirm>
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
                  <a-menu-item danger>
                    <a-popconfirm title="确认删除此对话？" @confirm="deleteSession(s.id)">
                      <template #icon><DeleteOutlined /></template>
                      删除
                    </a-popconfirm>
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

            <!-- Improve Question Card -->
            <div v-else-if="msg.type === 'improve_question'" class="improve-question-card">
              <div class="iq-header">
                <span class="iq-badge">📝 简历改进</span>
                <span class="iq-dim">{{ msg.improve_dimension_name }}</span>
                <span class="iq-progress">{{ msg.improve_progress }}</span>
              </div>
              <div class="iq-question">{{ msg.content }}</div>
              <div class="iq-hint">请在下方输入框回复，我会根据你的回答继续优化</div>
            </div>

            <!-- Improve Complete Card -->
            <div v-else-if="msg.type === 'improve_complete'" class="improve-complete-card">
              <div class="ic-header">
                <CheckCircleOutlined class="ic-icon" />
                <span>简历改进完成！已收集 {{ msg.answers_count }} 条补充信息</span>
              </div>
              <div class="ic-content" v-html="renderMarkdown(msg.content)" />
              <a-button type="primary" class="ic-download-btn" @click="downloadPDF">
                <template #icon><DownloadOutlined /></template>
                下载 PDF 简历
              </a-button>
            </div>

            <!-- Markdown Content -->
            <div v-else-if="msg.content" class="msg-content" v-html="renderMarkdown(msg.content)" />

            <div class="msg-time">{{ formatTime(msg.created_at) }}</div>
          </div>
          <div v-if="msg.role === 'user'" class="user-avatar">
            <a-avatar :size="32" class="user-avatar-icon">{{ userInitial }}</a-avatar>
          </div>
        </div>
      </div>

      <!-- Input Area -->
      <div class="input-area">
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
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { message as antMsg } from 'ant-design-vue'
import {
  PlusOutlined, MessageOutlined, DeleteOutlined, LogoutOutlined,
  PaperClipOutlined, SendOutlined, CloseOutlined,
  LoadingOutlined, CheckCircleOutlined, SettingOutlined,
  FolderOutlined, FolderAddOutlined, RightOutlined, PlusCircleOutlined,
  InboxOutlined, DownloadOutlined,
  PushpinFilled, PushpinOutlined, MoreOutlined, EditOutlined,
  AudioOutlined, DownOutlined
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

const resumeModalVisible = ref(false)
const newResumeTitle = ref('')
const newResumeFile = ref<any>(null)
const creatingResume = ref(false)

const renameModalVisible = ref(false)
const renameSessionId = ref('')
const renameTitle = ref('')
const renaming = ref(false)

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
    resume_eval: '📈', cover_letter: '✉️', quiz_gen: '❓',
    career_plan: '🗺️', audio_analysis: '🎤', standalone: '💬'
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

function renderMarkdown(text: string): string {
  if (!text) return ''
  // 先转义 HTML 防 XSS，再处理 markdown
  let safe = escapeHtml(text)
  return safe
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

function formatTime(ts: string) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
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
  messages.value.push({
    role: 'user',
    content: displayContent,
    created_at: new Date().toISOString(),
    file_ids: uploadedFile.value ? [uploadedFile.value.file_id] : [],
  })
  messages.value.push({ role: 'assistant', content: '', loading: true, created_at: new Date().toISOString() })
  inputText.value = ''
  const fileId = uploadedFile.value?.file_id
  uploadedFile.value = null
  await nextTick(); scrollBottom()

  const payload = { content: text, files: fileId ? [fileId] : [] }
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
.folder-actions { opacity: 0; color: var(--brand-400); transition: opacity 0.2s; }
.folder-header:hover .folder-actions { opacity: 1; }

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
  color: rgba(255,255,255,0.5);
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
.session-icon { font-size: 14px; opacity: 0.5; }
.session-delete { display: none; }
.session-more {
  opacity: 0;
  color: rgba(255,255,255,0.4);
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
</style>
