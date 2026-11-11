<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RefreshCw, Search } from 'lucide-vue-next'
import { api } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { dateTime, roleLabels } from '../utils/format'
import type { AuditLogRow } from '../types'
import StatePanel from '../components/StatePanel.vue'
const { loading, error, execute } = useAsyncState()
const rows = ref<AuditLogRow[]>([])
const actions = ref<string[]>([])
const total = ref(0)
const page = ref(1)
const actor = ref('')
const action = ref('')
const targetType = ref('')
const actionLabels: Record<string, string> = {
  LOGIN: '登录',
  USER_CREATE: '创建账号',
  USER_UPDATE: '修改账号',
  USER_PASSWORD_RESET: '重置密码',
  CONTRACT_UPLOAD: '上传合同',
  CONTRACT_VERSION_UPLOAD: '上传新版本',
  CONTRACT_ATTACHMENT_ADD: '补充材料',
  CONTRACT_DELETE: '删除合同',
  REVIEW_CLAIM: '领取审核',
  REVIEW_RELEASE: '释放审核',
  REVIEW_ROUND_START: '发起复核',
  REVIEW_SUBMIT: '提交审核结论',
  CONTRACT_APPROVE: '审批通过',
  CONTRACT_APPROVAL_DECISION: '审批结论',
}
function label(code: string) {
  return actionLabels[code] || code
}
function detailText(row: AuditLogRow) {
  const entries = Object.entries(row.detail || {}).filter(([, value]) => value !== null && value !== '')
  if (!entries.length) return '—'
  return entries.map(([key, value]) => `${key}=${String(value)}`).join(' · ')
}
async function load() {
  await execute(async () => {
    const { data } = await api.get<{
      items: AuditLogRow[]
      total: number
      actions: string[]
    }>('/audit-logs', {
      params: {
        actor: actor.value,
        action: action.value || undefined,
        target_type: targetType.value || undefined,
        page: page.value,
        page_size: 20,
      },
    })
    rows.value = data.items
    total.value = data.total
    actions.value = data.actions
  })
}
function filter() {
  page.value = 1
  void load()
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">AUDIT TRAIL</span>
        <h1>操作日志</h1>
        <p>记录账号、合同、审核与审批的关键动作；不记录合同正文、密码或模型密钥。</p>
      </div>
      <div class="page-actions">
        <el-button @click="load"><RefreshCw :size="15" /> 刷新</el-button>
      </div>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-input
          v-model="actor"
          placeholder="操作人名称"
          clearable
          aria-label="按操作人筛选"
          @keyup.enter="filter"
          @clear="filter"
        >
          <template #prefix><Search :size="17" /></template>
        </el-input>
        <el-select v-model="action" placeholder="全部动作" clearable aria-label="按动作筛选" @change="filter">
          <el-option v-for="code in actions" :key="code" :label="label(code)" :value="code" />
        </el-select>
        <el-select
          v-model="targetType"
          placeholder="全部对象"
          clearable
          aria-label="按对象类型筛选"
          @change="filter"
        >
          <el-option label="合同" value="contract" />
          <el-option label="用户" value="user" />
        </el-select>
        <el-button @click="filter">查询</el-button>
        <span class="filter-total">共 {{ total }} 条</span>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="!rows.length"
        title="暂无日志"
        description="当有人登录、上传合同、审核或审批后，这里会出现记录。"
        @retry="load"
      >
        <el-table :data="rows">
          <el-table-column label="时间" min-width="165">
            <template #default="{ row }">{{ dateTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作人" min-width="150">
            <template #default="{ row }">
              <strong>{{ row.actor_name || '系统' }}</strong>
              <small class="muted"> {{ roleLabels[row.actor_role] || row.actor_role }}</small>
            </template>
          </el-table-column>
          <el-table-column label="动作" min-width="130">
            <template #default="{ row }">{{ label(row.action) }}</template>
          </el-table-column>
          <el-table-column label="对象" min-width="200">
            <template #default="{ row }">
              <router-link v-if="row.target_type === 'contract'" :to="`/contracts/${row.target_id}`">
                {{ row.contract_name || `合同 #${row.target_id}` }}
              </router-link>
              <span v-else-if="row.target_type === 'user'">用户 #{{ row.target_id }}</span>
              <span v-else>—</span>
            </template>
          </el-table-column>
          <el-table-column label="详情" min-width="260">
            <template #default="{ row }"><span class="muted">{{ detailText(row) }}</span></template>
          </el-table-column>
          <el-table-column label="来源 IP" width="130">
            <template #default="{ row }">{{ row.ip || '—' }}</template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <div class="table-footer">
        <span>审计日志仅管理员可见</span>
        <el-pagination
          v-model:current-page="page"
          :page-size="20"
          :total="total"
          layout="prev,pager,next"
          @current-change="load"
        />
      </div>
    </section>
  </div>
</template>
