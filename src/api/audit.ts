import http from './http'

export interface AuditLogItem {
  id: string
  created_at: string
  actor_id: string
  actor_username: string
  actor_full_name: string
  actor_role: string
  action: string
  detail: string
  resource_type: string | null
  resource_id: string | null
}

export interface AuditLogListResponse {
  total: number
  items: AuditLogItem[]
}

export async function fetchAuditLogs(params: {
  page?: number
  page_size?: number
}): Promise<AuditLogListResponse> {
  const { data } = await http.get<AuditLogListResponse>('/audit-logs', { params })
  return data
}

export async function clearAuditLogs(): Promise<{ deleted_count: number }> {
  const { data } = await http.delete<{ deleted_count: number }>('/audit-logs')
  return data
}
