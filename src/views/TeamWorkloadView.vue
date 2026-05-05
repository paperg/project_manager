<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import dayjs from 'dayjs'
import AppLayout from '@/components/AppLayout.vue'
import { fetchTeamWorkload, type TeamWorkloadResponse, type WorkloadCell } from '@/api/workload'
import { formatTaskPriorityLabel } from '@/lib/taskLabels'

type FilterMode = 'all' | 'overload' | 'idle'

function formatTaskMeta(t: { score?: number | null; priority?: string | null }) {
  const pr = t.priority ? formatTaskPriorityLabel(t.priority) : '-'
  const sc = t.score != null && t.score !== undefined ? String(t.score) : '-'
  return `人天 ${sc} · ${pr}`
}

const loading = ref(false)
const payload = ref<TeamWorkloadResponse | null>(null)
const filterMode = ref<FilterMode>('all')
const chartRef = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null

const stats = computed(() => {
  const cells = payload.value?.cells ?? []
  if (!cells.length) {
    return { avgLoad: 0, overloadPeople: 0, idlePeople: 0 }
  }
  const sum = cells.reduce((s, c) => s + c.load, 0)
  const avgLoad = Math.round((sum / cells.length) * 1000) / 1000
  const overloadIds = new Set<string>()
  for (const c of cells) {
    if (c.load > 1) overloadIds.add(c.user_id)
  }
  const memberIds = payload.value?.member_ids ?? []
  const busy = new Set<string>()
  for (const c of cells) {
    if (c.load > 0 || c.task_count > 0) busy.add(c.user_id)
  }
  const idlePeople = memberIds.filter((id) => !busy.has(id)).length
  return { avgLoad, overloadPeople: overloadIds.size, idlePeople }
})

const rangeLabel = computed(() => {
  const days = payload.value?.days ?? []
  if (!days.length) return '-'
  return `${days[0]} ~ ${days[days.length - 1]}`
})

function cellDisplayValue(c: WorkloadCell, mode: FilterMode): number | string {
  if (mode === 'all') return c.load
  if (mode === 'overload') return c.load > 1 ? c.load : '-'
  return c.task_count === 0 && c.load === 0 ? 0 : '-'
}

function buildHeatmapData(res: TeamWorkloadResponse, mode: FilterMode): { data: [number, number, number][]; maxVal: number } {
  const dayIdx = new Map(res.days.map((d, i) => [d, i]))
  const memIdx = new Map(res.member_ids.map((id, i) => [id, i]))
  const data: [number, number, number][] = []
  let maxVal = 0.01
  for (const c of res.cells) {
    const xi = dayIdx.get(c.date)
    const yi = memIdx.get(c.user_id)
    if (xi === undefined || yi === undefined) continue
    const v = cellDisplayValue(c, mode)
    if (v === '-') continue
    const num = typeof v === 'number' ? v : 0
    if (num > maxVal) maxVal = num
    data.push([xi, yi, num])
  }
  return { data, maxVal: Math.max(maxVal, 1.05) }
}

function renderChart() {
  if (!chartRef.value || !payload.value) return
  const res = payload.value
  const { data, maxVal } = buildHeatmapData(res, filterMode.value)

  if (chart) {
    chart.dispose()
    chart = null
  }
  chart = echarts.init(chartRef.value)

  chart.setOption({
    title: {
      text: `成员 × 日期 负载（${rangeLabel.value}）`,
      left: 'center',
      textStyle: { fontSize: 15 }
    },
    tooltip: {
      position: 'top',
      formatter: (p: { data?: [number, number, number]; value?: [number, number, number] }) => {
        const tuple = p.data ?? p.value
        if (!tuple) return ''
        const [xi, yi] = tuple
        const date = res.days[xi]
        const name = res.member_names[yi] ?? res.member_ids[yi]
        const cell = res.cells.find((c) => c.date === date && c.user_id === res.member_ids[yi])
        if (!cell) return ''
        const lines = [
          `<b>${name}</b> ${date}`,
          `当日人天合计: <b>${cell.load}</b> · 进行中/阻塞任务数: <b>${cell.task_count}</b>`
        ]
        if (cell.high_urgent_task_count != null && cell.high_urgent_task_count > 0) {
          lines.push(
            `高/紧急并行: <b>${cell.high_urgent_task_count}</b>${
              cell.priority_warning
                ? ' <span style="color:#c0392b">（超过 2 个，请关注）</span>'
                : ''
            }`
          )
        }
        if (cell.tasks.length) {
          lines.push('<hr style="margin:6px 0"/>', '<b>任务</b>')
          for (const t of cell.tasks.slice(0, 12)) {
            const st = t.start_time ? dayjs(t.start_time).format('YYYY-MM-DD') : '-'
            const et = t.end_time ? dayjs(t.end_time).format('YYYY-MM-DD') : '-'
            lines.push(
              `· ${t.title} <span style="opacity:.85">(${st}→${et}) ${formatTaskMeta(t)}</span>`
            )
          }
          if (cell.tasks.length > 12) lines.push(`…共 ${cell.tasks.length} 条`)
        }
        return lines.join('<br/>')
      }
    },
    grid: { left: 140, right: 56, top: 72, bottom: 100 },
    xAxis: {
      type: 'category',
      data: res.days.map((d) => d.slice(5)),
      splitArea: { show: true },
      axisLabel: { rotate: 45 }
    },
    yAxis: {
      type: 'category',
      data: res.member_names.length ? res.member_names : res.member_ids,
      splitArea: { show: true }
    },
    visualMap: {
      min: 0,
      max: maxVal,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 16,
      inRange: {
        color: ['#f0f4f8', '#91bfdb', '#4575b4', '#d73027', '#67001f']
      },
      text: ['高人天', '低 / 空'],
      textStyle: { fontSize: 11 }
    },
    series: [
      {
        name: 'load',
        type: 'heatmap',
        data,
        label: {
          show: true,
          formatter: (p: { data?: [number, number, number]; value?: [number, number, number] }) => {
            const tuple = p.data ?? p.value
            if (!tuple) return ''
            const v = tuple[2]
            const cell = findCell(res, tuple[0], tuple[1])
            if (!cell) return String(v)
            const warn = cell.priority_warning ? '\n⚠' : ''
            return `${v}\n(${cell.task_count})${warn}`
          },
          fontSize: 10
        },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,.25)' }
        }
      }
    ]
  })
}

function findCell(res: TeamWorkloadResponse, xi: number, yi: number): WorkloadCell | undefined {
  const date = res.days[xi]
  const uid = res.member_ids[yi]
  return res.cells.find((c) => c.date === date && c.user_id === uid)
}

function onResize() {
  chart?.resize()
}

async function load() {
  loading.value = true
  try {
    payload.value = await fetchTeamWorkload()
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await load()
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  chart?.dispose()
  chart = null
})

watch([filterMode, () => payload.value], () => {
  if (payload.value) renderChart()
})
</script>

<template>
  <AppLayout>
    <el-card v-loading="loading" shadow="never">
      <template #header>
        <div class="header-row">
          <span class="title">Team Workload</span>
          <el-radio-group v-model="filterMode" size="small">
            <el-radio-button value="all">全部</el-radio-button>
            <el-radio-button value="overload">仅超载</el-radio-button>
            <el-radio-button value="idle">仅空闲</el-radio-button>
          </el-radio-group>
        </div>
      </template>

      <el-row :gutter="16" class="stats">
        <el-col :span="8">
          <el-statistic title="平均人天（全体格点）" :value="stats.avgLoad" :precision="3" />
        </el-col>
        <el-col :span="8">
          <el-statistic title="单日人天&gt;1 的人数" :value="stats.overloadPeople" />
        </el-col>
        <el-col :span="8">
          <el-statistic title="空闲人数（窗口内无任务）" :value="stats.idlePeople" />
        </el-col>
      </el-row>

      <el-alert
        class="hint"
        type="info"
        :closable="false"
        title="仅统计「进行中 / 阻塞」任务。分数为人天：有起止时，按区间内工作日数 N 均摊 min(分数,N)/N；无起止时每个工作日记 0.2 人天。高/紧急任务同一天超过 2 个会在提示中告警（不改变人天合计）。格子为当日人天合计与任务数。"
      />

      <div ref="chartRef" class="chart-box" />
    </el-card>
  </AppLayout>
</template>

<style scoped>
.header-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.title {
  font-weight: 600;
  font-size: 16px;
}
.stats {
  margin-bottom: 16px;
}
.hint {
  margin-bottom: 12px;
}
.chart-box {
  width: 100%;
  height: min(72vh, 720px);
  min-height: 420px;
}
</style>
