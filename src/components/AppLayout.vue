<script setup lang="ts">
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const activeMenu = computed(() => route.path)

function roleLabel(role?: string) {
  if (role === 'admin') return '管理员'
  if (role === 'project_manager') return '负责人'
  if (role === 'user') return '成员'
  return role || '-'
}

function logout() {
  authStore.logout()
  router.push('/login')
}
</script>

<template>
  <el-container class="app-shell">
    <el-aside width="220px" class="app-aside">
      <div class="logo">Project Manager</div>
      <el-menu :default-active="activeMenu" router>
        <el-menu-item v-if="!authStore.isAdmin" index="/dashboard">仪表盘</el-menu-item>
        <el-menu-item v-if="!authStore.isAdmin" index="/my-tasks">我的任务</el-menu-item>
        <el-menu-item v-if="authStore.isManagerView" index="/task-summary">任务汇总</el-menu-item>
        <el-menu-item v-if="authStore.isManagerView" index="/completed">已完成任务</el-menu-item>
        <el-menu-item
          v-if="authStore.isProjectManager && !authStore.isAdmin"
          index="/team-workload"
        >
          负载
        </el-menu-item>
        <el-menu-item index="/projects">项目列表</el-menu-item>
        <el-menu-item v-if="authStore.isAdmin" index="/users">账户管理</el-menu-item>
        <el-menu-item v-if="authStore.isAdmin" index="/audit-logs">操作日志</el-menu-item>
        <el-menu-item v-if="authStore.isManagerView && !authStore.isAdmin" index="/gantt">甘特图</el-menu-item>
        <el-menu-item v-if="!authStore.isAdmin" index="/calendar">占用日历</el-menu-item>
        <el-menu-item v-if="authStore.isManagerView" index="/scores">统计</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div>{{ authStore.user?.full_name }}（{{ roleLabel(authStore.user?.role) }}）</div>
        <el-button type="danger" plain @click="logout">退出登录</el-button>
      </el-header>
      <el-main>
        <slot />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
}
.app-aside {
  border-right: 1px solid #e5e7eb;
  background: #fff;
}
.logo {
  height: 60px;
  line-height: 60px;
  font-weight: 700;
  text-align: center;
  border-bottom: 1px solid #e5e7eb;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #e5e7eb;
  background: #fff;
}
</style>
