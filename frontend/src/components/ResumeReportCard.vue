<template>
  <div class="resume-report-card">
    <div class="report-header">
      <div class="score-main">
        <span class="score-value">{{ report.overall_score }}</span>
        <span class="score-label">分</span>
      </div>
      <div class="grade-badge" :class="report.grade?.toLowerCase()">
        {{ report.grade }}
      </div>
    </div>

    <div class="report-content">
      <div class="chart-container">
        <v-chart class="chart" :option="chartOption" autoresize />
      </div>

      <div class="details-section">
        <div class="section-title">✨ 核心亮点</div>
        <ul class="highlight-list">
          <li v-for="h in report.highlights" :key="h">{{ h }}</li>
        </ul>

        <div class="section-title">💡 改进建议</div>
        <ul class="suggestion-list">
          <li v-for="s in report.suggestions?.slice(0, 3)" :key="s">{{ s }}</li>
        </ul>

        <div v-if="report.forbidden_words?.total_count > 0" class="section-title warning">
          ⚠️ 发现违禁词 ({{ report.forbidden_words.total_count }})
        </div>
      </div>
    </div>

    <div class="report-footer">
      <div class="ai-comment">
        <strong>AI 点评：</strong> {{ report.llm_comment }}
      </div>
      <div class="footer-actions">
        <a-button type="primary" class="improve-btn" @click="$emit('improve')">
          ✨ 改进简历
        </a-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import VChart from 'vue-echarts'

const props = defineProps<{ report: any }>()
defineEmits<{ improve: [] }>()

const chartOption = computed(() => {
  const dims = props.report.dimensions || {}
  const data = [
    dims.basic_info?.score || 0,
    dims.work_experience?.score || 0,
    dims.skills?.score || 0,
    dims.projects?.score || 0,
    dims.format?.score || 0,
  ]

  return {
    radar: {
      center: ['50%', '50%'],
      radius: '60%',
      indicator: [
        { name: '基本信息', max: 100 },
        { name: '工作经历', max: 100 },
        { name: '技能描述', max: 100 },
        { name: '项目经历', max: 100 },
        { name: '格式规范', max: 100 },
      ],
      splitArea: { show: false },
      axisLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } },
      splitLine: { lineStyle: { color: 'rgba(255,255,255,0.08)' } },
      name: { textStyle: { color: 'rgba(255,255,255,0.5)', fontSize: 11 } },
    },
    series: [{
      type: 'radar',
      symbol: 'circle',
      symbolSize: 4,
      lineStyle: {
        color: '#818cf8',
        width: 2,
        shadowBlur: 10,
        shadowColor: 'rgba(99,102,241,0.3)',
      },
      itemStyle: { color: '#a5b4fc' },
      data: [{
        value: data,
        name: '评分',
        areaStyle: {
          color: {
            type: 'radial',
            x: 0.5, y: 0.5, r: 0.5,
            colorStops: [
              { offset: 0, color: 'rgba(99,102,241,0.35)' },
              { offset: 1, color: 'rgba(139,92,246,0.06)' },
            ],
          },
        },
      }],
    }],
  }
})
</script>

<style scoped>
.resume-report-card {
  background: rgba(255,255,255,0.04);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(99,102,241,0.15);
  border-radius: 16px;
  padding: 20px;
  color: white;
  width: 100%;
  max-width: 460px;
  margin: 10px 0;
  transition: all 0.3s var(--ease-out-expo);
  animation: scale-in 0.4s var(--ease-out-back);
  position: relative;
  overflow: hidden;
}

.resume-report-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(99,102,241,0.6), rgba(139,92,246,0.4), transparent);
}

.report-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.score-main {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.score-value {
  font-size: 38px;
  font-weight: 800;
  background: linear-gradient(135deg, #a5b4fc, #c4b5fd);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  animation: count-pop 0.6s var(--ease-out-back);
}

.score-label {
  font-size: 14px;
  color: var(--text-muted);
}

.grade-badge {
  padding: 6px 14px;
  border-radius: 8px;
  font-weight: 700;
  font-size: 18px;
  backdrop-filter: blur(8px);
}
.grade-badge.a\+ { background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.25); }
.grade-badge.a { background: rgba(16,185,129,0.12); color: #34d399; border: 1px solid rgba(52,211,153,0.2); }
.grade-badge.b\+ { background: rgba(99,102,241,0.15); color: #818cf8; border: 1px solid rgba(129,140,248,0.25); }
.grade-badge.b { background: rgba(99,102,241,0.1); color: #a5b4fc; border: 1px solid rgba(165,180,252,0.2); }
.grade-badge.c { background: rgba(245,158,11,0.12); color: #fbbf24; border: 1px solid rgba(251,191,36,0.2); }
.grade-badge.d { background: rgba(239,68,68,0.12); color: #f87171; border: 1px solid rgba(248,113,113,0.2); }

.report-content {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.chart-container { height: 200px; width: 100%; }
.chart { height: 100%; width: 100%; }

.section-title {
  font-size: 12px;
  font-weight: 600;
  color: rgba(255,255,255,0.55);
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
.section-title.warning { color: #f87171; }

.highlight-list, .suggestion-list {
  list-style: none;
  padding: 0;
  margin: 0 0 16px;
  font-size: 13px;
}

.highlight-list li {
  margin-bottom: 6px;
  padding-left: 18px;
  position: relative;
  color: rgba(255,255,255,0.8);
}
.highlight-list li::before {
  content: '✓';
  position: absolute;
  left: 0;
  color: #10b981;
  font-weight: 700;
}

.suggestion-list li {
  margin-bottom: 6px;
  padding-left: 18px;
  position: relative;
  color: rgba(255,255,255,0.7);
}
.suggestion-list li::before {
  content: '•';
  position: absolute;
  left: 0;
  color: #818cf8;
  font-weight: 700;
}

.report-footer {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--border-subtle);
}

.ai-comment {
  font-size: 13px;
  line-height: 1.6;
  color: var(--text-secondary);
}
.ai-comment strong {
  color: var(--text-brand);
}

.footer-actions {
  margin-top: 14px;
  display: flex;
  gap: 10px;
}

.improve-btn {
  background: var(--gradient-brand) !important;
  border: none !important;
  border-radius: 10px !important;
  font-weight: 600 !important;
  font-size: 13px !important;
  box-shadow: 0 4px 14px rgba(99,102,241,0.3) !important;
  transition: all 0.3s var(--ease-out-expo) !important;
}

.improve-btn:hover {
  transform: translateY(-2px) !important;
  box-shadow: 0 8px 24px rgba(99,102,241,0.45) !important;
}
</style>
