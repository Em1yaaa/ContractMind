<script setup lang="ts">
import { levelNames } from '../utils/format'
defineProps<{ level: string }>()
</script>
<template>
  <span class="risk-badge" :class="level.toLowerCase()">{{ levelNames[level] || level }}</span>
</template>
