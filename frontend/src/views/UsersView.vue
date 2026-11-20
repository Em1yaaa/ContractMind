<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { KeyRound, Plus, RefreshCw, Trash2, UserCog } from 'lucide-vue-next'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, errorMessage } from '../api/client'
import { useAsyncState } from '../composables/useAsyncState'
import { dateTime, roleLabels } from '../utils/format'
import { useAuthStore } from '../stores/auth'
import type { Role, User } from '../types'
import StatePanel from '../components/StatePanel.vue'
const { loading, error, execute } = useAsyncState()
const auth = useAuthStore()
const users = ref<User[]>([])
const roles = ref<{ code: Role; label: string }[]>([])
const counts = ref<Record<string, number>>({})
const roleFilter = ref<Role | ''>('')
const busy = ref(false)
const createDialog = ref(false)
const createForm = ref<{ username: string; password: string; display_name: string; role: Role }>({
  username: '',
  password: '',
  display_name: '',
  role: 'BUSINESS',
})
const editDialog = ref(false)
const editTarget = ref<User>()
const editForm = ref<{ display_name: string; role: Role; enabled: boolean }>({
  display_name: '',
  role: 'BUSINESS',
  enabled: true,
})
const secretDialog = ref(false)
const secret = ref<{ username: string; password: string }>({ username: '', password: '' })
async function load() {
  await execute(async () => {
    const { data } = await api.get<{
      items: User[]
      roles: { code: Role; label: string }[]
      counts: Record<string, number>
    }>('/users', { params: { role: roleFilter.value || undefined } })
    users.value = data.items
    roles.value = data.roles
    counts.value = data.counts
  })
}
function openEdit(row: User) {
  editTarget.value = row
  editForm.value = { display_name: row.display_name, role: row.role, enabled: row.enabled }
  editDialog.value = true
}
async function createUser() {
  if (!createForm.value.username.trim() || createForm.value.password.length < 8) {
    ElMessage.warning('请填写登录名，密码至少 8 位')
    return
  }
  busy.value = true
  try {
    await api.post('/users', createForm.value)
    ElMessage.success('账号已创建，请把初始密码单独告知本人')
    createDialog.value = false
    createForm.value = { username: '', password: '', display_name: '', role: 'BUSINESS' }
    await load()
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
async function saveEdit() {
  if (!editTarget.value) return
  busy.value = true
  try {
    await api.put(`/users/${editTarget.value.id}`, editForm.value)
    ElMessage.success('账号信息已更新')
    editDialog.value = false
    await load()
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
async function resetPassword(row: User) {
  busy.value = true
  try {
    const { data } = await api.post<{ username: string; password: string }>(
      `/users/${row.id}/reset-password`,
      {},
    )
    secret.value = data
    secretDialog.value = true
    await load()
  } catch (e) {
    ElMessage.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
async function removeUser(row: User) {
  try {
    await ElMessageBox.confirm(
      `删除账号「${row.username}」？若该账号有合同、审核或协商记录，系统会拒绝删除并建议停用。`,
      '删除账号',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' },
    )
    await api.delete(`/users/${row.id}`)
    ElMessage.success('账号已删除')
    await load()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') ElMessage.error(errorMessage(e))
  }
}
onMounted(load)
</script>
<template>
  <div>
    <div class="page-heading">
      <div>
        <h1>用户与角色</h1>
        <p>创建业务经办人与法务审核员账号，禁用或重置密码都会写入操作日志。</p>
      </div>
      <div class="page-actions">
        <el-button @click="load"><RefreshCw :size="15" /> 刷新</el-button>
        <el-button type="primary" @click="createDialog = true"><Plus :size="15" /> 新建账号</el-button>
      </div>
    </div>
    <section class="panel">
      <div class="filter-bar">
        <el-select
          v-model="roleFilter"
          placeholder="全部角色"
          clearable
          aria-label="按角色筛选"
          @change="load"
        >
          <el-option v-for="role in roles" :key="role.code" :label="role.label" :value="role.code" />
        </el-select>
        <span class="filter-total">
          共 {{ users.length }} 个账号
          <template v-if="counts.ADMIN"> · 管理员 {{ counts.ADMIN }}</template>
          <template v-if="counts.BUSINESS"> · 经办人 {{ counts.BUSINESS }}</template>
          <template v-if="counts.REVIEWER"> · 审核员 {{ counts.REVIEWER }}</template>
        </span>
      </div>
      <StatePanel
        :loading="loading"
        :error="error"
        :empty="!users.length"
        title="暂无账号"
        description="点击“新建账号”创建业务经办人或法务审核员。"
        @retry="load"
      >
        <el-table :data="users">
          <el-table-column label="账号" min-width="200">
            <template #default="{ row }">
              <strong>{{ row.display_name }}</strong>
              <small class="muted"> {{ row.username }}</small>
            </template>
          </el-table-column>
          <el-table-column label="角色" min-width="130">
            <template #default="{ row }">{{ row.role_label || roleLabels[row.role] }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <span class="status-badge" :class="row.enabled ? 'success' : 'danger'">
                <span class="status-dot" aria-hidden="true"></span>
                {{ row.enabled ? '已启用' : '已禁用' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="最近登录" min-width="170">
            <template #default="{ row }">{{ dateTime(row.last_login_at || null) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="300" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="openEdit(row)"><UserCog :size="14" /> 编辑</el-button>
              <el-button size="small" text @click="resetPassword(row)">
                <KeyRound :size="14" /> 重置密码
              </el-button>
              <el-button
                v-if="row.id !== auth.user?.id"
                size="small"
                text
                type="danger"
                @click="removeUser(row)"
              >
                <Trash2 :size="14" /> 删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </StatePanel>
    </section>

    <el-dialog v-model="createDialog" title="新建账号" width="520px">
      <el-form label-position="top">
        <el-form-item label="登录名">
          <el-input v-model="createForm.username" placeholder="例如 li.business" maxlength="80" />
        </el-form-item>
        <el-form-item label="显示名称">
          <el-input v-model="createForm.display_name" placeholder="例如 李经办" maxlength="80" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="createForm.role" aria-label="新账号角色">
            <el-option v-for="role in roles" :key="role.code" :label="role.label" :value="role.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="初始密码（至少 8 位，由管理员设定，不使用统一默认密码）">
          <el-input v-model="createForm.password" type="password" show-password maxlength="200" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy" @click="createUser">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editDialog" :title="`编辑账号：${editTarget?.username || ''}`" width="480px">
      <el-form label-position="top">
        <el-form-item label="显示名称">
          <el-input v-model="editForm.display_name" maxlength="80" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="editForm.role" aria-label="角色">
            <el-option v-for="role in roles" :key="role.code" :label="role.label" :value="role.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="账号状态">
          <el-switch v-model="editForm.enabled" active-text="启用" inactive-text="禁用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialog = false">取消</el-button>
        <el-button type="primary" :loading="busy" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="secretDialog" title="密码已重置" width="460px">
      <p>账号 <strong>{{ secret.username }}</strong> 的新密码（仅显示一次）：</p>
      <p class="tag-outline">{{ secret.password }}</p>
      <p class="muted">请通过安全渠道转交，并提醒对方登录后自行修改。</p>
      <template #footer>
        <el-button type="primary" @click="secretDialog = false">我已记录</el-button>
      </template>
    </el-dialog>
  </div>
</template>
