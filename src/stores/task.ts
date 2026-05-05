import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { createTask, deleteTask, fetchAllTasks, fetchMyTasks, updateTask } from '@/api/task'
import type { TaskItem } from '@/types'

export const useTaskStore = defineStore('task', () => {
  const tasks = ref<TaskItem[]>([])
  const loading = ref(false)

  const doneRate = computed(() => {
    if (!tasks.value.length) return 0
    const done = tasks.value.filter((task) => task.status === 'done').length
    return Math.round((done / tasks.value.length) * 100)
  })

  function normalizeTaskItem(t: TaskItem): TaskItem {
    return {
      ...t,
      main_task: t.main_task ?? '',
      module: t.module ?? ''
    }
  }

  async function loadMyTasks(params: Record<string, string | number> = {}) {
    loading.value = true
    try {
      const result = await fetchMyTasks(params)
      tasks.value = result.items.map(normalizeTaskItem)
    } finally {
      loading.value = false
    }
  }

  async function loadAllTasks(params: Record<string, string | number> = {}) {
    loading.value = true
    try {
      const result = await fetchAllTasks(params)
      tasks.value = result.items.map(normalizeTaskItem)
    } finally {
      loading.value = false
    }
  }

  async function addTask(payload: Partial<TaskItem>) {
    await createTask(payload)
  }

  async function editTask(taskId: string, payload: Partial<TaskItem>) {
    await updateTask(taskId, payload)
  }

  async function removeTask(taskId: string) {
    await deleteTask(taskId)
  }

  return { tasks, loading, doneRate, loadMyTasks, loadAllTasks, addTask, editTask, removeTask }
})
