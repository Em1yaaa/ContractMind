import { http } from './http'

export interface LoginRequest {
  username: string
  password: string
}

export interface CurrentUser {
  id: number
  username: string
  displayName: string
  roleCode: 'ADMIN' | 'LAW_USER' | 'USER'
}

export interface LoginResponse {
  accessToken: string
  tokenType: 'Bearer'
  expiresIn: number
  user: CurrentUser
}

export async function login(request: LoginRequest): Promise<LoginResponse> {
  const response = await http.post<LoginResponse>('/auth/login', request)
  return response.data
}

export async function getCurrentUser(): Promise<CurrentUser> {
  const response = await http.get<CurrentUser>('/auth/me')
  return response.data
}
