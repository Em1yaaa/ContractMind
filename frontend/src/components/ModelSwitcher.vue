<script setup lang="ts">
import { computed } from 'vue'
import { Cpu } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import { useSystemStore } from '../stores/system'
import type { ModelProvider } from '../types'

const props = defineProps<{ compact?: boolean; screen?: boolean }>()
const system = useSystemStore()
const profiles = computed(() => system.models?.profiles || [])
function label(id: string, model: string) {
  if (id === 'qwen') return model.includes('3.8') ? '千问3.8 · 云端' : '千问 · 云端'
  return id === 'local' ? '本地大模型' : 'Mock 离线演示'
}
async function change(value: ModelProvider) {
  await system.selectModel(value)
  if (props.compact) {
    if (system.switchError) ElMessage.error(system.switchError)
    else if (system.switchNotice) ElMessage.success(system.switchNotice)
  }
}
</script>

<template>
  <div class="model-switcher" :class="{ compact, screen }" :aria-busy="system.switching">
    <div class="model-switcher-control">
      <Cpu :size="16" aria-hidden="true" />
      <span v-if="!compact" class="model-switcher-label">选择审核模型</span>
      <el-select
        :model-value="system.selectedProvider"
        aria-label="选择审核模型"
        :loading="system.switching"
        :disabled="system.switching || !profiles.length"
        :placeholder="system.error ? '模型列表不可用' : '读取模型配置…'"
        @change="change"
      >
        <el-option
          v-for="profile in profiles"
          :key="profile.id"
          :value="profile.id"
          :label="label(profile.id, profile.model)"
          :disabled="!profile.configured"
        >
          <div class="model-option">
            <strong>{{ label(profile.id, profile.model) }}</strong>
            <small>{{ profile.configured ? profile.model : '尚未配置' }}</small>
          </div>
        </el-option>
      </el-select>
    </div>
    <template v-if="!compact">
      <p class="settings-help">启动默认本地模型，可切换千问 3.8。选择仅影响当前标签页的新审核和新问答；已提交的审核保持原模型。同次运行刷新保留选择，服务重启或退出登录恢复默认。</p>
      <p v-if="system.selectedProvider === 'local'" class="settings-help">自托管模型通过 HTTPS 接口访问，审核所需文本会发送至配置的模型服务。</p>
      <p v-if="system.switching" role="status" class="settings-help">正在检查所选模型连接，请稍候…</p>
      <p v-else-if="system.switchError" role="alert" class="error-text">{{ system.switchError }}</p>
      <p v-else-if="system.switchNotice" role="status" class="settings-help">{{ system.switchNotice }}</p>
    </template>
  </div>
</template>

<style scoped>
.model-switcher-control { display: flex; align-items: center; gap: 10px; }
.model-switcher-label { white-space: nowrap; font-weight: 600; }
.model-switcher .el-select { width: 220px; max-width: 100%; }
.model-switcher :deep(.el-select__wrapper) { min-height: 44px; }
.compact .el-select { width: 160px; }
.compact .model-switcher-control { gap: 6px; }
.compact { flex-shrink: 0; }
.screen {
  --el-text-color-regular: #dfefff;
  --el-text-color-placeholder: #9fbce0;
  --el-fill-color-blank: rgba(9, 24, 59, .96);
  --el-border-color: #2c537a;
  --el-border-color-hover: #49bbff;
}
.model-option { display: flex; align-items: center; gap: 16px; justify-content: space-between; }
.model-option small { color: var(--muted, #53647a); font-size: 12px; }
@media (max-width: 480px) {
  .model-switcher-control { flex-wrap: wrap; }
  .compact .el-select { width: 138px; }
  .compact .model-switcher-control > svg { display: none; }
}
</style>
