import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { login, type LoginPayload } from '@/api/auth'
import { clearAuthSession, getAuthToken, getAuthUserJson, setAuthSession } from '@/lib/authStorage'
import type { UserInfo } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getAuthToken())
  const user = ref<UserInfo | null>(
    getAuthUserJson() ? JSON.parse(getAuthUserJson() as string) : null
  )

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => user.value?.role === 'admin')
  const isProjectManager = computed(() => user.value?.role === 'project_manager')
  const isManagerView = computed(() => isAdmin.value || isProjectManager.value)

  async function doLogin(payload: LoginPayload) {
    const result = await login(payload)
    token.value = result.access_token
    user.value = result.user
    setAuthSession(result.access_token, JSON.stringify(result.user))
  }

  function logout() {
    token.value = ''
    user.value = null
    clearAuthSession()
  }

  function updateCurrentUserName(fullName: string) {
    if (!user.value) return
    user.value = { ...user.value, full_name: fullName }
    setAuthSession(token.value, JSON.stringify(user.value))
  }

  return { token, user, isLoggedIn, isAdmin, isProjectManager, isManagerView, doLogin, logout, updateCurrentUserName }
})
