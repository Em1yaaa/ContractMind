<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowUpRight, Inbox, RefreshCw, Search, Send } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { contractTypes, dateTime, workflowLabel } from '../utils/format'
import type { Contract, WorkflowSummary } from '../types'
import StatePanel from '../components/StatePanel.vue'
import StatusBadge from '../components/StatusBadge.vue'
const router = useRouter()
const { loading, error, execute } = useAsyncState()
const scope = ref<'pool' | 'mine' | 'reviewed'>('pool')
const rows = ref<Contract[]>([])
const total = ref(0)
const page = ref(1)
const q = ref('')
const summary = ref<WorkflowSummary>()
const busy = ref(0)
const tabs = [
  { value: 'pool', label: '待领取' },
  { value: 'mine', label: '我的审核任务' },
  { value: 'reviewed', label: '我已审核' },
] as const
const emptyText = computed(() =>
  scope.value === 'pool'
    ? '当前共享池没有待领取合同。AI 预审完成后会自动进入这里。'
    : scope.value === 'mine'
      ? '你还没有领取中的合同。'
      : '你还没有提交过审核结论。',
)
async function load() {
  await execute(async () => {
    const { data } = await api.get<{ items: Contract[]; total: number }>('/review-pool', {
      params: { scope: scope.value, q: q.value, page: page.value, page_size: 10 },
    })
    rows.value = data.items
    total.value = data.total
    summary.value = (await api.get<WorkflowSummary>('/workflow/summary')).data
  })
}
function switchScope(value: 'pool' | 'mine' | 'reviewed') {
  scope.value = value
  page.value = 1
  void load()
}
async function claim(row: Contract) {
  busy.value = row.id
  try {
    await api.post(`/contracts/${row.id}/claim`)
    ElMessage.success('已领取，可以开始人工审核')
    await load()
    await router.push(`/contracts/${row.id}`)
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = 0
  }
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">SHARED LEGAL POOL</span>
        <h1>共享审核池</h1>
        <p>全公司经办人提交的合同统一进入这里，所有法务审核员都可以领取与复核。</p>
      </div>
      <div class="page-actions">
        <span class="tag-outline">待领取 {{ summary?.pool_size ?? 0 }}</span>
        <span class="tag-outline">我的任务 {{ summary?.my_reviewing ?? 0 }}</span>
        <el-button @click="load"><RefreshCw :size="15" /> 刷新</el-button>
      </div>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-input
          v-model="q"
          placeholder="搜索合同名称"
          clearable
          aria-label="搜索合同名称"
          @keyup.enter="load"
          @clear="load"
        >
          <template #prefix><Search :size="17" /></template>
        </el-input>
        <el-button @click="load">查询</el-button>
        <span class="filter-total">共 {{ total }} 份合同</span>
      </div>
      <div class="review-tabs" role="tablist">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          role="tab"
          :aria-selected="scope === tab.value"
          :class="{ active: scope === tab.value }"
          @click="switchScope(tab.value)"
        >
          {{ tab.label }}
        </button>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="!rows.length"
        title="暂无合同"
        :description="emptyText"
        @retry="load"
      >
        <el-table :data="rows">
          <el-table-column label="合同" min-width="260">
            <template #default="{ row }">
              <div class="file-cell">
                <span class="file-symbol">{{ row.file_type.toUpperCase() }}</span>
                <div>
                  <router-link :to="`/contracts/${row.id}`"><strong>{{ row.name }}</strong></router-link>
                  <small>V{{ row.version }} · 提交人 {{ row.owner_name || '—' }}</small>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="类型" min-width="100">
            <template #default="{ row }">{{ contractTypes[row.contract_type] }}</template>
          </el-table-column>
          <el-table-column label="AI 风险" width="100">
            <template #default="{ row }">
              <strong v-if="row.status === 'COMPLETED'" class="score-number" :class="{ high: row.risk_score > 60 }">
                {{ row.risk_score }}
              </strong>
              <span v-else>—</span>
            </template>
          </el-table-column>
          <el-table-column label="流程" min-width="130">
            <template #default="{ row }">
              <StatusBadge :status="row.workflow_status" />
              <small v-if="row.claimed_by_name" class="muted"> {{ row.claimed_by_name }}</small>
            </template>
          </el-table-column>
          <el-table-column label="提交时间" min-width="160">
            <template #default="{ row }">{{ dateTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="190" fixed="right">
            <template #default="{ row }">
              <el-button
                v-if="scope === 'pool' && !row.claimed_by_id"
                type="primary"
                size="small"
                :loading="busy === row.id"
                @click="claim(row)"
              >
                <Inbox :size="14" /> 领取
              </el-button>
              <el-button v-else size="small" @click="router.push(`/contracts/${row.id}`)">
                <Send v-if="scope === 'mine'" :size="14" />
                <ArrowUpRight v-else :size="14" />
                {{ scope === 'mine' ? '继续审核' : '查看' }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <div class="table-footer">
        <span>{{ workflowLabel(rows[0]?.workflow_status) }}</span>
        <el-pagination
          v-model:current-page="page"
          :page-size="10"
          :total="total"
          layout="prev,pager,next"
          @current-change="load"
        />
      </div>
    </section>
  </div>
</template>
<style scoped>
.review-tabs {
  display: flex;
  gap: 6px;
  margin: 4px 0 12px;
  flex-wrap: wrap;
}
.review-tabs button {
  border: 1px solid rgba(15, 44, 92, 0.14);
  background: #fff;
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 0.82rem;
  cursor: pointer;
  color: #334155;
}
.review-tabs button.active {
  background: #0f2c5c;
  border-color: #0f2c5c;
  color: #fff;
}
</style>
