<script setup lang="ts">
import { computed } from 'vue'
import { statuses, workflowLabels, workflowTones } from '../utils/format'
const props = defineProps<{ status: string; label?: string }>()
const tone = computed(() => {
  if (workflowTones[props.status]) return workflowTones[props.status]
  return ['COMPLETED', 'SUCCESS', 'CONNECTED', 'READY', 'UP', 'MATCH', 'APPROVED'].includes(props.status)
    ? 'success'
    : ['FAILED', 'ERROR', 'HIGH', 'MISSING', 'DEVIATION', 'REJECTED', 'REVISION_REQUIRED'].includes(
          props.status,
        )
      ? 'danger'
      : [
            'RUNNING',
            'PARSING',
            'ANALYZING',
            'MEDIUM',
            'UNCERTAIN',
            'PARTIAL_MATCH',
            'PENDING_LEGAL',
            'IN_LEGAL_REVIEW',
            'ON_HOLD',
          ].includes(props.status)
        ? 'warning'
        : 'neutral'
})
const names: Record<string, string> = {
  CONNECTED: '已连接',
  READY: '可用',
  UP: '正常',
  NOT_CONFIGURED: '未配置',
  NOT_INSTALLED: '未安装',
  DISABLED: '已关闭',
  ERROR: '异常',
  DETECTED: '检测到候选',
  UNCERTAIN: '需人工复核',
  MISSING: '未检测到',
  SUCCESS: '已完成',
  RUNNING: '运行中',
  PENDING: '等待中',
}
</script>
<template>
  <span class="status-badge" :class="tone">
    <span class="status-dot" aria-hidden="true"></span>
    {{ label || workflowLabels[status] || statuses[status] || names[status] || status }}
  </span>
</template>
