import { demoDocuments } from './demo'
import type { SearchDocument, SearchFilters, SearchResponse } from './types'

const API_URL = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

export class ApiUnavailableError extends Error {}

export async function searchDocuments(
  query: string, filters: SearchFilters, page = 1, pageSize = 10,
): Promise<SearchResponse> {
  const params = new URLSearchParams({ q: query, page: String(page), limit: String(pageSize) })
  if (filters.documentType) params.set('document_type', filters.documentType)
  if (filters.dateFrom) params.set('date_from', filters.dateFrom)
  if (filters.dateTo) params.set('date_to', filters.dateTo)

  let response: Response
  try {
    response = await fetch(`${API_URL}/search?${params}`, { headers: { Accept: 'application/json' } })
  } catch {
    throw new ApiUnavailableError('Não foi possível alcançar a API.')
  }
  if (!response.ok) throw new Error(`A pesquisa falhou (${response.status}).`)
  const payload = await response.json()
  if (Array.isArray(payload)) {
    return { items: payload, total: payload.length, page, page_size: pageSize }
  }
  return {
    items: payload.items ?? payload.results ?? [],
    total: payload.total ?? (payload.items ?? payload.results ?? []).length,
    page: payload.page ?? page,
    page_size: payload.page_size ?? payload.limit ?? pageSize,
    query_time_ms: payload.query_time_ms,
  }
}

export async function getDocument(id: string): Promise<SearchDocument> {
  const response = await fetch(`${API_URL}/documents/${encodeURIComponent(id)}`)
  if (!response.ok) throw new Error('Não foi possível carregar o documento.')
  return response.json()
}

export function searchDemo(query: string, filters: SearchFilters): SearchResponse {
  const terms = query.toLocaleLowerCase('pt-BR').split(/\s+/).filter(Boolean)
  const items = demoDocuments.filter((doc) => {
    const text = [doc.summary, doc.snippet, doc.full_text, doc.process_number].join(' ').toLocaleLowerCase('pt-BR')
    const matchesQuery = !terms.length || terms.some((term) => text.includes(term))
    const matchesType = !filters.documentType || doc.document_type === filters.documentType
    const date = doc.decision_date ?? ''
    return matchesQuery && matchesType && (!filters.dateFrom || date >= filters.dateFrom) && (!filters.dateTo || date <= filters.dateTo)
  })
  return { items, total: items.length, page: 1, page_size: 10, query_time_ms: 4 }
}
