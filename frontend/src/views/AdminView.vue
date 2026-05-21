<template>
  <div class="admin-container">
    <!-- Sidebar -->
    <aside class="sidebar">
      <div class="logo-area">
        <div class="logo-icon">🛡️</div>
        <span class="logo-text">管理控制台</span>
      </div>

      <nav class="nav-menu">
        <div
          v-for="item in menuItems"
          :key="item.key"
          :class="['nav-item', { active: activeMenu === item.key }]"
          @click="activeMenu = item.key"
        >
          <component :is="item.icon" />
          <span>{{ item.label }}</span>
        </div>
      </nav>

      <div class="sidebar-footer">
        <div class="user-info">
          <a-avatar src="https://api.dicebear.com/7.x/avataaars/svg?seed=admin" />
          <div class="details">
            <div class="name">Admin</div>
            <div class="role">超级管理员</div>
          </div>
        </div>
        <button class="logout-btn" @click="handleLogout">
          <LogoutOutlined /> 退出系统
        </button>
      </div>
    </aside>

    <!-- Main Content -->
    <main class="main-content">
      <header class="content-header">
        <h2>{{ currentMenuLabel }}</h2>
        <div class="header-actions">
          <a-button type="primary" shape="round" @click="fetchData">
            <template #icon><ReloadOutlined /></template>
            刷新数据
          </a-button>
        </div>
      </header>

      <div class="scroll-area">
        <!-- Dashboard -->
        <div v-if="activeMenu === 'dashboard'" class="dashboard-grid">
          <div class="stats-cards">
            <div v-for="(s, idx) in statsList" :key="s.label"
              class="stat-card" :style="{ animationDelay: `${idx * 0.08}s` }">
              <div class="stat-icon" :style="{ background: s.color }">{{ s.icon }}</div>
              <div class="stat-info">
                <div class="stat-value">{{ s.value }}</div>
                <div class="stat-label">{{ s.label }}</div>
              </div>
            </div>
          </div>

          <div class="charts-row">
            <div class="chart-box glass">
              <h3>用户增长趋势 (近7天)</h3>
              <div class="bar-chart">
                <div v-for="(v, i) in stats.register_trend" :key="i" class="bar-container">
                  <div class="bar" :style="{ height: (v.count * 20) + 'px' }">
                    <span class="bar-value">{{ v.count }}</span>
                  </div>
                  <span class="date">{{ v.date }}</span>
                </div>
              </div>
            </div>
            <div class="chart-box glass">
              <h3>Agent 调用分布</h3>
              <div class="agent-list">
                <div v-for="a in stats.agent_stats" :key="a.agent" class="agent-row">
                  <span class="agent-name">{{ a.agent }}</span>
                  <div class="progress-bg">
                    <div
                      class="progress-fill"
                      :style="{ width: (a.count / totalAgentCalls * 100) + '%' }"
                    />
                  </div>
                  <span class="agent-count">{{ a.count }}次</span>
                </div>
              </div>
            </div>
          </div>

          <div class="recent-logs glass">
            <h3>最近操作日志</h3>
            <a-table
              :data-source="stats.recent_logs"
              :columns="logColumns"
              :pagination="false"
              size="small"
              class="custom-table"
            >
              <template #bodyCell="{ column, record }">
                <template v-if="column.key === 'status'">
                  <a-tag :color="record.status === 'success' ? 'success' : 'error'">
                    {{ record.status }}
                  </a-tag>
                </template>
                <template v-if="column.key === 'duration_ms'">
                  {{ record.duration_ms }}ms
                </template>
              </template>
            </a-table>
          </div>
        </div>

        <!-- User Management -->
        <div v-if="activeMenu === 'users'" class="users-section glass">
          <div class="section-header">
            <a-input-search
              v-model:value="userSearch"
              placeholder="搜索用户名/邮箱..."
              style="width: 300px"
              @search="fetchUsers"
            />
            <a-button type="primary" @click="openCreateUserModal">
              <template #icon><PlusOutlined /></template>
              新建用户
            </a-button>
          </div>
          <a-table
            :data-source="userList"
            :columns="userColumns"
            :loading="usersLoading"
            :pagination="userPagination"
            class="custom-table"
            @change="handleUserPageChange"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'counts'">
                💬{{ record.session_count ?? 0 }} / 📄{{ record.resume_count ?? 0 }}
              </template>
              <template v-if="column.key === 'is_admin'">
                <a-tag :color="record.is_admin ? 'purple' : 'default'">{{ record.is_admin ? '管理员' : '普通用户' }}</a-tag>
              </template>
              <template v-if="column.key === 'status'">
                <a-switch
                  :checked="record.is_active"
                  @change="(val: boolean) => handleUserStatus(record, val)"
                />
              </template>
              <template v-if="column.key === 'actions'">
                <a-dropdown :trigger="['click']">
                  <a-button type="link" size="small">操作 <DownOutlined /></a-button>
                  <template #overlay>
                    <a-menu @click="(e: any) => handleUserAction(e.key, record)">
                      <a-menu-item key="toggleAdmin">
                        {{ record.is_admin ? '降为普通用户' : '提升为管理员' }}
                      </a-menu-item>
                      <a-menu-item key="resetPassword">重置密码</a-menu-item>
                      <a-menu-divider />
                      <a-menu-item key="delete" danger>删除用户</a-menu-item>
                    </a-menu>
                  </template>
                </a-dropdown>
              </template>
            </template>
          </a-table>

          <!-- Create User Modal -->
          <a-modal v-model:open="createUserVisible" title="新建用户" @ok="handleCreateUser" :confirmLoading="creatingUser">
            <a-form layout="vertical">
              <a-form-item label="用户名" required>
                <a-input v-model:value="newUserForm.username" placeholder="登录用户名" />
              </a-form-item>
              <a-form-item label="邮箱" required>
                <a-input v-model:value="newUserForm.email" placeholder="user@example.com" />
              </a-form-item>
              <a-form-item label="密码" required>
                <a-input-password v-model:value="newUserForm.password" placeholder="至少6位" />
              </a-form-item>
              <a-form-item label="角色">
                <a-switch v-model:checked="newUserForm.is_admin" checked-children="管理员" un-checked-children="普通用户" />
              </a-form-item>
            </a-form>
          </a-modal>

          <!-- Reset Password Modal -->
          <a-modal v-model:open="resetPasswordVisible" title="重置密码" @ok="handleResetPassword" :confirmLoading="resettingPassword">
            <a-form layout="vertical">
              <a-form-item :label="`为用户「${resetTarget?.username}」设置新密码`">
                <a-input-password v-model:value="resetPasswordValue" placeholder="请输入新密码" />
              </a-form-item>
            </a-form>
          </a-modal>
        </div>

        <!-- LLM Config -->
        <div v-if="activeMenu === 'llm'" class="llm-section">
          <div class="provider-grid">
            <div v-for="p in providers" :key="p.id" class="provider-card glass">
              <div class="card-header">
                <div class="p-name">{{ p.name }}</div>
                <a-switch v-model:checked="p.enabled" @change="(v: boolean) => handleUpdateProvider(p.id, { enabled: v })" />
              </div>
              <div class="card-body">
                <div class="field">
                  <label>API Key</label>
                  <a-input-password v-model:value="providerApiKeys[p.id]" placeholder="输入新Key覆盖旧值" @blur="handleUpdateProvider(p.id, { api_key: providerApiKeys[p.id] })" />
                </div>
                <div class="field">
                  <label>Base URL</label>
                  <a-input v-model:value="p.base_url" placeholder="默认" @blur="handleUpdateProvider(p.id, { base_url: p.base_url })" />
                </div>
                <div class="field-row">
                  <div class="field">
                    <label>默认模型</label>
                    <a-input v-model:value="p.default_model" @blur="handleUpdateProvider(p.id, { default_model: p.default_model })" />
                  </div>
                  <div class="field">
                    <label>优先级</label>
                    <a-input-number v-model:value="p.priority" :min="1" @change="(v: number) => handleUpdateProvider(p.id, { priority: v })" />
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Reports / Content Audit -->
        <div v-if="activeMenu === 'reports'" class="reports-section glass">
          <div class="section-header">
            <a-radio-group v-model:value="reportFilter" button-style="solid" @change="fetchReports">
              <a-radio-button value="">全部</a-radio-button>
              <a-radio-button value="resume">简历评估</a-radio-button>
              <a-radio-button value="audio">录音分析</a-radio-button>
              <a-radio-button value="improve">简历改进</a-radio-button>
            </a-radio-group>
          </div>
          <a-table
            :data-source="reportList"
            :columns="reportColumns"
            :loading="reportsLoading"
            :pagination="{ pageSize: 20, showTotal: (total: number) => `共 ${total} 条` }"
            class="custom-table"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'report_type'">
                <a-tag :color="reportTypeColor(record.report_type)">{{ reportTypeLabel(record.report_type) }}</a-tag>
              </template>
              <template v-if="column.key === 'score'">
                <span :style="{ color: record.score >= 80 ? '#10b981' : record.score >= 60 ? '#f59e0b' : '#ef4444', fontWeight: 600 }">
                  {{ record.score ?? '-' }}
                </span>
              </template>
              <template v-if="column.key === 'created_at'">
                {{ formatDateTime(record.created_at) }}
              </template>
            </template>
          </a-table>
        </div>

        <!-- Question Bank -->
        <div v-if="activeMenu === 'questions'" class="questions-section glass">
          <div class="section-header">
            <a-input-search v-model:value="questionSearch" placeholder="搜索题目..." style="width: 260px" @search="fetchQuestions" />
            <a-select v-model:value="questionCategory" placeholder="学科分类" style="width: 170px" allow-clear>
              <a-select-option v-for="(subs, cat) in subCategoryMap" :key="cat" :value="cat">
                {{ cat }}
              </a-select-option>
            </a-select>
            <a-select v-model:value="questionSubCategory" placeholder="专业子类" style="width: 130px" allow-clear :disabled="!questionCategory" @change="fetchQuestions">
              <a-select-option v-for="sub in subCategories" :key="sub" :value="sub">
                {{ sub }}
              </a-select-option>
            </a-select>
            <a-select v-model:value="questionDifficulty" placeholder="难度" style="width: 100px" allow-clear @change="fetchQuestions">
              <a-select-option :value="1">⭐</a-select-option>
              <a-select-option :value="2">⭐⭐</a-select-option>
              <a-select-option :value="3">⭐⭐⭐</a-select-option>
              <a-select-option :value="4">⭐⭐⭐⭐</a-select-option>
              <a-select-option :value="5">⭐⭐⭐⭐⭐</a-select-option>
            </a-select>
            <a-button type="primary" @click="openCreateQuestion">
              <template #icon><PlusOutlined /></template>
              添加题目
            </a-button>
          </div>
          <a-table
            :data-source="questionList"
            :columns="questionColumns"
            :loading="questionsLoading"
            :pagination="questionPagination"
            class="custom-table"
            @change="handleQuestionPageChange"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'difficulty'">
                <span>{{ '⭐'.repeat(record.difficulty) }}</span>
              </template>
              <template v-if="column.key === 'question_text'">
                <span class="q-text" :title="record.question_text">{{ record.question_text }}</span>
              </template>
              <template v-if="column.key === 'tags'">
                <a-tag v-for="t in (record.tags || [])" :key="t" size="small">{{ t }}</a-tag>
              </template>
              <template v-if="column.key === 'actions'">
                <a-button type="link" size="small" @click="openEditQuestion(record)">编辑</a-button>
                <a-popconfirm title="确认删除此题目？" @confirm="handleDeleteQuestion(record.id)">
                  <a-button type="link" size="small" danger>删除</a-button>
                </a-popconfirm>
              </template>
            </template>
          </a-table>

          <!-- Question Edit Modal -->
          <a-modal v-model:open="questionModalVisible" :title="editingQuestion ? '编辑题目' : '添加题目'" width="640px" @ok="handleSaveQuestion" :confirmLoading="savingQuestion">
            <a-form layout="vertical">
              <a-row :gutter="16">
                <a-col :span="8">
                  <a-form-item label="分类">
                    <a-input v-model:value="questionForm.category" placeholder="如: Java" />
                  </a-form-item>
                </a-col>
                <a-col :span="8">
                  <a-form-item label="子分类">
                    <a-input v-model:value="questionForm.sub_category" placeholder="如: 并发" />
                  </a-form-item>
                </a-col>
                <a-col :span="8">
                  <a-form-item label="难度 (1-5)">
                    <a-input-number v-model:value="questionForm.difficulty" :min="1" :max="5" style="width:100%" />
                  </a-form-item>
                </a-col>
              </a-row>
              <a-form-item label="标签">
                <a-select v-model:value="questionForm.tags" mode="tags" placeholder="输入后回车添加">
                  <a-select-option v-for="t in commonTags" :key="t" :value="t">{{ t }}</a-select-option>
                </a-select>
              </a-form-item>
              <a-form-item label="题目内容" required>
                <a-textarea v-model:value="questionForm.question_text" :rows="3" placeholder="请输入面试题目" />
              </a-form-item>
              <a-form-item label="参考答案">
                <a-textarea v-model:value="questionForm.answer_text" :rows="5" placeholder="请输入参考答案（可选）" />
              </a-form-item>
            </a-form>
          </a-modal>
        </div>

        <!-- Agent Monitoring -->
        <div v-if="activeMenu === 'monitor'" class="monitor-section">
          <div class="charts-row">
            <div class="chart-box glass">
              <h3>Agent 调用分布 (近7天)</h3>
              <div class="agent-list">
                <div v-for="a in stats.agent_stats" :key="a.agent" class="agent-row">
                  <span class="agent-name">{{ a.agent }}</span>
                  <div class="progress-bg">
                    <div class="progress-fill" :style="{ width: (a.count / totalAgentCalls * 100) + '%' }" />
                  </div>
                  <span class="agent-count">{{ a.count }}次</span>
                </div>
                <div v-if="!stats.agent_stats?.length" class="empty-hint">暂无调用数据</div>
              </div>
            </div>
            <div class="chart-box glass">
              <h3>系统健康</h3>
              <div class="health-grid">
                <div class="health-item">
                  <span class="h-label">服务状态</span>
                  <a-tag color="success">运行中</a-tag>
                </div>
                <div class="health-item">
                  <span class="h-label">数据库</span>
                  <a-tag color="success">已连接</a-tag>
                </div>
                <div class="health-item">
                  <span class="h-label">ASR 引擎</span>
                  <a-tag color="processing">siliconflow</a-tag>
                </div>
                <div class="health-item">
                  <span class="h-label">LLM 模型</span>
                  <a-tag color="processing">openai</a-tag>
                </div>
              </div>
            </div>
          </div>

          <div class="recent-logs glass" style="margin-top: 24px;">
            <h3>最近操作日志</h3>
            <a-table
              :data-source="stats.recent_logs"
              :columns="logColumns"
              :pagination="false"
              size="small"
              class="custom-table"
            >
              <template #bodyCell="{ column, record }">
                <template v-if="column.key === 'status'">
                  <a-tag :color="record.status === 'success' ? 'success' : 'error'">
                    {{ record.status }}
                  </a-tag>
                </template>
                <template v-if="column.key === 'duration_ms'">
                  {{ record.duration_ms }}ms
                </template>
              </template>
            </a-table>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import {
  DashboardOutlined,
  UserOutlined,
  PlusOutlined,
  DownOutlined,
  CloudServerOutlined,
  FileTextOutlined,
  SafetyCertificateOutlined,
  LogoutOutlined,
  ReloadOutlined,
} from '@ant-design/icons-vue'
import { adminApi } from '../api'
import { useAuthStore } from '../stores'

const router = useRouter()
const auth = useAuthStore()
const activeMenu = ref('dashboard')
const stats = ref<any>({
  total_users: 0, active_today: 0, total_sessions: 0,
  total_resumes: 0, avg_score: 0, agent_stats: [],
  register_trend: [], recent_logs: [],
})
const userList = ref<any[]>([])
const userTotal = ref(0)
const userPage = ref(1)
const userPageSize = ref(20)
const providers = ref<any[]>([])
const usersLoading = ref(false)
const userSearch = ref('')

// Create user
const createUserVisible = ref(false)
const creatingUser = ref(false)
const newUserForm = reactive({ username: '', email: '', password: '', is_admin: false })

// Reset password
const resetPasswordVisible = ref(false)
const resettingPassword = ref(false)
const resetPasswordValue = ref('')
const resetTarget = ref<any>(null)

// Reports
const reportList = ref<any[]>([])
const reportFilter = ref('')
const reportsLoading = ref(false)

// Provider API key editing (separate from masked display value)
const providerApiKeys = reactive<Record<string, string>>({})

// Question bank
const questionList = ref<any[]>([])
const questionTotal = ref(0)
const questionPage = ref(1)
const questionPageSize = ref(20)
const questionSearch = ref('')
const questionCategory = ref<string | undefined>(undefined)
const questionSubCategory = ref<string | undefined>(undefined)
const questionDifficulty = ref<number | undefined>(undefined)
const questionsLoading = ref(false)
const questionModalVisible = ref(false)
const editingQuestion = ref<any>(null)
const savingQuestion = ref(false)
const questionForm = reactive({ category: '', sub_category: '', difficulty: 2, question_text: '', answer_text: '', tags: [] as string[] })
const commonTags = ['基础', '进阶', '高频', '框架', '并发', '集合', 'IO', '网络', 'Spring', '微服务', '分布式', '设计模式', '数据结构', '系统设计', '项目经验']

const subCategoryMap: Record<string, string[]> = {
  "计算机与软件工程": ["Java", "Python", "Go", "C++", "前端开发", "数据库技术"],
  "电子与通信工程": ["嵌入式开发", "电路设计"],
  "金融与经济学": ["投资银行", "量化分析"],
  "市场营销与商科": ["数字营销"],
  "产品与UI设计": ["产品经理"],
  "人力资源与管理": ["人力资源"],
  "外语与翻译": ["专业翻译"],
  "土木与建筑工程": ["土木工程"],
  "医学与生物制药": ["生物医药"],
  "机械与智能制造": ["智能制造"],
  "通用行为面试": ["通用行为"]
}

const subCategories = computed(() => {
  if (!questionCategory.value) return []
  return subCategoryMap[questionCategory.value] || []
})

watch(questionCategory, () => {
  questionSubCategory.value = undefined
  fetchQuestions()
})

import { ReadOutlined } from '@ant-design/icons-vue'

const menuItems = [
  { key: 'dashboard', label: '数据大盘', icon: DashboardOutlined },
  { key: 'users', label: '账号管理', icon: UserOutlined },
  { key: 'questions', label: '题库管理', icon: ReadOutlined },
  { key: 'llm', label: 'LLM 网关', icon: CloudServerOutlined },
  { key: 'reports', label: '内容审计', icon: FileTextOutlined },
  { key: 'monitor', label: 'Agent 监控', icon: SafetyCertificateOutlined },
]

const currentMenuLabel = computed(() => menuItems.find(i => i.key === activeMenu.value)?.label)

const statsList = computed(() => [
  { label: '用户总数', value: stats.value.total_users, icon: '👥', color: 'rgba(99,102,241,0.2)' },
  { label: '今日活跃', value: stats.value.active_today, icon: '📈', color: 'rgba(16,185,129,0.2)' },
  { label: '总对话数', value: stats.value.total_sessions, icon: '💬', color: 'rgba(245,158,11,0.2)' },
  { label: '简历档案', value: stats.value.total_resumes, icon: '📄', color: 'rgba(139,92,246,0.2)' },
  { label: '总消息数', value: stats.value.total_messages ?? 0, icon: '💭', color: 'rgba(236,72,153,0.2)' },
])

const totalAgentCalls = computed(() => {
  return stats.value.agent_stats?.reduce((acc: number, curr: any) => acc + curr.count, 0) || 1
})

const logColumns = [
  { title: 'Agent', dataIndex: 'agent', key: 'agent' },
  { title: '状态', dataIndex: 'status', key: 'status' },
  { title: '耗时', dataIndex: 'duration_ms', key: 'duration_ms' },
  { title: '时间', dataIndex: 'created_at', key: 'created_at' },
]

const userColumns = [
  { title: '用户名', dataIndex: 'username', key: 'username' },
  { title: '邮箱', dataIndex: 'email', key: 'email' },
  { title: '角色', key: 'is_admin', width: 90 },
  { title: '对话/简历', key: 'counts', width: 100 },
  { title: '注册时间', dataIndex: 'created_at', key: 'created_at' },
  { title: '启用', key: 'status', width: 70 },
  { title: '操作', key: 'actions', width: 100 },
]

const userPagination = computed(() => ({
  current: userPage.value,
  pageSize: userPageSize.value,
  total: userTotal.value,
  showSizeChanger: true,
  showTotal: (total: number) => `共 ${total} 个用户`,
}))

const reportColumns = [
  { title: '会话ID', dataIndex: 'session_id', key: 'session_id', ellipsis: true, width: 160 },
  { title: '类型', dataIndex: 'report_type', key: 'report_type', width: 100 },
  { title: '评分', dataIndex: 'score', key: 'score', width: 80 },
  { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
]

function reportTypeColor(type: string) {
  const map: Record<string, string> = { resume: 'blue', audio: 'cyan', improve: 'purple' }
  return map[type] || 'default'
}

function reportTypeLabel(type: string) {
  const map: Record<string, string> = { resume: '简历评估', audio: '录音分析', improve: '简历改进' }
  return map[type] || type
}

function formatDateTime(iso: string) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

async function fetchData() {
  try {
    const data = await adminApi.stats()
    stats.value = data
    if (activeMenu.value === 'users') fetchUsers()
    if (activeMenu.value === 'llm') fetchProviders()
    if (activeMenu.value === 'reports') fetchReports()
    if (activeMenu.value === 'questions') fetchQuestions()
  } catch (e) { message.error('加载数据失败') }
}

async function fetchUsers() {
  usersLoading.value = true
  try {
    const res = await adminApi.users(userPage.value, userSearch.value)
    userList.value = res.users
    userTotal.value = res.total
  } finally { usersLoading.value = false }
}

function handleUserPageChange(pag: any) {
  userPage.value = pag.current
  userPageSize.value = pag.pageSize
  fetchUsers()
}

async function fetchProviders() {
  providers.value = await adminApi.llmProviders()
  for (const p of providers.value) {
    if (!(p.id in providerApiKeys)) providerApiKeys[p.id] = ''
  }
}

async function fetchReports() {
  reportsLoading.value = true
  try {
    const res = await adminApi.reports(1, reportFilter.value || undefined)
    reportList.value = (res as any).reports || []
  } finally { reportsLoading.value = false }
}

// ===== User Actions =====
async function handleUserStatus(user: any, active: boolean) {
  try {
    await adminApi.updateUser(user.id, { is_active: active })
    user.is_active = active
    message.success(active ? '用户已启用' : '用户已禁用')
  } catch (e: any) {
    message.error(e?.response?.data?.detail || '操作失败')
  }
}

function handleUserAction(key: string, record: any) {
  switch (key) {
    case 'toggleAdmin':
      handleToggleAdmin(record)
      break
    case 'resetPassword':
      openResetPassword(record)
      break
    case 'delete':
      handleDeleteUser(record.id)
      break
  }
}

async function handleToggleAdmin(user: any) {
  await adminApi.updateUser(user.id, { is_admin: !user.is_admin })
  user.is_admin = !user.is_admin
  message.success(user.is_admin ? '已提升为管理员' : '已降为普通用户')
}

function openCreateUserModal() {
  newUserForm.username = ''
  newUserForm.email = ''
  newUserForm.password = ''
  newUserForm.is_admin = false
  createUserVisible.value = true
}

async function handleCreateUser() {
  if (!newUserForm.username || !newUserForm.email || !newUserForm.password) {
    message.warning('请填写完整信息')
    return
  }
  if (newUserForm.password.length < 6) {
    message.warning('密码至少6位')
    return
  }
  creatingUser.value = true
  try {
    await adminApi.createUser(newUserForm)
    message.success('用户已创建')
    createUserVisible.value = false
    fetchUsers()
  } catch (e: any) {
    message.error(e?.response?.data?.detail || '创建失败')
  } finally { creatingUser.value = false }
}

function openResetPassword(user: any) {
  resetTarget.value = user
  resetPasswordValue.value = ''
  resetPasswordVisible.value = true
}

async function handleResetPassword() {
  if (!resetPasswordValue.value || resetPasswordValue.value.length < 6) {
    message.warning('新密码至少6位')
    return
  }
  resettingPassword.value = true
  try {
    await adminApi.resetPassword(resetTarget.value.id, { new_password: resetPasswordValue.value })
    message.success('密码已重置')
    resetPasswordVisible.value = false
  } catch { message.error('重置失败') }
  finally { resettingPassword.value = false }
}

async function handleDeleteUser(id: string) {
  await adminApi.deleteUser(id)
  message.success('用户已禁用')
  fetchUsers()
}

// ===== Provider Actions =====
async function handleUpdateProvider(id: string, data: any) {
  const payload = { ...data }
  if (payload.api_key === '') delete payload.api_key
  await adminApi.updateProvider(id, payload)
  if (payload.api_key) providerApiKeys[id] = ''
  message.success('配置已保存')
}

const questionColumns = [
  { title: '题目', dataIndex: 'question_text', key: 'question_text', ellipsis: true },
  { title: '分类', dataIndex: 'category', key: 'category', width: 80 },
  { title: '难度', key: 'difficulty', width: 100 },
  { title: '标签', key: 'tags', width: 160 },
  { title: '使用次数', dataIndex: 'use_count', key: 'use_count', width: 80 },
  { title: '操作', key: 'actions', width: 120 },
]

const questionPagination = computed(() => ({
  current: questionPage.value,
  pageSize: questionPageSize.value,
  total: questionTotal.value,
  showSizeChanger: true,
  showTotal: (total: number) => `共 ${total} 题`,
}))

async function fetchQuestions() {
  questionsLoading.value = true
  try {
    const res = await adminApi.questions(questionPage.value, {
      category: questionCategory.value,
      sub_category: questionSubCategory.value,
      difficulty: questionDifficulty.value,
      search: questionSearch.value || undefined,
    })
    questionList.value = (res as any).questions || []
    questionTotal.value = (res as any).total || 0
  } finally { questionsLoading.value = false }
}

function handleQuestionPageChange(pag: any) {
  questionPage.value = pag.current
  questionPageSize.value = pag.pageSize
  fetchQuestions()
}

function openCreateQuestion() {
  editingQuestion.value = null
  questionForm.category = ''
  questionForm.sub_category = ''
  questionForm.difficulty = 2
  questionForm.question_text = ''
  questionForm.answer_text = ''
  questionForm.tags = []
  questionModalVisible.value = true
}

function openEditQuestion(q: any) {
  editingQuestion.value = q
  questionForm.category = q.category || ''
  questionForm.sub_category = q.sub_category || ''
  questionForm.difficulty = q.difficulty || 2
  questionForm.question_text = q.question_text || ''
  questionForm.answer_text = q.answer_text || ''
  questionForm.tags = q.tags || []
  questionModalVisible.value = true
}

async function handleSaveQuestion() {
  if (!questionForm.question_text.trim()) {
    message.warning('请输入题目内容')
    return
  }
  savingQuestion.value = true
  try {
    if (editingQuestion.value) {
      await adminApi.updateQuestion(editingQuestion.value.id, questionForm)
      message.success('题目已更新')
    } else {
      await adminApi.createQuestion(questionForm)
      message.success('题目已添加')
    }
    questionModalVisible.value = false
    fetchQuestions()
  } catch { message.error('保存失败') }
  finally { savingQuestion.value = false }
}

async function handleDeleteQuestion(id: string) {
  await adminApi.deleteQuestion(id)
  message.success('题目已删除')
  fetchQuestions()
}

function handleLogout() {
  auth.logout()
  router.push('/login')
}

onMounted(fetchData)
</script>

<style scoped>
.admin-container {
  display: flex;
  height: 100vh;
  background: var(--bg-deep);
  color: var(--text-primary);
  overflow: hidden;
}

.sidebar {
  width: 260px;
  background: var(--bg-raised);
  border-right: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
  padding: 24px 0;
}

.logo-area {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 24px 32px;
}

.logo-icon {
  font-size: 24px;
  background: var(--gradient-brand);
  width: 42px; height: 42px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
}

.logo-text {
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.nav-menu {
  flex: 1;
  padding: 0 12px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-radius: var(--radius-md);
  color: var(--text-muted);
  cursor: pointer;
  transition: all 0.25s var(--ease-out-expo);
  margin-bottom: 4px;
  border-left: 3px solid transparent;
}

.nav-item:hover {
  background: var(--bg-hover);
  color: white;
}

.nav-item.active {
  background: linear-gradient(90deg, rgba(99,102,241,0.15) 0%, rgba(99,102,241,0.03) 100%);
  color: var(--text-brand);
  border-left-color: var(--brand-500);
}

.sidebar-footer {
  padding: 24px;
  border-top: 1px solid var(--border-subtle);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.user-info .name { font-weight: 600; font-size: 14px; }
.user-info .role { font-size: 12px; color: var(--text-muted); }

.logout-btn {
  width: 100%;
  padding: 10px;
  background: rgba(239,68,68,0.08);
  border: 1px solid rgba(239,68,68,0.2);
  color: #ef4444;
  border-radius: var(--radius-sm);
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: all 0.25s;
}
.logout-btn:hover {
  background: rgba(239,68,68,0.15);
}

.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.content-header {
  height: 72px;
  padding: 0 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(15,23,42,0.8);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border-subtle);
}

.content-header h2 { margin: 0; font-size: 20px; font-weight: 600; }

.scroll-area {
  flex: 1;
  overflow-y: auto;
  padding: 32px;
}

.glass {
  background: rgba(255,255,255,0.03);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-subtle);
  border-radius: 20px;
}

/* Dashboard Stats */
.stats-cards {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 20px;
  margin-bottom: 32px;
}

.stat-card {
  background: rgba(255,255,255,0.03);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 16px;
  transition: all 0.35s var(--ease-out-expo);
  animation: scale-in 0.5s var(--ease-out-back) backwards;
}
.stat-card:hover {
  transform: translateY(-4px);
  border-color: rgba(99,102,241,0.3);
  box-shadow: 0 8px 24px rgba(0,0,0,0.3), 0 0 16px rgba(99,102,241,0.06);
}

.stat-icon {
  width: 48px; height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
}

.stat-value { font-size: 26px; font-weight: 800; }
.stat-label { font-size: 12px; color: var(--text-muted); }

/* Charts */
.charts-row {
  display: grid;
  grid-template-columns: 3fr 2fr;
  gap: 32px;
  margin-bottom: 32px;
}

.chart-box { padding: 24px; }
.chart-box h3 { font-size: 15px; font-weight: 600; margin: 0 0 20px; }

.bar-chart {
  height: 200px;
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  padding-top: 20px;
}

.bar-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.bar {
  width: 32px;
  background: linear-gradient(to top, var(--brand-500), var(--brand-400));
  border-radius: 4px 4px 0 0;
  min-height: 4px;
  position: relative;
  transition: height 0.6s var(--ease-out-expo);
}
.bar-value {
  position: absolute;
  top: -16px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 10px;
  color: var(--text-brand);
  font-weight: 600;
}

.date { font-size: 11px; color: var(--text-muted); }

/* Agent List */
.agent-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.agent-row {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 13px;
}

.agent-name { width: 90px; flex-shrink: 0; color: var(--text-secondary); }

.progress-bg {
  flex: 1;
  height: 8px;
  background: rgba(255,255,255,0.04);
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: var(--gradient-brand);
  border-radius: 4px;
  transition: width 0.8s var(--ease-out-expo);
  box-shadow: 0 0 8px rgba(99,102,241,0.3);
}

.agent-count { width: 40px; font-size: 12px; color: var(--text-muted); text-align: right; }

.recent-logs { padding: 24px; }
.recent-logs h3 { font-size: 15px; font-weight: 600; margin: 0 0 20px; }

/* LLM */
.provider-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 24px;
}

.provider-card { padding: 24px; transition: all 0.3s var(--ease-out-expo); }
.provider-card:hover {
  border-color: rgba(99,102,241,0.25);
  box-shadow: 0 8px 24px rgba(0,0,0,0.2);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border-subtle);
}

.p-name { font-size: 18px; font-weight: 600; color: var(--text-brand); }

.card-body .field { margin-bottom: 16px; }
.card-body label {
  display: block;
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--text-muted);
  font-weight: 600;
}

.field-row { display: flex; gap: 16px; }
.field-row .field { flex: 1; }

/* Table */
:deep(.custom-table .ant-table) {
  background: transparent;
  color: var(--text-primary);
}

:deep(.custom-table .ant-table-thead > tr > th) {
  background: rgba(255,255,255,0.025);
  color: var(--text-muted);
  border-bottom: 1px solid var(--border-subtle);
  font-size: 12px;
  font-weight: 600;
}

:deep(.custom-table .ant-table-tbody > tr > td) {
  border-bottom: 1px solid rgba(255,255,255,0.04);
  color: var(--text-secondary);
}

:deep(.custom-table .ant-table-tbody > tr) {
  transition: background 0.2s;
}

:deep(.custom-table .ant-table-tbody > tr:hover > td) {
  background: rgba(255,255,255,0.02) !important;
}

:deep(.ant-input), :deep(.ant-input-password), :deep(.ant-input-number) {
  background: rgba(0,0,0,0.2) !important;
  border-color: var(--border-default) !important;
  color: white !important;
}

.users-section { padding: 24px; }
.section-header { margin-bottom: 20px; display: flex; gap: 16px; align-items: center; }

/* 🌟 Contrast & Legibility Optimizations for Dark Mode */
:deep(input::placeholder), :deep(textarea::placeholder) {
  color: rgba(255, 255, 255, 0.45) !important;
}

:deep(.ant-select-selection-placeholder) {
  color: rgba(255, 255, 255, 0.4) !important;
}

:deep(.ant-tag:not(.ant-tag-has-color)) {
  background: rgba(255, 255, 255, 0.08) !important;
  color: rgba(255, 255, 255, 0.85) !important;
  border-color: rgba(255, 255, 255, 0.15) !important;
}

:deep(.ant-pagination), :deep(.ant-pagination-total-text) {
  color: rgba(255, 255, 255, 0.65) !important;
}

:deep(.custom-table .ant-table-thead > tr > th) {
  color: rgba(255, 255, 255, 0.65) !important;
}
</style>
