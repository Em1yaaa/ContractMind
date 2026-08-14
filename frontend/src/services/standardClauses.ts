import { http } from './http'

export const CONTRACT_TYPES = ['PURCHASE','SALES','NDA','OUTSOURCING','EMPLOYMENT','LEASE','LOAN','CONSTRUCTION','LICENSE','AGENCY','OTHER'] as const

export interface StandardClause {
  id: number
  templateId: number
  templateCode: string
  templateName: string
  contractType: string
  versionNo: number
  clauseCode: string
  clauseName: string
  clauseText: string
  requiredClause: boolean
  sortOrder: number
}

export type StandardClauseRequest = Omit<StandardClause, 'id' | 'templateId'>

export async function listStandardClauses(contractType?: string) {
  return (await http.get<StandardClause[]>('/admin/standard-clauses', { params: { contractType: contractType || undefined } })).data
}

export async function createStandardClause(body: StandardClauseRequest) {
  return (await http.post('/admin/standard-clauses', body)).data
}

export async function updateStandardClause(id: number, body: StandardClauseRequest) {
  return (await http.put(`/admin/standard-clauses/${id}`, body)).data
}

export async function deleteStandardClause(id: number) {
  await http.delete(`/admin/standard-clauses/${id}`)
}
