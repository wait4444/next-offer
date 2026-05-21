<template>
  <div class="audio-report-card">
    <div class="report-header">
      <div class="header-left">
        <div class="score-main">
          <span class="score-value">{{ report.overall_score }}</span>
          <span class="score-label">分</span>
        </div>
        <div class="stat-badge">
          检测到 {{ report.total_questions }} 道题
        </div>
      </div>
      <div class="header-right">
        <a-tag color="cyan" v-if="report.new_questions_added > 0">
          +{{ report.new_questions_added }} 题入库
        </a-tag>
      </div>
    </div>

    <!-- 📚 讲师对照审核面板 -->
    <div class="lecturer-audit-section" v-if="report.dialogue && report.dialogue.length > 0">
      <div class="section-title">📊 讲师对照审核面板 (点击段落跳转音频)</div>
      <div class="audit-timeline">
        <div 
          v-for="(seg, idx) in report.dialogue" 
          :key="idx" 
          class="audit-bubble-row" 
          :class="seg.speaker === '面试官' ? 'interviewer-row' : 'candidate-row'"
          @click="jumpToTime(seg.time_label)"
        >
          <div class="bubble-meta">
            <span class="bubble-speaker">{{ seg.speaker }}</span>
            <span class="bubble-time">⏱️ {{ seg.time_label }}</span>
          </div>
          <div class="bubble-content">
            {{ seg.text }}
          </div>
        </div>
      </div>
    </div>

    <div class="report-content">
      <div class="section-title">🎤 问答解析</div>
      <div class="qa-list">
        <div
          v-for="qa in report.qa_pairs"
          :key="qa.index"
          :class="['qa-item', { expanded: expandedQa === qa.index }]"
        >
          <div class="qa-header" @click="toggleQa(qa.index)">
            <span class="qa-index">Q{{ qa.index }}</span>
            <span class="qa-question">{{ qa.question }}</span>
            <div class="qa-score" :class="getScoreClass(qa.score)">
              {{ qa.score }}分
            </div>
            <RightOutlined class="qa-chevron" :class="{ rotated: expandedQa === qa.index }" />
          </div>

          <div v-if="expandedQa === qa.index" class="qa-body">
            <div class="detail-label">我的回答：</div>
            <div class="user-answer">{{ qa.answer }}</div>

            <div v-if="qa.missing_points?.length > 0" class="detail-label warning">
              缺失关键点：
            </div>
            <ul v-if="qa.missing_points?.length > 0" class="missing-list">
              <li v-for="p in qa.missing_points" :key="p">{{ p }}</li>
            </ul>

            <div class="detail-label success">改进建议：</div>
            <div class="qa-suggestion">{{ qa.suggestion }}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="report-footer" v-if="report.transcript && (!report.dialogue || report.dialogue.length === 0)">
      <div class="section-title">原文片段</div>
      <div class="transcript-snippet">
        {{ report.transcript.slice(0, 200) }}...
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { RightOutlined } from '@ant-design/icons-vue'

const props = defineProps<{ report: any }>()
const emit = defineEmits(['seek-audio'])

const expandedQa = ref<number | null>(1)

function toggleQa(index: number) {
  expandedQa.value = expandedQa.value === index ? null : index
}

function getScoreClass(score: number) {
  if (score >= 85) return 'high'
  if (score >= 70) return 'mid'
  return 'low'
}

function jumpToTime(timeLabel: string) {
  if (!timeLabel) return
  const parts = timeLabel.split(':')
  if (parts.length === 2) {
    const seconds = parseInt(parts[0], 10) * 60 + parseInt(parts[1], 10)
    emit('seek-audio', seconds)
  }
}
</script>

<style scoped>
.audio-report-card {
  background: rgba(255,255,255,0.04);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(34,211,238,0.15);
  border-radius: 16px;
  padding: 20px;
  color: white;
  width: 100%;
  max-width: 500px;
  margin: 10px 0;
  animation: scale-in 0.4s var(--ease-out-back);
  position: relative;
  overflow: hidden;
}

.audio-report-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(34,211,238,0.6), rgba(6,182,212,0.4), transparent);
}

.report-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.score-main {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.score-value {
  font-size: 34px;
  font-weight: 800;
  color: #22d3ee;
  text-shadow: 0 0 20px rgba(34,211,238,0.3);
  animation: count-pop 0.6s var(--ease-out-back);
}

.score-label {
  font-size: 14px;
  color: var(--text-muted);
}

.stat-badge {
  font-size: 12px;
  color: var(--text-muted);
  background: rgba(255,255,255,0.04);
  padding: 4px 10px;
  border-radius: 6px;
}

.section-title {
  font-size: 12px;
  font-weight: 600;
  color: rgba(255,255,255,0.35);
  margin-bottom: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

/* 📊 讲师审核对照面板样式 */
.lecturer-audit-section {
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid rgba(255,255,255,0.08);
}

.audit-timeline {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 220px;
  overflow-y: auto;
  padding-right: 6px;
}

/* 自定义滚动条 */
.audit-timeline::-webkit-scrollbar {
  width: 4px;
}
.audit-timeline::-webkit-scrollbar-track {
  background: rgba(255, 255, 255, 0.02);
}
.audit-timeline::-webkit-scrollbar-thumb {
  background: rgba(34, 211, 238, 0.3);
  border-radius: 2px;
}

.audit-bubble-row {
  display: flex;
  flex-direction: column;
  padding: 8px 12px;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.25, 0.8, 0.25, 1);
  border: 1px solid transparent;
}

.audit-bubble-row:hover {
  background: rgba(255, 255, 255, 0.06) !important;
  border-color: rgba(34, 211, 238, 0.3);
  transform: translateY(-1px);
}

.interviewer-row {
  background: rgba(239, 68, 68, 0.08);
  align-self: flex-start;
  width: 92%;
  border-left: 3px solid #ef4444;
}

.candidate-row {
  background: rgba(99, 102, 241, 0.08);
  align-self: flex-end;
  width: 92%;
  border-right: 3px solid #6366f1;
}

.bubble-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.4);
  margin-bottom: 2px;
}

.interviewer-row .bubble-speaker {
  color: #f87171;
  font-weight: 700;
}

.candidate-row .bubble-speaker {
  color: #818cf8;
  font-weight: 700;
}

.bubble-time {
  font-family: monospace;
}

.bubble-content {
  font-size: 12.5px;
  color: rgba(255, 255, 255, 0.9);
  line-height: 1.4;
  text-align: left;
}

.qa-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.qa-item {
  background: rgba(255,255,255,0.025);
  border: 1px solid var(--border-subtle);
  border-radius: 12px;
  overflow: hidden;
  transition: all 0.3s var(--ease-out-expo);
}
.qa-item:hover {
  border-color: rgba(34,211,238,0.2);
}
.qa-item.expanded {
  border-color: rgba(34,211,238,0.25);
  box-shadow: 0 0 16px rgba(34,211,238,0.06);
}

.qa-header {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  transition: background 0.2s;
}
.qa-header:hover { background: rgba(255,255,255,0.04); }

.qa-index {
  font-weight: 800;
  color: #22d3ee;
  font-size: 12px;
  min-width: 22px;
}

.qa-question {
  flex: 1;
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.qa-score {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 8px;
  border-radius: 5px;
  flex-shrink: 0;
}
.qa-score.high { color: #10b981; background: rgba(16,185,129,0.12); }
.qa-score.mid { color: #f59e0b; background: rgba(245,158,11,0.12); }
.qa-score.low { color: #ef4444; background: rgba(239,68,68,0.12); }

.qa-chevron {
  font-size: 10px;
  color: var(--text-muted);
  transition: transform 0.35s var(--ease-out-expo);
}
.qa-chevron.rotated { transform: rotate(90deg); }

.qa-body {
  padding: 0 16px 16px;
  border-top: 1px solid var(--border-subtle);
  animation: fade-up 0.3s var(--ease-out-expo);
}

.detail-label {
  font-size: 11px;
  font-weight: 700;
  color: rgba(255,255,255,0.28);
  margin: 12px 0 4px;
}
.detail-label.warning { color: #f87171; }
.detail-label.success { color: #34d399; }

.user-answer {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.missing-list {
  padding-left: 16px;
  margin: 4px 0;
  font-size: 12px;
  color: #fca5a5;
}

.qa-suggestion {
  font-size: 13px;
  color: rgba(255,255,255,0.9);
  line-height: 1.5;
}

.report-footer {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--border-subtle);
}

.transcript-snippet {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.5;
  font-style: italic;
}
</style>
