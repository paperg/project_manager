<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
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
const selectedOwner = ref('')
const showDialog = ref(false)
const currentTask = ref<TaskItem | null>(null)
const exporting = ref(false)

const doneTasks = computed(() =>
  taskStore.tasks.filter(
    (item) => item.status === 'done' && (!selectedOwner.value || item.owner_id === selectedOwner.value)
  )
)

async function loadMeta() {
  projects.value = await fetchProjects()
  users.value = await fetchUsers()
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
  }
  await taskStore.loadAllTasks()
}

async function removeTask(taskId: string) {
  await ElMessageBox.confirm('确认删除该任务？', '提示', { type: 'warning' })
  await taskStore.removeTask(taskId)
  ElMessage.success('删除成功')
  await taskStore.loadAllTasks()
}

async function exportExcel() {
  if (!doneTasks.value.length) {
    ElMessage.warning('暂无数据可导出')
    return
  }
  exporting.value = true
  try {
    const { exportCompletedTasksExcel } = await import('@/lib/taskExcelExport')
    await exportCompletedTasksExcel({ tasks: doneTasks.value })
    ElMessage.success('已导出 Excel')
  } finally {
    exporting.value = false
  }
}

onMounted(async () => {
  await Promise.all([taskStore.loadAllTasks(), loadMeta()])
})
</script>

<template>
  <AppLayout>
    <el-card style="margin-bottom: 12px">
      <el-form inline>
        <el-form-item label="负责人">
          <el-select v-model="selectedOwner" clearable style="width: 220px">
            <el-option v-for="u in users" :key="u.id" :label="u.full_name" :value="u.id" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button :loading="exporting" @click="exportExcel">导出 Excel</el-button>
        </el-form-item>
      </el-form>
    </el-card>
    <TaskTable
      :tasks="doneTasks"
      :loading="taskStore.loading"
      show-description
      show-owner
      show-project-name
      show-score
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
