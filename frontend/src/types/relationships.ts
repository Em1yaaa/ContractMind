export interface RelationEvidence {
  quote: string
  page_number: number | null
  clause_number: string
  bbox: [number, number, number, number] | null
}
export interface EnterpriseSource {
  source_title: string
  source_url: string
  as_of: string
  source_kind: 'imported' | 'qcc'
  source_tool: string
}
export interface EnterpriseRecord extends EnterpriseSource {
  id: string
  name: string
  credit_code: string
  legal_representative: string
  registered_address: string
  registration_status: string
  entity_type: 'ORGANIZATION' | 'PERSON' | 'UNKNOWN'
  registered_capital: string
  established_on: string
  risk_assessment?: EnterpriseRiskAssessment | null
}
export interface EnterpriseRiskAssessment {
  level: 'HIGH' | 'REVIEW' | 'NO_SIGNALS' | 'UNKNOWN'
  label: string
  factors: { name: string; count: number }[]
  evidence: { title: string; detail: string; tool: string; level: string }[]
  failures: string[]
  checked_at: string
  scope: string
  rule: string
}
export interface EnterpriseRelation extends EnterpriseSource {
  source_id: string
  target_id: string
  kind: string
  holding_percent: number | null
  proportion_text: string
  control_basis: string
}
export interface RelationGraph {
  nodes: { id: string; label: string; kind: string; status: string; risk_level?: string }[]
  edges: { source: string; target: string; label: string; kind: string }[]
}
export interface RelationshipAnalysis {
  contract_id: number
  review_version: number
  parties: {
    id: string
    name: string
    roles: string[]
    origins: string[]
    evidence: RelationEvidence[]
    record_id: string | null
    match_status: string
    risk_assessment?: EnterpriseRiskAssessment | null
  }[]
  companies: EnterpriseRecord[]
  relationships: EnterpriseRelation[]
  findings: {
    id: string
    title: string
    status: string
    reason: string
    suggestion: string
    clause_ids: number[]
    evidence: RelationEvidence[]
  }[]
  entity_graph: RelationGraph
  clause_graph: RelationGraph
  warnings: string[]
  audit: {
    imported_at?: string
    imported_by?: number
    revision?: string
    lookups?: {
      party_id: string
      company_name: string
      fetched_at: string
      partial: boolean
      coverage: string
      tools: {
        name: string
        status: string
        count?: number
        message?: string
        summary?: string
        limited?: boolean
      }[]
    }[]
  }
  cache_hit?: boolean
  coverage: {
    company_records: number
    matched_records: number
    max_hops: number
    analyzed_clauses: number
    truncated: boolean
  }
  external_lookup: string
  limitations: string[]
  method_reference: string
}
