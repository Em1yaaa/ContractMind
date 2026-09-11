<script setup lang="ts">
import { LocateFixed } from 'lucide-vue-next'
import type { ContractElement } from '../types'
defineProps<{ elements: ContractElement[] }>()
defineEmits<{ locate: [element: ContractElement] }>()
</script>
<template>
  <div class="element-table">
    <p class="panel-explainer">仅提取合同原文中的信息。空值表示未找到可靠证据。</p>
    <div v-for="element in elements" :key="element.id" class="element-row">
      <div class="element-label">
        {{ element.label }}
        <button
          v-if="element.value"
          class="icon-button"
          :aria-label="`定位${element.label}原文`"
          @click="$emit('locate', element)"
        >
          <LocateFixed :size="14" />
        </button>
      </div>
      <strong :class="{ missing: !element.value }">{{ element.value || '未提取到' }}</strong>
      <div v-if="element.value" class="element-evidence">
        <span>第 {{ element.page_number || '?' }} 页</span>
        <span>置信度 {{ Math.round(element.confidence * 100) }}%</span>
      </div>
    </div>
  </div>
</template>
