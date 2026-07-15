import axios from 'axios'

export interface HealthResponse {
  status: string
  service: string
  timestamp: string
}

export async function getBackendHealth(): Promise<HealthResponse> {
  const response = await axios.get<HealthResponse>('/api/health')
  return response.data
}

