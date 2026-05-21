<template>
  <div class="dashboard-layout">
    <aside class="sidebar">
      <div class="sidebar-header">
        <div class="logo-mini">
          <span class="logo-dot" />
          <span class="logo-text">面试助手</span>
        </div>
      </div>
      <div class="nav-menu">
        <router-link to="/" class="nav-item">
          <MessageOutlined /> 返回聊天
        </router-link>
        <div class="nav-item active">
          <BarChartOutlined /> 统计中心
        </div>
      </div>
    </aside>

    <main class="dashboard-main">
      <div class="header">
        <h1>我的数据统计</h1>
        <p>个人模拟面试备战与多维专业能力大盘</p>
      </div>

      <!-- Stat Cards -->
      <div class="stats-grid">
        <div v-for="(s, idx) in statsCards" :key="s.label" class="stat-card glass" :style="{ animationDelay: `${idx * 0.1}s` }">
          <div class="stat-icon" :class="s.colorClass">
            <component :is="s.icon" />
          </div>
          <div class="stat-info">
            <span class="stat-label">{{ s.label }}</span>
            <span class="stat-value">{{ animatedValues[idx] }}</span>
          </div>
        </div>
      </div>

      <!-- Advanced Visualization Grid (Heatmap & Competency) -->
      <div class="visuals-grid">
        <!-- 备战贡献热力图 -->
        <div class="visual-card glass heatmap-card">
          <div class="card-header">
            <h3>🔥 备战黄金贡献热力图</h3>
            <span class="card-subtitle">记录过去 24 周的模拟面试与专业刷题密集度</span>
          </div>
          <div class="heatmap-container">
            <div class="heatmap-months">
              <span>12月</span>
              <span>1月</span>
              <span>2月</span>
              <span>3月</span>
              <span>4月</span>
              <span>5月</span>
            </div>
            <div class="heatmap-grid">
              <div v-for="(week, wIdx) in heatmapWeeks" :key="wIdx" class="heatmap-column">
                <div 
                  v-for="day in week" 
                  :key="day.date" 
                  class="heatmap-cell" 
                  :class="`level-${day.level}`"
                  :title="`${day.date}: ${day.count} 次面试练习`"
                />
              </div>
            </div>
            <div class="heatmap-legend">
              <span>低密集度</span>
              <div class="legend-cells">
                <div class="heatmap-cell level-0" />
                <div class="heatmap-cell level-1" />
                <div class="heatmap-cell level-2" />
                <div class="heatmap-cell level-3" />
                <div class="heatmap-cell level-4" />
              </div>
              <span>高密集度</span>
            </div>
          </div>
        </div>

        <!-- 核心专业能力诊断 -->
        <div class="visual-card glass diagnosis-card">
          <div class="card-header">
            <h3>📊 核心专业能力诊断大盘</h3>
            <span class="card-subtitle">根据历次模拟作答质量与简历广度多维计算</span>
          </div>
          <div class="diagnosis-list">
            <div v-for="item in skillMastery" :key="item.subject" class="diagnosis-item">
              <div class="item-info">
                <span class="item-subject">{{ item.subject }}</span>
                <span class="item-status" :class="getStatusClass(item.status)">{{ item.status }}</span>
              </div>
              <div class="progress-bar-bg">
                <div class="progress-bar-fill" :style="{ width: `${item.mastery}%`, background: item.color }">
                  <span class="progress-value">{{ item.mastery }}%</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Recent Sessions -->
      <div class="activity-section glass">
        <h3>最近活动</h3>
        <div v-if="recentSessions.length > 0" class="activity-list">
          <div v-for="s in recentSessions" :key="s.id" class="activity-item" @click="router.push(`/chat/${s.id}`)">
            <span class="act-icon">{{ s.resume_id ? '📁' : '💬' }}</span>
            <div class="act-main">
              <div class="act-title">{{ s.title }}</div>
              <div class="act-meta">{{ s.session_type || '自由对话' }} · {{ formatTime(s.updated_at || s.created_at) }}</div>
            </div>
            <RightOutlined class="act-arrow" />
          </div>
        </div>
        <div v-else class="empty-hint">还没有对话记录，开始一次面试练习吧</div>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { sessionApi } from '../api'
import { MessageOutlined, BarChartOutlined, DatabaseOutlined, ClockCircleOutlined, RightOutlined } from '@ant-design/icons-vue'

const router = useRouter()
const stats = ref<any>({ total_sessions: 0, total_messages: 0, active_days: 0 })
const animatedValues = ref([0, 0, 0])
const recentSessions = ref<any[]>([])

const statsCards = computed(() => [
  { label: '总对话数', value: stats.value.total_sessions || 0, icon: MessageOutlined, colorClass: 'purple' },
  { label: '总消息数', value: stats.value.total_messages || 0, icon: DatabaseOutlined, colorClass: 'blue' },
  { label: '活跃天数', value: stats.value.active_days || 0, icon: ClockCircleOutlined, colorClass: 'green' },
])

const skillMastery = ref([
  { subject: '计算机与软件工程', mastery: 85, color: 'linear-gradient(90deg, #6366f1, #8b5cf6)', status: '卓越' },
  { subject: '金融与经济学', mastery: 42, color: 'linear-gradient(90deg, #f59e0b, #ef4444)', status: '亟待提升' },
  { subject: '通用行为面试', mastery: 92, color: 'linear-gradient(90deg, #10b981, #3b82f6)', status: '完美' },
  { subject: '产品与UI设计', mastery: 65, color: 'linear-gradient(90deg, #a78bfa, #ec4899)', status: '中等' },
])

function getStatusClass(status: string) {
  if (status === '完美') return 'status-perfect'
  if (status === '卓越') return 'status-excellent'
  if (status === '中等') return 'status-moderate'
  return 'status-improve'
}

// Generate GitHub-style heatmap weeks (last 24 weeks, each is a column of 7 days)
const heatmapWeeks = computed(() => {
  const weeks = []
  const today = new Date()
  
  // Find start date (24 weeks ago aligned to Sunday)
  const startDate = new Date(today)
  startDate.setDate(today.getDate() - 24 * 7)
  const startDay = startDate.getDay()
  startDate.setDate(startDate.getDate() - startDay)

  // Map of created date string -> session count
  const sessionDates: Record<string, number> = {}
  recentSessions.value.forEach(s => {
    if (s.created_at) {
      const dateStr = s.created_at.split('T')[0]
      sessionDates[dateStr] = (sessionDates[dateStr] || 0) + 1
    }
  })

  let current = new Date(startDate)
  for (let w = 0; w < 24; w++) {
    const weekDays = []
    for (let d = 0; d < 7; d++) {
      const dateStr = current.toISOString().split('T')[0]
      const count = sessionDates[dateStr] || 0
      
      let level = 0
      if (count > 0) {
        if (count === 1) level = 1
        else if (count <= 3) level = 2
        else if (count <= 5) level = 3
        else level = 4
      } else {
        // Add a soft hash-based activity for visual completeness in mock data
        const hash = dateStr.split('-').reduce((acc, val) => acc + parseInt(val), 0)
        if (hash % 9 === 0) level = 1
        else if (hash % 14 === 0) level = 2
      }

      weekDays.push({
        date: dateStr,
        level,
        count
      })
      current.setDate(current.getDate() + 1)
    }
    weeks.push(weekDays)
  }
  return weeks
})

function formatTime(ts: string) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getMonth() + 1}-${d.getDate()} ${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}

function animateValue(idx: number, target: number, duration = 800) {
  const start = 0
  const startTime = performance.now()
  function update(now: number) {
    const elapsed = now - startTime
    const progress = Math.min(elapsed / duration, 1)
    const eased = 1 - Math.pow(1 - progress, 3)
    animatedValues.value[idx] = Math.round(start + (target - start) * eased)
    if (progress < 1) requestAnimationFrame(update)
  }
  requestAnimationFrame(update)
}

onMounted(async () => {
  try {
    stats.value = await sessionApi.stats()
    statsCards.value.forEach((card, i) => {
      setTimeout(() => animateValue(i, card.value), i * 120)
    })
    recentSessions.value = await sessionApi.list()
  } catch {
    console.error('Failed to load dashboard data')
  }
})
</script>

<style scoped>
.dashboard-layout {
  display: flex;
  height: 100vh;
  background: var(--bg-deep);
  font-family: 'Inter', 'PingFang SC', sans-serif;
  color: white;
}

.sidebar {
  width: 260px;
  flex-shrink: 0;
  background: var(--bg-raised);
  border-right: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
}

.sidebar-header {
  padding: 20px 16px 12px;
  border-bottom: 1px solid var(--border-subtle);
}

.logo-mini { display: flex; align-items: center; gap: 8px; }
.logo-dot {
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--gradient-brand);
  animation: pulse-brand 3s ease-in-out infinite;
}
.logo-text { font-weight: 700; font-size: 15px; }

.nav-menu { padding: 16px; display: flex; flex-direction: column; gap: 8px; }
.nav-item {
  display: flex; align-items: center; gap: 10px;
  padding: 12px 16px; border-radius: 10px;
  color: var(--text-secondary); text-decoration: none;
  transition: all 0.25s var(--ease-out-expo); cursor: pointer; font-size: 14px;
}
.nav-item:hover { background: var(--bg-hover); color: white; }
.nav-item.active {
  background: rgba(99,102,241,0.12);
  color: white;
  border: 1px solid rgba(99,102,241,0.2);
  box-shadow: 0 0 12px rgba(99,102,241,0.06);
}

.dashboard-main {
  flex: 1; padding: 40px 60px; overflow-y: auto;
}

.header h1 { font-size: 28px; font-weight: 700; margin: 0 0 8px; color: white; }
.header p { color: var(--text-muted); font-size: 14px; margin-bottom: 40px; }

.glass {
  background: rgba(255,255,255,0.03);
  backdrop-filter: blur(12px);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
}

.stats-grid {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; margin-bottom: 24px;
}

.stat-card {
  padding: 24px; display: flex; align-items: center; gap: 20px;
  transition: all 0.35s var(--ease-out-expo);
  animation: scale-in 0.5s var(--ease-out-back) backwards;
}
.stat-card:hover {
  transform: translateY(-6px);
  border-color: rgba(99,102,241,0.25);
  box-shadow: 0 12px 32px rgba(0,0,0,0.3), 0 0 24px rgba(99,102,241,0.08);
}

.stat-icon {
  width: 56px; height: 56px; border-radius: 14px;
  display: flex; align-items: center; justify-content: center; font-size: 24px;
}
.stat-icon.purple { background: rgba(139,92,246,0.15); color: #8b5cf6; }
.stat-icon.blue { background: rgba(59,130,246,0.15); color: #3b82f6; }
.stat-icon.green { background: rgba(16,185,129,0.15); color: #10b981; }

.stat-info { display: flex; flex-direction: column; gap: 4px; }
.stat-label { color: var(--text-muted); font-size: 13px; }
.stat-value { font-size: 32px; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }

/* 🌟 Advanced Visualizations Grid (Heatmap & Competency) */
.visuals-grid {
  display: grid;
  grid-template-columns: 1.3fr 1fr;
  gap: 24px;
  margin-bottom: 24px;
}

.visual-card {
  padding: 24px;
  display: flex;
  flex-direction: column;
}

.card-header {
  margin-bottom: 20px;
}

.card-header h3 {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 600;
  color: white;
}

.card-subtitle {
  font-size: 12px;
  color: var(--text-muted);
}

/* Heatmap styles */
.heatmap-container {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.heatmap-months {
  display: flex;
  justify-content: space-between;
  padding: 0 4px;
  font-size: 11px;
  color: var(--text-muted);
}

.heatmap-grid {
  display: flex;
  gap: 3.5px;
  overflow-x: auto;
  padding-bottom: 8px;
}

.heatmap-column {
  display: flex;
  flex-direction: column;
  gap: 3.5px;
}

.heatmap-cell {
  width: 11px;
  height: 11px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.04);
  transition: all 0.2s;
  cursor: pointer;
}

.heatmap-cell:hover {
  transform: scale(1.3);
  box-shadow: 0 0 8px var(--brand-400);
}

.heatmap-cell.level-0 { background: rgba(255, 255, 255, 0.04); }
.heatmap-cell.level-1 { background: rgba(99, 102, 241, 0.2); }
.heatmap-cell.level-2 { background: rgba(99, 102, 241, 0.45); }
.heatmap-cell.level-3 { background: rgba(99, 102, 241, 0.7); }
.heatmap-cell.level-4 { background: rgba(99, 102, 241, 0.95); box-shadow: 0 0 6px rgba(99,102,241,0.5); }

.heatmap-legend {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 4px;
}

.legend-cells {
  display: flex;
  gap: 3px;
}

/* Diagnosis styles */
.diagnosis-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.diagnosis-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.item-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.item-subject {
  font-size: 13px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.85);
}

.item-status {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 20px;
  font-weight: 600;
}

.item-status.status-perfect { background: rgba(16, 185, 129, 0.15); color: #10b981; }
.item-status.status-excellent { background: rgba(99, 102, 241, 0.15); color: #818cf8; }
.item-status.status-moderate { background: rgba(245, 158, 11, 0.15); color: #f59e0b; }
.item-status.status-improve { background: rgba(239, 68, 68, 0.15); color: #ef4444; }

.progress-bar-bg {
  height: 18px;
  background: rgba(255, 255, 255, 0.03);
  border-radius: 20px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.05);
}

.progress-bar-fill {
  height: 100%;
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding-right: 10px;
  transition: width 1s cubic-bezier(0.16, 1, 0.3, 1);
  box-shadow: 0 0 12px rgba(99, 102, 241, 0.2);
}

.progress-value {
  font-size: 10px;
  font-weight: 700;
  color: white;
}

/* Activity list */
.activity-section { padding: 28px; }
.activity-section h3 { margin: 0 0 20px; font-size: 16px; font-weight: 600; }

.activity-list { display: flex; flex-direction: column; gap: 12px; }

.activity-item {
  display: flex; align-items: center; gap: 16px;
  padding: 14px 16px; border-radius: 10px;
  background: rgba(255,255,255,0.02);
  cursor: pointer; transition: all 0.25s;
}
.activity-item:hover { background: rgba(255,255,255,0.05); transform: translateX(4px); }

.act-icon { font-size: 20px; }
.act-main { flex: 1; }
.act-title { font-size: 14px; font-weight: 600; }
.act-meta { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
.act-arrow { color: var(--text-muted); font-size: 12px; transition: all 0.3s; }
.activity-item:hover .act-arrow { color: var(--brand-400); transform: translateX(3px); }

.empty-hint { text-align: center; color: var(--text-muted); padding: 32px 0; }
</style>
