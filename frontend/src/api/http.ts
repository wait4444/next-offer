import axios from 'axios'
import type { AxiosInstance } from 'axios'
import { message } from 'ant-design-vue'

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const http: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 60000,
})

// 请求拦截器 - 自动注入 Token
http.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token')
    if (token) {
      config.headers['Authorization'] = `Bearer ${token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// 是否正在刷新 token
let isRefreshing = false
let failedQueue: Array<{ resolve: Function; reject: Function }> = []

function processQueue(error: any, token: string | null) {
  failedQueue.forEach(({ resolve, reject }) => {
    error ? reject(error) : resolve(token)
  })
  failedQueue = []
}

// 响应拦截器 - 统一错误处理 + Token 自动刷新
http.interceptors.response.use(
  (response) => response.data,
  async (error) => {
    if (error.message === 'Network Error' || error.code === 'ERR_NETWORK') {
      message.error('网络连接失败，请检查服务是否正常启动')
      return Promise.reject(error)
    }

    const status = error.response?.status
    const originalRequest = error.config

    // Token 过期时尝试自动刷新
    if (status === 401 && !originalRequest._retry) {
      const refreshTokenStr = localStorage.getItem('refresh_token')
      if (refreshTokenStr) {
        if (isRefreshing) {
          return new Promise((resolve, reject) => {
            failedQueue.push({ resolve, reject })
          }).then((token) => {
            originalRequest.headers['Authorization'] = `Bearer ${token}`
            return http(originalRequest)
          })
        }

        originalRequest._retry = true
        isRefreshing = true

        try {
          const res = await axios.post(`${BASE_URL}/api/v1/auth/refresh`, {
            refresh_token: refreshTokenStr,
          })
          const newToken = res.data.access_token
          localStorage.setItem('access_token', newToken)
          if (res.data.refresh_token) {
            localStorage.setItem('refresh_token', res.data.refresh_token)
          }
          processQueue(null, newToken)
          originalRequest.headers['Authorization'] = `Bearer ${newToken}`
          return http(originalRequest)
        } catch (refreshError) {
          processQueue(refreshError, null)
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')
          window.location.href = '/login'
          message.error('登录已过期，请重新登录')
          return Promise.reject(refreshError)
        } finally {
          isRefreshing = false
        }
      } else {
        localStorage.removeItem('access_token')
        window.location.href = '/login'
        message.error('登录已过期，请重新登录')
      }
    } else if (status === 422) {
      message.error('请求参数错误')
    } else if (status === 500) {
      message.error('服务器内部错误')
    } else if (status !== 401) {
      message.error(error.response?.data?.detail || '请求失败')
    }
    return Promise.reject(error)
  }
)

export default http

