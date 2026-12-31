/**
 * The admin screens are generated from this table, mirroring the backend's field schemas and
 * TRANSLATABLE_FIELDS. Adding a content type means adding an entry here, not a new page.
 */
export type FieldKind =
  | 'text'
  | 'email'
  | 'url'
  | 'date'
  | 'number'
  | 'boolean'
  | 'select'
  | 'list'
  | 'image'
  | 'reference'

export interface FieldDef {
  name: string
  kind: FieldKind
  required?: boolean
  options?: readonly string[]
  /** i18n prefix for the labels of a select's options. */
  optionLabels?: string
  /** For a reference: the resource whose items can be picked (stored as the item's id). */
  source?: string
}

export interface TextFieldDef {
  name: string
  multiline: boolean
}

export interface ResourceDef {
  path: string
  fields: readonly FieldDef[]
  texts: readonly TextFieldDef[]
  /** Field or text names used to label an item in lists, in order of preference. */
  label: readonly string[]
  /** Items are published through the publication gate (status, findings, publish button). */
  publication?: boolean
}

const sortOrder: FieldDef = { name: 'sort_order', kind: 'number' }
const period: FieldDef[] = [
  { name: 'start_date', kind: 'date', required: true },
  { name: 'end_date', kind: 'date' },
]

export const RESOURCES: readonly ResourceDef[] = [
  {
    path: 'profile',
    fields: [
      { name: 'full_name', kind: 'text', required: true },
      { name: 'email', kind: 'email', required: true },
      { name: 'avatar_url', kind: 'image' },
      { name: 'about_image_url', kind: 'image' },
      { name: 'github_url', kind: 'url' },
      { name: 'linkedin_url', kind: 'url' },
    ],
    texts: [
      { name: 'headline', multiline: false },
      { name: 'summary', multiline: true },
      { name: 'about', multiline: true },
    ],
    label: ['full_name'],
  },
  {
    path: 'experiences',
    fields: [
      { name: 'company', kind: 'text', required: true },
      ...period,
      { name: 'technologies', kind: 'list' },
      sortOrder,
    ],
    texts: [
      { name: 'title', multiline: false },
      { name: 'summary', multiline: true },
      { name: 'description', multiline: true },
    ],
    label: ['title', 'company'],
  },
  {
    path: 'projects',
    fields: [
      { name: 'name', kind: 'text', required: true },
      { name: 'slug', kind: 'text', required: true },
      {
        name: 'kind',
        kind: 'select',
        required: true,
        options: ['personal', 'work'],
        optionLabels: 'projects.kind',
      },
      { name: 'url', kind: 'url' },
      { name: 'repository_url', kind: 'url' },
      { name: 'image_url', kind: 'image' },
      { name: 'technologies', kind: 'list' },
      { name: 'featured', kind: 'boolean' },
      sortOrder,
    ],
    texts: [
      { name: 'description', multiline: true },
      { name: 'details', multiline: true },
    ],
    label: ['name'],
  },
  {
    path: 'education',
    fields: [{ name: 'institution', kind: 'text', required: true }, ...period, sortOrder],
    texts: [
      { name: 'title', multiline: false },
      { name: 'description', multiline: true },
    ],
    label: ['title', 'institution'],
  },
  {
    path: 'certifications',
    fields: [
      { name: 'name', kind: 'text', required: true },
      { name: 'issuer', kind: 'text', required: true },
      { name: 'issued_on', kind: 'date', required: true },
      { name: 'credential_url', kind: 'url' },
      sortOrder,
    ],
    texts: [{ name: 'description', multiline: true }],
    label: ['name'],
  },
  {
    path: 'skills',
    fields: [{ name: 'name', kind: 'text', required: true }, sortOrder],
    texts: [{ name: 'category', multiline: false }],
    label: ['name'],
  },
  {
    path: 'knowledge',
    fields: [
      { name: 'slug', kind: 'text', required: true },
      {
        name: 'kind',
        kind: 'select',
        required: true,
        options: ['case_study', 'problem_solved', 'decision', 'lesson'],
        optionLabels: 'admin.knowledge.kinds',
      },
      ...period,
      { name: 'technologies', kind: 'list' },
      { name: 'techniques', kind: 'list' },
      { name: 'experience_id', kind: 'reference', source: 'experiences' },
      sortOrder,
    ],
    texts: [
      { name: 'title', multiline: false },
      { name: 'setting', multiline: false },
      { name: 'role', multiline: false },
      { name: 'context', multiline: true },
      { name: 'problem', multiline: true },
      { name: 'approach', multiline: true },
      { name: 'result', multiline: true },
      { name: 'lesson', multiline: true },
    ],
    label: ['title', 'slug'],
    publication: true,
  },
]

export const findResource = (path: string): ResourceDef | undefined =>
  RESOURCES.find((resource) => resource.path === path)
