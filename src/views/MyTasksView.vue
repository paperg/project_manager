<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppLayout from '@/components/AppLayout.vue'
import TaskFormDialog from '@/components/TaskFormDialog.vue'
import TaskTable from '@/components/TaskTable.vue'
import { fetchUsers } from '@/api/auth'
import { fetchProjects } from '@/api/project'
import { useTaskStore } from '@/stores/task'
import { useAuthStore } from '@/stores/auth'
import type { ProjectItem, TaskItem, UserInfo } from '@/types'

const taskStore = useTaskStore()
const authStore = useAuthStore()
const users = ref<UserInfo[]>([])
const projects = ref<ProjectItem[]>([])
const showDialog = ref(false)
const currentTask = ref<TaskItem | null>(null)
const exporting = ref(false)

async function loadData() {
  // "我的任务" always lists tasks owned by the current user (members and project managers alike).
  await taskStore.loadMyTasks()
}

async function loadMeta() {
  projects.value = await fetchProjects()
  if (authStore.isManagerView) {
    users.value = await fetchUsers()
  }
}

function openCreate() {
  if (!projects.value.length) {
    ElMessage.warning('请先加入项目后再新建任务')
    return
  }
  currentTask.value = null
  showDialog.value = true
}

function openEdit(task: TaskItem) {
  currentTask.value = task
  showDialog.value = true
}

async function saveTask(payload: Partial<TaskItem>) {
  if (!payload.project_id) {
    ElMessage.warning('请选择项目')
    return
  }
  if (currentTask.value) {
    await taskStore.editTask(currentTask.value.id, payload)
    ElMessage.success('任务更新成功')
  } else {
    await taskStore.addTask(payload)
    ElMessage.success('任务创建成功')
  }
  await loadData()
}

async function removeTask(taskId: string) {
  await ElMessageBox.confirm('确认删除该任务？', '提示', { type: 'warning' })
  await taskStore.removeTask(taskId)
  ElMessage.success('删除成功')
  await loadData()
}

async function exportExcel() {
  if (!taskStore.tasks.length) {
    ElMessage.warning('暂无数据可导出')
    return
  }
  exporting.value = true
  try {
    const { exportMyTasksExcel } = await import('@/lib/taskExcelExport')
    await exportMyTasksExcel({ tasks: taskStore.tasks })
    ElMessage.success('已导出 Excel')
  } finally {
    exporting.value = false
  }
}

function importCsv(file: File) {
  const reader = new FileReader()
  reader.onload = async () => {
    const text = String(reader.result || '')
    const lines = text.split('\n').filter(Boolean)
    const dataLines = lines.slice(1)
    for (const line of dataLines) {
      const [_, title, status, priority, progress] = line.split(',')
      if (!title) continue
      const rawStatus = (status || 'todo').toString().trim().toLowerCase()
      const normalizedStatus =
        rawStatus === 'on-going' ||
        rawStatus === 'on_going' ||
        rawStatus === 'ongoing' ||
        rawStatus === 'in_progress'
          ? 'in_progress'
          : rawStatus || 'todo'
      const rawPriority = (priority || 'medium').toString().trim().toLowerCase()
      await taskStore.addTask({
        title,
        description: '',
        main_task: '',
        module: '',
        status: normalizedStatus as TaskItem['status'],
        priority: (rawPriority || 'medium') as TaskItem['priority'],
        progress: Number(progress || 0),
        project_id: projects.value[0]?.id || null
      })
    }
    ElMessage.success('CSV 导入完成')
    await loadData()
  }
  reader.readAsText(file)
  return false
}

onMounted(async () => {
  await Promise.all([loadData(), loadMeta()])
})
</script>

<template>
  <AppLayout>
    <el-space style="margin-bottom: 12px">
      <el-button type="primary" :disabled="projects.length === 0" @click="openCreate">新建任务</el-button>
      <el-button :loading="exporting" @click="exportExcel">导出 Excel</el-button>
      <el-upload :auto-upload="false" :show-file-list="false" :before-upload="importCsv">
        <el-button>导入 CSV</el-button>
      </el-upload>
    </el-space>

    <TaskTable
      :tasks="taskStore.tasks"
      :loading="taskStore.loading"
      show-description
      show-owner
      show-main-task-module
      task-title-column-label="子任务"
      @edit="openEdit"
      @delete="removeTask"
    />
    <TaskFormDialog
      v-model:visible="showDialog"
      :model-value="currentTask"
      :can-edit-score="authStore.isManagerView"
      :can-assign-owner="authStore.isManagerView"
      :projects="projects"
      :users="users"
      @submit="saveTask"
    />
  </AppLayout>
</template>
