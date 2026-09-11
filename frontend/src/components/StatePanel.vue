<script setup lang="ts">
import { FileSearch, AlertCircle } from 'lucide-vue-next'
defineProps<{ error?: string; empty?: boolean; loading?: boolean; title?: string; description?: string }>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <el-skeleton v-if="loading" :rows="6" animated class="state-skeleton" />
  <div v-else-if="error" class="state-panel" role="alert">
    <AlertCircle :size="34" />
    <h3>暂时无法加载</h3>
    <p>{{ error }}</p>
    <el-button @click="$emit('retry')">重新加载</el-button>
  </div>
  <div v-else-if="empty" class="state-panel">
    <FileSearch :size="40" />
    <h3>{{ title || '这里还没有数据' }}</h3>
    <p>{{ description || '完成一次合同审核后，结果会显示在这里。' }}</p>
    <slot name="action" />
  </div>
  <slot v-else />
</template>
