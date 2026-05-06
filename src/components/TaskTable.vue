<script setup lang="ts">
import dayjs from 'dayjs'
import { formatTaskPriorityLabel, formatTaskStatusLabel } from '@/lib/taskLabels'
import type { TaskItem } from '@/types'

withDefaults(
  defineProps<{
    tasks: TaskItem[]
    loading: boolean
    showOwner?: boolean
    showDescription?: boolean
    showActions?: boolean
    showScore?: boolean
    showUpdatedAt?: boolean
    showProjectName?: boolean
    /** Show main task + module columns before the title column. */
    showMainTaskModule?: boolean
    /** Column header for the title column (e.g. 子任务). */
    taskTitleColumnLabel?: string
    rowClassName?: (data: { row: TaskItem; rowIndex: number }) => string
  }>(),
  { showActions: true, taskTitleColumnLabel: '任务' }
)

const emit = defineEmits<{
  edit: [task: TaskItem]
  delete: [taskId: string]
}>()

function fmtDate(dateStr: string | null) {
  return dateStr ? dayjs(dateStr).format('YYYY-MM-DD') : '-'
}

function fmtDateTime(dateStr: string | null) {
  return dateStr ? dayjs(dateStr).format('YYYY-MM-DD HH:mm') : '-'
}

</script>

<template>
  <div class="task-table-wrapper">
    <el-table
      :data="tasks"
      border
      stripe
      v-loading="loading"
      :row-class-name="rowClassName"
    >
      <el-table-column
        v-if="showMainTaskModule"
        prop="main_task"
        label="主任务"
        width="120"
        align="center"
        header-align="center"
        show-overflow-tooltip
      >
        <template #default="{ row }">{{ row.main_task?.trim() || '—' }}</template>
      </el-table-column>
      <el-table-column
        v-if="showMainTaskModule"
        prop="module"
        label="模块"
        width="120"
        align="center"
        header-align="center"
        show-overflow-tooltip
      >
        <template #default="{ row }">{{ row.module?.trim() || '—' }}</template>
      </el-table-column>
      <el-table-column prop="title" :label="taskTitleColumnLabel" min-width="280" align="center" header-align="center">
        <template #default="{ row }">
          <div class="task-cell">
            <span class="task-title" :title="row.title">{{ row.title }}</span>
            <div v-if="showActions" class="task-row-actions">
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
        min-width="240"
        align="center"
        header-align="center"
        class-name="description-cell"
      >
        <template #default="{ row }">
          <div class="description-text">{{ row.description || '-' }}</div>
        </template>
      </el-table-column>
      <el-table-column
        label="状态"
        width="120"
        align="center"
        header-align="center"
        class-name="cell-nowrap"
      >
        <template #default="{ row }">
          <el-tag>{{ formatTaskStatusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column
        label="优先级"
        width="120"
        align="center"
        header-align="center"
        class-name="cell-nowrap"
      >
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
      <el-table-column
        v-if="showProjectName"
        prop="project_name"
        label="项目"
        min-width="140"
        align="center"
        header-align="center"
        show-overflow-tooltip
      />
      <el-table-column label="开始时间" width="120" align="center" header-align="center">
        <template #default="{ row }">{{ fmtDate(row.start_time) }}</template>
      </el-table-column>
      <el-table-column label="结束时间" width="120" align="center" header-align="center">
        <template #default="{ row }">{{ fmtDate(row.end_time) }}</template>
      </el-table-column>
      <el-table-column v-if="showScore" label="分数" width="88" align="center" header-align="center">
        <template #default="{ row }">{{ row.score ?? '-' }}</template>
      </el-table-column>
      <el-table-column v-if="showUpdatedAt" label="更新时间" width="168" align="center" header-align="center">
        <template #default="{ row }">{{ fmtDateTime(row.updated_at) }}</template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.task-table-wrapper {
  width: 100%;
  max-width: 100%;
  overflow-x: auto;
}
.task-table-wrapper :deep(.el-table td.el-table__cell) {
  vertical-align: middle;
}
.task-table-wrapper :deep(.el-table th.el-table__cell) {
  vertical-align: middle;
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
.task-table-wrapper :deep(td.cell-nowrap) {
  white-space: nowrap;
}
.task-table-wrapper :deep(td.description-cell .cell) {
  white-space: normal;
}
.description-text {
  white-space: pre-wrap;
  word-break: break-word;
  text-align: left;
  line-height: 1.5;
}
</style>
