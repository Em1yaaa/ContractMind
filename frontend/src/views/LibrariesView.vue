<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookOpen, Lightbulb, ShieldCheck } from 'lucide-vue-next'
import LibraryManager from '../components/LibraryManager.vue'
import RiskSuggestionsView from './RiskSuggestionsView.vue'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
type Tab = 'rules' | 'standards' | 'suggestions'
const allowed = computed<Tab[]>(() =>
  auth.can('ADMIN', 'REVIEWER') ? ['rules', 'standards', 'suggestions'] : ['rules', 'standards'],
)
function initial(): Tab {
  const value = String(route.query.tab || 'rules') as Tab
  return allowed.value.includes(value) ? value : 'rules'
}
const tab = ref<Tab>(initial())
watch(
  () => route.query.tab,
  () => {
    tab.value = initial()
  },
)
function change(value: string | number) {
  tab.value = value as Tab
  void router.replace({ path: '/libraries', query: { tab: value } })
}
</script>

<template>
  <div>
    <div class="page-heading">
      <div>
        <h1>规则与条款库</h1>
        <p>风险规则、企业标准条款与风险处理建议集中维护；审核时自动引用。</p>
      </div>
    </div>
    <el-tabs :model-value="tab" class="library-tabs" @tab-change="change">
      <el-tab-pane name="rules">
        <template #label><ShieldCheck :size="15" /> 风险规则库</template>
        <LibraryManager v-if="tab === 'rules'" mode="rules" />
      </el-tab-pane>
      <el-tab-pane name="standards">
        <template #label><BookOpen :size="15" /> 标准条款库</template>
        <LibraryManager v-if="tab === 'standards'" mode="standards" />
      </el-tab-pane>
      <el-tab-pane v-if="allowed.includes('suggestions')" name="suggestions">
        <template #label><Lightbulb :size="15" /> 风险处理建议库</template>
        <RiskSuggestionsView v-if="tab === 'suggestions'" embedded />
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<style scoped>
.library-tabs :deep(.el-tabs__header) {
  margin-bottom: 14px;
}
.library-tabs :deep(.el-tabs__item) {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
</style>
