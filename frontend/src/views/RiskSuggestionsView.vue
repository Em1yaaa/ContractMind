<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Lightbulb, Pencil, Plus, Search, Trash2 } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { useAuthStore } from '../stores/auth'
import { contractTypes } from '../utils/format'
import type { RiskSuggestionLibraryRow, SuggestionOptions } from '../types'
import StatePanel from '../components/StatePanel.vue'

const props = defineProps<{ embedded?: boolean }>()
const auth = useAuthStore()
const { loading, error, execute } = useAsyncState()
const rows = ref<RiskSuggestionLibraryRow[]>([])
const options = ref<SuggestionOptions>({
  risk_types: [],
  contract_types: [],
  party_roles: [],
  actions: [],
  standard_clauses: [],
})
const q = ref('')
const riskFilter = ref('')
const enabledFilter = ref<boolean | undefined>()
const dialog = ref(false)
const editingId = ref<number | null>(null)
const busy = ref(false)
const formError = ref('')
const form = ref<RiskSuggestionLibraryRow>(blank())

const enabledCount = computed(() => rows.value.filter((row) => row.enabled).length)
const riskName = computed(() => {
  const map = new Map(options.value.risk_types.map((item) => [item.code, item.name]))
  return (code: string) => map.get(code) || code
})
const actionName = computed(() => {
  const map = new Map(options.value.actions.map((item) => [item.code, item.label]))
  return (code: string) => map.get(code) || code
})
const roleName = computed(() => {
  const map = new Map(options.value.party_roles.map((item) => [item.code, item.label]))
  return (code: string) => map.get(code) || code
})

function blank(): RiskSuggestionLibraryRow {
  return {
    risk_type: '',
    applicable_contract_types: [],
    party_role: 'ANY',
    condition_text: '',
    name: '',
    description: '',
    recommended_action: 'REPLACE',
    template_text: '',
    alternatives: [],
    is_mandatory: false,
    standard_clause_id: null,
    priority: 50,
    enabled: true,
  }
}

async function load() {
  await execute(async () => {
    if (!options.value.risk_types.length) {
      options.value = (await api.get<SuggestionOptions>('/risk-suggestions/options')).data
    }
    const { data } = await api.get<RiskSuggestionLibraryRow[]>('/risk-suggestions', {
      params: {
        q: q.value,
        risk_type: riskFilter.value || undefined,
        enabled: enabledFilter.value,
      },
    })
    rows.value = data
  })
}

function clearEnabled() {
  enabledFilter.value = undefined
  void load()
}
function openCreate() {
  editingId.value = null
  form.value = blank()
  formError.value = ''
  dialog.value = true
}
function openEdit(row: RiskSuggestionLibraryRow) {
  editingId.value = row.id || null
  form.value = {
    ...row,
    applicable_contract_types: [...(row.applicable_contract_types || [])],
    alternatives: (row.alternatives || []).map((item) => ({ ...item })),
  }
  formError.value = ''
  dialog.value = true
}
function addAlternative() {
  form.value.alternatives.push({ label: '', text: '' })
}
function removeAlternative(index: number) {
  form.value.alternatives.splice(index, 1)
}
async function save() {
  if (!form.value.risk_type || !form.value.name.trim() || !form.value.template_text.trim()) {
    formError.value = '请填写风险类型、建议名称和具体建议文本'
    return
  }
  const payload = {
    ...form.value,
    alternatives: form.value.alternatives.filter((item) => item.text.trim()),
  }
  busy.value = true
  formError.value = ''
  try {
    if (editingId.value) {
      await api.put(`/risk-suggestions/${editingId.value}`, payload)
      ElMessage.success('已保存，下次审核将使用新建议')
    } else {
      await api.post('/risk-suggestions', payload)
      ElMessage.success('已保存，下次审核将使用新建议')
    }
    dialog.value = false
    await load()
  } catch (e) {
    formError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
async function toggle(row: RiskSuggestionLibraryRow, value: boolean) {
  try {
    await api.put(`/risk-suggestions/${row.id}`, { ...row, enabled: value })
    row.enabled = value
    ElMessage.success(value ? '已启用' : '已停用')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
async function remove(row: RiskSuggestionLibraryRow) {
  try {
    await ElMessageBox.confirm(`删除「${row.name}」？已生成的合同建议记录仍保留历史快照。`, '删除建议', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
    await api.delete(`/risk-suggestions/${row.id}`)
    await load()
    ElMessage.success('已删除')
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(errorMessage(e))
  }
}
onMounted(load)
</script>

<template>
  <div>
    <div class="page-heading">
      <div>
        <h1>风险处理建议库</h1>
        <p>维护企业风险处理方向、建议文本与备选方案；AI 审核时优先引用，最终意见由法务确认。</p>
      </div>
      <el-button v-if="auth.isAdmin" type="primary" size="large" @click="openCreate">
        <Plus :size="18" />
        新增处理建议
      </el-button>
    </div>
    <div class="library-summary">
      <Lightbulb :size="23" />
      <div>
        <strong>{{ enabledCount }} 项已启用建议</strong>
        <span>风险类型 · 合同类型 · 我方身份匹配 · 结合标准条款生成</span>
      </div>
      <span class="tag-outline">企业可配置</span>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-input
          v-model="q"
          placeholder="搜索建议名称、处理说明或建议文本"
          clearable
          aria-label="搜索建议"
          @keyup.enter="load"
          @clear="load"
        >
          <template #prefix><Search :size="16" /></template>
        </el-input>
        <el-select
          v-model="riskFilter"
          placeholder="全部风险类型"
          clearable
          aria-label="按风险类型筛选"
          @change="load"
        >
          <el-option v-for="item in options.risk_types" :key="item.code" :label="item.name" :value="item.code" />
        </el-select>
        <el-select
          v-model="enabledFilter"
          placeholder="全部启用状态"
          clearable
          aria-label="按启用状态筛选"
          @clear="clearEnabled"
          @change="load"
        >
          <el-option label="已启用" :value="true" />
          <el-option label="已停用" :value="false" />
        </el-select>
        <el-button @click="load">查询</el-button>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="!rows.length"
        title="没有匹配的建议"
        description="调整筛选条件，或新增企业风险处理建议。"
        @retry="load"
      >
        <el-table :data="rows">
          <el-table-column label="建议名称 / 风险类型" min-width="235">
            <template #default="{ row }">
              <div class="library-name">
                <strong>{{ row.name }}</strong>
                <small>{{ riskName(row.risk_type) }}</small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="适用合同" min-width="180">
            <template #default="{ row }">
              <span v-if="!row.applicable_contract_types?.length">全部类型</span>
              <div v-else class="keyword-tags">
                <span v-for="code in row.applicable_contract_types.slice(0, 3)" :key="code">
                  {{ contractTypes[code] || code }}
                </span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="我方身份" min-width="130">
            <template #default="{ row }">{{ roleName(row.party_role) }}</template>
          </el-table-column>
          <el-table-column label="立场" width="105">
            <template #default="{ row }">
              <span class="status-badge" :class="row.is_mandatory ? 'danger' : 'warning'">
                {{ row.is_mandatory ? '必须修改' : '允许协商' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="修改方式" width="110">
            <template #default="{ row }">{{ actionName(row.recommended_action) }}</template>
          </el-table-column>
          <el-table-column label="优先级" width="85" prop="priority" />
          <el-table-column label="启用" width="85">
            <template #default="{ row }">
              <el-switch
                :model-value="row.enabled"
                :disabled="!auth.isAdmin"
                :aria-label="`${row.name}启用状态`"
                @change="(value: string | number | boolean) => toggle(row, Boolean(value))"
              />
            </template>
          </el-table-column>
          <el-table-column v-if="auth.isAdmin" label="操作" width="105" fixed="right">
            <template #default="{ row }">
              <el-button text aria-label="编辑建议" @click="openEdit(row)"><Pencil :size="15" /></el-button>
              <el-button text type="danger" aria-label="删除建议" @click="remove(row)">
                <Trash2 :size="15" />
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <p class="library-footnote">
        建议来自企业预设政策或模型生成，需审核员逐条确认后发布；AI 不直接修改合同，也不改变审核流程状态。
      </p>
    </section>

    <el-dialog
      v-model="dialog"
      :title="`${editingId ? '编辑' : '新增'}风险处理建议`"
      width="720px"
      :close-on-click-modal="false"
    >
      <el-alert v-if="formError" :title="formError" type="error" :closable="false" show-icon class="mb-24" />
      <el-form label-position="top">
        <div class="form-grid">
          <el-form-item label="风险类型">
            <el-select v-model="form.risk_type" filterable aria-label="风险类型">
              <el-option v-for="item in options.risk_types" :key="item.code" :label="item.name" :value="item.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="建议名称">
            <el-input v-model="form.name" maxlength="120" />
          </el-form-item>
          <el-form-item label="适用合同类型（留空为全部）" class="span-2">
            <el-select v-model="form.applicable_contract_types" multiple collapse-tags aria-label="适用合同类型">
              <el-option v-for="code in options.contract_types" :key="code" :label="contractTypes[code] || code" :value="code" />
            </el-select>
          </el-form-item>
          <el-form-item label="我方身份">
            <el-select v-model="form.party_role" aria-label="我方身份">
              <el-option v-for="item in options.party_roles" :key="item.code" :label="item.label" :value="item.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="推荐修改方式">
            <el-select v-model="form.recommended_action" aria-label="推荐修改方式">
              <el-option v-for="item in options.actions" :key="item.code" :label="item.label" :value="item.code" />
            </el-select>
          </el-form-item>
          <el-form-item label="适用条件说明" class="span-2">
            <el-input v-model="form.condition_text" type="textarea" :rows="2" maxlength="2000" />
          </el-form-item>
          <el-form-item label="风险处理说明" class="span-2">
            <el-input v-model="form.description" type="textarea" :rows="2" maxlength="4000" />
          </el-form-item>
          <el-form-item label="具体建议文本" class="span-2">
            <el-input v-model="form.template_text" type="textarea" :rows="4" maxlength="6000" />
          </el-form-item>
          <el-form-item label="备选修改方案" class="span-2">
            <div class="alternative-editor">
              <div v-for="(item, index) in form.alternatives" :key="index" class="alternative-row">
                <el-input v-model="item.label" placeholder="方案名称" maxlength="120" />
                <el-input v-model="item.text" type="textarea" :rows="2" placeholder="备选条款文本" maxlength="4000" />
                <el-button text type="danger" @click="removeAlternative(index)">删除</el-button>
              </div>
              <el-button size="small" @click="addAlternative">+ 添加备选方案</el-button>
            </div>
          </el-form-item>
          <el-form-item label="修改立场">
            <el-switch v-model="form.is_mandatory" active-text="必须修改" inactive-text="允许协商" />
          </el-form-item>
          <el-form-item label="优先级（数值越大越优先）">
            <el-input-number v-model="form.priority" :min="0" :max="999" />
          </el-form-item>
          <el-form-item label="关联企业标准条款（可选）" class="span-2">
            <el-select v-model="form.standard_clause_id" clearable filterable placeholder="不关联">
              <el-option
                v-for="item in options.standard_clauses"
                :key="item.id"
                :label="`${item.code} · ${item.name}`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="启用状态">
            <el-switch v-model="form.enabled" active-text="启用" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dialog = false">取消</el-button>
        <el-button type="primary" :loading="busy" @click="save">保存配置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.alternative-editor {
  display: grid;
  gap: 10px;
  width: 100%;
}
.alternative-row {
  display: grid;
  grid-template-columns: 180px minmax(0, 1fr) 56px;
  gap: 8px;
  align-items: start;
  border: 1px solid var(--line, #e1e7ef);
  border-radius: 8px;
  padding: 8px;
}
</style>
