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
