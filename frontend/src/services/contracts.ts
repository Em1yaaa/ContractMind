import { http } from './http'

export interface ContractDocument {
  originalFilename: string
  contentType: string
  fileSize: number
  fileExtension: string
  sha256: string
}
export interface ContractRecord {
  id: number
  ownerUserId: number
  contractName: string
  contractType: string | null
  status: string
  riskLevel: string | null
  createdAt: string
  updatedAt: string
  document: ContractDocument
}
export interface ContractPage { records: ContractRecord[]; total: number; page: number; size: number }
export interface ParseTask {
  id: number
  status: string
  parserType: string
  attemptCount: number
  maxAttempts: number
  messageId: string
  workerId: string | null
  startedAt: string | null
  heartbeatAt: string | null
  nextRetryAt: string | null
  finishedAt: string | null
  errorCode: string | null
  errorMessage: string | null
}
export interface ParseStart { taskId: number; contractId: number; status: string; messageId: string; acceptedAt: string }
export interface ParseStatus { contractId: number; contractStatus: string; task: ParseTask | null }
export interface ParsedContent { contractId: number; rawText: string; cleanText: string; characterCount: number; paragraphCount: number; languageCode: string | null }
export interface TextChunk { chunkIndex: number; chunkText: string; characterCount: number; startOffset: number | null; endOffset: number | null }
export interface ChunkPage { records: TextChunk[]; total: number; page: number; size: number }

export async function listContracts(page: number, size: number) {
  return (await http.get<ContractPage>('/contracts', { params: { page, size } })).data
}
export async function getContract(id: number) { return (await http.get<ContractRecord>(`/contracts/${id}`)).data }
export async function uploadContract(file: File, contractName: string, onProgress: (value: number) => void) {
  const form = new FormData(); form.append('file', file)
  if (contractName.trim()) form.append('contractName', contractName.trim())
  return (await http.post<ContractRecord>('/contracts', form, {
    timeout: 120_000,
    onUploadProgress: (event) => onProgress(event.total ? Math.round(event.loaded * 100 / event.total) : 0),
  })).data
}
export async function deleteContract(id: number) { await http.delete(`/contracts/${id}`) }
export async function openContractDownload(id: number) {
  const { data } = await http.get<{ url: string }>(`/contracts/${id}/download-url`)
  window.open(data.url, '_blank', 'noopener,noreferrer')
}
export async function parseContract(id: number, reparse = false) { return (await http.post<ParseStart>(`/contracts/${id}/${reparse ? 'reparse' : 'parse'}`)).data }
export async function getParseStatus(id: number) { return (await http.get<ParseStatus>(`/contracts/${id}/parse-status`)).data }
export async function getParsedContent(id: number) { return (await http.get<ParsedContent>(`/contracts/${id}/parsed-content`)).data }
export async function getChunks(id: number, page: number, size: number) { return (await http.get<ChunkPage>(`/contracts/${id}/chunks`, { params: { page, size } })).data }

export interface AdminParseTaskPage { records: ParseTaskRecord[]; total: number; current: number; size: number }
export interface ParseTaskRecord extends ParseTask { contractId: number; documentId: number; createdAt: string }
export async function listAdminParseTasks(page: number, size: number, status?: string) {
  return (await http.get<AdminParseTaskPage>('/admin/parse-tasks', { params: { page, size, status: status || undefined } })).data
}
export async function retryAdminParseTask(taskId: number) { return (await http.post<ParseStart>(`/admin/parse-tasks/${taskId}/retry`)).data }
