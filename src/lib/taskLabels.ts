import type { TaskPriority, TaskStatus } from '@/types'

/**
 * English title case for task status/priority enum strings (e.g. in_progress -> In Progress, urgent -> Urgent).
 */
export function formatTaskEnumLabel(raw: string | null | undefined): string {
  if (raw == null || raw === '') return ''
  return String(raw)
    .split('_')
    .map((part) => (part ? part.charAt(0).toUpperCase() + part.slice(1).toLowerCase() : ''))
    .filter(Boolean)
    .join(' ')
}

export function formatTaskStatusLabel(status: TaskStatus | string | null | undefined): string {
  return formatTaskEnumLabel(status)
}

export function formatTaskPriorityLabel(priority: TaskPriority | string | null | undefined): string {
  return formatTaskEnumLabel(priority)
}
