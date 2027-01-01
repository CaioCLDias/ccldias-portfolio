export type Locale = 'pt' | 'en'
export type IsoDate = string

export interface Profile {
  full_name: string
  headline: string
  summary: string
  about: string
  email: string
  avatar_url: string | null
  about_image_url: string | null
  github_url: string | null
  linkedin_url: string | null
}

export interface Experience {
  company: string
  title: string
  summary: string
  description: string
  start_date: IsoDate
  end_date: IsoDate | null
  current: boolean
  technologies: string[]
}

export type ProjectKind = 'personal' | 'work'

export interface Project {
  slug: string
  name: string
  kind: ProjectKind
  description: string
  details: string
  url: string | null
  repository_url: string | null
  image_url: string | null
  technologies: string[]
  featured: boolean
}

export interface MediaItem {
  id: number
  url: string
  width: number
  height: number
  size_bytes: number
  created_at: string
}

export interface Education {
  institution: string
  title: string
  description: string
  start_date: IsoDate
  end_date: IsoDate | null
}

export interface Certification {
  name: string
  issuer: string
  issued_on: IsoDate
  credential_url: string | null
  description: string
}

export interface Skill {
  name: string
  category: string
}

export interface Resume {
  locale: Locale
  profile: Profile
  experiences: Experience[]
  projects: Project[]
  education: Education[]
  certifications: Certification[]
  skills: Skill[]
}

/* ---- admin ---- */

export interface LoginRequest {
  email: string
  password: string
  totp_code: string
}

export interface AdminMe {
  email: string
}

export type TranslationSource = 'human' | 'machine'

export interface Translation {
  id: number
  locale: Locale
  field: string
  value: string
  source: TranslationSource
  reviewed: boolean
  updated_at: string | null
}

export type FieldValue = string | number | boolean | string[] | null
export type EntityFields = Record<string, FieldValue>

export interface ContentItem {
  id: number
  fields: EntityFields
  translations: Translation[]
}

export interface ContentWrite {
  fields: EntityFields
  locale: Locale
  texts: Record<string, string>
}

export type ChatRole = 'user' | 'assistant'

export interface ChatTurn {
  role: ChatRole
  content: string
}

/** `normal` answers as Aurora, `interview` as Lua (direct answers for recruiters). */
export type ChatMode = 'normal' | 'interview'

export interface ChatRequest {
  question: string
  history: ChatTurn[]
  mode: ChatMode
}

export interface ChatSource {
  kind: 'project' | 'experience' | 'resume' | 'case'
  label: string
  ref: string
}

export type ChatFinish = 'answered' | 'declined' | 'truncated'

export interface ChatDone {
  finish: ChatFinish
  decline_reason: string | null
  sources: ChatSource[]
  /** Rates this answer later through `ChatApi.rate`. */
  feedback_token: string | null
}

export type ChatRating = 'up' | 'down'

export type ChatStreamEvent = { type: 'delta'; text: string } | ({ type: 'done' } & ChatDone)

export type QuestionOutcome = 'answered' | 'declined' | 'truncated' | 'error' | 'aborted'

export interface AskedQuestion {
  id: number
  created_at: string
  locale: Locale
  mode: ChatMode
  question: string
  answer: string | null
  outcome: QuestionOutcome
  decline_reason: string | null
  tools: string[]
  latency_ms: number
  rating: ChatRating | null
  flagged: boolean
}

export interface QuestionPage {
  items: AskedQuestion[]
  total: number
}

export type KnowledgeStatus = 'draft' | 'published'
export type FindingReason = 'denied_term' | 'secret' | 'placeholder' | 'missing'

export interface Finding {
  field: string
  reason: FindingReason
  locale: Locale | null
  match: string | null
}

export interface PublicationReview {
  entry_id: number
  status: KnowledgeStatus
  /** Published and passing the gate right now: what visitors and the cats can see. */
  visible: boolean
  findings: Finding[]
}

export interface DenyTerm {
  id: number
  term: string
  match_case: boolean
  note: string | null
}

export type DenyTermWrite = Omit<DenyTerm, 'id'>
