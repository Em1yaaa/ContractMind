export const contractTypes: Record<string, string> = {
  PURCHASE: '采购合同',
  SALES: '销售合同',
  NDA: '保密协议',
  OUTSOURCING: '服务外包',
  EMPLOYMENT: '劳动合同',
  LEASE: '租赁合同',
  TECH_SERVICE: '技术服务',
  SOFTWARE: '软件开发',
  COOPERATION: '合作协议',
  LOAN: '借款合同',
  OTHER: '其他',
  ALL: '全部类型',
}
export const statuses: Record<string, string> = {
  UPLOADED: '待审核',
  PARSING: '解析中',
  PARSED: '已解析',
  ANALYZING: '审核中',
  COMPLETED: '已完成',
  FAILED: '审核失败',
}
export const levelNames: Record<string, string> = { HIGH: '高风险', MEDIUM: '中风险', LOW: '低风险' }
export const roleLabels: Record<string, string> = {
  ADMIN: '超级管理员',
  BUSINESS: '业务经办人',
  REVIEWER: '法务审核员',
  APPROVER: '合同审批人',
}
export const workflowLabels: Record<string, string> = {
  DRAFT: '草稿',
  AI_PROCESSING: 'AI 预审中',
  PENDING_LEGAL: '待法务审核',
  IN_LEGAL_REVIEW: '法务审核中',
  PENDING_APPROVAL: '待审批',
  REVISION_REQUIRED: '退回修改',
  APPROVED: '已批准',
  REJECTED: '不予批准',
  ON_HOLD: '暂缓处理',
  FAILED: 'AI 分析失败',
}
export const workflowTones: Record<string, string> = {
  AI_PROCESSING: 'info',
  PENDING_LEGAL: 'warning',
  IN_LEGAL_REVIEW: 'warning',
  PENDING_APPROVAL: 'info',
  REVISION_REQUIRED: 'danger',
  APPROVED: 'success',
  REJECTED: 'danger',
  ON_HOLD: 'warning',
  FAILED: 'danger',
  DRAFT: 'info',
}
export const conclusionLabels: Record<string, string> = {
  PASS: '无需修改，建议通过',
  REVISE: '需要修改，退回经办人',
  SUPPLEMENT: '需要补充材料',
  REJECT: '不建议签署，提交审批人',
}
export const decisionLabels: Record<string, string> = {
  APPROVED: '批准',
  RETURNED: '退回修改',
  REJECTED: '不予批准',
  ON_HOLD: '暂缓处理',
}
export function workflowLabel(value: string | null | undefined) {
  return value ? workflowLabels[value] || value : '—'
}
export const comparisonNames: Record<string, string> = {
  MATCH: '匹配',
  PARTIAL_MATCH: '部分匹配',
  DEVIATION: '存在偏离',
  MISSING: '未检索到',
}
export function dateTime(value: string | null | undefined) {
  if (!value) return '—'
  const date = new Date(value.endsWith('Z') || /[+-]\d\d:\d\d$/.test(value) ? value : value + 'Z')
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString('zh-CN', {
        hour12: false,
        timeZone: import.meta.env.VITE_APP_TIMEZONE || 'Asia/Shanghai',
      })
}
export function sizeLabel(bytes: number) {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`
}
export function percent(value: number) {
  return `${Math.round(value * 100)}%`
}
