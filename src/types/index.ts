export type UserRole = 'admin' | 'project_manager' | 'user'

export type TaskStatus = 'todo' | 'in_progress' | 'done' | 'blocked'
export type TaskPriority = 'low' | 'medium' | 'high' | 'urgent'

export interface TaskItem {
  id: string
  title: string
  description: string
  status: TaskStatus
  priority: TaskPriority
  progress: number
  start_time: string | null
  end_time: string | null
  project_id: string | null
  project_name: string | null
  tags: string[]
  /** Parent workstream name; subtasks are grouped under this in task summary. */
  main_task: string
  /** Submodule within a main task for grouping. */
  module: string
  owner_id: string
  owner_name: string
  score?: number
  created_at: string
  updated_at: string
}

export interface TaskListResponse {
  total: number
  items: TaskItem[]
}

export interface UserInfo {
  id: string
  username: string
  full_name: string
  role: UserRole
  total_score: number
}

export interface ProjectItem {
  id: string
  name: string
  description: string
  manager_ids: string[]
  manager_names: string[]
  /** Legacy compatibility fields; backend keeps first manager mirrored here. */
  manager_id: string
  manager_name: string
  member_ids: string[]
  member_names: string[]
  created_at: string
  updated_at: string
}
