import type { TaskItem, TaskPriority } from '@/types'

export const PRIORITY_ORDER: Record<TaskPriority, number> = {
  urgent: 4,
  high: 3,
  medium: 2,
  low: 1
}

/** Sort: main_task (empty last) → module (empty last) → priority high first → updated_at desc. */
export function sortTasksForSummaryGrouped(a: TaskItem, b: TaskItem): number {
  const emptyLast = (s: string) => (s.trim() === '' ? '\uffff' : s.trim().toLowerCase())
  const c0 = emptyLast(a.main_task ?? '').localeCompare(emptyLast(b.main_task ?? ''), 'zh-CN')
  if (c0 !== 0) return c0
  const c1 = emptyLast(a.module ?? '').localeCompare(emptyLast(b.module ?? ''), 'zh-CN')
  if (c1 !== 0) return c1
  const p = PRIORITY_ORDER[b.priority] - PRIORITY_ORDER[a.priority]
  if (p !== 0) return p
  return String(b.updated_at || '').localeCompare(String(a.updated_at || ''))
}

/** Rowspan for column 0 (main_task) and column 1 (module); 0 means hidden (merged upward). */
export function buildMainTaskAndModuleSpans(rows: TaskItem[]): { mainSpan: number[]; modSpan: number[] } {
  const n = rows.length
  const mainSpan = Array(n).fill(0)
  const modSpan = Array(n).fill(0)
  let i = 0
  while (i < n) {
    const mk = rows[i].main_task ?? ''
    let j = i
    while (j < n && (rows[j].main_task ?? '') === mk) j++
    mainSpan[i] = j - i
    for (let k = i + 1; k < j; k++) mainSpan[k] = 0

    let p = i
    while (p < j) {
      const mod = rows[p].module ?? ''
      let q = p
      while (q < j && (rows[q].module ?? '') === mod) q++
      modSpan[p] = q - p
      for (let k = p + 1; k < q; k++) modSpan[k] = 0
      p = q
    }
    i = j
  }
  return { mainSpan, modSpan }
}
