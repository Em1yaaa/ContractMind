<script setup lang="ts">
import { computed, ref } from 'vue'
import { LocateFixed, Plus, ChevronDown } from 'lucide-vue-next'
import type { Comparison, MissingClause } from '../types'
import { comparisonNames } from '../utils/format'
import StatusBadge from './StatusBadge.vue'
import RiskBadge from './RiskBadge.vue'
const props = defineProps<{ comparisons: Comparison[]; missing: MissingClause[] }>()
defineEmits<{ locate: [clause: string] }>()
const open = ref<number | null>(null)
const keyMissing = computed(() =>
  props.missing.filter((item) => item.missing_type === 'KEY_REQUIRED_MISSING'),
)
const standardMissing = computed(() =>
  props.missing.filter((item) => item.missing_type !== 'KEY_REQUIRED_MISSING'),
)
</script>
<template>
  <div class="comparison-panel">
    <p class="panel-explainer">基于企业配置的标准条款检索与语义比对；文本相似度不等同于法律等价性。</p>
    <div v-if="keyMissing.length" class="missing-summary">
      <h4>
        <Plus :size="16" />
        {{ keyMissing.length }} 项关键缺失条款
      </h4>
      <div v-for="item in keyMissing" :key="item.id">
        <RiskBadge :level="item.risk_level" />
        <span>{{ item.name }}</span>
      </div>
    </div>
    <div v-if="standardMissing.length" class="missing-summary standard-item-summary">
      <h4>
        <Plus :size="16" />
        {{ standardMissing.length }} 项其他企业标准项缺失
      </h4>
      <div v-for="item in standardMissing" :key="item.id">
        <RiskBadge :level="item.risk_level" />
        <span>{{ item.name }}</span>
      </div>
    </div>
    <article v-for="item in comparisons" :key="item.id" class="comparison-item">
      <button
        class="comparison-heading"
        :aria-expanded="open === item.id"
        @click="open = open === item.id ? null : item.id"
      >
        <strong>{{ item.standard_name }}</strong>
        <StatusBadge :status="item.status" :label="comparisonNames[item.status]" />
        <ChevronDown :size="16" />
      </button>
      <template v-if="open === item.id">
        <div class="comparison-grid">
          <section>
            <div class="comparison-label">
              合同原文
              <button
                v-if="item.actual_clause"
                aria-label="定位对比条款"
                @click="$emit('locate', item.clause_number.split(', ')[0] || '')"
              >
                <LocateFixed :size="13" />
              </button>
            </div>
            <p>{{ item.actual_clause || '未检索到对应条款' }}</p>
          </section>
          <section>
            <div class="comparison-label">企业标准条款</div>
            <p>{{ item.standard_clause }}</p>
          </section>
        </div>
        <p class="comparison-difference">{{ item.difference }}</p>
        <p class="comparison-reason">{{ item.reason }}</p>
        <div class="inline-meta">
          <span>文本相似度 {{ Math.round(item.similarity_score * 100) }}%</span>
          <span>{{ item.clause_number }}</span>
        </div>
      </template>
    </article>
  </div>
</template>
