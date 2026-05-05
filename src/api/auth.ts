import http from './http'
import type { UserInfo } from '@/types'

export interface LoginPayload {
  username: string
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: UserInfo
}

export interface RegisterPayload {
  username: string
  full_name: string
  password: string
}

export interface ChangePasswordByCredentialPayload {
  username: string
  old_password: string
  new_password: string
}

export async function login(payload: LoginPayload): Promise<LoginResponse> {
  const { data } = await http.post<LoginResponse>('/auth/login', payload)
  return data
}

export async function register(payload: RegisterPayload): Promise<UserInfo> {
  const { data } = await http.post<UserInfo>('/auth/register', payload)
  return data
}

export async function changePasswordByCredential(payload: ChangePasswordByCredentialPayload): Promise<void> {
  await http.put('/auth/password/by-credential', payload)
}

export async function fetchUsers(): Promise<UserInfo[]> {
  const { data } = await http.get<UserInfo[]>('/auth/users')
  return data
}

/** All registered users (admin only) — e.g. selecting a project manager when creating a project. */
export async function fetchAllRegistryUsers(): Promise<UserInfo[]> {
  const { data } = await http.get<UserInfo[]>('/auth/admin/registry-users')
  return data
}

export async function deleteUser(userId: string): Promise<void> {
  await http.delete(`/auth/users/${userId}`)
}

export async function resetUserPassword(userId: string, password: string): Promise<void> {
  await http.put(`/auth/users/${userId}/password`, { password })
}

export async function updateUserName(userId: string, fullName: string): Promise<void> {
  await http.put(`/auth/users/${userId}/name`, { full_name: fullName })
}
