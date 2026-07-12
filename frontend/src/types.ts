export type DocumentType = 'Acórdão' | 'Decisão Monocrática' | string

export interface SearchDocument {
  id: string
  document_type?: DocumentType | null
  process_number?: string | null
  case_class?: string | null
  judging_body?: string | null
  decision_date?: string | null
  publication_date?: string | null
  judge?: string | null
  snippet?: string | null
  summary?: string | null
  llm_summary?: string | null
  decision_text?: string | null
  full_text?: string | null
  content_markdown?: string | null
  document_header?: string | null
  sections?: LegalSection[]
  insights?: DocumentInsight[]
  full_text_url?: string | null
  process_url?: string | null
  source_url?: string | null
  citation?: string | null
  score?: number | null
}

export interface LegalSection {
  id: string
  title: string
  markdown: string
}

export interface DocumentInsight {
  field: string
  label: string
  value: string
  evidence?: string | null
  confidence?: number | null
  model?: string | null
}

export interface SearchResponse {
  items: SearchDocument[]
  total: number
  page: number
  page_size: number
  query_time_ms?: number
}

export interface SearchFilters {
  documentType: string
  dateFrom: string
  dateTo: string
}
