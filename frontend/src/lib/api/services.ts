/** Service modules: one per backend resource. Pages never call `api` directly. */
import { api, apiList, type Paginated } from './client'
import type {
  AuthPayload,
  GenerationJob,
  MediaAsset,

  ResearchSource,
  ResearchSourceCreate,
  ScheduledPost,
  ScheduledPostCreate,
  ScheduledPostUpdate,
  Script,
  ScriptCreate,
  ScriptUpdate,
  SocialAccount,
  SocialAccountCreate,
  Topic,
  TopicCreate,
  TopicUpdate,
  User,
  UserCreate,
  UserUpdate,
  Video,
  VideoCreate,
  VideoUpdate,
} from './types'

export type ListParams = Record<string, string | number | boolean | undefined>

/* ---- Auth ---- */

export const authService = {
  register: (body: { email: string; password: string; full_name: string }) =>
    api.post<AuthPayload>('/auth/register', body),
  login: (body: { email: string; password: string }) =>
    api.post<AuthPayload>('/auth/login', body),
  logout: () =>
    api.post<{ logged_out: boolean }>('/auth/logout'),
  logoutAll: () => api.post<{ sessions_revoked: number }>('/auth/logout-all'),
  me: () => api.get<User>('/auth/me'),
  registration: () => api.get<{registration:boolean}>('/health'),
}

/* ---- Users (admin) ---- */

export const userService = {
  list: (params?: ListParams) => apiList<User>('/users', params),
  create: (body: UserCreate) => api.post<User>('/users', body),
  update: (id: number, body: UserUpdate) => api.patch<User>(`/users/${id}`, body),
}

/* ---- Topics ---- */

export const topicService = {
  list: (params?: ListParams) => apiList<Topic>('/topics', params),
  get: (id: number) => api.get<Topic>(`/topics/${id}`),
  create: (body: TopicCreate) => api.post<Topic>('/topics', body),
  update: (id: number, body: TopicUpdate) => api.patch<Topic>(`/topics/${id}`, body),
  remove: (id: number) => api.delete<{ id: number }>(`/topics/${id}`),
}

/* ---- Research sources ---- */

export const researchService = {
  list: (params?: ListParams) => apiList<ResearchSource>('/research-sources', params),
  create: (body: ResearchSourceCreate) => api.post<ResearchSource>('/research-sources', body),
  remove: (id: number) => api.delete<{ id: number }>(`/research-sources/${id}`),
}

/* ---- Scripts ---- */

export const scriptService = {
  list: (params?: ListParams) => apiList<Script>('/scripts', params),
  get: (id: number) => api.get<Script>(`/scripts/${id}`),
  create: (body: ScriptCreate) => api.post<Script>('/scripts', body),
  update: (id: number, body: ScriptUpdate) => api.patch<Script>(`/scripts/${id}`, body),
  remove: (id: number) => api.delete<{ id: number }>(`/scripts/${id}`),
}

/* ---- Media assets ---- */

export const mediaService = {
  list: (params?: ListParams) => apiList<MediaAsset>('/media-assets', params),
  remove: (id: number) => api.delete<{ id: number }>(`/media-assets/${id}`),
}

/* ---- Videos ---- */

export const videoService = {
  list: (params?: ListParams) => apiList<Video>('/videos', params),
  get: (id: number) => api.get<Video>(`/videos/${id}`),
  create: (body: VideoCreate) => api.post<Video>('/videos', body),
  update: (id: number, body: VideoUpdate) => api.patch<Video>(`/videos/${id}`, body),
  remove: (id: number) => api.delete<{ id: number }>(`/videos/${id}`),
}

/* ---- Scheduled posts ---- */

export const scheduleService = {
  list: (params?: ListParams) => apiList<ScheduledPost>('/scheduled-posts', params),
  create: (body: ScheduledPostCreate) => api.post<ScheduledPost>('/scheduled-posts', body),
  update: (id: number, body: ScheduledPostUpdate) =>
    api.patch<ScheduledPost>(`/scheduled-posts/${id}`, body),
  remove: (id: number) => api.delete<{ id: number }>(`/scheduled-posts/${id}`),
}

/* ---- Social accounts ---- */

export const socialService = {
  list: (params?: ListParams) => apiList<SocialAccount>('/social-accounts', params),
  create: (body: SocialAccountCreate) => api.post<SocialAccount>('/social-accounts', body),
  remove: (id: number) => api.delete<{ id: number }>(`/social-accounts/${id}`),
}

/* ---- Generation jobs ---- */

export const jobService = {
  list: (params?: ListParams) => apiList<GenerationJob>('/generation-jobs', params),
}

export type { Paginated }
