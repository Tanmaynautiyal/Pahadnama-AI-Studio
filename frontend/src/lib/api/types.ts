/** Shared API types mirroring backend envelopes and schemas. */

export interface ApiErrorBody {
  success: false
  error: { code: string; message: string; details?: { loc: string[]; msg: string }[] }
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details?: ApiErrorBody['error']['details']

  constructor(status: number, code: string, message: string, details?: ApiErrorBody['error']['details']) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

export interface PaginationMeta {
  page: number
  page_size: number
  total_items: number
  total_pages: number
}

export type UserRole = 'admin' | 'editor' | 'viewer'

export interface User {
  id: number
  email: string
  full_name: string
  role: UserRole
  is_active: boolean
  last_login_at: string | null
  created_at: string
  updated_at: string
}

export interface TokenPair {
  access_token: string
  refresh_token?: string
  token_type: string
  expires_in: number
}

export interface AuthPayload {
  user: User
  tokens: TokenPair
}

/* ---- Resource entities (snake_case, straight from the backend) ---- */

export type TopicStatus = 'idea' | 'researching' | 'ready' | 'archived'

export interface Topic {
  id: number
  title: string
  description: string | null
  status: TopicStatus
  created_by_id: number | null
  created_at: string
  updated_at: string
}

export interface ResearchSource {
  id: number
  topic_id: number
  url: string | null
  title: string | null
  content: string | null
  status: 'pending' | 'fetched' | 'failed'
  created_at: string
  updated_at: string
}

export interface Script {
  id: number
  topic_id: number
  title: string
  body: string
  version: number
  status: 'draft' | 'review' | 'approved'
  created_at: string
  updated_at: string
}

export interface MediaAsset {
  id: number
  script_id: number | null
  asset_type: 'image' | 'audio' | 'video' | 'document'
  status: 'uploaded' | 'processing' | 'ready' | 'failed'
  file_path: string
  original_filename: string | null
  mime_type: string | null
  size_bytes: number | null
  duration_seconds: number | null
  created_at: string
  updated_at: string
}

export interface Video {
  id: number
  script_id: number | null
  title: string
  status: 'queued' | 'rendering' | 'completed' | 'failed'
  output_path: string | null
  duration_seconds: number | null
  error_message: string | null
  created_at: string
  updated_at: string
}

export interface ScheduledPost {
  id: number
  video_id: number
  social_account_id: number
  caption: string | null
  status: 'draft' | 'scheduled' | 'publishing' | 'published' | 'failed'
  scheduled_for: string
  published_at: string | null
  external_post_url: string | null
  error_message: string | null
  created_at: string
  updated_at: string
}

export interface SocialAccount {
  id: number
  user_id: number
  platform: 'youtube' | 'instagram' | 'facebook' | 'x'
  account_name: string
  external_account_id: string | null
  token_expires_at: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface GenerationJob {
  id: number
  job_type: 'research' | 'script' | 'tts' | 'video_render'
  status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled'
  user_id: number | null
  target_type: string | null
  target_id: number | null
  payload: string | null
  started_at: string | null
  finished_at: string | null
  error_message: string | null
  created_at: string
  updated_at: string
}

/* ---- Request payloads ---- */

export interface TopicCreate { title: string; description?: string; status?: TopicStatus }
export type TopicUpdate = Partial<TopicCreate>

export interface ResearchSourceCreate {
  topic_id: number
  url?: string
  title?: string
  content?: string
  status?: ResearchSource['status']
}

export interface ScriptCreate {
  topic_id: number
  title: string
  body: string
  version?: number
  status?: Script['status']
}
export type ScriptUpdate = Partial<Omit<ScriptCreate, 'topic_id'>>

export interface VideoCreate { script_id?: number | null; title: string; status?: Video['status'] }
export type VideoUpdate = Partial<VideoCreate>

export interface ScheduledPostCreate {
  video_id: number
  social_account_id: number
  caption?: string
  status?: ScheduledPost['status']
  scheduled_for: string
}
export type ScheduledPostUpdate = Partial<Omit<ScheduledPostCreate, 'video_id' | 'social_account_id'>>

export interface SocialAccountCreate {
  user_id: number
  platform: SocialAccount['platform']
  account_name: string
  external_account_id?: string
  is_active?: boolean
}

export interface UserCreate { email: string; password: string; full_name: string; role?: UserRole }
export interface UserUpdate { full_name?: string; role?: UserRole; is_active?: boolean }
