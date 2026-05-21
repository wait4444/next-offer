<template>
  <div class="login-page">
    <!-- 动态渐变光斑 -->
    <div class="bg-orbs">
      <div class="orb orb-1" />
      <div class="orb orb-2" />
      <div class="orb orb-3" />
      <div class="orb orb-4" />
    </div>

    <!-- 浮动粒子 -->
    <div class="particles">
      <div v-for="i in 30" :key="i" class="particle" :style="particleStyle(i)" />
    </div>

    <div class="login-card animated-border">
      <!-- Logo区 -->
      <div class="logo-area">
        <div class="logo-icon">
          <svg viewBox="0 0 64 64" fill="none">
            <circle cx="32" cy="32" r="28" fill="url(#g1)" opacity="0.9"/>
            <path d="M20 26h24M20 32h18M20 38h22" stroke="white" stroke-width="2.5" stroke-linecap="round"/>
            <circle cx="44" cy="44" r="8" fill="url(#g2)"/>
            <path d="M41 44l2 2 4-4" stroke="white" stroke-width="2" stroke-linecap="round"/>
            <defs>
              <linearGradient id="g1" x1="4" y1="4" x2="60" y2="60" gradientUnits="userSpaceOnUse">
                <stop stop-color="#6366F1"/>
                <stop offset="1" stop-color="#8B5CF6"/>
              </linearGradient>
              <linearGradient id="g2" x1="36" y1="36" x2="52" y2="52" gradientUnits="userSpaceOnUse">
                <stop stop-color="#10B981"/>
                <stop offset="1" stop-color="#059669"/>
              </linearGradient>
            </defs>
          </svg>
        </div>
        <h1 class="brand-name">智能面试助手</h1>
        <p class="brand-sub">AI 驱动 · 助你赢得心仪 offer</p>
      </div>

      <!-- Tab切换 -->
      <div class="tab-bar">
        <button :class="['tab-btn', { active: mode === 'login' }]" @click="mode = 'login'">登录</button>
        <button :class="['tab-btn', { active: mode === 'register' }]" @click="mode = 'register'">注册</button>
        <div class="tab-indicator" :style="{ transform: mode === 'login' ? 'translateX(0)' : 'translateX(100%)' }" />
      </div>

      <!-- 角色选择 -->
      <div v-if="mode === 'login'" class="role-switcher">
        <div
          :class="['role-item', { active: role === 'user' }]"
          @click="role = 'user'"
        >
          <UserOutlined /> 普通用户
        </div>
        <div
          :class="['role-item', { active: role === 'admin' }]"
          @click="role = 'admin'"
        >
          <SafetyCertificateOutlined /> 管理员
        </div>
      </div>

      <!-- 登录表单 -->
      <a-form v-if="mode === 'login'" layout="vertical" :model="loginForm" @finish="handleLogin">
        <a-form-item name="username" :rules="[{ required: true, message: '请输入用户名' }]">
          <a-input
            v-model:value="loginForm.username"
            size="large"
            placeholder="用户名"
            class="custom-input"
          >
            <template #prefix><UserOutlined class="input-icon" /></template>
          </a-input>
        </a-form-item>
        <a-form-item name="password" :rules="[{ required: true, message: '请输入密码' }]">
          <a-input-password
            v-model:value="loginForm.password"
            size="large"
            placeholder="密码"
            class="custom-input"
          >
            <template #prefix><LockOutlined class="input-icon" /></template>
          </a-input-password>
        </a-form-item>
        <a-button
          type="primary"
          html-type="submit"
          size="large"
          block
          :loading="auth.loading"
          class="submit-btn"
        >
          {{ auth.loading ? (role === 'admin' ? '管理后台进入中...' : '登录中...') : (role === 'admin' ? '进入管理后台' : '立即登录') }}
        </a-button>
      </a-form>

      <!-- 注册表单 -->
      <a-form v-else layout="vertical" :model="regForm" @finish="handleRegister">
        <a-form-item name="username" :rules="[{ required: true, min: 3, message: '用户名至少3位' }]">
          <a-input v-model:value="regForm.username" size="large" placeholder="用户名" class="custom-input">
            <template #prefix><UserOutlined class="input-icon" /></template>
          </a-input>
        </a-form-item>
        <a-form-item name="email" :rules="[{ required: true, type: 'email', message: '请输入有效邮箱' }]">
          <a-input v-model:value="regForm.email" size="large" placeholder="邮箱" class="custom-input">
            <template #prefix><MailOutlined class="input-icon" /></template>
          </a-input>
        </a-form-item>
        <a-form-item name="password" :rules="[{ required: true, min: 6, message: '密码至少6位' }]">
          <a-input-password v-model:value="regForm.password" size="large" placeholder="密码" class="custom-input">
            <template #prefix><LockOutlined class="input-icon" /></template>
          </a-input-password>
        </a-form-item>
        <a-button
          type="primary"
          html-type="submit"
          size="large"
          block
          :loading="regLoading"
          class="submit-btn"
        >
          {{ regLoading ? '注册中...' : '创建账号' }}
        </a-button>
      </a-form>

      <!-- 功能亮点 -->
      <div class="features">
        <div class="feature-item" v-for="f in features" :key="f.label">
          <span class="feature-icon">{{ f.icon }}</span>
          <span>{{ f.label }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import { UserOutlined, LockOutlined, MailOutlined, SafetyCertificateOutlined } from '@ant-design/icons-vue'
import { useAuthStore } from '../stores'
import { authApi } from '../api'

const router = useRouter()
const auth = useAuthStore()
const mode = ref<'login' | 'register'>('login')
const role = ref<'user' | 'admin'>('user')

const loginForm = reactive({ username: '', password: '' })
const regForm = reactive({ username: '', email: '', password: '' })
const regLoading = ref(false)

const features = [
  { icon: '📄', label: '简历评估' },
  { icon: '🎤', label: '录音分析' },
  { icon: '❓', label: '题目生成' },
  { icon: '✉️', label: '求职信' },
  { icon: '🗺️', label: '职业规划' },
]

function particleStyle(i: number) {
  const size = Math.random() * 4 + 2
  return {
    width: `${size}px`,
    height: `${size}px`,
    left: `${(i * 3.7 + Math.sin(i) * 20) % 100}%`,
    top: `${(i * 7.1) % 100}%`,
    animationDelay: `${(i * 0.4) % 4}s`,
    animationDuration: `${5 + (i % 6)}s`,
  }
}

async function handleLogin() {
  const res = await auth.login(loginForm.username, loginForm.password)
  if (res) {
    message.success(res.is_admin ? '管理员登录成功！' : '登录成功，欢迎回来！')
    if (res.is_admin) {
      router.push('/admin')
    } else {
      router.push('/')
    }
  }
}

async function handleRegister() {
  regLoading.value = true
  try {
    await authApi.register(regForm)
    message.success('注册成功，请登录')
    mode.value = 'login'
    loginForm.username = regForm.username
  } finally {
    regLoading.value = false
  }
}
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  background: var(--bg-deep);
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  font-family: 'Inter', 'PingFang SC', sans-serif;
}

/* ═══════════════ Animated Gradient Orbs ═══════════════ */
.bg-orbs {
  position: absolute;
  inset: 0;
  pointer-events: none;
  overflow: hidden;
}

.orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(100px);
  opacity: 0.45;
  animation-timing-function: ease-in-out;
  animation-iteration-count: infinite;
}

.orb-1 {
  width: 500px; height: 500px;
  background: radial-gradient(circle, rgba(99,102,241,0.5), transparent);
  top: -15%; left: -10%;
  animation: float-slow 8s alternate infinite, gradient-shift 6s infinite;
}
.orb-2 {
  width: 400px; height: 400px;
  background: radial-gradient(circle, rgba(139,92,246,0.4), transparent);
  bottom: -12%; right: -8%;
  animation: float-slow 10s alternate-reverse infinite;
  animation-delay: -2s;
}
.orb-3 {
  width: 350px; height: 350px;
  background: radial-gradient(circle, rgba(16,185,129,0.25), transparent);
  top: 50%; left: 60%;
  animation: float-slow 9s alternate infinite;
  animation-delay: -4s;
}
.orb-4 {
  width: 300px; height: 300px;
  background: radial-gradient(circle, rgba(99,102,241,0.3), transparent);
  bottom: 20%; left: 15%;
  animation: float-slow 11s alternate-reverse infinite;
  animation-delay: -1s;
}

/* ═══════════════ Particles ═══════════════ */
.particles {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.particle {
  position: absolute;
  border-radius: 50%;
  background: rgba(139, 92, 246, 0.5);
  animation: float linear infinite;
  box-shadow: 0 0 6px rgba(139,92,246,0.4);
}

/* ═══════════════ Login Card ═══════════════ */
.login-card {
  position: relative;
  z-index: 10;
  width: 420px;
  padding: 48px 40px;
  background: rgba(15,15,35,0.7);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  border-radius: 24px;
  box-shadow: 0 32px 64px rgba(0,0,0,0.5), 0 0 80px rgba(99,102,241,0.08);
  animation: scale-in 0.5s var(--ease-out-expo);
}

/* ═══════════════ Logo ═══════════════ */
.logo-area {
  text-align: center;
  margin-bottom: 32px;
}

.logo-icon svg {
  width: 64px;
  height: 64px;
  filter: drop-shadow(0 8px 24px rgba(99,102,241,0.5));
  animation: float-slow 6s ease-in-out infinite;
}

.brand-name {
  margin: 12px 0 4px;
  font-size: 24px;
  font-weight: 700;
  background: linear-gradient(135deg, #a5b4fc, #c4b5fd, #86efac);
  background-size: 200% 200%;
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  animation: gradient-shift 4s ease infinite;
}

.brand-sub {
  color: var(--text-muted);
  font-size: 13px;
  margin: 0;
}

/* ═══════════════ Tab ═══════════════ */
.tab-bar {
  display: flex;
  position: relative;
  background: rgba(255,255,255,0.04);
  border-radius: 12px;
  padding: 4px;
  margin-bottom: 20px;
  overflow: hidden;
}

.tab-indicator {
  position: absolute;
  width: calc(50% - 4px);
  top: 4px;
  bottom: 4px;
  left: 4px;
  background: var(--gradient-brand);
  border-radius: 9px;
  transition: transform 0.35s var(--ease-out-expo);
  pointer-events: none;
  box-shadow: 0 4px 12px rgba(99,102,241,0.4);
}

.tab-btn {
  flex: 1;
  padding: 10px;
  border: none;
  background: transparent;
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  border-radius: 9px;
  position: relative;
  z-index: 1;
  transition: color 0.3s;
}

.tab-btn.active { color: white; font-weight: 600; }

/* ═══════════════ Role Switcher ═══════════════ */
.role-switcher {
  display: flex;
  gap: 12px;
  margin-bottom: 24px;
}

.role-item {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 10px;
  border-radius: 10px;
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.08);
  color: var(--text-muted);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.3s var(--ease-out-expo);
}

.role-item:hover {
  background: rgba(255,255,255,0.05);
  color: var(--text-secondary);
}

.role-item.active {
  background: rgba(99,102,241,0.12);
  border-color: rgba(99,102,241,0.4);
  color: var(--text-brand);
  box-shadow: 0 0 16px rgba(99,102,241,0.1);
}

/* ═══════════════ Input ═══════════════ */
:deep(.custom-input) {
  background: rgba(255,255,255,0.05) !important;
  border: 1px solid rgba(255,255,255,0.1) !important;
  border-radius: 12px !important;
  color: white !important;
  transition: all 0.3s var(--ease-out-expo) !important;
}

:deep(.custom-input:hover) {
  border-color: rgba(99,102,241,0.3) !important;
  background: rgba(255,255,255,0.08) !important;
}

:deep(.custom-input:focus-within) {
  border-color: rgba(99,102,241,0.6) !important;
  background: rgba(255,255,255,0.1) !important;
  box-shadow: 0 0 0 3px rgba(99,102,241,0.15), 0 0 16px rgba(99,102,241,0.1) !important;
}

:deep(.custom-input .ant-input) {
  background: transparent !important;
  color: white !important;
}

:deep(.custom-input .ant-input::placeholder) {
  color: rgba(255,255,255,0.3) !important;
}

:deep(.custom-input.ant-input-affix-wrapper-disabled) {
  background: rgba(255,255,255,0.02) !important;
  opacity: 0.5;
}

.input-icon { color: rgba(255,255,255,0.35); }

/* ═══════════════ Submit Button ═══════════════ */
.submit-btn {
  background: var(--gradient-brand) !important;
  background-size: 200% 200% !important;
  border: none !important;
  border-radius: 12px !important;
  font-size: 15px !important;
  font-weight: 600 !important;
  height: 48px !important;
  box-shadow: 0 8px 24px rgba(99,102,241,0.4) !important;
  transition: all 0.3s var(--ease-out-expo) !important;
  margin-top: 8px;
  position: relative;
  overflow: hidden;
}

.submit-btn::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.08), transparent);
  animation: shimmer 2s infinite;
}

.submit-btn:hover {
  transform: translateY(-2px) !important;
  box-shadow: 0 12px 36px rgba(99,102,241,0.55) !important;
  background-position: right center !important;
}

.submit-btn:active {
  transform: translateY(0) !important;
}

/* ═══════════════ Features ═══════════════ */
.features {
  display: flex;
  justify-content: space-around;
  margin-top: 28px;
  padding-top: 20px;
  border-top: 1px solid rgba(255,255,255,0.06);
}

.feature-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  color: var(--text-muted);
  font-size: 11px;
  transition: all 0.3s;
  animation: fade-up 0.6s var(--ease-out-expo) backwards;
}
.feature-item:nth-child(1) { animation-delay: 0.1s; }
.feature-item:nth-child(2) { animation-delay: 0.2s; }
.feature-item:nth-child(3) { animation-delay: 0.3s; }
.feature-item:nth-child(4) { animation-delay: 0.4s; }
.feature-item:nth-child(5) { animation-delay: 0.5s; }

.feature-item:hover {
  color: var(--text-brand);
  transform: translateY(-2px);
}

.feature-icon {
  font-size: 20px;
  transition: transform 0.3s var(--ease-out-back);
}
.feature-item:hover .feature-icon {
  transform: scale(1.2);
}

:deep(.ant-form-item-label label) { color: rgba(255,255,255,0.65) !important; }
:deep(.ant-form-item-explain-error) { color: #f87171 !important; }
</style>
