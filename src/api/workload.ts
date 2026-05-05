import http from './http'

export interface WorkloadTaskBrief {
  id: string
  title: string
  project_name: string | null
  start_time: string | null
  end_time: string | null
  progress: number
  score?: number | null
  priority?: string | null
}

export interface WorkloadCell {
  user_id: string
  full_name: string
  date: string
  load: number
  task_count: number
  tasks: WorkloadTaskBrief[]
  high_urgent_task_count?: number
  priority_warning?: boolean
}

export interface TeamWorkloadResponse {
  days: string[]
  member_ids: string[]
  member_names: string[]
  cells: WorkloadCell[]
}

export async function fetchTeamWorkload(): Promise<TeamWorkloadResponse> {
  const { data } = await http.get<TeamWorkloadResponse>('/workload/team')
  return data
}
