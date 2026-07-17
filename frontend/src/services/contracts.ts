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
