import http from './http'

// ========== Auth API ==========
export const authApi = {
  login: (data: { username: string; password: string }) =>
    http.post<any, any>('/api/v1/auth/login', data),

  register: (data: { username: string; email: string; password: string }) =>
    http.post<any, any>('/api/v1/auth/register', data),

  me: () => http.get<any, any>('/api/v1/auth/me'),
}

// ========== Session API ==========
export const sessionApi = {
  list: () => http.get<any, any[]>('/api/v1/sessions/'),

  create: (title?: string) =>
    http.post<any, any>('/api/v1/sessions/', { title: title || '新对话' }),

  messages: (sessionId: string) =>
    http.get<any, any[]>(`/api/v1/sessions/${sessionId}/messages`),

  delete: (sessionId: string) =>
    http.delete(`/api/v1/sessions/${sessionId}`),

  update: (sessionId: string, data: { title?: string; is_pinned?: boolean }) =>
    http.patch<any, any>(`/api/v1/sessions/${sessionId}`, data),

  stats: () => http.get<any, { total_sessions: number; total_messages: number; active_days: number }>('/api/v1/sessions/stats'),
  
  suggestScenarios: (skill: string, level: string, webSearch: boolean) =>
    http.post<any, { scenarios: string[] }>('/api/v1/chat/suggest-scenarios', { skill, level, web_search: webSearch }),
}

// ========== File API ==========
export const fileApi = {
  upload: (file: File, sessionId: string, onProgress?: (percent: number) => void) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.post<any, any>(`/api/v1/files/upload?session_id=${sessionId}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (e) => {
        if (onProgress && e.total) {
          onProgress(Math.round((e.loaded / e.total) * 100))
        }
      },
    })
  },

  getUrl: (fileId: string) => http.get<any, { url: string }>(`/api/v1/files/${fileId}/url`),
}

// ========== Resume Portfolio API ==========
export const resumeApi = {
  list: () => http.get<any, any[]>('/api/v1/resumes/'),

  create: (title: string, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.post<any, any>(`/api/v1/resumes/?title=${encodeURIComponent(title)}`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  get: (id: string) => http.get<any, any>(`/api/v1/resumes/${id}`),

  createSession: (resumeId: string, sessionType: string, title?: string) =>
    http.post<any, any>(`/api/v1/resumes/${resumeId}/sessions?session_type=${sessionType}${title ? `&title=${encodeURIComponent(title)}` : ''}`),

  updateFile: (id: string, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.patch<any, any>(`/api/v1/resumes/${id}/update-file`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  getContent: (id: string) => http.get<any, any>(`/api/v1/resumes/${id}/content`),

  updateContent: (id: string, data: { raw_text?: string; sections?: Record<string, string> }) =>
    http.patch<any, any>(`/api/v1/resumes/${id}/content`, data),

  delete: (id: string) => http.delete(`/api/v1/resumes/${id}`),
}

// ========== Admin API ==========
export const adminApi = {
  stats: () => http.get<any, any>('/api/v1/admin/stats'),
  users: (page = 1, search?: string) =>
    http.get<any, any>(`/api/v1/admin/users?page=${page}${search ? `&search=${search}` : ''}`),
  createUser: (data: { username: string; email: string; password: string; is_admin?: boolean }) =>
    http.post<any, any>('/api/v1/admin/users', data),
  updateUser: (id: string, data: any) => http.patch<any, any>(`/api/v1/admin/users/${id}`, data),
  resetPassword: (id: string, data: { new_password: string }) =>
    http.post<any, any>(`/api/v1/admin/users/${id}/reset-password`, data),
  deleteUser: (id: string) => http.delete(`/api/v1/admin/users/${id}`),
  llmProviders: () => http.get<any, any[]>('/api/v1/admin/llm-providers'),
  updateProvider: (id: string, data: any) => http.patch<any, any>(`/api/v1/admin/llm-providers/${id}`, data),
  reports: (params?: {
    page?: number; page_size?: number; report_type?: string; user_id?: string;
    score_min?: number; score_max?: number; is_flagged?: boolean;
    keyword?: string; date_from?: string; date_to?: string;
  }) => {
    const query = new URLSearchParams()
    if (params?.page) query.set('page', String(params.page))
    if (params?.page_size) query.set('page_size', String(params.page_size))
    if (params?.report_type) query.set('report_type', params.report_type)
    if (params?.user_id) query.set('user_id', params.user_id)
    if (params?.score_min !== undefined) query.set('score_min', String(params.score_min))
    if (params?.score_max !== undefined) query.set('score_max', String(params.score_max))
    if (params?.is_flagged !== undefined) query.set('is_flagged', String(params.is_flagged))
    if (params?.keyword) query.set('keyword', params.keyword)
    if (params?.date_from) query.set('date_from', params.date_from)
    if (params?.date_to) query.set('date_to', params.date_to)
    const qs = query.toString()
    return http.get<any, any>(`/api/v1/admin/reports${qs ? '?' + qs : ''}`)
  },
  reportDetail: (id: string) => http.get<any, any>(`/api/v1/admin/reports/${id}`),
  reportAnalytics: () => http.get<any, any>('/api/v1/admin/reports/analytics'),
  annotateReport: (id: string, data: { admin_notes?: string; is_flagged?: boolean; flagged_reason?: string }) =>
    http.patch<any, any>(`/api/v1/admin/reports/${id}/annotate`, data),
  deleteReport: (id: string) => http.delete(`/api/v1/admin/reports/${id}`),
  batchReports: (action: string, reportIds: string[]) =>
    http.post<any, any>(`/api/v1/admin/reports/batch?action=${action}`, reportIds),
  sessionDetail: (sessionId: string) => http.get<any, any>(`/api/v1/admin/sessions/${sessionId}/detail`),
  userReports: (userId: string, page = 1) =>
    http.get<any, any>(`/api/v1/admin/users/${userId}/reports?page=${page}`),
  // 题库管理
  questions: (page = 1, params?: { category?: string; sub_category?: string; difficulty?: number; search?: string }) => {
    let url = `/api/v1/admin/questions?page=${page}`
    if (params?.category) url += `&category=${encodeURIComponent(params.category)}`
    if (params?.sub_category) url += `&sub_category=${encodeURIComponent(params.sub_category)}`
    if (params?.difficulty) url += `&difficulty=${params.difficulty}`
    if (params?.search) url += `&search=${encodeURIComponent(params.search)}`
    return http.get<any, any>(url)
  },
  createQuestion: (data: any) => http.post<any, any>('/api/v1/admin/questions', data),
  updateQuestion: (id: string, data: any) => http.patch<any, any>(`/api/v1/admin/questions/${id}`, data),
  deleteQuestion: (id: string) => http.delete(`/api/v1/admin/questions/${id}`),
}

// ========== User Settings API ==========
export const settingsApi = {
  get: () => http.get<any, any>('/api/v1/settings/'),
  update: (data: any) => http.patch<any, any>('/api/v1/settings/', data),
  updateProfile: (data: any) => http.patch<any, any>('/api/v1/settings/profile', data),
  history: () => http.get<any, any[]>('/api/v1/settings/history'),
}

// ========== Audio API ==========
export const audioApi = {
  transcribe: (file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.post<any, { text: string; rms_db?: number; hint?: string }>('/api/v1/audio/transcribe', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}

// ========== WebSocket Chat ==========
export function createChatWS(sessionId: string, token: string): WebSocket {
  const wsBase = (import.meta.env.VITE_API_URL || 'http://localhost:8000')
    .replace('http://', 'ws://')
    .replace('https://', 'wss://')
  return new WebSocket(`${wsBase}/api/v1/ws/chat/${sessionId}?token=${token}`)
}
