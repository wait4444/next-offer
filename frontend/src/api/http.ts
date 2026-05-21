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

// 响应拦截器 - 统一错误处理
http.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.message === 'Network Error' || error.code === 'ERR_NETWORK') {
      message.error('网络连接失败或后端服务无响应，请检查服务是否正常启动')
      return Promise.reject(error)
    }

    const status = error.response?.status
    const msg = error.response?.data?.detail || '请求失败'
    
    if (status === 401) {
      localStorage.removeItem('access_token')
      window.location.href = '/login'
      message.error('登录已过期，请重新登录')
    } else if (status === 422) {
      message.error('请求参数错误')
    } else if (status === 500) {
      message.error('服务器内部错误，请稍后重试或联系管理员')
    } else {
      message.error(msg)
    }
    return Promise.reject(error)
  }
)

export default http
