<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import AppLayout from '@/components/AppLayout.vue'
import { formatTaskStatusLabel } from '@/lib/taskLabels'
import { useTaskStore } from '@/stores/task'
import { useAuthStore } from '@/stores/auth'

const taskStore = useTaskStore()
const authStore = useAuthStore()
const chartRef = ref<HTMLDivElement | null>(null)

const totalCount = computed(() => taskStore.tasks.length)
const inProgressCount = computed(
  () => taskStore.tasks.filter((item) => item.status === 'in_progress').length
)

function renderChart() {
  if (!chartRef.value) return
  const chart = echarts.init(chartRef.value)
  chart.setOption({
    tooltip: { trigger: 'item' },
    legend: { top: 'bottom' },
    series: [
      {
        type: 'pie',
        radius: '58%',
        data: [
          { name: '待开始', value: taskStore.tasks.filter((task) => task.status === 'todo').length },
          { name: formatTaskStatusLabel('in_progress'), value: inProgressCount.value },
          { name: '已完成', value: taskStore.tasks.filter((task) => task.status === 'done').length },
          { name: '阻塞', value: taskStore.tasks.filter((task) => task.status === 'blocked').length }
        ]
      }
    ]
  })
}

onMounted(async () => {
  if (authStore.isManagerView) {
    await taskStore.loadAllTasks()
  } else {
    await taskStore.loadMyTasks()
  }
  renderChart()
})
</script>

<template>
  <AppLayout>
    <el-row :gutter="16">
      <el-col :span="8"><el-statistic title="任务总数" :value="totalCount" /></el-col>
      <el-col :span="8"><el-statistic :title="formatTaskStatusLabel('in_progress')" :value="inProgressCount" /></el-col>
      <el-col :span="8"><el-statistic title="完成率(%)" :value="taskStore.doneRate" /></el-col>
    </el-row>
    <el-card style="margin-top: 16px">
      <template #header>任务状态分布图</template>
      <div ref="chartRef" style="height: 380px"></div>
    </el-card>
  </AppLayout>
</template>
