<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Network, FileSearch, Upload, Download, ArrowUpRight } from 'lucide-vue-next'
import { api, errorMessage } from '../api/client'
import { useAuthStore } from '../stores/auth'
import { dateTime } from '../utils/format'
import type { RelationEvidence, RelationshipAnalysis } from '../types/relationships'
import type { FocusTarget } from '../types'
import RelationshipGraph from './RelationshipGraph.vue'
const props = defineProps<{ contractId: number; version: number }>()
const emit = defineEmits<{ locate: [target: FocusTarget] }>()
const auth = useAuthStore()
const data = ref<RelationshipAnalysis>(),
  loading = ref(false),
  error = ref(''),
  mode = ref('entities'),
  selected = ref(''),
  importing = ref(false),
  importOpen = ref(false)
const picker = ref<HTMLInputElement>(),
  importText = ref(''),
  importError = ref(''),
  importNotice = ref('')
const lookupOpen = ref(false),
  lookupName = ref(''),
  lookupCode = ref(''),
  consent = ref(false),
  querying = ref(false),
  lookupError = ref('')
const includeRelations = ref(false),
  verifyRisk = ref(false)
let requestId = 0
const party = computed(() => data.value?.parties.find((p) => p.id === selected.value))
const company = computed(() =>
  data.value?.companies.find((c) => 'company-' + c.id === selected.value || c.id === party.value?.record_id),
)
const assessment = computed(() => company.value?.risk_assessment || party.value?.risk_assessment)
const finding = computed(() => data.value?.findings.find((f) => f.id === selected.value))
const graph = computed(() =>
  mode.value === 'entities' ? data.value?.entity_graph : data.value?.clause_graph,
)
const relations = computed(
  () =>
    data.value?.relationships.filter(
      (r) => r.source_id === company.value?.id || r.target_id === company.value?.id,
    ) || [],
)
const currentLookup = computed(() => data.value?.audit.lookups?.find((q) => q.party_id === selected.value))
const relationLabels: Record<string, string> = {
  PARENT_OF: '母子公司',
  HOLDS: '直接持股',
  CONTROLS: '控制关系',
  GUARANTEES: '担保',
  BRANCH_OF: '分支机构',
}
const names = computed(() => Object.fromEntries((data.value?.companies || []).map((c) => [c.id, c.name])))
function resetSelection() {
  selected.value =
    mode.value === 'entities' ? data.value?.parties[0]?.id || 'contract' : data.value?.findings[0]?.id || ''
}
async function load() {
  const current = ++requestId
  data.value = undefined
  error.value = ''
  loading.value = true
  try {
    const response = await api.get<RelationshipAnalysis>(`/contracts/${props.contractId}/relationships`, {
      params: { version: props.version || undefined },
    })
    if (current !== requestId) return
    data.value = response.data
    resetSelection()
  } catch (e) {
    if (current === requestId) error.value = errorMessage(e)
  } finally {
    if (current === requestId) loading.value = false
  }
}
watch(
  () => [props.contractId, props.version],
  () => {
    importOpen.value = false
    importText.value = ''
    void load()
  },
  { immediate: true },
)
watch(mode, resetSelection)
watch(selected, () => {
  lookupOpen.value = false
  lookupError.value = ''
})
function prepareLookup() {
  lookupName.value = company.value?.name || party.value?.name || ''
  lookupCode.value = company.value?.credit_code || ''
  consent.value = false
  includeRelations.value = false
  verifyRisk.value = false
  lookupError.value = ''
  lookupOpen.value = true
}
async function lookup() {
  if (!consent.value || querying.value) return
  const id = props.contractId,
    version = props.version,
    selection = selected.value
  querying.value = true
  lookupError.value = ''
  importNotice.value = ''
  try {
    const response = await api.post<RelationshipAnalysis>(
      `/contracts/${id}/relationships/lookup`,
      {
        party_id: selection,
        company_name: lookupName.value.trim(),
        credit_code: lookupCode.value.trim().toUpperCase(),
        consent: true,
        include_relations: includeRelations.value,
        verify_risk: verifyRisk.value,
      },
      { params: { version } },
    )
    if (id !== props.contractId || version !== props.version) return
    data.value = response.data
    lookupOpen.value = false
    importNotice.value = response.data.cache_hit
      ? '已复用此主体的查询快照，未重复调用企查查。'
      : '企业资料已更新。请查看查询时间、返回范围和未成功的项目。'
  } catch (e) {
    lookupError.value = errorMessage(e)
  } finally {
    querying.value = false
  }
}
function select(id: string) {
  if (mode.value === 'clauses' && id.startsWith('clause-')) {
    selected.value = data.value?.findings.find((f) => f.clause_ids.includes(Number(id.slice(7))))?.id || id
  } else selected.value = id
}
function locate(item: RelationEvidence) {
  emit('locate', {
    page: item.page_number,
    bbox: item.bbox,
    clause: item.clause_number,
    evidence: item.quote,
  })
}
async function readImport(event: Event) {
  const input = event.target as HTMLInputElement,
    file = input.files?.[0]
  if (!file) return
  if (file.size > 512 * 1024) {
    importError.value = '文件不能超过 512 KB'
    input.value = ''
    return
  }
  importText.value = await file.text()
  input.value = ''
  importError.value = ''
}
async function save() {
  importError.value = ''
  importNotice.value = ''
  importing.value = true
  const id = props.contractId,
    version = props.version
  try {
    const body = JSON.parse(importText.value)
    const response = await api.put<RelationshipAnalysis>(`/contracts/${id}/relationships/dossier`, body, {
      params: { version },
    })
    if (id !== props.contractId || version !== props.version) return
    data.value = response.data
    resetSelection()
    importOpen.value = false
    importText.value = ''
    importNotice.value = '资料已导入当前审核版本，来源与导入记录已保留。'
  } catch (e) {
    importError.value =
      e instanceof SyntaxError ? '不是有效的 JSON 文件，请按模板检查格式。' : errorMessage(e)
  } finally {
    importing.value = false
  }
}
function exportFile(value: unknown, filename: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
function template() {
  exportFile(
    {
      companies: [
        {
          id: 'company_1',
          name: '请填写工商登记全称',
          credit_code: '',
          source_title: '请填写资料名称',
          source_url: 'https://www.gsxt.gov.cn/',
          as_of: new Date().toLocaleDateString('en-CA'),
        },
      ],
      relationships: [],
    },
    '企业关系导入模板.json',
  )
}
</script>
<template>
  <section class="relationship-analysis" aria-label="企业关系与跨条款分析">
    <header class="relationship-intro">
      <span class="relation-eyebrow">CONNECTED REVIEW</span>
      <h2>从单条风险，到关联证据</h2>
      <p>先核对主体，再联审条款。关联线索独立展示，不改变当前风险评分。</p>
    </header>
    <div class="relation-modes" role="tablist" aria-label="关联分析方式">
      <button
        role="tab"
        :aria-selected="mode === 'entities'"
        :class="{ active: mode === 'entities' }"
        @click="mode = 'entities'"
      >
        <Network :size="17" />
        企业关系
      </button>
      <button
        role="tab"
        :aria-selected="mode === 'clauses'"
        :class="{ active: mode === 'clauses' }"
        @click="mode = 'clauses'"
      >
        <FileSearch :size="17" />
        跨条款联审
        <span v-if="data?.findings.length">{{ data.findings.length }}</span>
      </button>
    </div>
    <p v-if="loading" role="status" class="relation-empty">正在整理当前版本的原文与关系证据…</p>
    <div v-else-if="error" role="alert" class="relation-empty">
      <p>{{ error }}</p>
      <el-button @click="load">重试</el-button>
    </div>
    <template v-else-if="data">
      <p v-if="importNotice" role="status" class="relation-notice">{{ importNotice }}</p>
      <div v-if="mode === 'entities'" class="relation-toolbar">
        <p>{{ data.parties.length }} 个主体候选 · {{ data.relationships.length }} 条资料关系</p>
        <el-button v-if="auth.isAdmin" :disabled="!version" @click="importOpen = !importOpen">
          <Upload :size="15" />
          导入关系资料
        </el-button>
      </div>
      <p v-if="mode === 'entities'" class="relation-source-note">
        {{
          data.external_lookup === 'CONFIGURED'
            ? '企查查已配置 · 确认主体后按需查询，不自动外发合同。'
            : '工商数据源未接入 · 可查看合同识别结果和有来源的导入资料。'
        }}
        关系资料不代表企业全部关联信息。
      </p>
      <form v-if="importOpen && mode === 'entities'" class="relation-import" @submit.prevent="save">
        <h3>导入当前合同的企业资料</h3>
        <p>
          仅管理员可操作。名称、每条关系的来源链接和资料日期必填。导入资料不会自动变为已核验工商事实；请先核对企业信用代码。
        </p>
        <div class="relation-actions">
          <el-button @click="picker?.click()">选择 JSON 文件</el-button>
          <el-button @click="template">
            <Download :size="14" />
            下载模板
          </el-button>
        </div>
        <input
          ref="picker"
          type="file"
          accept=".json,application/json"
          hidden
          aria-label="企业关系资料文件"
          @change="readImport"
        />
        <label for="relation-import-json">企业资料 JSON</label>
        <textarea
          id="relation-import-json"
          v-model="importText"
          rows="7"
          maxlength="524288"
          required
          spellcheck="false"
        />
        <p v-if="importError" role="alert">{{ importError }}</p>
        <div class="relation-actions">
          <el-button type="primary" native-type="submit" :loading="importing">保存资料</el-button>
          <el-button @click="importOpen = false">取消</el-button>
        </div>
      </form>
      <div
        v-if="(mode === 'entities' && !data.parties.length) || (mode === 'clauses' && !data.findings.length)"
        class="relation-empty"
      >
        <h3>{{ mode === 'entities' ? '尚未识别到可定位的企业主体' : '本轮未发现规则命中的关联线索' }}</h3>
        <p>
          {{
            mode === 'entities'
              ? '请先完成合同解析，并核对公司全称或印章关联候选；遮挡、模糊和简称可能影响识别。'
              : '这不代表合同没有关联风险。当前覆盖付款与验收、责任范围、争议路径和保密披露四组联审规则。'
          }}
        </p>
      </div>
      <div v-else class="relation-layout">
        <div class="relation-map-column">
          <RelationshipGraph v-if="graph" :graph="graph" :selected="selected" @select="select" />
          <div class="relation-list" aria-label="关系图谱文字列表">
            <template v-if="mode === 'entities'">
              <button
                v-for="item in data.parties"
                :key="item.id"
                :aria-pressed="selected === item.id"
                @click="selected = item.id"
              >
                <span>{{ item.name }}</span>
                <small :class="{ 'enterprise-high': item.risk_assessment?.level === 'HIGH' }">
                  <template v-if="item.risk_assessment?.level === 'HIGH'">高风险关注 ·</template>
                  {{
                    item.match_status === 'AMBIGUOUS'
                      ? '同名待核验'
                      : item.record_id
                        ? '名称匹配'
                        : '待补充资料'
                  }}
                </small>
              </button>
              <button
                v-for="item in data.companies.filter((c) => !data?.parties.some((p) => p.record_id === c.id))"
                :key="item.id"
                :aria-pressed="selected === 'company-' + item.id"
                @click="selected = 'company-' + item.id"
              >
                <span>{{ item.name }}</span>
                <small :class="{ 'enterprise-high': item.risk_assessment?.level === 'HIGH' }">
                  {{ item.risk_assessment?.label || '未核验' }}
                </small>
              </button>
            </template>
            <template v-else>
              <button
                v-for="item in data.findings"
                :key="item.id"
                :aria-pressed="selected === item.id"
                @click="selected = item.id"
              >
                <span>{{ item.title }}</span>
                <small>待复核</small>
              </button>
            </template>
          </div>
        </div>
        <aside class="relation-detail" aria-live="polite">
          <template v-if="mode === 'entities'">
            <h3>{{ party?.name || company?.name || '选择一个主体查看依据' }}</h3>
            <template v-if="party">
              <p class="relation-source-note">{{ party.origins.join(' / ') }} · 仅为主体候选</p>
              <button
                v-for="(item, i) in party.evidence"
                :key="i"
                class="relation-evidence"
                @click="locate(item)"
              >
                <span>{{ item.quote || '查看印章候选区域（不代表真伪验证）' }}</span>
                <small>
                  第 {{ item.page_number || '—' }} 页 · 定位原文
                  <ArrowUpRight :size="13" />
                </small>
              </button>
            </template>
            <template v-if="party || company?.entity_type === 'ORGANIZATION'">
              <el-button
                v-if="data.external_lookup === 'CONFIGURED'"
                type="primary"
                plain
                :disabled="querying || !version"
                @click="prepareLookup"
              >
                {{ currentLookup ? '更新企查查资料' : '查询企查查资料' }}
              </el-button>
              <form v-if="lookupOpen" class="relation-import" @submit.prevent="lookup">
                <h4>确认查询主体</h4>
                <label for="qcc-name">企业登记全称</label>
                <input id="qcc-name" v-model="lookupName" required maxlength="160" />
                <label for="qcc-code">统一社会信用代码（选填）</label>
                <input id="qcc-code" v-model="lookupCode" maxlength="18" pattern="[0-9A-HJ-NPQRTUWXY]{18}" />
                <label class="relation-consent">
                  <input v-model="consent" type="checkbox" required />
                  同意仅将上述名称或信用代码发送至企查查。默认查询登记和风险概况（2
                  项工具），可能消耗账户额度；不发送合同全文、图片。
                </label>
                <label class="relation-consent">
                  <input v-model="includeRelations" type="checkbox" />
                  额外查询股东、投资、实控及分支（最多 4 项，按需勾选）
                </label>
                <label class="relation-consent">
                  <input v-model="verifyRisk" type="checkbox" />
                  核验命中的失信 / 严重违法明细（最多 2 项，无命中不调用）
                </label>
                <p>完整结果 24 小时内复用；部分失败结果 5 分钟后可重试，不自动翻页。</p>
                <p v-if="lookupError" role="alert">{{ lookupError }}</p>
                <div class="relation-actions">
                  <el-button native-type="submit" type="primary" :loading="querying">确认并查询</el-button>
                  <el-button :disabled="querying" @click="lookupOpen = false">取消</el-button>
                </div>
              </form>
            </template>
            <details v-if="currentLookup" class="relation-query-status">
              <summary>查询记录{{ currentLookup.partial ? ' · 部分项目未成功' : '' }}</summary>
              <p>获取时间：{{ dateTime(currentLookup.fetched_at) }}</p>
              <p>{{ currentLookup.coverage }}</p>
              <ul>
                <li v-for="tool in currentLookup.tools" :key="tool.name">
                  {{ tool.name }}：{{ tool.status === 'SUCCESS' ? `${tool.count} 条` : tool.message
                  }}{{ tool.limited ? '（条数已截取）' : '' }}
                  <small v-if="tool.summary">{{ tool.summary }}</small>
                </li>
              </ul>
            </details>
            <section
              v-if="assessment"
              class="enterprise-risk"
              :class="{ high: assessment.level === 'HIGH' }"
              aria-label="企业风险核验结果"
            >
              <strong>{{ assessment.label }}</strong>
              <p>
                {{
                  assessment.level === 'HIGH'
                    ? '请优先核验以下记录及其对当前交易的影响，不直接推定合同无效。'
                    : '这是已查询维度的记录状态，不等于企业整体安全或风险较低。'
                }}
              </p>
              <small>核验时间 {{ dateTime(assessment.checked_at) }}</small>
              <details v-if="assessment.evidence.length">
                <summary>查看 {{ assessment.evidence.length }} 项标红依据</summary>
                <div
                  v-for="item in assessment.evidence"
                  :key="item.tool + item.detail"
                  class="enterprise-risk-evidence"
                >
                  <b>{{ item.title }}</b>
                  <p>{{ item.detail }}</p>
                  <small>企查查 · {{ item.tool }}</small>
                </div>
              </details>
              <details>
                <summary>查看风险依据与判定规则</summary>
                <p>{{ assessment.rule }}</p>
                <ul>
                  <li v-for="factor in assessment.factors.filter((f) => f.count > 0)" :key="factor.name">
                    {{ factor.name }}：{{ factor.count }} 条（待核验，不跨维度相加）
                  </li>
                  <li v-for="failure in assessment.failures" :key="failure">查询未完成：{{ failure }}</li>
                </ul>
                <p>{{ assessment.scope }}</p>
              </details>
            </section>
            <p v-else class="relation-source-note">企业风险尚未核验。未查询不等于无风险。</p>
            <template v-if="company">
              <h4>主体资料 · {{ company.source_kind === 'qcc' ? '企查查快照' : '人工导入，待核验' }}</h4>
              <dl>
                <dt>统一社会信用代码</dt>
                <dd>{{ company.credit_code || '资料未提供 / 不适用' }}</dd>
                <dt>登记状态</dt>
                <dd>{{ company.registration_status || '资料未提供' }}</dd>
                <dt>法定代表人</dt>
                <dd>{{ company.legal_representative || '资料未提供 / 不适用' }}</dd>
                <dt>注册资本 / 成立日期</dt>
                <dd>
                  {{ company.registered_capital || '未提供' }} / {{ company.established_on || '未提供' }}
                </dd>
                <dt>注册地址</dt>
                <dd>{{ company.registered_address || '资料未提供' }}</dd>
              </dl>
              <a :href="company.source_url" target="_blank" rel="noopener noreferrer">
                {{ company.source_title }}
              </a>
              <p class="relation-source-note">
                {{ company.source_kind === 'qcc' ? '获取日期' : '资料日期' }} {{ company.as_of }} ·
                名称相同不等于合同主体身份已确认
              </p>
              <details
                v-for="kind in [...new Set(relations.map((r) => r.kind))]"
                :key="kind"
                class="relation-group"
              >
                <summary>
                  {{ relationLabels[kind] }} · {{ relations.filter((r) => r.kind === kind).length }} 条
                </summary>
                <section
                  v-for="(rel, i) in relations.filter((r) => r.kind === kind)"
                  :key="i"
                  class="relation-record"
                >
                  <strong>{{ relationLabels[rel.kind] }}</strong>
                  <p>{{ names[rel.source_id] }} → {{ names[rel.target_id] }}</p>
                  <p v-if="rel.proportion_text">披露比例 {{ rel.proportion_text }}（不自动推断控制）</p>
                  <p v-else-if="rel.holding_percent !== null">
                    资料披露持股 {{ rel.holding_percent }}%（不据此自动认定控制）
                  </p>
                  <p v-if="rel.control_basis">{{ rel.control_basis }}</p>
                  <a :href="rel.source_url" target="_blank" rel="noopener noreferrer">
                    {{ rel.source_title }}
                  </a>
                  <small>{{ rel.source_kind === 'qcc' ? '获取日期' : '资料日期' }} {{ rel.as_of }}</small>
                </section>
              </details>
              <p v-if="!relations.length" class="relation-source-note">
                资料中没有该主体的关联关系，不代表不存在关联企业。
              </p>
            </template>
            <p v-else class="relation-source-note">
              尚无唯一匹配的企业资料。不能仅凭公司名字或印章推断母子公司关系。
            </p>
          </template>
          <template v-else-if="finding">
            <span class="relation-eyebrow">待人工复核 · 不计入评分</span>
            <h3>{{ finding.title }}</h3>
            <p>{{ finding.reason }}</p>
            <h4>关联原文</h4>
            <button
              v-for="(item, i) in finding.evidence"
              :key="i"
              class="relation-evidence"
              @click="locate(item)"
            >
              <strong>{{ item.clause_number }}</strong>
              <span>{{ item.quote }}</span>
              <small>
                第 {{ item.page_number || '—' }} 页 · 定位原文
                <ArrowUpRight :size="13" />
              </small>
            </button>
            <h4>复核建议</h4>
            <p>{{ finding.suggestion }}</p>
          </template>
        </aside>
      </div>
      <details class="relation-boundary">
        <summary>数据来源与能力边界</summary>
        <ul>
          <li v-for="warning in [...data.warnings, ...data.limitations]" :key="warning">{{ warning }}</li>
        </ul>
        <p>
          本次分析 {{ data.coverage.analyzed_clauses }} 条原文条款{{
            data.coverage.truncated ? '（达到分析上限，剩余条款需另行复核）' : ''
          }}；企业关系最多展开 {{ data.coverage.max_hops }} 跳，不推导间接控制关系。
        </p>
        <p v-if="data.audit.imported_at">
          资料保存时间：{{ data.audit.imported_at }}；记录编号：{{ data.audit.revision }}
        </p>
        <a :href="data.method_reference" target="_blank" rel="noopener noreferrer">
          证券业务示范实践第 4 号 · 方法参考
        </a>
        <el-button text @click="exportFile(data, `合同-${contractId}-v${version}-关联证据.json`)">
          导出关联证据 JSON
        </el-button>
      </details>
    </template>
  </section>
</template>
<style scoped>
.relationship-analysis {
  min-width: 0;
  max-width: 100%;
  color: #16253b;
  font-size: 14px;
  line-height: 1.7;
}
.relationship-intro h2 {
  font-size: 24px;
  margin: 6px 0;
}
.relationship-intro p,
.relation-toolbar p {
  color: #53647a;
  margin: 8px 0;
}
.relation-eyebrow {
  color: #2457d6;
  font-size: 12px;
  letter-spacing: 1px;
}
.relation-modes {
  display: flex;
  gap: 8px;
  margin: 24px 0 16px;
  border-bottom: 1px solid #e1e7ef;
  padding-bottom: 12px;
}
.relation-modes button {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  border: 0;
  background: transparent;
  padding: 8px 16px;
  border-radius: 6px;
  color: #53647a;
  cursor: pointer;
}
.relation-modes button.active {
  background: #edf2fe;
  color: #2457d6;
  font-weight: 600;
}
.relation-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.relation-source-note {
  color: #53647a;
  font-size: 12px;
}
.relation-notice {
  color: #23715a;
}
.relation-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
  gap: 24px;
  margin: 20px 0;
}
.relation-map-column {
  min-width: 0;
}
.relation-list {
  display: grid;
  gap: 8px;
  margin-top: 16px;
  max-height: 300px;
  overflow-y: auto;
}
.relation-list button {
  box-sizing: border-box;
  text-align: left;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  padding: 12px;
  min-height: 48px;
  border: 1px solid #e1e7ef;
  border-radius: 6px;
  background: white;
  color: #16253b;
  cursor: pointer;
}
.relation-list button[aria-pressed='true'] {
  border-color: #2457d6;
  background: #edf2fe;
}
.relation-list small {
  color: #53647a;
  flex-shrink: 0;
  font-size: 12px;
}
.relation-detail {
  min-width: 0;
}
.relation-detail h3 {
  font-size: 18px;
  margin: 0 0 12px;
  overflow-wrap: anywhere;
}
.relation-detail h4 {
  font-size: 14px;
  margin: 24px 0 12px;
}
.relation-detail p {
  overflow-wrap: anywhere;
}
.relation-detail dl {
  margin: 0;
}
.relation-detail dt {
  color: #53647a;
  font-size: 12px;
}
.relation-detail dd {
  margin: 2px 0 12px;
  overflow-wrap: anywhere;
}
.relation-evidence {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 14px;
  margin: 12px 0;
  width: 100%;
  background: #f5f7fa;
  border: 1px solid #e1e7ef;
  border-left: 3px solid #2457d6;
  border-radius: 6px;
  text-align: left;
  color: #16253b;
  font-size: 14px;
  line-height: 1.7;
  cursor: pointer;
  overflow-wrap: anywhere;
}
.relation-evidence small {
  display: flex;
  align-items: center;
  gap: 4px;
  color: #2457d6;
  font-size: 12px;
}
.relation-group {
  border-top: 1px solid #e1e7ef;
  margin-top: 8px;
}
.relation-group summary {
  cursor: pointer;
  min-height: 44px;
  padding: 12px 0;
  font-weight: 600;
}
.relation-record {
  border-top: 1px solid #e1e7ef;
  padding: 16px 0;
}
.relation-record small {
  display: block;
  color: #53647a;
}
a {
  color: #2457d6;
  overflow-wrap: anywhere;
}
.relation-boundary {
  margin-top: 28px;
  padding-top: 16px;
  border-top: 1px solid #e1e7ef;
  color: #53647a;
  font-size: 12px;
}
.relation-boundary summary {
  cursor: pointer;
  min-height: 44px;
  padding: 10px 0;
}
.relation-boundary ul {
  padding-left: 20px;
}
.relation-empty {
  padding: 36px 20px;
  text-align: center;
  background: #f5f7fa;
  border-radius: 8px;
  color: #53647a;
}
.relation-import {
  padding: 20px;
  background: #f5f7fa;
  margin: 16px 0;
  border-radius: 8px;
}
.relation-import h3 {
  margin-top: 0;
}
.relation-import p {
  font-size: 12px;
  color: #53647a;
}
.relation-import label {
  display: block;
  margin-top: 16px;
}
.relation-import textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #a7b5c9;
  border-radius: 6px;
  padding: 12px;
  resize: vertical;
}
.relation-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 12px;
}
.relation-import input:not([type='checkbox']) {
  width: 100%;
  box-sizing: border-box;
  min-height: 44px;
  border: 1px solid #a7b5c9;
  border-radius: 6px;
  padding: 8px;
}
.relation-consent {
  font-size: 12px;
}
.relation-consent input {
  margin-right: 8px;
}
.relation-query-status {
  margin-top: 16px;
  padding: 12px;
  border: 1px solid #e1e7ef;
  border-radius: 6px;
  font-size: 12px;
  color: #53647a;
}
.relation-query-status summary {
  cursor: pointer;
  padding: 8px 0;
}
.relation-query-status small {
  display: block;
}
.enterprise-risk {
  margin-top: 20px;
  padding: 16px;
  background: #f5f7fa;
  border-left: 3px solid #53647a;
  border-radius: 6px;
}
.enterprise-risk.high {
  border-color: #b42332;
  background: #fff4f4;
}
.enterprise-risk.high > strong,
.enterprise-high {
  color: #b42332 !important;
  font-weight: 600;
}
.enterprise-risk p,
.enterprise-risk small {
  font-size: 12px;
}
.enterprise-risk summary {
  cursor: pointer;
  min-height: 44px;
  padding-top: 10px;
}
.enterprise-risk-evidence {
  border-top: 1px solid #e1e7ef;
  margin-top: 12px;
  padding-top: 12px;
}
button:focus-visible,
a:focus-visible,
summary:focus-visible,
textarea:focus-visible {
  outline: 3px solid #2457d6;
  outline-offset: 3px;
}
@media (max-width: 700px) {
  .relation-layout {
    grid-template-columns: 1fr;
  }
  .relationship-intro h2 {
    font-size: 21px;
  }
  .relation-modes button {
    padding: 8px 12px;
  }
  .relation-toolbar {
    flex-wrap: wrap;
  }
  .relation-list button {
    flex-wrap: wrap;
  }
  .relation-list {
    max-height: 200px;
  }
}
</style>
