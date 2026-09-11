<script setup lang="ts">
import { computed, ref } from 'vue'
import { Stamp, PenLine, LocateFixed } from 'lucide-vue-next'
import type { VisualFinding } from '../types'
import StatusBadge from './StatusBadge.vue'
const props = defineProps<{ findings: VisualFinding[] }>()
defineEmits<{ locate: [finding: VisualFinding] }>()
const filter = ref('ALL'),
  visible = computed(() =>
    props.findings.filter((v) => filter.value === 'ALL' || v.finding_type === filter.value),
  )
</script>
<template>
  <div class="visual-findings">
    <div class="surface-note">候选检测只辅助检查签署区域，不鉴定印章、签名的真伪或法律效力。</div>
    <el-radio-group v-model="filter" size="small" class="visual-filter">
      <el-radio-button value="ALL">全部</el-radio-button>
      <el-radio-button value="SEAL">印章候选</el-radio-button>
      <el-radio-button value="SIGNATURE">签名区域</el-radio-button>
    </el-radio-group>
    <article v-for="finding in visible" :key="finding.id" class="visual-card">
      <div class="section-heading">
        <h4>
          <Stamp v-if="finding.finding_type === 'SEAL'" :size="18" />
          <PenLine v-else :size="18" />
          {{ finding.finding_type === 'SEAL' ? '疑似印章' : '签名区域检查' }}
        </h4>
        <StatusBadge :status="finding.status" />
      </div>
      <div class="inline-meta">
        <span>第 {{ finding.page_number }} 页</span>
        <span>{{ finding.related_party || '主体未验证' }}</span>
        <span>{{ finding.source }} · {{ Math.round(finding.confidence * 100) }}%</span>
      </div>
      <p>{{ finding.reason }}</p>
      <div class="visual-card-footer">
        <span>主体匹配：{{ finding.party_match === 'UNVERIFIED' ? '未验证' : finding.party_match }}</span>
        <el-button text type="primary" @click="$emit('locate', finding)">
          <LocateFixed :size="14" />
          定位区域
        </el-button>
      </div>
    </article>
    <div v-if="!visible.length" class="empty-inline">
      没有可靠的视觉候选。请核对文档类型与警告，必要时上传扫描原件。
    </div>
  </div>
</template>
