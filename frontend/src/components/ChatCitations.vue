<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import { Quote, ChevronDown, ArrowUpRight } from 'lucide-vue-next'
import type { CitationSource, CitationTarget } from '../utils/chatCitations'
import { citationLabel, citationPage, matchingClauses } from '../utils/chatCitations'
const props = defineProps<{ citations: string[]; version: number; source: CitationSource }>()
const emit = defineEmits<{ locate: [target: CitationTarget]; retry: [] }>()
const selected = ref<string | null>(null),
  panelId = useId()
const references = computed(() => [...new Set(props.citations)])
const items = computed(() =>
  references.value.map((reference) => {
    const matches = matchingClauses(reference, props.source.clauses)
    const clause = matches.length === 1 ? matches[0] : undefined
    return { reference, clause, ambiguous: matches.length > 1, label: citationLabel(reference, clause) }
  }),
)
const active = computed(() => items.value.find((item) => item.reference === selected.value))
function toggle(reference: string) {
  selected.value = selected.value === reference ? null : reference
}
function locate() {
  const clause = active.value?.clause
  if (!clause || props.source.loading || props.source.error || !props.version) return
  emit('locate', {
    clauseId: clause.id,
    reviewVersion: props.version,
    clause: clause.clause_number,
    page: clause.page_start,
    bbox: clause.bbox,
    evidence: clause.clause_text,
  })
}
</script>
<template>
  <section class="answer-sources" aria-label="回答的原文依据">
    <div class="answer-sources-heading">
      <Quote :size="14" aria-hidden="true" />
      <strong>原文依据</strong>
      <span>{{ references.length }} 处</span>
      <small>点击查看原文</small>
    </div>
    <div class="answer-source-links">
      <button
        v-for="item in items"
        :key="item.reference"
        type="button"
        :aria-expanded="selected === item.reference"
        :aria-controls="panelId"
        :aria-label="`查看原文依据：${item.label}`"
        @click="toggle(item.reference)"
      >
        <span>{{ item.label }}</span>
        <small v-if="item.clause">{{ citationPage(item.clause, source.logicalPages) }}</small>
        <ChevronDown :size="13" aria-hidden="true" />
      </button>
    </div>
    <div v-if="active" :id="panelId" class="answer-source-preview" role="region" aria-label="引用原文预览">
      <p v-if="source.loading" role="status">正在读取这条回答对应的合同原文…</p>
      <div v-else-if="source.error" role="alert">
        <p>{{ source.error }}</p>
        <button type="button" class="source-action" @click="emit('retry')">重新加载原文依据</button>
      </div>
      <template v-else-if="active.clause">
        <div class="source-preview-heading">
          <strong>{{ active.label }}</strong>
          <span>v{{ version }} · {{ citationPage(active.clause, source.logicalPages) }}</span>
        </div>
        <p class="source-preview-note">以下是合同原文，不是 AI 生成的修改建议。</p>
        <blockquote>
          {{ active.clause.clause_text.slice(0, 600) }}{{ active.clause.clause_text.length > 600 ? '…' : '' }}
        </blockquote>
        <p v-if="active.clause.clause_text.length > 600" class="source-preview-note">
          此处仅预览前 600 字符，可定位查看完整条款。
        </p>
        <button type="button" class="source-action" @click="locate">
          定位到合同原文
          <ArrowUpRight :size="14" aria-hidden="true" />
        </button>
      </template>
      <p v-else>
        {{
          active.ambiguous
            ? '该编号在此审核版本中对应多处条款，暂不自动定位，请在审核工作台核对。'
            : '暂未匹配到此引用对应的原文，不会跳转到相似编号的其他条款。'
        }}
      </p>
    </div>
  </section>
</template>
<style scoped>
.answer-sources {
  margin-top: 12px;
  font-size: 12px;
  color: #53647a;
}
.answer-sources-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 8px;
}
.answer-sources-heading strong {
  color: #16253b;
  font-weight: 600;
}
.answer-sources-heading small {
  font-size: 12px;
  margin-left: 4px;
}
.answer-source-links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.answer-source-links button {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  min-height: 44px;
  max-width: 100%;
  box-sizing: border-box;
  padding: 8px 10px;
  border: 1px solid #d4dfef;
  border-radius: 6px;
  background: #fff;
  color: #2457d6;
  font-size: 12px;
  cursor: pointer;
  text-align: left;
}
.answer-source-links button > span {
  overflow-wrap: anywhere;
}
.answer-source-links small {
  color: #53647a;
  font-size: 12px;
}
.answer-source-links button[aria-expanded='true'],
.answer-source-links button:hover {
  border-color: #2457d6;
  background: #edf2fe;
}
.answer-source-links button[aria-expanded='true'] > svg {
  transform: rotate(180deg);
}
.answer-source-preview {
  margin-top: 10px;
  border: 1px solid #e1e7ef;
  border-left: 3px solid #2457d6;
  border-radius: 6px;
  padding: 14px;
  background: #fff;
  overflow-wrap: anywhere;
}
.source-preview-heading {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}
.source-preview-heading strong {
  color: #16253b;
}
.source-preview-note {
  font-size: 12px;
  color: #53647a;
}
blockquote {
  margin: 12px 0;
  padding: 12px;
  background: #f5f7fa;
  color: #16253b;
  font-size: 14px;
  line-height: 1.8;
  white-space: pre-wrap;
}
.source-action {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  border: 0;
  border-radius: 4px;
  padding: 6px 0;
  background: transparent;
  color: #2457d6;
  font-size: 12px;
  cursor: pointer;
}
button:focus-visible {
  outline: 3px solid #2457d6;
  outline-offset: 3px;
}
@media (prefers-reduced-motion: no-preference) {
  .answer-source-links button {
    transition:
      background-color 160ms,
      border-color 160ms;
  }
}
</style>
