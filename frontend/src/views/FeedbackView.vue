<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Download, Search, ThumbsUp, ThumbsDown, MessagesSquare } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { api, download, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { useAuthStore } from '../stores/auth'
import { dateTime } from '../utils/format'
import type { Feedback } from '../types'
import StatePanel from '../components/StatePanel.vue'
import RiskBadge from '../components/RiskBadge.vue'
const { loading, error, execute } = useAsyncState(),
  auth = useAuthStore(),
  rows = ref<Feedback[]>([]),
  q = ref(''),
  filter = ref('ALL'),
  exporting = ref(false)
const visible = computed(() =>
  rows.value.filter(
    (row) =>
      (filter.value === 'ALL' || row.is_correct === (filter.value === 'CORRECT')) &&
      `${row.contract_name}${row.risk.risk_name}${row.comment}`.includes(q.value),
  ),
)
async function load() {
  await execute(async () => {
    rows.value = (await api.get<Feedback[]>('/feedback')).data
  })
}
async function exportData(format: string) {
  exporting.value = true
  try {
    await download(`/feedback/export/${format}`, `contract-feedback.${format}`)
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    exporting.value = false
  }
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">HUMAN FEEDBACK / CONTINUOUS IMPROVEMENT</span>
        <h1>审核反馈数据</h1>
        <p>沉淀真实人工标注，关联风险、模型与 Prompt 版本，为后续优化提供依据。</p>
      </div>
      <el-dropdown v-if="auth.isAdmin" @command="exportData">
        <el-button type="primary" size="large" :loading="exporting">
          <Download :size="17" />
          导出标注数据
        </el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="json">导出 JSON</el-dropdown-item>
            <el-dropdown-item command="jsonl">导出 JSONL</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
    <div class="feedback-stats">
      <section>
        <MessagesSquare :size="22" />
        <div>
          <strong>{{ rows.length }}</strong>
          <span>累计人工反馈</span>
        </div>
      </section>
      <section>
        <ThumbsUp :size="22" />
        <div>
          <strong>{{ rows.filter((r) => r.is_correct).length }}</strong>
          <span>标注为正确</span>
        </div>
      </section>
      <section>
        <ThumbsDown :size="22" />
        <div>
          <strong>{{ rows.filter((r) => !r.is_correct).length }}</strong>
          <span>标注为误报</span>
        </div>
      </section>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-input v-model="q" placeholder="搜索合同、风险或备注" clearable aria-label="搜索反馈">
          <template #prefix><Search :size="16" /></template>
        </el-input>
        <el-radio-group v-model="filter">
          <el-radio-button value="ALL">全部反馈</el-radio-button>
          <el-radio-button value="CORRECT">正确</el-radio-button>
          <el-radio-button value="INCORRECT">误报</el-radio-button>
        </el-radio-group>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="!visible.length"
        title="还没有匹配的反馈"
        description="在合同详情的风险卡片上标记正确或误报，也可以修正等级和建议。"
        @retry="load"
      >
        <el-table :data="visible">
          <el-table-column type="expand">
            <template #default="{ row }">
              <div class="feedback-expanded">
                <h4>原始证据</h4>
                <p>{{ row.risk.evidence }}</p>
                <h4>人工修正</h4>
                <p>
                  类型：{{ row.corrected_risk_type || '未修改' }} · 等级：{{
                    row.corrected_risk_level || '未修改'
                  }}
                </p>
                <p>{{ row.corrected_suggestion || '未填写修正建议' }}</p>
                <p>备注：{{ row.comment || '无' }}</p>
                <p class="muted">
                  模型：{{ row.risk.provider }} / {{ row.risk.model }} · Prompt
                  {{ row.risk.prompt_version }} · 审核 v{{ row.risk.review_version }}
                </p>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="合同名称" min-width="200">
            <template #default="{ row }">
              <router-link :to="`/contracts/${row.contract_id}`">{{ row.contract_name }}</router-link>
            </template>
          </el-table-column>
          <el-table-column label="风险判断" min-width="210">
            <template #default="{ row }">
              <RiskBadge :level="row.risk.risk_level" />
              <span>{{ row.risk.risk_name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="人工标注" width="115">
            <template #default="{ row }">
              <span :class="['feedback-label', row.is_correct ? 'correct' : 'incorrect']">
                <ThumbsUp v-if="row.is_correct" :size="13" />
                <ThumbsDown v-else :size="13" />
                {{ row.is_correct ? '正确' : '误报' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="模型 / 版本" min-width="145">
            <template #default="{ row }">
              <span class="tag-outline">{{ row.risk.provider }} · v{{ row.risk.review_version }}</span>
            </template>
          </el-table-column>
          <el-table-column label="反馈时间" min-width="180">
            <template #default="{ row }">{{ dateTime(row.updated_at) }}</template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <p class="library-footnote">
        标注数量与比例不是模型准确率。导出包含合同证据，用于企业内部评测与训练前需完成数据审查。
      </p>
    </section>
  </div>
</template>
