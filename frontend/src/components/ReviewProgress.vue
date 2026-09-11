<script setup lang="ts">
import { Check, LoaderCircle, CircleAlert } from 'lucide-vue-next'
import type { ReviewTask } from '../types'
defineProps<{ task: ReviewTask }>()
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
</script>
<template>
  <section class="review-progress" aria-live="polite">
    <div class="section-heading">
      <div>
        <h3>
          {{
            task.status === 'FAILED' ? '审核中断' : task.status === 'SUCCESS' ? '审核已完成' : '正在智能审核'
          }}
        </h3>
        <p>{{ task.error_message || task.stage_description }}</p>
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
          done: task.status === 'SUCCESS' || index < stages.findIndex((s) => s[0] === task.stage),
          current: item[0] === task.stage,
        }"
      >
        <Check
          v-if="task.status === 'SUCCESS' || index < stages.findIndex((s) => s[0] === task.stage)"
          :size="14"
        />
        <CircleAlert v-else-if="task.status === 'FAILED' && item[0] === task.stage" :size="14" />
        <LoaderCircle v-else-if="item[0] === task.stage" :size="14" class="spin" />
        <span v-else class="step-circle">{{ index + 1 }}</span>
        <span>{{ item[1] }}</span>
      </div>
    </div>
  </section>
</template>
