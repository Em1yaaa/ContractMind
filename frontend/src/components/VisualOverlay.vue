<script setup lang="ts">
import type { BBox, PageBlock, VisualFinding } from '../types'
defineProps<{
  width: number
  height: number
  blocks: PageBlock[]
  visuals: VisualFinding[]
  showOcr: boolean
  showVisual: boolean
  selectedBox?: BBox | null
  selectedVisual?: number
}>()
defineEmits<{ select: [finding: VisualFinding] }>()
</script>
<template>
  <svg
    class="visual-overlay"
    :viewBox="`0 0 ${width} ${height}`"
    :width="width"
    :height="height"
    aria-label="OCR 与视觉候选位置"
  >
    <g v-if="showOcr" class="ocr-boxes">
      <template v-for="(block, index) in blocks" :key="index">
        <rect
          v-if="block.bbox"
          :x="block.bbox[0]"
          :y="block.bbox[1]"
          :width="block.bbox[2] - block.bbox[0]"
          :height="block.bbox[3] - block.bbox[1]"
        >
          <title>{{ block.text }}（{{ Math.round(block.confidence * 100) }}%）</title>
        </rect>
      </template>
    </g>
    <g v-if="showVisual">
      <template v-for="finding in visuals" :key="finding.id">
        <rect
          v-if="finding.bbox"
          :x="finding.bbox[0]"
          :y="finding.bbox[1]"
          :width="finding.bbox[2] - finding.bbox[0]"
          :height="finding.bbox[3] - finding.bbox[1]"
          :class="[
            'candidate-box',
            finding.finding_type.toLowerCase(),
            { selected: finding.id === selectedVisual },
          ]"
          tabindex="0"
          role="button"
          :aria-label="`${finding.finding_type === 'SEAL' ? '印章' : '签名'}候选：${finding.reason}`"
          @click="$emit('select', finding)"
          @keydown.enter="$emit('select', finding)"
        >
          <title>{{ finding.reason }}</title>
        </rect>
      </template>
    </g>
    <rect
      v-if="selectedBox"
      :x="selectedBox[0]"
      :y="selectedBox[1]"
      :width="selectedBox[2] - selectedBox[0]"
      :height="selectedBox[3] - selectedBox[1]"
      class="selected-region"
    />
  </svg>
</template>
