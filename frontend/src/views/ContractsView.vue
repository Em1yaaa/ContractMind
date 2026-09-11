<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Plus, Search, Trash2, ArrowUpRight } from 'lucide-vue-next'
import { ElMessageBox, ElMessage } from 'element-plus'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { contractTypes, dateTime, statuses, sizeLabel } from '../utils/format'
import type { Contract } from '../types'
import StatePanel from '../components/StatePanel.vue'
import StatusBadge from '../components/StatusBadge.vue'
const router = useRouter(),
  route = useRoute(),
  { loading, error, execute } = useAsyncState()
const contracts = ref<Contract[]>([]),
  total = ref(0),
  page = ref(1),
  q = ref(String(route.query.q || '')),
  type = ref(''),
  status = ref('')
async function load() {
  await execute(async () => {
    const { data } = await api.get<{ items: Contract[]; total: number }>('/contracts', {
      params: {
        q: q.value,
        contract_type: type.value || undefined,
        status: status.value || undefined,
        page: page.value,
        page_size: 10,
      },
    })
    contracts.value = data.items
    total.value = data.total
  })
}
function filter() {
  page.value = 1
  void load()
}
async function remove(row: Contract) {
  try {
    await ElMessageBox.confirm(
      `将删除「${row.name}」的原文件、全部审核版本与反馈。此操作不可恢复。`,
      '删除合同',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' },
    )
    await api.delete(`/contracts/${row.id}`)
    ElMessage.success('合同已删除')
    await load()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(errorMessage(e))
  }
}
watch(
  () => route.query.q,
  (value) => {
    q.value = String(value || '')
    filter()
  },
)
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">CONTRACT LIBRARY</span>
        <h1>合同管理</h1>
        <p>统一管理合同原件、审核结果与历史版本。</p>
      </div>
      <el-button type="primary" size="large" @click="router.push('/review')">
        <Plus :size="18" />
        上传新合同
      </el-button>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-input
          v-model="q"
          placeholder="搜索合同名称"
          clearable
          aria-label="搜索合同名称"
          @keyup.enter="filter"
          @clear="filter"
        >
          <template #prefix><Search :size="17" /></template>
        </el-input>
        <el-select
          v-model="type"
          placeholder="全部合同类型"
          clearable
          aria-label="按合同类型筛选"
          @change="filter"
        >
          <el-option v-for="(label, value) in contractTypes" :key="value" :label="label" :value="value" />
        </el-select>
        <el-select
          v-model="status"
          placeholder="全部审核状态"
          clearable
          aria-label="按状态筛选"
          @change="filter"
        >
          <el-option v-for="(label, value) in statuses" :key="value" :label="label" :value="value" />
        </el-select>
        <el-button @click="filter">查询</el-button>
        <span class="filter-total">共 {{ total }} 份合同</span>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="!contracts.length"
        title="没有找到合同"
        description="调整搜索条件，或上传新合同开始审核。"
        @retry="load"
      >
        <el-table :data="contracts">
          <el-table-column label="合同名称" min-width="270">
            <template #default="{ row }">
              <div class="file-cell">
                <span class="file-symbol">{{ row.file_type.toUpperCase() }}</span>
                <div>
                  <router-link :to="`/contracts/${row.id}`">
                    <strong>{{ row.name }}</strong>
                  </router-link>
                  <small>
                    {{ sizeLabel(row.file_size) }} ·
                    {{ row.review_version ? `审核版本 v${row.review_version}` : '尚未审核' }}
                  </small>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="合同类型" min-width="105">
            <template #default="{ row }">{{ contractTypes[row.contract_type] }}</template>
          </el-table-column>
          <el-table-column label="状态" min-width="110">
            <template #default="{ row }"><StatusBadge :status="row.status" /></template>
          </el-table-column>
          <el-table-column label="风险数" prop="risk_count" width="85" />
          <el-table-column label="风险评分" width="95">
            <template #default="{ row }">
              <strong
                v-if="row.status === 'COMPLETED'"
                class="score-number"
                :class="{ high: row.risk_score > 60 }"
              >
                {{ row.risk_score }}
              </strong>
              <span v-else>—</span>
            </template>
          </el-table-column>
          <el-table-column label="上传时间" min-width="170">
            <template #default="{ row }">{{ dateTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="112" fixed="right">
            <template #default="{ row }">
              <el-button text aria-label="打开审核详情" @click="router.push(`/contracts/${row.id}`)">
                <ArrowUpRight :size="18" />
              </el-button>
              <el-button
                text
                type="danger"
                aria-label="删除合同"
                :disabled="['PARSING', 'PARSED', 'ANALYZING'].includes(row.status)"
                @click="remove(row)"
              >
                <Trash2 :size="16" />
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <div class="table-footer">
        <span>文件与结果均保存在当前部署环境中</span>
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
