<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import dayjs from 'dayjs'
import AppLayout from '@/components/AppLayout.vue'
import { useTaskStore } from '@/stores/task'
import { useAuthStore } from '@/stores/auth'
import type { TaskItem } from '@/types'

const taskStore = useTaskStore()
const authStore = useAuthStore()
const ganttRef = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null

/** Tasks with a date range, shown one row per task on Y axis. */
const ganttTasks = computed(() =>
  taskStore.tasks.filter((task) => task.start_time && task.end_time)
)

function buildCategories(tasks: TaskItem[]): string[] {
  const counts = new Map<string, number>()
  return tasks.map((t) => {
    const raw = (t.title || '').trim() || t.id
    const n = (counts.get(raw) || 0) + 1
    counts.set(raw, n)
    const short = raw.length > 36 ? `${raw.slice(0, 33)}…` : raw
    return n > 1 ? `${short}（${t.owner_name}）` : short
  })
}

function timeRangeFor(tasks: TaskItem[]) {
  let minT = dayjs().startOf('day')
  let maxT = dayjs().add(1, 'month').endOf('day')
  for (const t of tasks) {
    const s = dayjs(t.start_time)
    const e = dayjs(t.end_time)
    if (s.isValid() && s.isBefore(minT)) minT = s.subtract(1, 'day').startOf('day')
    if (e.isValid() && e.isAfter(maxT)) maxT = e.add(1, 'day').endOf('day')
  }
  return { minT, maxT }
}

function renderGantt() {
  if (!ganttRef.value) return
  const tasks = ganttTasks.value
  const categories = buildCategories(tasks)
  const { minT, maxT } = timeRangeFor(tasks)

  const rows = tasks.map((task, index) => [
    index,
    dayjs(task.start_time).valueOf(),
    dayjs(task.end_time).valueOf(),
    task.progress,
    task.title,
    task.owner_name,
    task.project_name || ''
  ])

  if (chart) {
    chart.dispose()
    chart = null
  }
  chart = echarts.init(ganttRef.value)

  chart.setOption({
    grid: { left: 200, right: 48, top: 24, bottom: 48 },
    tooltip: {
      trigger: 'item',
      formatter: (params: { value: (string | number)[] }) => {
        const v = params.value
        const title = v[4]
        const owner = v[5]
        const proj = v[6]
        const p = v[3]
        const s = dayjs(v[1] as number).format('YYYY-MM-DD')
        const e = dayjs(v[2] as number).format('YYYY-MM-DD')
        return `${title}<br/>${proj ? `项目：${proj}<br/>` : ''}负责人：${owner}<br/>${s} — ${e}<br/>进度：${p}%`
      }
    },
    xAxis: {
      type: 'time',
      min: minT.valueOf(),
      max: maxT.valueOf(),
      axisLabel: { formatter: '{yyyy}-{MM}-{dd}' }
    },
    yAxis: {
      type: 'category',
      inverse: true,
      data: categories,
      axisLabel: { width: 190, overflow: 'truncate', ellipsis: '…' }
    },
    series: [
      {
        type: 'custom',
        renderItem(_params: unknown, api: { value: (n: number) => number; coord: (p: number[]) => number[]; size: (p: number[]) => number[] }) {
          const index = api.value(0)
          const t0 = api.value(1)
          const t1 = api.value(2)
          const start = api.coord([t0, index])
          const end = api.coord([t1, index])
          const sz = api.size([0, 1])
          const height = (Array.isArray(sz) ? sz[1] : 0) * 0.55
          return {
            type: 'rect',
            shape: {
              x: start[0],
              y: start[1] - height / 2,
              width: Math.max(end[0] - start[0], 2),
              height
            },
            style: {
              fill: '#5470c6',
              opacity: 0.85
            }
          }
        },
        encode: { x: [1, 2], y: 0 },
        data: rows
      }
    ]
  })
}

function onResize() {
  chart?.resize()
}

onMounted(async () => {
  if (authStore.isManagerView) {
    await taskStore.loadAllTasks()
  } else {
    await taskStore.loadMyTasks()
  }
  renderGantt()
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  chart?.dispose()
  chart = null
})

watch(
  () => taskStore.tasks,
  () => renderGantt(),
  { deep: true }
)

const chartHeight = computed(() => {
  const n = ganttTasks.value.length
  return Math.min(900, Math.max(360, 80 + n * 32))
})
</script>

<template>
  <AppLayout>
    <el-alert title="甘特图：横轴为时间，纵轴为任务；仅展示已填写开始与结束时间的任务。" type="info" :closable="false" />
    <el-card style="margin-top: 12px">
      <div ref="ganttRef" :style="{ height: `${chartHeight}px`, minHeight: '360px' }" />
    </el-card>
  </AppLayout>
</template>
