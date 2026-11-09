import type { Clause, FocusTarget } from '../types'

export interface CitationSource {
  clauses: Clause[]
  loading: boolean
  error: string
  logicalPages: boolean
}
export interface CitationTarget extends FocusTarget {
  clauseId: number
  reviewVersion: number
}

/** Exact identifiers only: do not guess that “三、” and “第三条” are interchangeable. */
export function matchingClauses(reference: string, clauses: Clause[]): Clause[] {
  const key = reference.replace(/\s/g, '')
  return clauses.filter((clause) => clause.clause_number.replace(/\s/g, '') === key)
}

export function citationLabel(reference: string, clause?: Clause): string {
  const raw = reference.trim()
  let title = (clause?.clause_title || '').trim()
  if (title.startsWith(raw)) title = title.slice(raw.length).replace(/^[\s:：、.．]+/, '')
  // Only use an existing heading; never generate a topic or infer one from the AI answer.
  if (title === raw) title = ''
  const chapter = raw.match(/^([一二三四五六七八九十百]+)[、.．]$/)
  const label =
    raw === '前言' ? '合同前言' : chapter ? `章节${chapter[1]}` : /^第.+条$/.test(raw) ? raw : `条款 ${raw}`
  return title ? `${label} · ${title.slice(0, 28)}${title.length > 28 ? '…' : ''}` : label
}

export function citationPage(clause: Clause, logical = false): string {
  if (!clause.page_start) return '页码未提供'
  const range =
    clause.page_end > clause.page_start ? `${clause.page_start}–${clause.page_end}` : `${clause.page_start}`
  return logical ? `逻辑第 ${range} 页` : `第 ${range} 页`
}
