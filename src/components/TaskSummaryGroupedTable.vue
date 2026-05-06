<script setup lang="ts">
import { computed } from 'vue'
import dayjs from 'dayjs'
import type { TableColumnCtx } from 'element-plus'
import { formatTaskPriorityLabel, formatTaskStatusLabel } from '@/lib/taskLabels'
import { buildMainTaskAndModuleSpans, sortTasksForSummaryGrouped } from '@/lib/taskGrouping'
import type { TaskItem } from '@/types'

const props = withDefaults(
  defineProps<{
    tasks: TaskItem[]
    loading: boolean
    showDescription?: boolean
    showOwner?: boolean
    showUpdatedAt?: boolean
    rowClassName?: (data: { row: TaskItem; rowIndex: number }) => string
  }>(),
  { showDescription: true, showOwner: true, showUpdatedAt: true }
)

const emit = defineEmits<{
  edit: [task: TaskItem]
  delete: [taskId: string]
}>()

const sortedRows = computed(() => [...props.tasks].sort(sortTasksForSummaryGrouped))

const spanMaps = computed(() => buildMainTaskAndModuleSpans(sortedRows.value))

const spanMethod = ({
  rowIndex,
  column
}: {
  row: TaskItem
  column: TableColumnCtx<TaskItem>
  rowIndex: number
  columnIndex: number
}) => {
  const { mainSpan, modSpan } = spanMaps.value
  const prop = column.property
  if (prop === 'main_task') {
    const r = mainSpan[rowIndex] ?? 0
    return r > 0 ? [r, 1] : [0, 0]
  }
  if (prop === 'module') {
    const r = modSpan[rowIndex] ?? 0
    return r > 0 ? [r, 1] : [0, 0]
  }
  return [1, 1]
}

function fmtDate(dateStr: string | null) {
  return dateStr ? dayjs(dateStr).format('YYYY-MM-DD') : '-'
}

function fmtDateTime(dateStr: string | null) {
  return dateStr ? dayjs(dateStr).format('YYYY-MM-DD HH:mm') : '-'
}

function cellMainTask(row: TaskItem) {
  const s = row.main_task?.trim()
  return s || '—'
}

function cellModule(row: TaskItem) {
  const s = row.module?.trim()
  return s || '—'
}
</script>

<template>
  <div class="grouped-task-table-wrapper">
    <el-table
      :data="sortedRows"
      border
      stripe
      v-loading="loading"
      :span-method="spanMethod"
      :row-class-name="rowClassName"
      class="grouped-task-table"
    >
      <el-table-column
        prop="main_task"
        label="主任务"
        width="140"
        align="center"
        header-align="center"
        class-name="merge-cell"
      >
        <template #default="{ row }">{{ cellMainTask(row) }}</template>
      </el-table-column>
      <el-table-column prop="module" label="模块" width="140" align="center" header-align="center" class-name="merge-cell">
        <template #default="{ row }">{{ cellModule(row) }}</template>
      </el-table-column>
      <el-table-column prop="title" label="子任务" min-width="220" align="center" header-align="center">
        <template #default="{ row }">
          <div class="task-cell">
            <span class="task-title" :title="row.title">{{ row.title }}</span>
            <div class="task-row-actions">
              <el-button type="primary" link @click.stop="emit('edit', row)">编辑</el-button>
              <el-button type="danger" link @click.stop="emit('delete', row.id)">删除</el-button>
            </div>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="showDescription"
        prop="description"
        label="备注"
        min-width="200"
        align="center"
        header-align="center"
        class-name="description-cell"
      >
        <template #default="{ row }">
          <div class="description-text">{{ row.description || '-' }}</div>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="120" align="center" header-align="center" class-name="cell-nowrap">
        <template #default="{ row }">
          <el-tag>{{ formatTaskStatusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="优先级" width="120" align="center" header-align="center" class-name="cell-nowrap">
        <template #default="{ row }">
          <el-tag type="warning">{{ formatTaskPriorityLabel(row.priority) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="progress" label="进度" width="160" align="center" header-align="center">
        <template #default="{ row }">
          <div class="progress-cell">
            <el-progress :percentage="row.progress" />
          </div>
        </template>
      </el-table-column>
      <el-table-column v-if="showOwner" prop="owner_name" label="负责人" width="110" align="center" header-align="center" />
      <el-table-column label="开始时间" width="120" align="center" header-align="center">
        <template #default="{ row }">{{ fmtDate(row.start_time) }}</template>
      </el-table-column>
      <el-table-column label="结束时间" width="120" align="center" header-align="center">
        <template #default="{ row }">{{ fmtDate(row.end_time) }}</template>
      </el-table-column>
      <el-table-column v-if="showUpdatedAt" label="更新时间" width="168" align="center" header-align="center">
        <template #default="{ row }">{{ fmtDateTime(row.updated_at) }}</template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.grouped-task-table-wrapper {
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
}
.grouped-task-table-wrapper :deep(.el-table td.el-table__cell) {
  vertical-align: middle;
}
.grouped-task-table-wrapper :deep(.el-table th.el-table__cell) {
  vertical-align: middle;
}
.grouped-task-table-wrapper :deep(td.merge-cell .cell) {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 40px;
}
.task-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 4px 0;
  text-align: center;
}
.progress-cell {
  display: flex;
  justify-content: center;
  width: 100%;
}
.progress-cell :deep(.el-progress) {
  width: 100%;
  max-width: 140px;
}
.task-title {
  font-weight: 500;
  line-height: 1.4;
  word-break: break-word;
}
.task-row-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
}
.task-row-actions :deep(.el-button) {
  padding: 0;
  height: auto;
}
.grouped-task-table-wrapper :deep(td.cell-nowrap) {
  white-space: nowrap;
}
.grouped-task-table-wrapper :deep(td.description-cell .cell) {
  white-space: normal;
}
.description-text {
  white-space: pre-wrap;
  word-break: break-word;
  text-align: left;
  line-height: 1.5;
}
</style>
