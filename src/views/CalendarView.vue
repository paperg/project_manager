<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import dayjs from 'dayjs'
import AppLayout from '@/components/AppLayout.vue'
import { useTaskStore } from '@/stores/task'
import { useAuthStore } from '@/stores/auth'

const taskStore = useTaskStore()
const authStore = useAuthStore()
const selectedDate = ref(new Date())

const STATUTORY_HOLIDAY_MM_DD = new Set(['01-01', '05-01', '10-01', '10-02', '10-03'])
const STATUTORY_HOLIDAY_DATES = new Set<string>([])

function isNonWorkingDay(dateInput: dayjs.ConfigType) {
  const d = dayjs(dateInput)
  if (!d.isValid()) return false
  const weekday = d.day()
  if (weekday === 0 || weekday === 6) return true
  const iso = d.format('YYYY-MM-DD')
  return STATUTORY_HOLIDAY_DATES.has(iso) || STATUTORY_HOLIDAY_MM_DD.has(d.format('MM-DD'))
}

const loadMap = computed(() => {
  const map: Record<string, Record<string, number>> = {}
  for (const task of taskStore.tasks) {
    if (!task.start_time || !task.end_time) continue
    const start = dayjs(task.start_time).startOf('day')
    const end = dayjs(task.end_time).startOf('day')
    let cursor = start
    while (cursor.isBefore(end) || cursor.isSame(end)) {
      if (isNonWorkingDay(cursor)) {
        cursor = cursor.add(1, 'day')
        continue
      }
      const key = cursor.format('YYYY-MM-DD')
      map[key] ||= {}
      map[key][task.owner_name] = (map[key][task.owner_name] || 0) + 1
      cursor = cursor.add(1, 'day')
    }
  }
  return map
})

const dayOccupancy = computed(() => {
  const key = dayjs(selectedDate.value).format('YYYY-MM-DD')
  if (isNonWorkingDay(key)) return []
  const owners = loadMap.value[key] || {}
  return Object.entries(owners)
    .map(([owner, count]) => ({ owner, count }))
    .sort((a, b) => b.count - a.count)
})

onMounted(async () => {
  if (authStore.isManagerView) {
    await taskStore.loadAllTasks()
  } else {
    await taskStore.loadMyTasks()
  }
})
</script>

<template>
  <AppLayout>
    <el-row :gutter="16">
      <el-col :span="16">
        <el-card>
          <template #header>人员占用日历</template>
          <el-calendar v-model="selectedDate">
            <template #date-cell="{ data }">
              <div>
                <div>{{ data.day.split('-').slice(2).join('') }}</div>
                <el-tag
                  v-if="isNonWorkingDay(data.day)"
                  size="small"
                  type="info"
                  style="margin-top: 4px"
                >
                  休息日
                </el-tag>
                <el-tag
                  v-for="(count, owner) in loadMap[data.day] || {}"
                  :key="`${data.day}-${owner}`"
                  size="small"
                  style="margin-top: 4px; margin-right: 4px"
                >
                  {{ owner }}:{{ count }}
                </el-tag>
              </div>
            </template>
          </el-calendar>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card>
          <template #header>当天占用详情（{{ dayjs(selectedDate).format('YYYY-MM-DD') }}）</template>
          <el-empty v-if="dayOccupancy.length === 0" description="当天无任务占用" />
          <el-table v-else :data="dayOccupancy" border>
            <el-table-column prop="owner" label="负责人" />
            <el-table-column prop="count" label="占用任务数" width="110" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </AppLayout>
</template>
