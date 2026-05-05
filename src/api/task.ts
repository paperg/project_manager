import http from './http'
import type { TaskItem, TaskListResponse } from '@/types'

export type TaskQuery = Record<string, string | number | undefined>

/** Drop empty strings so FastAPI enum query params (status, priority) do not get `""` and fail validation. */
function compactTaskParams(params: TaskQuery): Record<string, string | number> {
  const out: Record<string, string | number> = {}
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === '') continue
    out[key] = value
  }
  return out
}

export async function fetchMyTasks(params: TaskQuery = {}): Promise<TaskListResponse> {
  const { data } = await http.get<TaskListResponse>('/tasks/me', { params: compactTaskParams(params) })
  return data
}

export async function fetchAllTasks(params: TaskQuery = {}): Promise<TaskListResponse> {
  const { data } = await http.get<TaskListResponse>('/tasks/all', { params: compactTaskParams(params) })
  return data
}

export async function createTask(payload: Partial<TaskItem>): Promise<TaskItem> {
  const { data } = await http.post<TaskItem>('/tasks', payload)
  return data
}

export async function updateTask(taskId: string, payload: Partial<TaskItem>): Promise<TaskItem> {
  const { data } = await http.put<TaskItem>(`/tasks/${taskId}`, payload)
  return data
}

export async function deleteTask(taskId: string): Promise<void> {
  await http.delete(`/tasks/${taskId}`)
}

export interface TaskGroupingLabels {
  main_tasks: string[]
  modules: string[]
}

export async function fetchTaskGroupingLabels(): Promise<TaskGroupingLabels> {
  const { data } = await http.get<TaskGroupingLabels>('/tasks/grouping-labels')
  return data
}
