<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import AppLayout from '@/components/AppLayout.vue'
import { fetchUsers } from '@/api/auth'
import { fetchAllTasks } from '@/api/task'
import type { UserInfo } from '@/types'

const users = ref<UserInfo[]>([])
const loading = ref(false)
const chartRef = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null

const scoreChartRows = computed(() =>
  users.value.map((item) => ({ fullName: item.full_name, totalScore: item.total_score }))
)

async function loadData() {
  loading.value = true
  try {
    const [userData, taskData] = await Promise.all([fetchUsers(), fetchAllTasks()])
    const taskOwnerIds = new Set(taskData.items.map((item) => item.owner_id))
    const doneScoreByOwner = new Map<string, number>()
    for (const t of taskData.items) {
      if (t.status !== 'done') continue
      const cur = doneScoreByOwner.get(t.owner_id) ?? 0
      doneScoreByOwner.set(t.owner_id, cur + Number(t.score || 0))
    }
    users.value = [...userData]
      // 统计当前可见项目范围内，所有有任务的用户（含 total_score = 0）。
      .filter((item) => taskOwnerIds.has(item.id))
      .map((item) => ({
        ...item,
        // 用已完成任务实时汇总，避免历史累计字段未回填导致显示为 0。
        total_score: Math.round((doneScoreByOwner.get(item.id) ?? 0) * 100) / 100
      }))
      .sort((a, b) => b.total_score - a.total_score)
  } finally {
    loading.value = false
  }
}

function renderChart() {
  if (!chartRef.value) return
  if (chart) {
    chart.dispose()
    chart = null
  }
  chart = echarts.init(chartRef.value)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 48, right: 20, top: 40, bottom: 80 },
    xAxis: {
      type: 'category',
      data: scoreChartRows.value.map((item) => item.fullName),
      axisLabel: { interval: 0, rotate: 30 }
    },
    yAxis: {
      type: 'value',
      name: '总积分'
    },
    series: [
      {
        type: 'bar',
        data: scoreChartRows.value.map((item) => item.totalScore),
        barMaxWidth: 42,
        itemStyle: { color: '#409eff' },
        label: { show: true, position: 'top' }
      }
    ]
  })
}

function onResize() {
  chart?.resize()
}

onMounted(loadData)

onMounted(() => {
  window.addEventListener('resize', onResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  chart?.dispose()
  chart = null
})

watch(
  () => scoreChartRows.value,
  () => {
    renderChart()
  },
  { deep: true }
)
</script>

<template>
  <AppLayout>
    <el-card>
      <template #header>任务用户积分汇总</template>
      <el-table :data="users" border v-loading="loading">
        <el-table-column type="index" label="排名" width="90" />
        <el-table-column prop="full_name" label="用户" min-width="180" />
        <el-table-column prop="total_score" label="总积分" width="140" />
      </el-table>
      <el-divider />
      <div class="chart-title">积分柱状图（姓名 / 总积分）</div>
      <div ref="chartRef" class="score-chart" />
    </el-card>
  </AppLayout>
</template>

<style scoped>
.chart-title {
  margin-bottom: 8px;
  font-weight: 600;
}

.score-chart {
  width: 100%;
  height: 360px;
}
</style>
