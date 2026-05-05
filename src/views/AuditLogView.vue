<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import dayjs from 'dayjs'
import { ElMessage, ElMessageBox } from 'element-plus'
import AppLayout from '@/components/AppLayout.vue'
import { clearAuditLogs, fetchAuditLogs, type AuditLogItem } from '@/api/audit'

const loading = ref(false)
const clearing = ref(false)
const items = ref<AuditLogItem[]>([])
const total = ref(0)
const pager = reactive({ page: 1, pageSize: 50 })

function roleLabel(role: string) {
  if (role === 'anonymous') return '未登录/无效令牌'
  if (role === 'admin') return '管理员'
  if (role === 'project_manager') return '负责人'
  if (role === 'user') return '成员'
  return role || '-'
}

async function load() {
  loading.value = true
  try {
    const res = await fetchAuditLogs({ page: pager.page, page_size: pager.pageSize })
    items.value = res.items
    total.value = res.total
  } finally {
    loading.value = false
  }
}

async function onClearLogs() {
  try {
    await ElMessageBox.confirm('确认清空全部操作日志？此操作不可恢复。', '清空日志', {
      type: 'warning',
      confirmButtonText: '清空',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  clearing.value = true
  try {
    const { deleted_count } = await clearAuditLogs()
    ElMessage.success(`已清空 ${deleted_count} 条日志`)
    pager.page = 1
    await load()
  } finally {
    clearing.value = false
  }
}

onMounted(load)
</script>

<template>
  <AppLayout>
    <el-card shadow="never">
      <template #header>
        <div class="header-row">
          <div>
            <span class="title">操作日志</span>
            <span class="sub">动作记录操作类型（如登录/注册/任务变更），详情记录具体信息；管理员可见</span>
          </div>
          <el-button type="danger" plain :loading="clearing" @click="onClearLogs">清空日志</el-button>
        </div>
      </template>
      <el-table v-loading="loading" :data="items" border stripe style="width: 100%">
        <el-table-column label="时间" width="178">
          <template #default="{ row }">{{ dayjs(row.created_at).format('YYYY-MM-DD HH:mm:ss') }}</template>
        </el-table-column>
        <el-table-column prop="actor_full_name" label="操作人" width="120" />
        <el-table-column label="角色" width="100">
          <template #default="{ row }">{{ roleLabel(row.actor_role) }}</template>
        </el-table-column>
        <el-table-column prop="action" label="动作" width="160" show-overflow-tooltip />
        <el-table-column prop="detail" label="详情" min-width="220" show-overflow-tooltip />
        <el-table-column prop="resource_type" label="资源类型" width="100" />
        <el-table-column prop="resource_id" label="资源 ID" width="200" show-overflow-tooltip />
      </el-table>
      <el-pagination
        v-model:current-page="pager.page"
        :page-size="pager.pageSize"
        :total="total"
        layout="total, prev, pager, next"
        class="pager"
        @current-change="load"
      />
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
  margin-right: 12px;
}
.sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.pager {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>
