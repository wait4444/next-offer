<template>
  <div class="settings-container">
    <header class="settings-header">
      <div class="back-area" @click="router.back()">
        <ArrowLeftOutlined />
        <span>返回对话</span>
      </div>
      <h2>个人中心与设置</h2>
    </header>

    <main class="settings-main">
      <div class="settings-sidebar">
        <div
          v-for="s in sections"
          :key="s.key"
          :class="['section-nav', { active: activeSection === s.key }]"
          @click="activeSection = s.key"
        >
          <component :is="s.icon" />
          <span>{{ s.label }}</span>
        </div>
      </div>

      <div class="settings-content glass">
        <!-- Account -->
        <div v-if="activeSection === 'profile'" class="profile-section">
          <h3>账号信息</h3>
          <div class="avatar-edit">
            <div class="avatar-ring">
              <a-avatar :size="80" :src="`https://api.dicebear.com/7.x/avataaars/svg?seed=${profile.username}`" />
            </div>
          </div>

          <a-form layout="vertical" class="profile-form">
            <a-form-item label="用户名">
              <a-input v-model:value="profile.username" placeholder="请输入用户名" />
            </a-form-item>
            <a-form-item label="注册时间">
              <a-input :value="auth.user?.created_at" disabled />
            </a-form-item>
            <a-button type="primary" @click="handleUpdateProfile" :loading="updating">保存基本信息</a-button>
          </a-form>
        </div>

        <!-- AI Preferences -->
        <div v-if="activeSection === 'ai'" class="ai-section">
          <h3>AI 偏好设置</h3>
          <p class="subtitle">您可以切换系统默认使用的 AI 模型，或使用您自己的 API Key。</p>

          <div class="setting-group">
            <h4>默认模型</h4>
            <div class="model-grid">
              <div
                v-for="m in models"
                :key="m.id"
                :class="['model-card', { active: settings.preferred_llm === m.id }]"
                @click="settings.preferred_llm = m.id"
              >
                <div class="model-icon">{{ m.icon }}</div>
                <div class="model-info">
                  <div class="m-name">{{ m.name }}</div>
                  <div class="m-desc">{{ m.desc }}</div>
                </div>
                <div v-if="settings.preferred_llm === m.id" class="check-mark">
                  <CheckCircleFilled />
                </div>
              </div>
            </div>
          </div>

          <div class="setting-group">
            <h4>自定义 API Key（加密存储）</h4>
            <a-form layout="vertical">
              <a-form-item label="自定义 API Key">
                <a-input-password v-model:value="settings.custom_api_key" placeholder="留空则使用系统默认额度" />
              </a-form-item>
              <a-form-item label="自定义 Base URL">
                <a-input v-model:value="settings.custom_base_url" placeholder="例如: https://api.openai.com/v1" />
              </a-form-item>
            </a-form>
          </div>

          <a-button type="primary" size="large" @click="handleUpdateSettings" :loading="updating">
            保存 AI 设置
          </a-button>
        </div>

        <!-- History -->
        <div v-if="activeSection === 'history'" class="history-section">
          <h3>对话历史</h3>
          <div class="history-list">
            <div v-for="h in history" :key="h.id" class="history-item" @click="router.push(`/chat/${h.id}`)">
              <div class="h-icon">{{ h.resume_id ? '📁' : '💬' }}</div>
              <div class="h-main">
                <div class="h-title">{{ h.title }}</div>
                <div class="h-meta">
                  {{ h.session_type }} · {{ formatDate(h.updated_at) }}
                </div>
              </div>
              <ArrowRightOutlined class="h-arrow" />
            </div>
            <div v-if="history.length === 0" class="empty">暂无历史记录</div>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import {
  UserOutlined,
  RobotOutlined,
  HistoryOutlined,
  ArrowLeftOutlined,
  CheckCircleFilled,
  ArrowRightOutlined,
} from '@ant-design/icons-vue'
import { settingsApi } from '../api'
import { useAuthStore } from '../stores'

const router = useRouter()
const auth = useAuthStore()
const activeSection = ref('profile')
const updating = ref(false)

const profile = reactive({ username: auth.user?.username || '' })

const settings = reactive({
  preferred_llm: 'deepseek',
  custom_api_key: '',
  custom_base_url: '',
})

const history = ref<any[]>([])

const sections = [
  { key: 'profile', label: '账号设置', icon: UserOutlined },
  { key: 'ai', label: 'AI 模型偏好', icon: RobotOutlined },
  { key: 'history', label: '历史记录浏览', icon: HistoryOutlined },
]

const models = [
  { id: 'deepseek', name: 'DeepSeek Chat', desc: '中文表现极佳，高性价比', icon: '🏮' },
  { id: 'claude', name: 'Claude 3.5 Sonnet', desc: '最强逻辑推理与代码能力', icon: '🔮' },
  { id: 'openai', name: 'GPT-4o', desc: '全能型冠军，多模态支持', icon: '🧠' },
  { id: 'volcengine', name: '豆包 Pro 32K', desc: '国产大模型，高速响应', icon: '🌋' },
]

async function loadData() {
  try {
    const s = await settingsApi.get()
    settings.preferred_llm = s.preferred_llm
    settings.custom_base_url = s.custom_base_url
    history.value = await settingsApi.history()
  } catch (e) {
    message.error('加载设置失败')
  }
}

async function handleUpdateProfile() {
  updating.value = true
  try {
    await settingsApi.updateProfile({ username: profile.username })
    message.success('个人信息已更新')
    await auth.fetchMe()
  } finally { updating.value = false }
}

async function handleUpdateSettings() {
  updating.value = true
  try {
    await settingsApi.update(settings)
    message.success('偏好设置已保存')
  } finally { updating.value = false }
}

function formatDate(dateStr: string) {
  const d = new Date(dateStr)
  return `${d.getMonth() + 1}-${d.getDate()} ${d.getHours()}:${d.getMinutes().toString().padStart(2, '0')}`
}

onMounted(loadData)
</script>

<style scoped>
.settings-container {
  min-height: 100vh;
  background: var(--bg-deep);
  color: var(--text-primary);
  display: flex;
  flex-direction: column;
}

.settings-header {
  height: 80px;
  padding: 0 40px;
  display: flex;
  align-items: center;
  gap: 40px;
  border-bottom: 1px solid var(--border-subtle);
}

.back-area {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: var(--text-muted);
  transition: all 0.25s;
}
.back-area:hover { color: var(--brand-400); }

.settings-header h2 { margin: 0; font-size: 22px; font-weight: 700; }

.settings-main {
  flex: 1;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  display: flex;
  padding: 40px;
  gap: 40px;
}

.settings-sidebar {
  width: 240px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.section-nav {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  border-radius: var(--radius-md);
  cursor: pointer;
  color: var(--text-muted);
  transition: all 0.3s var(--ease-out-expo);
}
.section-nav:hover { background: var(--bg-hover); color: white; }
.section-nav.active {
  background: var(--gradient-brand);
  color: white;
  box-shadow: 0 4px 16px rgba(99,102,241,0.3);
}

.settings-content {
  flex: 1;
  padding: 40px;
  animation: fade-up 0.4s var(--ease-out-expo);
}

.glass {
  background: rgba(255,255,255,0.03);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-xl);
}

h3 { font-size: 20px; font-weight: 600; margin-bottom: 24px; }
.subtitle { color: var(--text-muted); margin-bottom: 32px; }

/* Avatar */
.avatar-edit {
  margin-bottom: 32px;
  cursor: pointer;
}
.avatar-ring {
  width: 88px; height: 88px;
  border-radius: 50%;
  padding: 4px;
  background: var(--gradient-brand);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: box-shadow 0.3s;
}
.avatar-ring:hover {
  box-shadow: 0 0 24px rgba(99,102,241,0.4);
}

.profile-form { max-width: 400px; }

/* AI Section */
.setting-group { margin-bottom: 40px; }
.setting-group h4 { font-size: 14px; color: var(--text-muted); margin-bottom: 16px; font-weight: 600; }

.model-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.model-card {
  padding: 20px;
  background: rgba(255,255,255,0.03);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
  display: flex;
  align-items: center;
  gap: 16px;
  cursor: pointer;
  position: relative;
  transition: all 0.3s var(--ease-out-expo);
}
.model-card:hover {
  background: rgba(255,255,255,0.06);
  transform: translateY(-2px);
}
.model-card.active {
  border-color: rgba(99,102,241,0.4);
  background: rgba(99,102,241,0.08);
  box-shadow: 0 0 16px rgba(99,102,241,0.08);
}

.model-icon { font-size: 26px; }
.m-name { font-weight: 600; font-size: 15px; margin-bottom: 2px; }
.m-desc { font-size: 12px; color: var(--text-muted); }

.check-mark {
  position: absolute;
  top: 12px; right: 12px;
  color: var(--brand-400);
  font-size: 18px;
  animation: scale-in 0.3s var(--ease-out-back);
}

/* History */
.history-list { display: flex; flex-direction: column; gap: 12px; }

.history-item {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px;
  background: rgba(255,255,255,0.02);
  border-radius: var(--radius-md);
  border: 1px solid transparent;
  cursor: pointer;
  transition: all 0.3s var(--ease-out-expo);
}

.history-item:hover {
  background: rgba(255,255,255,0.05);
  border-color: var(--border-subtle);
  transform: translateX(4px);
}

.h-icon { font-size: 20px; opacity: 0.7; }
.h-main { flex: 1; }
.h-title { font-weight: 600; font-size: 15px; }
.h-meta { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
.h-arrow { color: var(--text-muted); font-size: 12px; transition: all 0.3s; }
.history-item:hover .h-arrow { color: var(--brand-400); transform: translateX(3px); }

.empty { text-align: center; color: var(--text-muted); padding: 48px 0; }

:deep(.ant-input), :deep(.ant-input-password) {
  background: rgba(0,0,0,0.2) !important;
  border-color: var(--border-default) !important;
  color: white !important;
  border-radius: var(--radius-sm);
}

:deep(.ant-form-item-label label) { color: var(--text-muted) !important; }
</style>
