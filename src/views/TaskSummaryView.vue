<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import dayjs from 'dayjs'
import isoWeek from 'dayjs/plugin/isoWeek'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppLayout from '@/components/AppLayout.vue'
import TaskFormDialog from '@/components/TaskFormDialog.vue'
import TaskSummaryGroupedTable from '@/components/TaskSummaryGroupedTable.vue'
import { fetchUsers } from '@/api/auth'
import { fetchProjects } from '@/api/project'
import { useTaskStore } from '@/stores/task'
import { useAuthStore } from '@/stores/auth'
import { formatTaskEnumLabel } from '@/lib/taskLabels'
import type { ProjectItem, TaskItem, UserInfo } from '@/types'

const FILTER_STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: 'todo', label: formatTaskEnumLabel('todo') },
  { value: 'in_progress', label: formatTaskEnumLabel('in_progress') },
  { value: 'done', label: formatTaskEnumLabel('done') },
  { value: 'blocked', label: formatTaskEnumLabel('blocked') }
]

const FILTER_PRIORITY_OPTIONS: { value: string; label: string }[] = [
  { value: 'low', label: formatTaskEnumLabel('low') },
  { value: 'medium', label: formatTaskEnumLabel('medium') },
  { value: 'high', label: formatTaskEnumLabel('high') },
  { value: 'urgent', label: formatTaskEnumLabel('urgent') }
]

dayjs.extend(isoWeek)

const taskStore = useTaskStore()
const authStore = useAuthStore()
const projects = ref<ProjectItem[]>([])
const users = ref<UserInfo[]>([])
const showDialog = ref(false)
const currentTask = ref<TaskItem | null>(null)
const exporting = ref(false)

const filter = reactive({
  status: '',
  priority: '',
  sort_by: 'updated_at',
  sort_order: -1
})

/** Highlight tasks updated within a configurable window (week / month / from date). */
const highlight = reactive({
  mode: 'week' as 'week' | 'month' | 'date',
  /** ISO weekday: 1 = Monday … 7 = Sunday (used when mode is week) */
  isoWeekday: 1,
  /** Start date yyyy-MM-dd when mode is date */
  fromDate: '' as string
})

const HIGHLIGHT_STORAGE_PREFIX = 'pm_task_summary_highlight_v1:'

type HighlightPersist = {
  mode: 'week' | 'month' | 'date'
  isoWeekday: number
  fromDate: string
}

function highlightStorageKey(): string {
  const uid = authStore.user?.id ?? 'anon'
  return `${HIGHLIGHT_STORAGE_PREFIX}${uid}`
}

function loadHighlightPrefs() {
  try {
    const raw = localStorage.getItem(highlightStorageKey())
    if (!raw) return
    const p = JSON.parse(raw) as Partial<HighlightPersist>
    if (p.mode === 'week' || p.mode === 'month' || p.mode === 'date') {
      highlight.mode = p.mode
    }
    if (typeof p.isoWeekday === 'number' && p.isoWeekday >= 1 && p.isoWeekday <= 7) {
      highlight.isoWeekday = p.isoWeekday
    }
    if (typeof p.fromDate === 'string') {
      highlight.fromDate = p.fromDate
    }
  } catch {
    // ignore invalid JSON
  }
}

function saveHighlightPrefs() {
  try {
    const payload: HighlightPersist = {
      mode: highlight.mode,
      isoWeekday: highlight.isoWeekday,
      fromDate: highlight.fromDate
    }
    localStorage.setItem(highlightStorageKey(), JSON.stringify(payload))
  } catch {
    // quota / private mode
  }
}

const highlightPrefsReady = ref(false)

const ISO_WEEKDAY_OPTIONS = [
  { label: '周一', value: 1 },
  { label: '周二', value: 2 },
  { label: '周三', value: 3 },
  { label: '周四', value: 4 },
  { label: '周五', value: 5 },
  { label: '周六', value: 6 },
  { label: '周日', value: 7 }
]

const ownerNameById = computed(() => {
  const map: Record<string, string> = {}
  for (const user of users.value) {
    map[user.id] = user.full_name
  }
  return map
})

async function loadData() {
  await taskStore.loadAllTasks(filter)
}

async function loadMeta() {
  projects.value = await fetchProjects()
  users.value = await fetchUsers()
}

/** Inclusive range [start, end] for updated_at highlight; end is end of today. */
function highlightWindow(): { start: dayjs.Dayjs; end: dayjs.Dayjs } | null {
  const end = dayjs().endOf('day')
  if (highlight.mode === 'month') {
    return { start: dayjs().startOf('month'), end }
  }
  if (highlight.mode === 'date') {
    if (!highlight.fromDate) return null
    const start = dayjs(highlight.fromDate).startOf('day')
    if (!start.isValid()) return null
    return { start, end }
  }
  // week: from the chosen weekday in the previous ISO week (Mon–Sun) through end of today
  const n = highlight.isoWeekday
  if (n < 1 || n > 7) return null
  const today = dayjs()
  const startOfThisIsoWeek = today.startOf('isoWeek')
  // Previous ISO week Monday + (n-1) days => last week's weekday n (1=Mon … 7=Sun)
  const mondayLastWeek = startOfThisIsoWeek.subtract(1, 'week')
  const start = mondayLastWeek.add(n - 1, 'day').startOf('day')
  return { start, end }
}

const highlightRangeLabel = computed(() => {
  const w = highlightWindow()
  if (!w) return ''
  return `${w.start.format('YYYY-MM-DD HH:mm')} — ${w.end.format('YYYY-MM-DD HH:mm')}`
})

function isUpdatedInHighlightRange(updatedAt: string) {
  const w = highlightWindow()
  if (!w) return false
  const t = dayjs(updatedAt)
  const ts = t.valueOf()
  return ts >= w.start.valueOf() && ts <= w.end.valueOf()
}

function inHighlightRangeByTime(value: string | null | undefined) {
  if (!value) return false
  return isUpdatedInHighlightRange(value)
}

/** Done tasks only appear when end_time falls inside the highlight window. */
function isDoneInHighlightRange(task: TaskItem) {
  if (task.status !== 'done') return false
  return inHighlightRangeByTime(task.end_time)
}

const visibleTasks = computed(() =>
  [...taskStore.tasks]
    .filter((task) => task.status !== 'done' || isDoneInHighlightRange(task))
    .map((task) => ({
      ...task,
      owner_name: ownerNameById.value[task.owner_id] || task.owner_name
    }))
)

function rowClassName({ row }: { row: TaskItem }) {
  const refTime = row.status === 'done' ? row.end_time : row.updated_at
  return inHighlightRangeByTime(refTime) ? 'task-updated-highlight' : ''
}

function openEdit(task: TaskItem) {
  currentTask.value = task
  showDialog.value = true
}

async function saveTask(payload: Partial<TaskItem>) {
  if (!payload.project_id) {
    ElMessage.warning('请选择项目')
    return
  }
  if (currentTask.value) {
    await taskStore.editTask(currentTask.value.id, payload)
    ElMessage.success('任务更新成功')
  }
  await loadData()
}

async function removeTask(taskId: string) {
  await ElMessageBox.confirm('确认删除该任务？', '提示', { type: 'warning' })
  await taskStore.removeTask(taskId)
  ElMessage.success('删除成功')
  await loadData()
}

async function onExportExcel() {
  if (!visibleTasks.value.length) {
    ElMessage.warning('暂无数据可导出')
    return
  }
  exporting.value = true
  try {
    const { exportTaskSummaryExcel } = await import('@/lib/taskExcelExport')
    await exportTaskSummaryExcel({
      tasks: visibleTasks.value,
      doneTasks: []
    })
    ElMessage.success('已导出 Excel')
  } finally {
    exporting.value = false
  }
}

watch(
  () => ({
    mode: highlight.mode,
    isoWeekday: highlight.isoWeekday,
    fromDate: highlight.fromDate
  }),
  () => {
    if (!highlightPrefsReady.value) return
    saveHighlightPrefs()
  },
  { deep: true }
)

watch(
  () => authStore.user?.id,
  async () => {
    highlightPrefsReady.value = false
    loadHighlightPrefs()
    await nextTick()
    highlightPrefsReady.value = true
  }
)

onMounted(async () => {
  loadHighlightPrefs()
  await nextTick()
  highlightPrefsReady.value = true
  await Promise.all([loadData(), loadMeta()])
})
</script>

<template>
  <AppLayout>
    <el-card style="margin-bottom: 12px">
      <el-form inline>
        <el-form-item label="状态">
          <el-select v-model="filter.status" clearable style="width: 140px">
            <el-option v-for="o in FILTER_STATUS_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="filter.priority" clearable style="width: 140px">
            <el-option v-for="o in FILTER_PRIORITY_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="排序">
          <el-select v-model="filter.sort_by" style="width: 140px">
            <el-option label="更新时间" value="updated_at" />
            <el-option label="开始时间" value="start_time" />
            <el-option label="结束时间" value="end_time" />
            <el-option label="进度" value="progress" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">查询</el-button>
          <el-button :loading="exporting" @click="onExportExcel">导出 Excel</el-button>
        </el-form-item>
      </el-form>
      <el-divider style="margin: 12px 0" />
      <el-collapse>
        <el-collapse-item title="高亮设置" name="highlight-settings">
          <el-form label-width="120px" class="highlight-form">
            <el-form-item label="更新高亮范围">
              <el-select v-model="highlight.mode" style="width: 160px">
                <el-option label="按周" value="week" />
                <el-option label="按月" value="month" />
                <el-option label="自指定日期" value="date" />
              </el-select>
            </el-form-item>
            <el-form-item v-if="highlight.mode === 'week'" label="高亮从上周">
              <el-select v-model="highlight.isoWeekday" style="width: 120px">
                <el-option v-for="o in ISO_WEEKDAY_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
              </el-select>
              <span class="hint">起算到今日末，在该区间内更新过的任务高亮</span>
            </el-form-item>
            <el-form-item v-if="highlight.mode === 'date'" label="起始日期">
              <el-date-picker
                v-model="highlight.fromDate"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width: 200px"
              />
            </el-form-item>
            <el-form-item v-if="highlightRangeLabel" label="当前区间">
              <span class="range-text">{{ highlightRangeLabel }}</span>
            </el-form-item>
          </el-form>
          <p class="persist-hint">高亮范围已自动保存到本浏览器（按登录账号区分）。</p>
        </el-collapse-item>
      </el-collapse>
    </el-card>
    <div style="overflow-x: auto">
      <TaskSummaryGroupedTable
        :tasks="visibleTasks"
        :loading="taskStore.loading"
        show-description
        show-owner
        show-updated-at
        :row-class-name="rowClassName"
        @edit="openEdit"
        @delete="removeTask"
      />
    </div>
    <TaskFormDialog
      v-model:visible="showDialog"
      :model-value="currentTask"
      :can-edit-score="authStore.isManagerView"
      :can-assign-owner="authStore.isManagerView"
      :projects="projects"
      :users="users"
      @submit="saveTask"
    />
  </AppLayout>
</template>

<style scoped>
.hint {
  margin-left: 12px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.range-text {
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.highlight-form :deep(.el-form-item) {
  margin-bottom: 8px;
}
.persist-hint {
  margin: 0 0 0 120px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
/* Stripe rows set td background with higher specificity; override per-cell so every highlighted row shows. */
:deep(tr.task-updated-highlight > td.el-table__cell) {
  background-color: #fff7e6 !important;
}
:deep(tr.task-updated-highlight:hover > td.el-table__cell) {
  background-color: #ffefcc !important;
}
</style>
