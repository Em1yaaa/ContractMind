export type Level = 'HIGH' | 'MEDIUM' | 'LOW'
export type ContractStatus = 'UPLOADED' | 'PARSING' | 'PARSED' | 'ANALYZING' | 'COMPLETED' | 'FAILED'
export type BBox = [number, number, number, number]
export interface User {
  id: number
  username: string
  display_name: string
  role: 'ADMIN' | 'REVIEWER'
  enabled: boolean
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
  trend: { date: string; count: number }[]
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
