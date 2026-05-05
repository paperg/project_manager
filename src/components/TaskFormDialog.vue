<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import dayjs from 'dayjs'
import { fetchTaskGroupingLabels } from '@/api/task'
import { formatTaskEnumLabel } from '@/lib/taskLabels'
import type { ProjectItem, TaskItem, UserInfo } from '@/types'

const STATUS_OPTIONS: { value: TaskItem['status']; label: string }[] = [
  { value: 'todo', label: formatTaskEnumLabel('todo') },
  { value: 'in_progress', label: formatTaskEnumLabel('in_progress') },
  { value: 'done', label: formatTaskEnumLabel('done') },
  { value: 'blocked', label: formatTaskEnumLabel('blocked') }
]

const PRIORITY_OPTIONS: { value: TaskItem['priority']; label: string }[] = [
  { value: 'low', label: formatTaskEnumLabel('low') },
  { value: 'medium', label: formatTaskEnumLabel('medium') },
  { value: 'high', label: formatTaskEnumLabel('high') },
  { value: 'urgent', label: formatTaskEnumLabel('urgent') }
]

const props = defineProps<{
  visible: boolean
  modelValue?: TaskItem | null
  canEditScore?: boolean
  projects?: ProjectItem[]
  users?: UserInfo[]
  canAssignOwner?: boolean
}>()

const emit = defineEmits<{
  'update:visible': [value: boolean]
  submit: [payload: Partial<TaskItem>]
}>()

const form = reactive<Partial<TaskItem>>({
  title: '',
  description: '',
  status: 'todo',
  priority: 'medium',
  progress: 0,
  start_time: null,
  end_time: null,
  main_task: '',
  module: '',
  tags: [],
  score: 0
})

const groupingFromApi = reactive<{ main_tasks: string[]; modules: string[] }>({
  main_tasks: [],
  modules: []
})

const mainTaskComboOptions = computed(() => {
  const set = new Set(groupingFromApi.main_tasks)
  const cur = typeof form.main_task === 'string' ? form.main_task.trim() : ''
  if (cur) set.add(cur)
  return [...set].sort((a, b) => a.localeCompare(b, 'zh-CN'))
})

const moduleComboOptions = computed(() => {
  const set = new Set(groupingFromApi.modules)
  const cur = typeof form.module === 'string' ? form.module.trim() : ''
  if (cur) set.add(cur)
  return [...set].sort((a, b) => a.localeCompare(b, 'zh-CN'))
})

const dialogVisible = computed({
  get: () => props.visible,
  set: (value: boolean) => emit('update:visible', value)
})

let syncingStatusProgress = false

function applyCompletionEndTime() {
  form.end_time = dayjs().format('YYYY-MM-DD')
}

watch(
  () => props.modelValue,
  (value) => {
    if (!value) {
      Object.assign(form, {
        title: '',
        description: '',
        status: 'todo',
        priority: 'medium',
        progress: 0,
        start_time: null,
        end_time: null,
        main_task: '',
        module: '',
        project_id: null,
        project_name: null,
        owner_id: null,
        owner_name: null,
        tags: [],
        score: 0
      })
      return
    }
    Object.assign(form, value)
    form.main_task = value.main_task ?? ''
    form.module = value.module ?? ''
    if (!form.project_id && props.projects?.length) {
      form.project_id = props.projects[0].id
    }
  },
  { immediate: true }
)

watch(
  () => props.projects,
  (projects) => {
    if (!projects?.length) return
    if (!form.project_id) {
      form.project_id = projects[0].id
    }
  },
  { immediate: true, deep: true }
)

watch(
  () => dialogVisible.value,
  async (open) => {
    if (!open) return
    try {
      const data = await fetchTaskGroupingLabels()
      groupingFromApi.main_tasks = data.main_tasks
      groupingFromApi.modules = data.modules
    } catch {
      /* ElMessage from http interceptor */
    }
  }
)

watch(
  () => form.status,
  (status) => {
    if (syncingStatusProgress) return
    syncingStatusProgress = true
    if (status === 'done') {
      form.progress = 100
      applyCompletionEndTime()
    } else if (status === 'todo') {
      form.progress = 0
    }
    syncingStatusProgress = false
  }
)

watch(
  () => form.progress,
  (progressValue) => {
    if (syncingStatusProgress) return
    syncingStatusProgress = true
    const normalized = Number.isFinite(progressValue) ? Math.max(0, Math.min(100, Number(progressValue))) : 0
    if (normalized !== progressValue) {
      form.progress = normalized
    }
    if (normalized === 100) {
      form.status = 'done'
      applyCompletionEndTime()
    } else if (normalized === 0) {
      form.status = 'todo'
    } else if (form.status === 'todo' || form.status === 'done') {
      form.status = 'in_progress'
    }
    syncingStatusProgress = false
  }
)

function onSubmit() {
  const payload = { ...form }
  payload.main_task = typeof payload.main_task === 'string' ? payload.main_task.trim() : ''
  payload.module = typeof payload.module === 'string' ? payload.module.trim() : ''
  emit('submit', payload)
  dialogVisible.value = false
}
</script>

<template>
  <el-dialog v-model="dialogVisible" :title="modelValue ? '编辑任务' : '新建任务'" width="780">
    <el-form label-width="110px">
      <el-form-item label="子任务">
        <el-input v-model="form.title" placeholder="子任务名称" />
      </el-form-item>
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="主任务">
            <el-select
              v-model="form.main_task"
              filterable
              clearable
              allow-create
              default-first-option
              placeholder="选择已有或输入新的主任务"
              style="width: 100%"
            >
              <el-option v-for="x in mainTaskComboOptions" :key="x" :label="x" :value="x" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="模块">
            <el-select
              v-model="form.module"
              filterable
              clearable
              allow-create
              default-first-option
              placeholder="选择已有或输入新的模块"
              style="width: 100%"
            >
              <el-option v-for="x in moduleComboOptions" :key="x" :label="x" :value="x" />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
      <el-form-item label="备注">
        <el-input v-model="form.description" type="textarea" />
      </el-form-item>
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="状态">
            <el-select v-model="form.status">
              <el-option v-for="o in STATUS_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="优先级">
            <el-select v-model="form.priority">
              <el-option v-for="o in PRIORITY_OPTIONS" :key="o.value" :label="o.label" :value="o.value" />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
      <el-form-item label="项目">
        <el-select v-model="form.project_id" clearable>
          <el-option
            v-for="project in projects || []"
            :key="project.id"
            :label="project.name"
            :value="project.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item v-if="canAssignOwner" label="负责人">
        <el-select v-model="form.owner_id" clearable>
          <el-option v-for="item in users || []" :key="item.id" :label="item.full_name" :value="item.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="进度">
        <el-slider v-model="form.progress" />
      </el-form-item>
      <el-row :gutter="12">
        <el-col :span="12">
          <el-form-item label="开始时间">
            <el-date-picker v-model="form.start_time" type="date" value-format="YYYY-MM-DD" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="结束时间">
            <el-date-picker v-model="form.end_time" type="date" value-format="YYYY-MM-DD" />
          </el-form-item>
        </el-col>
      </el-row>
      <el-form-item v-if="canEditScore" label="任务分数">
        <el-input-number v-model="form.score" :step="0.1" :precision="2" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" @click="onSubmit">保存</el-button>
    </template>
  </el-dialog>
</template>
