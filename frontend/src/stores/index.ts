import { defineStore } from 'pinia'
import { ref } from 'vue'
import { authApi } from '../api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem('access_token') || '')
  const refreshToken = ref<string>(localStorage.getItem('refresh_token') || '')
  const user = ref<any>(null)
  const loading = ref(false)

  async function login(username: string, password: string) {
    loading.value = true
    try {
      const res = await authApi.login({ username, password })
      token.value = res.access_token
      refreshToken.value = res.refresh_token || ''
      localStorage.setItem('access_token', res.access_token)
      if (res.refresh_token) localStorage.setItem('refresh_token', res.refresh_token)
      user.value = { username: res.username, user_id: res.user_id, is_admin: res.is_admin }
      await fetchMe()
      return res
    } finally {
      loading.value = false
    }
  }

  async function fetchMe() {
    if (!token.value) return
    try {
      user.value = await authApi.me()
    } catch {
      logout()
    }
  }

  function logout() {
    token.value = ''
    refreshToken.value = ''
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  return { token, refreshToken, user, loading, login, logout, fetchMe }
})

export const useChatStore = defineStore('chat', () => {
  const sessions = ref<any[]>([])
  const currentSession = ref<any>(null)
  const messages = ref<any[]>([])
  const uploading = ref(false)
  const uploadedFile = ref<any>(null)

  return { sessions, currentSession, messages, uploading, uploadedFile }
})
