<script setup lang="ts">
import { onMounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { useAuthStore } from '@/stores/auth'
import { changePasswordByCredential, register } from '@/api/auth'

const router = useRouter()
const authStore = useAuthStore()
const LAST_LOGIN_KEY = 'last_login_credentials'

const form = reactive({
  username: '',
  password: ''
})
const registerForm = reactive({
  username: '',
  full_name: '',
  password: ''
})
const changePasswordForm = reactive({
  username: '',
  old_password: '',
  new_password: ''
})

async function submit() {
  try {
    await authStore.doLogin(form)
    localStorage.setItem(LAST_LOGIN_KEY, JSON.stringify({ username: form.username, password: form.password }))
    router.push('/dashboard')
    ElMessage.success('登录成功')
  } catch (error) {
    if (axios.isAxiosError(error)) {
      const detail = error.response?.data?.detail
      ElMessage.error(detail || '登录失败，请确认后端服务已启动')
      return
    }
    ElMessage.error('登录失败，请检查用户名和密码')
  }
}

async function submitRegister() {
  try {
    await register(registerForm)
    ElMessage.success('注册成功，请登录')
    form.username = registerForm.username
    form.password = registerForm.password
    registerForm.username = ''
    registerForm.full_name = ''
    registerForm.password = ''
  } catch (error) {
    if (axios.isAxiosError(error)) {
      ElMessage.error(error.response?.data?.detail || '注册失败')
      return
    }
    ElMessage.error('注册失败')
  }
}

async function submitChangePassword() {
  try {
    await changePasswordByCredential(changePasswordForm)
    ElMessage.success('密码修改成功，请使用新密码登录')
    form.username = changePasswordForm.username
    form.password = changePasswordForm.new_password
    changePasswordForm.username = ''
    changePasswordForm.old_password = ''
    changePasswordForm.new_password = ''
  } catch (error) {
    if (axios.isAxiosError(error)) {
      ElMessage.error(error.response?.data?.detail || '修改密码失败')
      return
    }
    ElMessage.error('修改密码失败')
  }
}

onMounted(() => {
  try {
    const raw = localStorage.getItem(LAST_LOGIN_KEY)
    if (!raw) return
    const parsed = JSON.parse(raw) as { username?: string; password?: string }
    form.username = parsed.username || ''
    form.password = parsed.password || ''
  } catch {
    form.username = ''
    form.password = ''
  }
})
</script>

<template>
  <div class="login-page">
    <el-card class="login-card">
      <h2>项目管理系统登录</h2>
      <el-tabs>
        <el-tab-pane label="登录">
          <el-form label-width="70px">
            <el-form-item label="账号">
              <el-input v-model="form.username" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="form.password" type="password" show-password @keyup.enter="submit" />
            </el-form-item>
            <el-button type="primary" style="width: 100%" @click="submit">登录</el-button>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="注册">
          <el-form label-width="70px">
            <el-form-item label="账号">
              <el-input v-model="registerForm.username" />
            </el-form-item>
            <el-form-item label="姓名">
              <el-input v-model="registerForm.full_name" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="registerForm.password" type="password" show-password />
            </el-form-item>
            <el-button type="success" style="width: 100%" @click="submitRegister">注册</el-button>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="修改密码">
          <el-form label-width="90px">
            <el-form-item label="账号">
              <el-input v-model="changePasswordForm.username" />
            </el-form-item>
            <el-form-item label="旧密码">
              <el-input v-model="changePasswordForm.old_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="新密码">
              <el-input
                v-model="changePasswordForm.new_password"
                type="password"
                show-password
                @keyup.enter="submitChangePassword"
              />
            </el-form-item>
            <el-button type="warning" style="width: 100%" @click="submitChangePassword">修改密码</el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f3f4f6;
}
.login-card {
  width: 400px;
}
</style>
