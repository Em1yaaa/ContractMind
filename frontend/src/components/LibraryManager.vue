<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { Plus, Search, Pencil, Trash2, ShieldCheck, BookOpen } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance } from 'element-plus'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { useAuthStore } from '../stores/auth'
import { contractTypes } from '../utils/format'
import type { RiskRule, StandardClause } from '../types'
import StatePanel from './StatePanel.vue'
import RiskBadge from './RiskBadge.vue'
type Row = Partial<RiskRule & StandardClause> & { id: number; name: string; code: string; enabled: boolean }
const props = defineProps<{ mode: 'rules' | 'standards' }>(),
  auth = useAuthStore(),
  { loading, error, execute } = useAsyncState()
const isRule = computed(() => props.mode === 'rules'),
  endpoint = computed(() => (isRule.value ? '/risk-rules' : '/standard-clauses')),
  rows = ref<Row[]>([]),
  query = ref(''),
  category = ref(''),
  type = ref(''),
  enabled = ref<boolean | undefined>(),
  editing = ref(false),
  editingId = ref<number | null>(null),
  saving = ref(false),
  formRef = ref<FormInstance>(),
  formError = ref(''),
  keywordText = ref('')
const initial = (): RiskRule & StandardClause => ({
  code: '',
  name: '',
  category: '责任',
  description: '',
  default_level: 'MEDIUM',
  keywords: [],
  regex_pattern: '',
  condition_description: '',
  suggestion_template: '',
  applicable_contract_types: [],
  enabled: true,
  contract_type: 'ALL',
  clause_category: '责任',
  standard_text: '',
  required: true,
  risk_level_if_missing: 'MEDIUM',
})
const form = reactive(initial())
const categories = computed(
  () =>
    [...new Set(rows.value.map((row) => (isRule.value ? row.category : row.clause_category)))].filter(
      Boolean,
    ) as string[],
)
const rules = computed(() => ({
  code: [
    { required: true, message: '请输入唯一编码', trigger: 'blur' },
    {
      pattern: /^[A-Za-z0-9_-]{2,80}$/,
      message: '编码使用2–80位字母、数字、下划线或连字符',
      trigger: 'blur',
    },
  ],
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  suggestion_template: [{ required: isRule.value, message: '请填写建议模板', trigger: 'blur' }],
  standard_text: [{ required: !isRule.value, min: 5, message: '请填写至少5字的标准条款', trigger: 'blur' }],
}))
function clearEnabled() {
  enabled.value = undefined
  void load()
}
async function load() {
  await execute(async () => {
    rows.value = (
      await api.get<Row[]>(endpoint.value, {
        params: {
          q: query.value,
          category: category.value || undefined,
          contract_type: type.value || undefined,
          enabled: enabled.value,
        },
      })
    ).data
  })
}
function edit(row?: Row) {
  editingId.value = row?.id || null
  Object.assign(form, initial(), row || {})
  keywordText.value = (form.keywords || []).join('，')
  formError.value = ''
  editing.value = true
  formRef.value?.clearValidate()
}
function payload(row: Partial<RiskRule & StandardClause>) {
  const keys = isRule.value
    ? [
        'code',
        'name',
        'category',
        'description',
        'default_level',
        'keywords',
        'regex_pattern',
        'condition_description',
        'suggestion_template',
        'applicable_contract_types',
        'enabled',
      ]
    : [
        'code',
        'name',
        'contract_type',
        'clause_category',
        'standard_text',
        'description',
        'keywords',
        'required',
        'risk_level_if_missing',
        'enabled',
      ]
  return Object.fromEntries(keys.map((key) => [key, row[key as keyof typeof row]]))
}
async function save() {
  if (!(await formRef.value?.validate().catch(() => false))) return
  saving.value = true
  formError.value = ''
  try {
    form.keywords = keywordText.value
      .split(/[,，\n]/)
      .map((s) => s.trim())
      .filter(Boolean)
    const body = payload(form)
    if (editingId.value) await api.put(`${endpoint.value}/${editingId.value}`, body)
    else await api.post(endpoint.value, body)
    editing.value = false
    ElMessage.success('已保存，下次审核将使用新配置')
    await load()
  } catch (e) {
    formError.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
async function toggle(row: Row, value: boolean) {
  try {
    await api.put(`${endpoint.value}/${row.id}`, { ...payload(row), enabled: value })
    row.enabled = value
    ElMessage.success(value ? '已启用' : '已停用')
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
async function remove(row: Row) {
  try {
    await ElMessageBox.confirm(`删除「${row.name}」？历史审核结果仍保留。`, '删除配置', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
    await api.delete(`${endpoint.value}/${row.id}`)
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
        <span class="eyebrow">{{ isRule ? 'ENTERPRISE RISK POLICIES' : 'STANDARD CLAUSE LIBRARY' }}</span>
        <h1>{{ isRule ? '风险规则库' : '标准条款库' }}</h1>
        <p>
          {{
            isRule
              ? '将企业审核政策转为可配置规则，与模型结果共同形成风险依据。'
              : '维护企业标准条款，识别合同中的偏离与缺失内容。'
          }}
        </p>
      </div>
      <el-button v-if="auth.isAdmin" type="primary" size="large" @click="edit()">
        <Plus :size="18" />
        新增{{ isRule ? '风险规则' : '标准条款' }}
      </el-button>
    </div>
    <div class="library-summary">
      <component :is="isRule ? ShieldCheck : BookOpen" :size="23" />
      <div>
        <strong>{{ rows.filter((r) => r.enabled).length }} 项已启用{{ isRule ? '规则' : '标准' }}</strong>
        <span>
          {{
            isRule
              ? '关键词与正则匹配 · 条款级模型分析 · 证据校验'
              : '按合同类型匹配 · 必选条款检查 · 语义差异分析'
          }}
        </span>
      </div>
      <span class="tag-outline">企业可配置</span>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-input
          v-model="query"
          placeholder="搜索名称、编码或标准内容"
          clearable
          aria-label="搜索库内容"
          @keyup.enter="load"
          @clear="load"
        >
          <template #prefix><Search :size="16" /></template>
        </el-input>
        <el-select
          v-if="!isRule"
          v-model="type"
          placeholder="全部合同类型"
          clearable
          aria-label="按适用合同筛选"
          @change="load"
        >
          <el-option v-for="(label, value) in contractTypes" :key="value" :value="value" :label="label" />
        </el-select>
        <el-select
          v-model="category"
          placeholder="全部风险类别"
          clearable
          aria-label="按条款类别筛选"
          @change="load"
        >
          <el-option v-for="item in categories" :key="item" :label="item" :value="item" />
        </el-select>
        <el-select
          v-model="enabled"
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
        title="没有匹配的配置"
        description="调整筛选条件，或新增企业审核配置。"
        @retry="load"
      >
        <el-table :data="rows">
          <el-table-column label="名称 / 编码" min-width="235">
            <template #default="{ row }">
              <div class="library-name">
                <strong>{{ row.name }}</strong>
                <small>{{ row.code }}</small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="类别" min-width="100">
            <template #default="{ row }">{{ isRule ? row.category : row.clause_category }}</template>
          </el-table-column>
          <el-table-column :label="isRule ? '命中条件' : '适用合同'" min-width="230">
            <template #default="{ row }">
              <template v-if="isRule">
                <div class="keyword-tags">
                  <span v-for="word in (row.keywords || []).slice(0, 3)" :key="word">{{ word }}</span>
                  <small v-if="!row.keywords?.length">
                    {{ row.regex_pattern ? '正则匹配' : '确定性专项检查' }}
                  </small>
                </div>
              </template>
              <template v-else>
                {{ contractTypes[row.contract_type] || row.contract_type }}
                <span v-if="row.required" class="required-label">必选</span>
              </template>
            </template>
          </el-table-column>
          <el-table-column :label="isRule ? '默认等级' : '缺失等级'" min-width="100">
            <template #default="{ row }">
              <RiskBadge :level="isRule ? row.default_level : row.risk_level_if_missing" />
            </template>
          </el-table-column>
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
              <el-button text aria-label="编辑配置" @click="edit(row)"><Pencil :size="15" /></el-button>
              <el-button text type="danger" aria-label="删除配置" @click="remove(row)">
                <Trash2 :size="15" />
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </StatePanel>
      <p class="library-footnote">
        {{
          isRule
            ? '规则阈值属于企业演示政策，不代表法律规定。新增规则后重新审核即可观察结果。'
            : '预置标准为合成企业模板。正式使用前请由法务根据企业业务修订。'
        }}
      </p>
    </section>
    <el-dialog
      v-model="editing"
      :title="`${editingId ? '编辑' : '新增'}${isRule ? '风险规则' : '标准条款'}`"
      width="720px"
      :close-on-click-modal="false"
    >
      <el-alert v-if="formError" :title="formError" type="error" :closable="false" show-icon class="mb-24" />
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <div class="form-grid">
          <el-form-item label="唯一编码" prop="code">
            <el-input v-model="form.code" maxlength="80" placeholder="如 CUSTOM_DELIVERY" />
          </el-form-item>
          <el-form-item label="名称" prop="name">
            <el-input v-model="form.name" maxlength="100" />
          </el-form-item>
          <el-form-item label="风险 / 条款类别">
            <el-input v-if="isRule" v-model="form.category" maxlength="60" />
            <el-input v-else v-model="form.clause_category" maxlength="60" />
          </el-form-item>
          <el-form-item :label="isRule ? '默认风险等级' : '缺失风险等级'">
            <el-select v-if="isRule" v-model="form.default_level">
              <el-option label="高风险" value="HIGH" />
              <el-option label="中风险" value="MEDIUM" />
              <el-option label="低风险" value="LOW" />
            </el-select>
            <el-select v-else v-model="form.risk_level_if_missing">
              <el-option label="高风险" value="HIGH" />
              <el-option label="中风险" value="MEDIUM" />
              <el-option label="低风险" value="LOW" />
            </el-select>
          </el-form-item>
          <el-form-item class="span-2" label="关键词（逗号分隔）">
            <el-input v-model="keywordText" placeholder="例如：交付，交货" />
          </el-form-item>
          <template v-if="isRule">
            <el-form-item label="适用合同类型" class="span-2">
              <el-select
                v-model="form.applicable_contract_types"
                multiple
                placeholder="不选择表示全部合同类型"
              >
                <el-option
                  v-for="(label, value) in contractTypes"
                  :key="value"
                  :value="value"
                  :label="label"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="正则表达式（可选，执行有超时保护）" class="span-2">
              <el-input
                v-model="form.regex_pattern"
                maxlength="1000"
                placeholder="正则匹配优先于关键词；无需填写时留空"
              />
            </el-form-item>
            <el-form-item label="规则触发说明" class="span-2">
              <el-input v-model="form.condition_description" type="textarea" :rows="2" />
            </el-form-item>
            <el-form-item label="修改建议模板" prop="suggestion_template" class="span-2">
              <el-input v-model="form.suggestion_template" type="textarea" :rows="3" maxlength="5000" />
            </el-form-item>
          </template>
          <template v-else>
            <el-form-item label="适用合同类型">
              <el-select v-model="form.contract_type">
                <el-option
                  v-for="(label, value) in contractTypes"
                  :key="value"
                  :value="value"
                  :label="label"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="是否为必备条款">
              <el-switch v-model="form.required" active-text="必选" inactive-text="可选" />
            </el-form-item>
            <el-form-item label="标准条款正文" prop="standard_text" class="span-2">
              <el-input v-model="form.standard_text" type="textarea" :rows="5" maxlength="12000" />
            </el-form-item>
          </template>
          <el-form-item label="描述" class="span-2">
            <el-input v-model="form.description" type="textarea" :rows="2" maxlength="5000" />
          </el-form-item>
          <el-form-item label="启用状态">
            <el-switch v-model="form.enabled" active-text="启用" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="editing = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
      </template>
    </el-dialog>
  </div>
</template>
