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
}
export const workflowLabels: Record<string, string> = {
  DRAFT: '草稿',
  AI_PROCESSING: 'AI 预审中',
  PENDING_LEGAL: '待法务审核',
  IN_LEGAL_REVIEW: '法务审核中',
  WAITING_BUSINESS: '待业务协调',
  PENDING_REREVIEW: '待复审',
  PASSED: '审核通过',
  REJECTED: '不予签署',
  FAILED: 'AI 分析失败',
}
export const workflowTones: Record<string, string> = {
  AI_PROCESSING: 'info',
  PENDING_LEGAL: 'warning',
  IN_LEGAL_REVIEW: 'warning',
  WAITING_BUSINESS: 'danger',
  PENDING_REREVIEW: 'info',
  PASSED: 'success',
  REJECTED: 'danger',
  FAILED: 'danger',
  DRAFT: 'info',
}
export const partyRoles: Record<string, string> = {
  ANY: '未指定 / 不区分',
  BUYER: '我方为采购方（甲方/买方）',
  SUPPLIER: '我方为供应方（乙方/卖方）',
  LESSOR: '我方为出租方',
  LESSEE: '我方为承租方',
  EMPLOYER: '我方为用人单位',
  EMPLOYEE: '我方为劳动者',
}
export const conclusionLabels: Record<string, string> = {
  PASS: '无需修改，审核通过',
  REVISE: '需要修改，返回业务协调',
  SUPPLEMENT: '需要补充材料',
  REJECT: '不建议签署',
}
export const responseLabels: Record<string, string> = {
  AGREED: '协商一致，采用法务修订稿',
  UPLOADED: '上传对方返回的修改版本',
  NEED_MORE: '仍需修改，退回法务判断',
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
