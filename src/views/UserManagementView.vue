<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppLayout from '@/components/AppLayout.vue'
import { deleteUser, fetchUsers, register, resetUserPassword, updateUserName } from '@/api/auth'
import { useAuthStore } from '@/stores/auth'
import type { UserInfo } from '@/types'

const authStore = useAuthStore()
const users = ref<UserInfo[]>([])
const loading = ref(false)
const showCreate = ref(false)
const form = reactive({
  username: '',
  full_name: '',
  password: ''
})

function roleLabel(role: string) {
  if (role === 'admin') return '管理员'
  if (role === 'project_manager') return '负责人'
  if (role === 'user') return '成员'
  return role
}

async function loadUsers() {
  loading.value = true
  try {
    users.value = await fetchUsers()
  } finally {
    loading.value = false
  }
}

async function createUser() {
  await register({ ...form })
  ElMessage.success('账户创建成功')
  showCreate.value = false
  form.username = ''
  form.full_name = ''
  form.password = ''
  await loadUsers()
}

async function onDelete(user: UserInfo) {
  await ElMessageBox.confirm(`确认删除 ${user.full_name}？`, '提示', { type: 'warning' })
  await deleteUser(user.id)
  ElMessage.success('账户删除成功')
  await loadUsers()
}

async function onResetPassword(user: UserInfo) {
  const { value } = await ElMessageBox.prompt(`请输入 ${user.full_name} 的新密码`, '重置密码', {
    inputType: 'password'
  })
  await resetUserPassword(user.id, value)
  ElMessage.success('密码已更新')
}

async function onUpdateName(user: UserInfo) {
  const { value } = await ElMessageBox.prompt(`请输入 ${user.full_name} 的新姓名`, '修改姓名', {
    inputValue: user.full_name
  })
  const fullName = String(value || '').trim()
  if (!fullName) {
    ElMessage.warning('姓名不能为空')
    return
  }
  await updateUserName(user.id, fullName)
  if (user.id === authStore.user?.id) {
    authStore.updateCurrentUserName(fullName)
  }
  ElMessage.success('姓名已更新')
  await loadUsers()
}

onMounted(loadUsers)
</script>

<template>
  <AppLayout>
    <el-alert v-if="!authStore.isAdmin" title="仅管理员可访问" type="warning" :closable="false" />
    <template v-else>
      <el-button type="primary" style="margin-bottom: 12px" @click="showCreate = true">添加账户</el-button>
      <el-table :data="users" border v-loading="loading">
        <el-table-column prop="full_name" label="姓名" width="180" />
        <el-table-column label="角色" width="120">
          <template #default="{ row }">
            {{ roleLabel(row.role) }}
          </template>
        </el-table-column>
        <el-table-column prop="total_score" label="总积分" width="120" />
        <el-table-column label="操作" width="300">
          <template #default="{ row }">
            <el-button size="small" @click="onUpdateName(row)">修改姓名</el-button>
            <el-button size="small" @click="onResetPassword(row)">修改密码</el-button>
            <el-button
              size="small"
              type="danger"
              :disabled="row.id === authStore.user?.id"
              @click="onDelete(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </template>

    <el-dialog v-model="showCreate" title="添加账户" width="420px">
      <el-form label-width="80px">
        <el-form-item label="账号"><el-input v-model="form.username" /></el-form-item>
        <el-form-item label="姓名"><el-input v-model="form.full_name" /></el-form-item>
        <el-form-item label="密码"><el-input v-model="form.password" type="password" show-password /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" @click="createUser">创建</el-button>
      </template>
    </el-dialog>
  </AppLayout>
</template>
