<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppLayout from '@/components/AppLayout.vue'
import { fetchAllRegistryUsers } from '@/api/auth'
import {
  createProject,
  deleteProject,
  fetchProjects,
  joinProject,
  removeProjectManager,
  removeProjectMember,
  updateProject,
  type ProjectWritePayload
} from '@/api/project'
import { useAuthStore } from '@/stores/auth'
import type { ProjectItem, UserInfo } from '@/types'

const authStore = useAuthStore()
const projects = ref<ProjectItem[]>([])
const users = ref<UserInfo[]>([])
const loading = ref(false)
const showDialog = ref(false)
const editingId = ref<string | null>(null)
const form = reactive({
  name: '',
  description: '',
  manager_ids: [] as string[]
})

const dialogTitle = computed(() => (editingId.value ? '编辑项目' : '添加项目'))

function resetForm() {
  form.name = ''
  form.description = ''
  form.manager_ids = []
}

async function loadData() {
  loading.value = true
  try {
    projects.value = await fetchProjects()
    if (authStore.isAdmin) {
      users.value = await fetchAllRegistryUsers()
    } else {
      users.value = []
    }
  } finally {
    loading.value = false
  }
}

async function openCreate() {
  editingId.value = null
  resetForm()
  if (authStore.isAdmin) {
    users.value = await fetchAllRegistryUsers()
  }
  showDialog.value = true
}

async function openEdit(row: ProjectItem) {
  editingId.value = row.id
  form.name = row.name
  form.description = row.description
  form.manager_ids = row.manager_ids?.length ? [...row.manager_ids] : (row.manager_id ? [row.manager_id] : [])
  if (authStore.isAdmin) {
    users.value = await fetchAllRegistryUsers()
  }
  showDialog.value = true
}

function formPayload(): ProjectWritePayload {
  return {
    name: form.name.trim(),
    description: form.description.trim(),
    manager_ids: [...form.manager_ids]
  }
}

async function onSaveProject() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写项目名称')
    return
  }
  if (!form.manager_ids.length) {
    ElMessage.warning('请至少选择一个项目负责人')
    return
  }
  const payload = formPayload()
  if (editingId.value) {
    await updateProject(editingId.value, payload)
    ElMessage.success('项目已更新')
  } else {
    await createProject(payload)
    ElMessage.success('项目创建成功')
  }
  showDialog.value = false
  editingId.value = null
  resetForm()
  await loadData()
}

async function onDelete(row: ProjectItem) {
  await ElMessageBox.confirm(`确认删除项目「${row.name}」？相关任务将一并删除。`, '提示', { type: 'warning' })
  await deleteProject(row.id)
  ElMessage.success('已删除')
  await loadData()
}

async function onJoin(projectId: string) {
  await joinProject(projectId)
  ElMessage.success('已加入项目')
  await loadData()
}

async function onRemoveManager(row: ProjectItem, userId: string) {
  if (!userId) return
  const managerName = row.manager_names[row.manager_ids.indexOf(userId)] || userId
  await ElMessageBox.confirm(`确认移除负责人「${managerName}」？`, '提示', { type: 'warning' })
  await removeProjectManager(row.id, userId)
  ElMessage.success('负责人已移除')
  await loadData()
}

async function onRemoveMember(row: ProjectItem, userId: string) {
  const memberName = row.member_names[row.member_ids.indexOf(userId)] || userId
  await ElMessageBox.confirm(`确认移除成员「${memberName}」？`, '提示', { type: 'warning' })
  await removeProjectMember(row.id, userId)
  ElMessage.success('成员已移除')
  await loadData()
}

function onDialogClosed() {
  editingId.value = null
  resetForm()
}

onMounted(loadData)
</script>

<template>
  <AppLayout>
    <el-button v-if="authStore.isAdmin" type="primary" style="margin-bottom: 12px" @click="openCreate">
      添加项目
    </el-button>
    <el-table :data="projects" border v-loading="loading">
      <el-table-column prop="name" label="项目名称" min-width="180" />
      <el-table-column prop="description" label="描述" min-width="220" />
      <el-table-column label="负责人" min-width="220">
        <template #default="{ row }">
          <el-space wrap>
            <el-tag
              v-for="(name, idx) in (row.manager_names?.length ? row.manager_names : [row.manager_name])"
              :key="`${row.id}-m-${(row.manager_ids?.length ? row.manager_ids[idx] : row.manager_id) || idx}`"
              size="small"
            >
              {{ name }}
            </el-tag>
          </el-space>
        </template>
      </el-table-column>
      <el-table-column label="成员" min-width="220">
        <template #default="{ row }">
          <el-space wrap>
            <el-tag
              v-for="(name, idx) in row.member_names"
              :key="`${row.id}-u-${row.member_ids[idx]}`"
              size="small"
            >
              {{ name }}
            </el-tag>
          </el-space>
        </template>
      </el-table-column>
      <el-table-column label="操作" min-width="220" width="260">
        <template #default="{ row }">
          <el-space wrap>
            <template v-if="authStore.isAdmin">
              <el-button size="small" @click="openEdit(row)">编辑</el-button>
              <el-button size="small" type="danger" @click="onDelete(row)">删除</el-button>
            </template>
            <el-dropdown v-if="authStore.isAdmin && (row.manager_ids?.length || row.manager_id)" trigger="click">
              <el-button size="small">移除负责人</el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item
                    v-for="(managerName, idx) in (row.manager_names?.length ? row.manager_names : [row.manager_name])"
                    :key="`${row.id}-rm-${(row.manager_ids?.length ? row.manager_ids[idx] : row.manager_id) || idx}`"
                    @click="onRemoveManager(row, (row.manager_ids?.length ? row.manager_ids[idx] : row.manager_id) || '')"
                  >
                    {{ managerName }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <el-dropdown
              v-if="authStore.isAdmin && row.member_ids.length"
              trigger="click"
            >
              <el-button size="small">移除成员</el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item
                    v-for="(memberName, idx) in row.member_names"
                    :key="`${row.id}-ru-${row.member_ids[idx]}`"
                    @click="onRemoveMember(row, row.member_ids[idx])"
                  >
                    {{ memberName }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
            <el-button
              v-if="authStore.user && !row.member_ids.includes(authStore.user.id)"
              size="small"
              @click="onJoin(row.id)"
            >
              加入
            </el-button>
            <el-tag
              v-else-if="authStore.user && row.member_ids.includes(authStore.user.id)"
              type="success"
              size="small"
            >
              已加入
            </el-tag>
          </el-space>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showDialog" :title="dialogTitle" width="480px" @closed="onDialogClosed">
      <el-form label-width="90px">
        <el-form-item label="项目名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="描述"><el-input v-model="form.description" type="textarea" /></el-form-item>
        <el-form-item label="项目管理人">
          <el-select
            v-model="form.manager_ids"
            multiple
            filterable
            clearable
            placeholder="从全部注册用户中选择"
            style="width: 100%"
          >
            <el-option
              v-for="u in users"
              :key="u.id"
              :label="u.full_name"
              :value="u.id"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" @click="onSaveProject">{{ editingId ? '保存' : '创建' }}</el-button>
      </template>
    </el-dialog>
  </AppLayout>
</template>
