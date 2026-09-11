<script setup lang="ts">
import { computed } from 'vue'
import { Server, Database, Cpu, ScanLine, ScanEye, RefreshCw } from 'lucide-vue-next'
import { useSystemStore } from '../stores/system'
import StatusBadge from './StatusBadge.vue'
const system = useSystemStore()
const items = computed(() => {
  const s = system.status
  return s
    ? [
        { name: 'Backend', detail: 'FastAPI', icon: Server, status: s.backend.status },
        {
          name: 'Database',
          detail: s.database.engine === 'sqlite' ? 'SQLite · 开发模式' : 'MySQL 8',
          icon: Database,
          status: s.database.status,
        },
        { name: 'LLM', detail: s.llm.model || '型号未配置', icon: Cpu, status: s.llm.status },
        {
          name: 'OCR',
          detail: `${s.ocr.active || s.ocr.configured}${s.ocr.fallback ? ' · 已降级' : ''}`,
          icon: ScanLine,
          status: s.ocr.status,
        },
        {
          name: 'Vision',
          detail: s.vision.provider === 'none' ? 'CV 可用 · VLM 关闭' : s.vision.provider,
          icon: ScanEye,
          status: s.vision.status,
        },
      ]
    : []
})
</script>
<template>
  <section class="panel system-panel">
    <div class="section-heading">
      <h3>系统运行状态</h3>
      <el-button text :loading="system.loading" aria-label="刷新系统状态" @click="system.refresh">
        <RefreshCw :size="15" />
      </el-button>
    </div>
    <p v-if="system.error" class="error-text" role="alert">{{ system.error }}</p>
    <div class="system-items">
      <div v-for="item in items" :key="item.name" class="system-item">
        <component :is="item.icon" :size="19" class="muted" />
        <div>
          <strong>{{ item.name }}</strong>
          <small>{{ item.detail }}</small>
        </div>
        <StatusBadge :status="item.status" />
      </div>
    </div>
    <p v-if="system.status?.llm.mock" class="system-note">Mock 离线演示已启用，模型调用不依赖网络。</p>
  </section>
</template>
