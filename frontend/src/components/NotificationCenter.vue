<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Bell, CheckCheck } from 'lucide-vue-next'
import { api, errorMessage } from '../api/client'
import { useAuthStore } from '../stores/auth'
import type { NotificationRow } from '../types'
import { dateTime } from '../utils/format'
import { ElMessage } from 'element-plus'

const props = defineProps<{ dark?: boolean }>()
const router = useRouter()
const auth = useAuthStore()
const items = ref<NotificationRow[]>([])
const unread = ref(0)
const open = ref(false)
const loading = ref(false)
let timer: ReturnType<typeof setInterval> | undefined

async function load() {
  if (!auth.token) return
  loading.value = true
  try {
    const { data } = await api.get<{ items: NotificationRow[]; unread: number }>('/notifications', {
      params: { page_size: 8 },
    })
    items.value = data.items
    unread.value = data.unread
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}
async function readAll() {
  try {
    await api.post('/notifications/read-all')
    unread.value = 0
    items.value = items.value.map((item) => ({ ...item, read: true }))
  } catch (e) {
    ElMessage.error(errorMessage(e))
  }
}
async function openItem(item: NotificationRow) {
  if (!item.read) {
    try {
      await api.post(`/notifications/${item.id}/read`)
      item.read = true
      unread.value = Math.max(0, unread.value - 1)
    } catch {
      /* reading state is best-effort */
    }
  }
  open.value = false
  if (item.contract_id) await router.push(`/contracts/${item.contract_id}`)
}
const badge = computed(() => (unread.value > 99 ? '99+' : String(unread.value)))

onMounted(() => {
  void load()
  timer = setInterval(() => {
    if (!document.hidden) void load()
  }, 60_000)
})
onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <el-popover v-model:visible="open" trigger="click" :width="380" placement="bottom-end" @show="load">
    <template #reference>
      <button class="icon-button notification-button" :class="{ dark: props.dark }" aria-label="通知">
        <Bell :size="19" />
        <span v-if="unread" class="notification-badge">{{ badge }}</span>
      </button>
    </template>
    <div class="notification-panel">
      <header>
        <strong>通知</strong>
        <button v-if="unread" class="link" @click="readAll">
          <CheckCheck :size="14" /> 全部已读
        </button>
      </header>
      <p v-if="!items.length" class="muted empty">
        {{ loading ? '正在加载…' : '暂无通知。合同审核结果、退回修改、业务反馈等会显示在这里。' }}
      </p>
      <ul v-else class="notification-list">
        <li v-for="item in items" :key="item.id" :class="{ unread: !item.read }">
          <button @click="openItem(item)">
            <span class="dot" />
            <span class="content">
              <strong>{{ item.title }}</strong>
              <small v-if="item.body">{{ item.body }}</small>
              <em>{{ item.actor_name }} · {{ dateTime(item.created_at) }} · {{ item.type_label }}</em>
            </span>
          </button>
        </li>
      </ul>
    </div>
  </el-popover>
</template>

<style scoped>
.notification-button {
  position: relative;
}
.notification-button.dark {
  background: transparent;
  border-color: #1c5a7e;
  color: #cfe8ff;
}
.notification-button.dark:hover {
  border-color: #59dcff;
  color: #eaf9ff;
}
.notification-badge {
  position: absolute;
  top: -3px;
  right: -3px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 999px;
  background: #c84856;
  color: #fff;
  font-size: 10px;
  line-height: 16px;
  text-align: center;
  font-style: normal;
}
.notification-panel header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--line, #e1e7ef);
}
.notification-panel .link {
  border: none;
  background: none;
  color: #2457d6;
  font-size: 12px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
}
.notification-list {
  list-style: none;
  margin: 4px 0 0;
  padding: 0;
  max-height: 360px;
  overflow-y: auto;
}
.notification-list li button {
  width: 100%;
  display: flex;
  gap: 8px;
  text-align: left;
  border: none;
  background: none;
  padding: 8px 4px;
  border-bottom: 1px dashed var(--line, #e8edf5);
  cursor: pointer;
}
.notification-list li button:hover {
  background: #f6f9ff;
}
.notification-list .dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-top: 6px;
  background: transparent;
  flex: 0 0 auto;
}
.notification-list li.unread .dot {
  background: #2457d6;
}
.notification-list .content {
  display: grid;
  gap: 2px;
  min-width: 0;
}
.notification-list strong {
  font-size: 13px;
  color: #16253b;
}
.notification-list small {
  font-size: 12px;
  color: #53647a;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.notification-list em {
  font-style: normal;
  font-size: 11px;
  color: #8a99ad;
}
.empty {
  padding: 14px 4px;
  font-size: 12px;
}
</style>
