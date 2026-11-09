<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { FlaskConical, Play, RefreshCw } from 'lucide-vue-next'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { useAuthStore } from '../stores/auth'
import { dateTime, percent } from '../utils/format'
import type { Evaluation } from '../types'
import StatePanel from '../components/StatePanel.vue'
const { loading, error, execute } = useAsyncState(),
  auth = useAuthStore(),
  evaluations = ref<Evaluation[]>([]),
  running = ref(false),
  runError = ref('')
const latest = computed(() => evaluations.value[0])
async function load() {
  await execute(async () => {
    evaluations.value = (await api.get<Evaluation[]>('/evaluations')).data
  })
}
async function run() {
  running.value = true
  runError.value = ''
  try {
    await api.post('/evaluations/run-demo', {}, { timeout: 300000 })
    await load()
  } catch (e) {
    runError.value = errorMessage(e)
  } finally {
    running.value = false
  }
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <span class="eyebrow">EVALUATION & MODEL QUALITY</span>
        <h1>模型评测</h1>
        <p>从有标注的数据出发，检验分类、要素抽取与风险识别。</p>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="load">
          <RefreshCw :size="16" />
          刷新
        </el-button>
        <el-button v-if="auth.isAdmin" type="primary" :loading="running" size="large" @click="run">
          <Play :size="16" />
          运行合成集评测
        </el-button>
      </div>
    </div>
    <div class="evaluation-notice">
      <FlaskConical :size="24" />
      <div>
        <h3>Synthetic Evaluation · 合成演示评测</h3>
        <p>
          当前评测集为 10 份程序生成合同。结果仅验证闭环和回归行为，不能证明真实业务准确率；不作为 A24
          指标达标声明。
        </p>
      </div>
    </div>
    <el-alert v-if="runError" :title="runError" type="error" :closable="false" show-icon class="mb-24" />
    <div v-if="running" class="surface-note mb-24" role="status">
      正在以 Mock 模式重新审核合成数据并计算真实匹配指标，完成后保存结果。不会调用付费模型。
    </div>
    <StatePanel
      :loading="loading && !latest"
      :error="error"
      :empty="!latest"
      title="尚未运行评测"
      description="点击运行合成集评测，或通过 evaluation/evaluate.py 导入自己的 Ground Truth 与预测 JSON / JSONL。"
      @retry="load"
    >
      <template v-if="latest">
        <div class="evaluation-metrics">
          <section class="panel">
            <span>合同分类 Accuracy</span>
            <strong>{{ percent(latest.metrics.classification_accuracy) }}</strong>
            <small>{{ latest.sample_count }} 份合成合同</small>
          </section>
          <section class="panel">
            <span>要素抽取 F1</span>
            <strong>{{ percent(latest.metrics.elements.f1) }}</strong>
            <small>
              Precision {{ percent(latest.metrics.elements.precision) }} · Recall
              {{ percent(latest.metrics.elements.recall) }}
            </small>
            <small v-if="latest.metrics.elements_exact">
              原值精确 F1 {{ percent(latest.metrics.elements_exact.f1) }}
            </small>
          </section>
          <section class="panel">
            <span>风险识别 F1</span>
            <strong>{{ percent(latest.metrics.risks.f1) }}</strong>
            <small>
              Precision {{ percent(latest.metrics.risks.precision) }} · Recall
              {{ percent(latest.metrics.risks.recall) }}
            </small>
          </section>
        </div>
        <section class="panel">
          <div class="section-heading">
            <h3>评测运行记录</h3>
            <span class="tag-outline">无真实业务数据</span>
          </div>
          <el-table :data="evaluations">
            <el-table-column label="数据集" prop="dataset_name" min-width="200" />
            <el-table-column label="模型 / Prompt" min-width="210">
              <template #default="{ row }">
                {{ row.provider }} / {{ row.model }}
                <br />
                <small class="muted">Prompt {{ row.prompt_version }}</small>
              </template>
            </el-table-column>
            <el-table-column label="样本数" prop="sample_count" width="85" />
            <el-table-column label="分类 Accuracy" min-width="110">
              <template #default="{ row }">{{ percent(row.metrics.classification_accuracy) }}</template>
            </el-table-column>
            <el-table-column label="要素 F1" min-width="95">
              <template #default="{ row }">{{ percent(row.metrics.elements.f1) }}</template>
            </el-table-column>
            <el-table-column label="风险 F1" min-width="95">
              <template #default="{ row }">{{ percent(row.metrics.risks.f1) }}</template>
            </el-table-column>
            <el-table-column label="评测时间" min-width="175">
              <template #default="{ row }">{{ dateTime(row.created_at) }}</template>
            </el-table-column>
          </el-table>
        </section>
      </template>
    </StatePanel>
    <section class="panel evaluation-method">
      <h3>评测口径</h3>
      <p>
        分类按整份合同比较类型标签；要素同时报告原值精确匹配与归一化匹配；风险映射为 canonical 类型后，按合同内类型集合统计微平均
        Precision / Recall / F1。多次出现同一类型不重复计数。缺失预测不会从分母中移除。
      </p>
      <p>
        后续可使用专家标注的独立测试集，在保持相同口径的条件下比较 Qwen、本地模型及不同 Prompt
        版本。反馈导出保留风险、模型调用及 Prompt 关联。
      </p>
    </section>
  </div>
</template>
