<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ClipboardCheck, RefreshCw } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { contractTypes, dateTime, decisionLabels } from '../utils/format'
import type { ApprovalDecision, Contract, ContractApproval } from '../types'
import StatePanel from '../components/StatePanel.vue'
import StatusBadge from '../components/StatusBadge.vue'
const router = useRouter()
const { loading, error, execute } = useAsyncState()
const tab = ref<'pending' | 'history'>('pending')
const pending = ref<Contract[]>([])
const history = ref<ContractApproval[]>([])
const total = ref(0)
const page = ref(1)
const dialog = ref(false)
const target = ref<Contract>()
const form = ref<{ decision: ApprovalDecision; comment: string }>({ decision: 'APPROVED', comment: '' })
const busy = ref(false)
const decisions = Object.entries(decisionLabels).map(([value, label]) => ({ value, label }))
async function load() {
  await execute(async () => {
    if (tab.value === 'pending') {
      const { data } = await api.get<{ items: Contract[]; total: number }>('/approvals/pending', {
        params: { page: page.value, page_size: 10 },
      })
      pending.value = data.items
      total.value = data.total
    } else {
      const { data } = await api.get<{ items: ContractApproval[]; total: number }>(
        '/approvals/history',
        { params: { page: page.value, page_size: 10 } },
      )
      history.value = data.items
      total.value = data.total
    }
  })
}
function switchTab(value: 'pending' | 'history') {
  tab.value = value
  page.value = 1
  void load()
}
function openDecision(row: Contract) {
  target.value = row
  form.value = { decision: 'APPROVED', comment: '' }
  dialog.value = true
}
async function submit() {
  if (!target.value) return
  busy.value = true
  try {
    await api.post(`/contracts/${target.value.id}/approvals`, form.value)
    ElMessage.success(`已记录审批结论：${decisionLabels[form.value.decision]}`)
    dialog.value = false
    await load()
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">FINAL APPROVAL</span>
        <h1>合同审批</h1>
        <p>法务审核通过后由审批人做出最终决定；审批意见、时间与结论全部留痕。</p>
      </div>
      <div class="page-actions">
        <el-button @click="load"><RefreshCw :size="15" /> 刷新</el-button>
      </div>
    </div>
    <section class="panel">
      <div class="review-tabs" role="tablist">
        <button
          role="tab"
          :aria-selected="tab === 'pending'"
          :class="{ active: tab === 'pending' }"
          @click="switchTab('pending')"
        >
          待审批合同
        </button>
        <button
          role="tab"
          :aria-selected="tab === 'history'"
          :class="{ active: tab === 'history' }"
          @click="switchTab('history')"
        >
          审批历史
        </button>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="tab === 'pending' ? !pending.length : !history.length"
        title="暂无记录"
        :description="tab === 'pending' ? '当前没有等待审批的合同。' : '你还没有提交过审批结论。'"
        @retry="load"
      >
        <el-table v-if="tab === 'pending'" :data="pending">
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
          <el-table-column label="风险评分" width="100">
            <template #default="{ row }">
              <strong class="score-number" :class="{ high: row.risk_score > 60 }">{{ row.risk_score }}</strong>
            </template>
          </el-table-column>
          <el-table-column label="法务结论" min-width="150">
            <template #default="{ row }">{{ row.last_conclusion_label || '—' }}</template>
          </el-table-column>
          <el-table-column label="流程" min-width="120">
            <template #default="{ row }"><StatusBadge :status="row.workflow_status" /></template>
          </el-table-column>
          <el-table-column label="操作" width="170" fixed="right">
            <template #default="{ row }">
              <el-button type="primary" size="small" @click="openDecision(row)">
                <ClipboardCheck :size="14" /> 审批
              </el-button>
              <el-button size="small" text @click="router.push(`/contracts/${row.id}`)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-table v-else :data="history">
          <el-table-column label="合同" min-width="240">
            <template #default="{ row }">
              <router-link :to="`/contracts/${row.contract_id}`"><strong>{{ row.contract_name }}</strong></router-link>
              <small class="muted"> V{{ row.contract_version }}</small>
            </template>
          </el-table-column>
          <el-table-column label="审批结论" min-width="120">
            <template #default="{ row }">{{ row.decision_label }}</template>
          </el-table-column>
          <el-table-column label="审批人" min-width="110">
            <template #default="{ row }">{{ row.approver_name }}</template>
          </el-table-column>
          <el-table-column label="审批意见" min-width="220">
            <template #default="{ row }">{{ row.comment || '—' }}</template>
          </el-table-column>
          <el-table-column label="时间" min-width="160">
            <template #default="{ row }">{{ dateTime(row.decided_at) }}</template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <div class="table-footer">
        <span>共 {{ total }} 条记录</span>
        <el-pagination
          v-model:current-page="page"
          :page-size="10"
          :total="total"
          layout="prev,pager,next"
          @current-change="load"
        />
      </div>
    </section>
    <el-dialog v-model="dialog" :title="`审批：${target?.name || ''}`" width="520px">
      <p class="muted">
        风险评分 {{ target?.risk_score ?? '—' }} · 法务结论 {{ target?.last_conclusion_label || '—' }} ·
        业务版本 V{{ target?.version }}
      </p>
      <el-form label-position="top">
        <el-form-item label="审批结论">
          <el-select v-model="form.decision" aria-label="审批结论">
            <el-option
              v-for="option in decisions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="审批意见">
          <el-input v-model="form.comment" type="textarea" :rows="3" maxlength="2000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="busy" @click="submit">提交审批</el-button>
      </template>
    </el-dialog>
  </div>
</template>
<style scoped>
.review-tabs {
  display: flex;
  gap: 6px;
  margin: 4px 0 12px;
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
