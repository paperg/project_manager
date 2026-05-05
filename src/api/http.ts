import axios from 'axios'
import { ElMessage } from 'element-plus'
import { getAuthToken } from '@/lib/authStorage'

const http = axios.create({
  // Use Vite proxy in development to avoid CORS/proxy issues.
  baseURL: '/api/v1',
  timeout: 10000
})

http.interceptors.request.use((config) => {
  const token = getAuthToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  (error) => {
    const detail = error?.response?.data?.detail
    const message =
      (typeof detail === 'string' && detail) ||
      (Array.isArray(detail) && detail.length && detail[0]?.msg) ||
      '请求失败，请稍后重试'
    ElMessage.error(message)
    return Promise.reject(error)
  }
)

export default http
