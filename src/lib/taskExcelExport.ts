/**
 * Shared Excel (ExcelJS) layout for task tables: title band, export time, navy header,
 * grouped sort (main task → module → priority), merges on A/B, done rows green, progress data bars.
 */
import ExcelJS from 'exceljs'
import dayjs from 'dayjs'
import { buildMainTaskAndModuleSpans, sortTasksForSummaryGrouped } from '@/lib/taskGrouping'
import { formatTaskPriorityLabel, formatTaskStatusLabel } from '@/lib/taskLabels'
import type { TaskItem } from '@/types'

function statusExportCell(status: TaskItem['status']): string {
  return formatTaskStatusLabel(status)
}

function priorityExportCell(priority: TaskItem['priority']): string {
  return formatTaskPriorityLabel(priority)
}

function groupingExportCell(value: string | null | undefined): string {
  const s = (value ?? '').trim()
  return s || '—'
}

const DONE_FILL: ExcelJS.Fill = {
  type: 'pattern',
  pattern: 'solid',
  fgColor: { argb: 'FFC6EFCE' }
}

const LAST_COL = 'J'
const MAIN_HEADERS = [
  '主任务',
  '模块',
  '子任务',
  '备注',
  '状态',
  '优先级',
  '进度(%)',
  '负责人',
  '开始时间',
  '结束时间'
] as const

const COL_WIDTHS = { main: 22, module: 22, title: 36, desc: 44 } as const

const DATA_START_ROW = 5

/** Start / end columns: date only. */
function fmtDate(value: string | null | undefined): string {
  if (!value) return '-'
  const d = dayjs(value)
  return d.isValid() ? d.format('YYYY-MM-DD') : '-'
}

function thinAll(): Partial<ExcelJS.Borders> {
  const edge: Partial<ExcelJS.Border> = { style: 'thin', color: { argb: 'FFB4B4B4' } }
  return { top: edge, left: edge, bottom: edge, right: edge }
}

function sortTasksForExport(tasks: TaskItem[]): TaskItem[] {
  return [...tasks].sort(sortTasksForSummaryGrouped)
}

function wrappedLines(text: string, colWidthChars: number): number {
  const t = text || ''
  const w = Math.max(6, Math.floor(colWidthChars * 0.92))
  if (!t.length) return 1
  return Math.max(1, Math.ceil(t.length / w))
}

function estimateDataRowHeight(title: string, remark: string, wTitle: number, wDesc: number): number {
  const lines = Math.max(wrappedLines(title, wTitle), wrappedLines(remark, wDesc))
  const ptPerLine = 15
  return Math.min(409, Math.max(22, 4 + lines * ptPerLine))
}

function taskRowValues(t: TaskItem): (string | number)[] {
  return [
    groupingExportCell(t.main_task),
    groupingExportCell(t.module),
    t.title,
    t.description || '',
    statusExportCell(t.status),
    priorityExportCell(t.priority),
    t.progress,
    t.owner_name,
    fmtDate(t.start_time),
    fmtDate(t.end_time)
  ]
}

function mergeMainTaskAndModuleColumns(ws: ExcelJS.Worksheet, sorted: TaskItem[]): void {
  const { mainSpan, modSpan } = buildMainTaskAndModuleSpans(sorted)
  const n = sorted.length
  for (let i = 0; i < n; i++) {
    const mr = mainSpan[i] ?? 0
    if (mr > 1) {
      const r0 = DATA_START_ROW + i
      const r1 = DATA_START_ROW + i + mr - 1
      ws.mergeCells(`A${r0}:A${r1}`)
      ws.getCell(r0, 1).alignment = { vertical: 'middle', horizontal: 'center', wrapText: true }
    }
    const gr = modSpan[i] ?? 0
    if (gr > 1) {
      const r0 = DATA_START_ROW + i
      const r1 = DATA_START_ROW + i + gr - 1
      ws.mergeCells(`B${r0}:B${r1}`)
      ws.getCell(r0, 2).alignment = { vertical: 'middle', horizontal: 'center', wrapText: true }
    }
  }
}

function addProgressDataBar(ws: ExcelJS.Worksheet, lastDataRow: number): void {
  if (lastDataRow < DATA_START_ROW) return
  ws.addConditionalFormatting({
    ref: `G${DATA_START_ROW}:G${lastDataRow}`,
    rules: [
      {
        type: 'dataBar',
        priority: 1,
        gradient: true,
        showValue: true,
        cfvo: [
          { type: 'num', value: 0 },
          { type: 'num', value: 100 }
        ],
        color: { argb: 'FF70AD47' }
      } as ExcelJS.ConditionalFormattingRule
    ]
  })
}

export type StandardTaskSheetOptions = {
  sheetName: string
  sheetTitle: string
  tasks: TaskItem[]
  exportedAt: Date
  /** All rows use completed green (e.g. completed-task-only sheet). */
  forceAllDoneStyle?: boolean
  titleFontSize?: number
  titleRowHeight?: number
}

/** Append one worksheet with the standard 10-column task table (main task + module + subtask). */
export function appendStandardTaskSheet(wb: ExcelJS.Workbook, opts: StandardTaskSheetOptions): void {
  const {
    sheetName,
    sheetTitle,
    tasks,
    exportedAt,
    forceAllDoneStyle = false,
    titleFontSize = 16,
    titleRowHeight = 34
  } = opts

  const meta = `导出时间：${dayjs(exportedAt).format('YYYY-MM-DD HH:mm:ss')}`
  const sorted = sortTasksForExport(tasks)

  const ws = wb.addWorksheet(sheetName, {
    views: [{ state: 'frozen', ySplit: 4, activeCell: 'A5', showGridLines: true }]
  })

  ws.mergeCells(`A1:${LAST_COL}1`)
  const titleCell = ws.getCell('A1')
  titleCell.value = sheetTitle
  titleCell.font = { size: titleFontSize, bold: true, color: { argb: 'FF1F2937' } }
  titleCell.alignment = { vertical: 'middle', horizontal: 'center' }
  titleCell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFDCE6F1' } }
  ws.getRow(1).height = titleRowHeight

  ws.mergeCells(`A2:${LAST_COL}2`)
  const sub = ws.getCell('A2')
  sub.value = meta
  sub.font = { size: 10, color: { argb: 'FF4B5563' } }
  sub.alignment = { vertical: 'middle', horizontal: 'center' }
  ws.getRow(2).height = 20
  ws.getRow(3).height = 6

  const hr = ws.getRow(4)
  hr.values = [...MAIN_HEADERS]
  hr.height = 24
  hr.font = { bold: true, size: 11, color: { argb: 'FFFFFFFF' } }
  hr.alignment = { vertical: 'middle', horizontal: 'center', wrapText: true }
  hr.eachCell({ includeEmpty: false }, (cell) => {
    cell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF1F4E79' } }
    cell.border = {
      top: { style: 'medium', color: { argb: 'FF1F4E79' } },
      bottom: { style: 'medium', color: { argb: 'FF1F4E79' } },
      left: { style: 'thin', color: { argb: 'FFFFFFFF' } },
      right: { style: 'thin', color: { argb: 'FFFFFFFF' } }
    }
  })

  sorted.forEach((t, i) => {
    const row = ws.addRow(taskRowValues(t))
    const isDone = forceAllDoneStyle || t.status === 'done'
    row.height = estimateDataRowHeight(t.title, t.description || '', COL_WIDTHS.title, COL_WIDTHS.desc)
    const stripe = !isDone && i % 2 === 1
    row.eachCell({ includeEmpty: false }, (cell, col) => {
      cell.border = thinAll()
      const isTitleOrDesc = col === 3 || col === 4
      cell.alignment = {
        vertical: 'middle',
        horizontal: isTitleOrDesc ? 'left' : 'center',
        wrapText: isTitleOrDesc
      }
      if (isDone) {
        cell.fill = DONE_FILL
      } else if (stripe) {
        cell.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFF3F4F6' } }
      }
      if (col === 7) {
        cell.numFmt = '0'
      }
    })
  })

  if (sorted.length > 0) {
    mergeMainTaskAndModuleColumns(ws, sorted)
  }

  ws.columns = [
    { width: COL_WIDTHS.main },
    { width: COL_WIDTHS.module },
    { width: COL_WIDTHS.title },
    { width: COL_WIDTHS.desc },
    { width: 18 },
    { width: 16 },
    { width: 12 },
    { width: 14 },
    { width: 14 },
    { width: 14 }
  ]

  if (sorted.length > 0) {
    addProgressDataBar(ws, 4 + sorted.length)
  }
}

async function downloadWorkbook(wb: ExcelJS.Workbook, fileStem: string, exportedAt: Date): Promise<void> {
  const buffer = await wb.xlsx.writeBuffer()
  const blob = new Blob([buffer], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  })
  const name = `${fileStem}_${dayjs(exportedAt).format('YYYYMMDD_HHmmss')}.xlsx`
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

export async function exportTaskSummaryExcel(params: {
  tasks: TaskItem[]
  doneTasks: TaskItem[]
  exportedAt?: Date
}): Promise<void> {
  const exportedAt = params.exportedAt ?? new Date()
  const wb = new ExcelJS.Workbook()
  wb.creator = 'Project Manager'
  wb.created = exportedAt

  appendStandardTaskSheet(wb, {
    sheetName: '任务汇总',
    sheetTitle: '任务汇总 / Task summary',
    tasks: params.tasks,
    exportedAt,
    titleFontSize: 16,
    titleRowHeight: 34
  })

  appendStandardTaskSheet(wb, {
    sheetName: '已完成任务',
    sheetTitle: '已完成任务汇总',
    tasks: params.doneTasks,
    exportedAt,
    forceAllDoneStyle: true,
    titleFontSize: 14,
    titleRowHeight: 30
  })

  await downloadWorkbook(wb, '任务汇总', exportedAt)
}

export async function exportMyTasksExcel(params: { tasks: TaskItem[]; exportedAt?: Date }): Promise<void> {
  const exportedAt = params.exportedAt ?? new Date()
  const wb = new ExcelJS.Workbook()
  wb.creator = 'Project Manager'
  wb.created = exportedAt
  appendStandardTaskSheet(wb, {
    sheetName: '我的任务',
    sheetTitle: '我的任务',
    tasks: params.tasks,
    exportedAt
  })
  await downloadWorkbook(wb, '我的任务', exportedAt)
}

export async function exportCompletedTasksExcel(params: { tasks: TaskItem[]; exportedAt?: Date }): Promise<void> {
  const exportedAt = params.exportedAt ?? new Date()
  const wb = new ExcelJS.Workbook()
  wb.creator = 'Project Manager'
  wb.created = exportedAt
  appendStandardTaskSheet(wb, {
    sheetName: '已完成任务',
    sheetTitle: '已完成任务',
    tasks: params.tasks,
    exportedAt,
    forceAllDoneStyle: true
  })
  await downloadWorkbook(wb, '已完成任务', exportedAt)
}
