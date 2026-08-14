<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter } from 'vue-router'
import { CONTRACT_TYPES, createStandardClause, deleteStandardClause, listStandardClauses, updateStandardClause, type StandardClause, type StandardClauseRequest } from '../services/standardClauses'

const router = useRouter()
const rows = ref<StandardClause[]>([])
const loading = ref(false)
const saving = ref(false)
const contractType = ref('')
const dialogVisible = ref(false)
const editingId = ref<number>()
const emptyForm = (): StandardClauseRequest => ({ templateCode:'',templateName:'',contractType:'OTHER',versionNo:1,clauseCode:'',clauseName:'',clauseText:'',requiredClause:false,sortOrder:0 })
const form = reactive<StandardClauseRequest>(emptyForm())

async function load() {
  loading.value = true
  try { rows.value = await listStandardClauses(contractType.value) }
  catch (error: any) { ElMessage.error(error.response?.data?.message || '标准条款加载失败') }
  finally { loading.value = false }
}
function openCreate() { editingId.value=undefined;Object.assign(form,emptyForm());dialogVisible.value=true }
function openEdit(row: StandardClause) { editingId.value=row.id;Object.assign(form,{templateCode:row.templateCode,templateName:row.templateName,contractType:row.contractType,versionNo:row.versionNo,clauseCode:row.clauseCode,clauseName:row.clauseName,clauseText:row.clauseText,requiredClause:Boolean(row.requiredClause),sortOrder:row.sortOrder});dialogVisible.value=true }
async function save() {
  if (![form.templateCode,form.templateName,form.clauseCode,form.clauseName,form.clauseText].every(value=>value.trim())) { ElMessage.warning('请完整填写模板与条款信息');return }
  saving.value=true
  try { if(editingId.value) await updateStandardClause(editingId.value,form);else await createStandardClause(form);ElMessage.success(editingId.value?'条款已更新':'条款已创建');dialogVisible.value=false;await load() }
  catch(error:any){ElMessage.error(error.response?.data?.message||'标准条款保存失败')}
  finally{saving.value=false}
}
async function remove(row: StandardClause) {
  await ElMessageBox.confirm(`确认删除标准条款“${row.clauseName}”吗？此操作只删除该条款，不删除合同审核数据。`,'删除确认',{type:'warning'})
  try { await deleteStandardClause(row.id);ElMessage.success('条款已删除');await load() }
  catch(error:any){ElMessage.error(error.response?.data?.message||'标准条款删除失败')}
}
onMounted(load)
</script>

<template><div class="app-shell"><header class="app-header"><div><span class="logo-mark">CM</span><strong>标准条款管理</strong></div><el-button @click="router.push('/dashboard')">返回首页</el-button></header><main class="contracts-content"><div class="page-heading"><div><p class="eyebrow">ADMIN · STANDARD CLAUSES</p><h1>企业标准条款库</h1><p class="muted">用于审核阶段的匹配、偏离和缺失比对。现场演示建议只查看预置条款。</p></div><div class="page-actions"><el-select v-model="contractType" clearable placeholder="全部合同类型" style="width:180px" @change="load"><el-option v-for="value in CONTRACT_TYPES" :key="value" :label="value" :value="value"/></el-select><el-button type="primary" @click="openCreate">新增条款</el-button></div></div><el-table v-loading="loading" :data="rows" empty-text="暂无标准条款"><el-table-column prop="contractType" label="合同类型" width="120"/><el-table-column prop="templateName" label="模板" min-width="150"/><el-table-column prop="clauseCode" label="条款编码" width="150"/><el-table-column prop="clauseName" label="条款名称" min-width="170"/><el-table-column prop="clauseText" label="条款内容" min-width="320" show-overflow-tooltip/><el-table-column label="必需" width="75"><template #default="{row}">{{row.requiredClause?'是':'否'}}</template></el-table-column><el-table-column label="操作" width="130" fixed="right"><template #default="{row}"><el-button link type="primary" @click="openEdit(row)">编辑</el-button><el-button link type="danger" @click="remove(row)">删除</el-button></template></el-table-column></el-table></main><el-dialog v-model="dialogVisible" :title="editingId?'编辑标准条款':'新增标准条款'" width="720"><el-form label-position="top"><div class="form-grid"><el-form-item label="合同类型"><el-select v-model="form.contractType" style="width:100%"><el-option v-for="value in CONTRACT_TYPES" :key="value" :label="value" :value="value"/></el-select></el-form-item><el-form-item label="模板版本"><el-input-number v-model="form.versionNo" :min="1"/></el-form-item><el-form-item label="模板编码"><el-input v-model="form.templateCode" maxlength="64"/></el-form-item><el-form-item label="模板名称"><el-input v-model="form.templateName" maxlength="128"/></el-form-item><el-form-item label="条款编码"><el-input v-model="form.clauseCode" maxlength="64"/></el-form-item><el-form-item label="条款名称"><el-input v-model="form.clauseName" maxlength="128"/></el-form-item></div><el-form-item label="条款内容"><el-input v-model="form.clauseText" type="textarea" :rows="6" maxlength="10000" show-word-limit/></el-form-item><el-form-item><el-checkbox v-model="form.requiredClause">必需条款</el-checkbox><span class="sort-label">排序</span><el-input-number v-model="form.sortOrder" :min="0"/></el-form-item></el-form><template #footer><el-button @click="dialogVisible=false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存</el-button></template></el-dialog></div></template>
