import http from './http'
import type { ProjectItem } from '@/types'

export async function fetchProjects(): Promise<ProjectItem[]> {
  const { data } = await http.get<ProjectItem[]>('/projects')
  return data
}

export type ProjectWritePayload = {
  name: string
  description: string
  manager_ids: string[]
}

export async function createProject(payload: ProjectWritePayload): Promise<ProjectItem> {
  const { data } = await http.post<ProjectItem>('/projects', payload)
  return data
}

export async function updateProject(projectId: string, payload: ProjectWritePayload): Promise<ProjectItem> {
  const { data } = await http.put<ProjectItem>(`/projects/${projectId}`, payload)
  return data
}

export async function deleteProject(projectId: string): Promise<void> {
  await http.delete(`/projects/${projectId}`)
}

export async function joinProject(projectId: string): Promise<void> {
  await http.post(`/projects/${projectId}/join`)
}

export async function removeProjectManager(projectId: string, userId: string): Promise<ProjectItem> {
  const { data } = await http.delete<ProjectItem>(`/projects/${projectId}/managers/${userId}`)
  return data
}

export async function removeProjectMember(projectId: string, userId: string): Promise<ProjectItem> {
  const { data } = await http.delete<ProjectItem>(`/projects/${projectId}/members/${userId}`)
  return data
}
