export type Level = 'HIGH' | 'MEDIUM' | 'LOW'
export type ContractStatus = 'UPLOADED' | 'PARSING' | 'PARSED' | 'ANALYZING' | 'COMPLETED' | 'FAILED'
export type Role = 'ADMIN' | 'BUSINESS' | 'REVIEWER'
export type WorkflowStatus =
  | 'DRAFT'
  | 'AI_PROCESSING'
  | 'PENDING_LEGAL'
  | 'IN_LEGAL_REVIEW'
  | 'WAITING_BUSINESS'
  | 'PENDING_REREVIEW'
  | 'PASSED'
  | 'REJECTED'
  | 'FAILED'
export type ReviewConclusion = 'PASS' | 'REVISE' | 'SUPPLEMENT' | 'REJECT'
export type BusinessDecision = 'AGREED' | 'UPLOADED' | 'NEED_MORE'
export type BBox = [number, number, number, number]
export interface User {
  id: number
  username: string
  display_name: string
  role: Role
  role_label?: string
  enabled: boolean
  last_login_at?: string | null
}
export interface ReviewTask {
  id: number
  review_version: number
  status: 'PENDING' | 'RUNNING' | 'SUCCESS' | 'FAILED'
  stage: string
  progress: number
  stage_description: string
  provider: string
  model: string
  error_code: string | null
  error_message: string | null
  started_at: string | null
  finished_at: string | null
  result_snapshot: {
    stage_results?: Record<
      string,
      { status: 'SUCCESS' | 'DEGRADED' | 'FAILED'; message: string; duration_seconds: number }
    >
    [key: string]: unknown
  }
}
export interface Contract {
  id: number
  name: string
  original_filename: string
  file_type: string
  file_size: number
  created_at: string
  reviewed_at: string | null
  status: ContractStatus
  contract_type: string
  risk_score: number
  risk_count?: number
  review_version: number
  warnings: string[]
  workflow_status: WorkflowStatus
  workflow_label?: string
  version: number
  partner_name?: string
  amount?: string
  business_context?: string
  our_party_role?: string
  owner_id?: number
  owner_name?: string
  claimed_by_id?: number | null
  claimed_by_name?: string
  claimed_at?: string | null
  last_conclusion?: ReviewConclusion | null
  last_conclusion_label?: string
}
export interface LegalReview {
  id: number
  contract_id: number
  contract_version: number
  review_round: number
  reviewer_id: number | null
  reviewer_name: string
  ai_review_version: number
  status: 'CLAIMED' | 'SUBMITTED'
  conclusion: ReviewConclusion | null
  conclusion_label: string
  opinion: string
  internal_note?: string
  claimed_at: string | null
  submitted_at: string | null
  created_at: string
}
export interface BusinessResponse {
  id: number
  contract_id: number
  review_id: number | null
  contract_version: number
  responded_by_id: number | null
  responded_by_name: string
  decision: BusinessDecision
  decision_label: string
  comment: string
  created_at: string
  workflow_status?: WorkflowStatus
  version?: number
}
export interface ContractVersionRow {
  id: number
  contract_id: number
  version_no: number
  original_filename: string
  file_type: string
  file_size: number
  sha256: string
  uploaded_by_id: number | null
  uploaded_by_name: string
  change_note: string
  origin: 'BUSINESS' | 'REVIEWER' | 'MIGRATION'
  origin_label: string
  is_current: boolean
  created_at: string
}
export interface ContractAttachmentRow {
  id: number
  contract_id: number
  version_no: number
  original_filename: string
  file_type: string
  file_size: number
  note: string
  uploaded_by_name: string
  created_at: string
}
export interface WorkflowPermissions {
  can_claim: boolean
  can_submit_review: boolean
  can_upload_revision: boolean
  can_business_respond: boolean
  can_upload_version: boolean
  can_upload_attachment: boolean
  can_view_internal_note: boolean
  can_delete: boolean
  last_reviewer_name: string
}
export interface WorkflowState {
  contract: Contract
  open_review: LegalReview | null
  reviews: LegalReview[]
  responses: BusinessResponse[]
  versions: ContractVersionRow[]
  permissions: WorkflowPermissions
}
export interface WorkflowSummary {
  role: Role
  role_label: string
  workflow: Record<string, number>
  my_reviewing: number
  my_documents: number
  waiting_business: number
  pool_size: number
  rereview_size: number
}
export interface AuditLogRow {
  id: number
  actor_id: number | null
  actor_name: string
  actor_role: string
  action: string
  target_type: string
  target_id: number | null
  detail: Record<string, unknown>
  ip: string
  created_at: string
  contract_name?: string
}
export interface PageBlock {
  text: string
  bbox: BBox | null
  confidence: number
  block_index: number
  page_number: number
  kind?: string
}
export interface ContractPage {
  id: number
  page_number: number
  width: number
  height: number
  image_path: string | null
  blocks: PageBlock[]
  normalized_text: string
  raw_ocr_text: string
  extraction_method: string
  warning: string | null
}
export interface Clause {
  id: number
  clause_number: string
  clause_title: string
  clause_text: string
  page_start: number
  page_end: number
  bbox: BBox | null
}
export interface ContractElement {
  id: number
  key: string
  label: string
  value: string | null
  normalized_value: string | null
  confidence: number
  source_text: string
  page_number: number | null
  bbox: BBox | null
}
export interface Risk {
  id: number
  risk_type: string
  risk_name: string
  category: string
  risk_level: Level
  original_clause: string
  evidence: string
  page_number: number | null
  bbox: BBox | null
  clause_number: string
  reason: string
  potential_impact: string
  suggestion: string
  suggested_clause: string
  confidence: number
  source: string
  provider: string
  model: string
  review_version: number
  prompt_version: string
  matched_rule: string | null
}
export interface VisualFinding {
  id: number
  page_number: number
  finding_type: 'SEAL' | 'SIGNATURE'
  bbox: BBox | null
  confidence: number
  status: 'DETECTED' | 'MISSING' | 'UNCERTAIN'
  reason: string
  source: string
  evidence_image: string | null
  related_party: string | null
  party_match: string
}
export interface Comparison {
  id: number
  standard_name: string
  standard_clause: string
  actual_clause: string
  clause_number: string
  similarity_score: number
  status: 'MATCH' | 'PARTIAL_MATCH' | 'DEVIATION' | 'MISSING'
  difference: string
  risk_level: Level
  reason: string
  suggestion: string
}
export interface MissingClause {
  id: number
  name: string
  category: string
  risk_level: Level
  reason: string
  recommended_clause: string
  missing_type: 'KEY_REQUIRED_MISSING' | 'STANDARD_ITEM_MISSING'
  missing_code: string
}
export interface Summary {
  overall_assessment?: string
  top_issues?: string[]
  priority_actions?: string[]
  signing_recommendation?: string
}
export interface ScorePoint {
  name: string
  points: number
  level?: Level
  confidence?: number
  risk_type?: string
  missing_type?: 'KEY_REQUIRED_MISSING' | 'STANDARD_ITEM_MISSING'
  clause_number?: string
}
export interface ScoreBreakdown {
  grade?: string
  risks?: ScorePoint[]
  missing_clauses?: ScorePoint[]
  visual?: ScorePoint[]
  raw_total?: number
  base_score?: number
  high_count?: number
  medium_count?: number
  low_count?: number
  clause_cap?: number
  clause_caps_applied?: { clause_number: string; before: number; after: number }[]
  risk_score_after_clause_caps?: number
  final_score?: number
  cap?: number
  formula_version?: string
}
export interface ContractDetail extends Contract {
  pages: ContractPage[]
  clauses: Clause[]
  elements: ContractElement[]
  risks: Risk[]
  visual_findings: VisualFinding[]
  clause_comparisons: Comparison[]
  missing_clauses: MissingClause[]
  task: ReviewTask | null
  summary: Summary
  score_breakdown: ScoreBreakdown
  classification: { confidence?: number; reason?: string; evidence?: string }
  collaboration?: Contract
}
export interface FocusTarget {
  clauseId?: number
  page?: number | null
  bbox?: BBox | null
  evidence?: string
  clause?: string
  visualId?: number
}
export interface Session {
  id: number
  title: string
  contract_id: number
  created_at: string
}
export interface Revision {
  original_clause: string
  suggested_clause: string
  changes: string[]
  reason: string
  risk_reduction: string
}
export interface Message {
  id: number
  role: 'user' | 'assistant'
  content: string
  citations: string[]
  revision: Revision | null
  provider: string | null
  model: string | null
  review_version: number
}
export interface Feedback {
  id: number
  contract_id: number
  contract_name: string
  risk_id: number
  is_correct: boolean
  corrected_risk_level: Level | null
  corrected_risk_type: string | null
  corrected_suggestion: string | null
  comment: string
  updated_at: string
  risk: Risk
}
export type ModelProvider = 'qwen' | 'local' | 'mock'
export interface ModelProfiles {
  default_provider: ModelProvider
  server_session_id?: string
  profiles: {
    id: ModelProvider
    label: string
    model: string
    configured: boolean
    capabilities: { context_length: number; supports_thinking: boolean; supports_vision: boolean }
  }[]
}
export interface SystemStatus {
  backend: { status: string }
  database: { status: string; engine: string }
  llm: {
    status: string
    provider: string
    model: string
    mock: boolean
    detail: string
    capabilities: {
      supports_json: boolean
      supports_vision: boolean
      supports_streaming: boolean
      context_length: number
    }
  }
  ocr: { status: string; configured: string; active: string | null; fallback: boolean; detail: string }
  vision: { status: string; provider: string; cv: string; vlm?: string; detail: string }
  settings: {
    provider: string
    model: string
    base_url: string
    api_key_configured: boolean
    mock_fallback: boolean
    max_upload_size_mb: number
    max_image_upload_count: number
    max_image_batch_size_mb: number
    chunk_size: number
    chunk_overlap: number
    vision_provider: string
    timezone: string
  }
}
export interface Statistics {
  role?: Role
  total_contracts: number
  completed: number
  in_progress: number
  high_risk_contracts: number
  today_reviews: number
  month_reviews: number
  average_risk_score: number
  total_risks: number
  contract_types: Record<string, number>
  risk_levels: Record<string, number>
  top_risks: Record<string, number>
  workflow: Record<string, number>
  pending_legal: number
  waiting_business: number
  pending_rereview: number
  in_legal_review: number
  passed: number
  rejected: number
  today_uploaded: number
  today_reviewed: number
  my_reviews: number
  my_reviewing: number
  trend: { date: string; count: number; created: number }[]
}
export interface Evaluation {
  id: number
  dataset_name: string
  provider: string
  model: string
  prompt_version: string
  sample_count: number
  synthetic: boolean
  created_at: string
  metrics: {
    classification_accuracy: number
    elements: { precision: number; recall: number; f1: number }
    elements_exact?: { precision: number; recall: number; f1: number }
    elements_normalized?: { precision: number; recall: number; f1: number }
    risks: { precision: number; recall: number; f1: number }
    missing?: { precision: number; recall: number; f1: number }
  }
}
export interface RiskRule {
  id?: number
  code: string
  name: string
  category: string
  description: string
  default_level: Level
  keywords: string[]
  regex_pattern: string
  condition_description: string
  suggestion_template: string
  applicable_contract_types: string[]
  enabled: boolean
}
export interface StandardClause {
  id?: number
  code: string
  name: string
  contract_type: string
  clause_category: string
  standard_text: string
  description: string
  keywords: string[]
  required: boolean
  risk_level_if_missing: Level
  enabled: boolean
}


export interface RiskSuggestionLibraryRow {
  id?: number
  risk_type: string
  applicable_contract_types: string[]
  party_role: string
  condition_text: string
  name: string
  description: string
  recommended_action: string
  template_text: string
  alternatives: { label: string; text: string }[]
  is_mandatory: boolean
  standard_clause_id: number | null
  standard_clause_name?: string
  standard_clause_text?: string
  priority: number
  enabled: boolean
}

export type SuggestionStatus =
  | 'PROPOSED'
  | 'ADOPTED'
  | 'EDITED'
  | 'ALTERNATIVE'
  | 'REJECTED'
  | 'PUBLISHED'

export interface ContractRiskSuggestion {
  id: number
  contract_id: number
  review_version: number
  risk_finding_id: number | null
  risk_type: string
  risk_name: string
  risk_level: Level
  clause_number: string
  source: 'ENTERPRISE' | 'AI_ONLY'
  source_label: string
  status: SuggestionStatus
  status_label: string
  final_text: string
  alternatives: { label: string; text: string; library_id?: number }[]
  published_at: string | null
  reviewer_id: number | null
  reviewer_name: string
  library_id?: number | null
  matched_library_ids?: number[]
  enterprise_text?: string
  standard_clause_id?: number | null
  standard_text?: string
  ai_text?: string
  reviewer_note?: string
  reject_reason?: string
  generated_by?: string
}

export interface SuggestionOptions {
  risk_types: { code: string; name: string }[]
  contract_types: string[]
  party_roles: { code: string; label: string }[]
  actions: { code: string; label: string }[]
  standard_clauses: { id: number; code: string; name: string }[]
}


export interface NotificationRow {
  id: number
  type: string
  type_label: string
  title: string
  body: string
  contract_id: number | null
  actor_name: string
  read: boolean
  read_at: string | null
  created_at: string
}
