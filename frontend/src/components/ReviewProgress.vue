<script setup lang="ts">
import { computed } from 'vue'
import { Check, LoaderCircle, CircleAlert } from 'lucide-vue-next'
import type { ReviewTask } from '../types'
const props = defineProps<{ task: ReviewTask }>()
const stages = [
  ['PARSE', '文档解析'],
  ['OCR', '扫描件 OCR'],
  ['VISUAL_ANALYSIS', '印章签名'],
  ['CLASSIFICATION', '类型识别'],
  ['ELEMENT_EXTRACTION', '要素提取'],
  ['CLAUSE_SPLITTING', '条款切分'],
  ['RISK_ANALYSIS', '风险审核'],
  ['CLAUSE_COMPARISON', '标准比对'],
  ['MISSING_CLAUSE', '缺失检测'],
  ['SUMMARY', '综合意见'],
  ['REPORT', '报告生成'],
]
const results = computed(() => props.task.result_snapshot?.stage_results || {})
const hasDegraded = computed(() => Object.values(results.value).some((item) => item.status === 'DEGRADED'))
const duration = computed(() => {
  if (!props.task.started_at) return ''
  const end = props.task.finished_at ? Date.parse(props.task.finished_at) : Date.now()
  const seconds = Math.max(0, Math.round((end - Date.parse(props.task.started_at)) / 1000))
  return seconds >= 60 ? `${Math.floor(seconds / 60)}分${seconds % 60}秒` : `${seconds}秒`
})
</script>
<template>
  <section class="review-progress" aria-live="polite">
    <div class="section-heading">
      <div>
        <h3>
          {{
            task.status === 'FAILED'
              ? '审核中断'
              : task.status === 'SUCCESS' && hasDegraded
                ? '审核已完成（含降级阶段）'
                : task.status === 'SUCCESS'
                  ? '审核已完成'
                  : '正在智能审核'
          }}
        </h3>
        <p>{{ task.error_message || task.stage_description }}<span v-if="duration"> · 用时 {{ duration }}</span></p>
      </div>
      <strong>
        {{ task.progress }}
        <small>%</small>
      </strong>
    </div>
    <el-progress
      :percentage="task.progress"
      :status="task.status === 'FAILED' ? 'exception' : task.status === 'SUCCESS' ? 'success' : undefined"
      :show-text="false"
      :stroke-width="5"
    />
    <div class="pipeline-steps">
      <div
        v-for="(item, index) in stages"
        :key="item[0]"
        :class="{
          done:
            results[item[0]]?.status === 'SUCCESS' ||
            results[item[0]]?.status === 'DEGRADED' ||
            (task.status === 'SUCCESS' && !results[item[0]]) ||
            index < stages.findIndex((s) => s[0] === task.stage),
          degraded: results[item[0]]?.status === 'DEGRADED',
          failed: results[item[0]]?.status === 'FAILED',
          current: item[0] === task.stage,
        }"
        :title="results[item[0]]?.message"
      >
        <CircleAlert
          v-if="['DEGRADED', 'FAILED'].includes(results[item[0]]?.status || '')"
          :size="14"
        />
        <Check
          v-else-if="
            results[item[0]]?.status === 'SUCCESS' ||
            (task.status === 'SUCCESS' && !results[item[0]]) ||
            index < stages.findIndex((s) => s[0] === task.stage)
          "
          :size="14"
        />
        <CircleAlert v-else-if="task.status === 'FAILED' && item[0] === task.stage" :size="14" />
        <LoaderCircle v-else-if="item[0] === task.stage" :size="14" class="spin" />
        <span v-else class="step-circle">{{ index + 1 }}</span>
        <span>{{ item[1] }}</span>
        <small v-if="results[item[0]]?.status === 'DEGRADED'">降级</small>
        <small v-else-if="results[item[0]]?.duration_seconds">
          {{ results[item[0]].duration_seconds }}s
        </small>
      </div>
    </div>
  </section>
</template>
