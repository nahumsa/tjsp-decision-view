import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { ArrowLeft, ArrowRight, BookOpen, CalendarDays, ChevronRight, Gavel, Menu, RotateCcw, Search, SlidersHorizontal } from 'lucide-react'
import { ApiUnavailableError, getDocument, searchDemo, searchDocuments } from './api'
import type { SearchDocument, SearchFilters, SearchResponse } from './types'
import DocumentReader from './DocumentReader'
import ReaderErrorBoundary from './ReaderErrorBoundary'

const emptyFilters: SearchFilters = { documentType: '', dateFrom: '', dateTo: '' }
const RECENT_SEARCHES_KEY = 'tjsp-recent-searches'
const MAX_RECENT_SEARCHES = 6

const formatDate = (value?: string | null) => value
  ? new Intl.DateTimeFormat('pt-BR', { timeZone: 'UTC' }).format(new Date(`${value.slice(0, 10)}T00:00:00Z`))
  : '—'

const formatIsoDate = (value: Date) => value.toISOString().slice(0, 10)

function loadRecentSearches(): string[] {
  try {
    const stored = JSON.parse(window.localStorage.getItem(RECENT_SEARCHES_KEY) || '[]')
    return Array.isArray(stored) ? stored.filter((value): value is string => typeof value === 'string') : []
  } catch {
    return []
  }
}

function formatDecisionSummary(value?: string | null) {
  if (!value) return 'Decisão judicial sem resumo disponível.'
  let text = value
    .replace(/\s+/g, ' ')
    .replace(/^VOTO\s+\d+\s*/i, '')
    .replace(/\b(?:I|II|III|IV|V)\.\s*(?:CASO EM EXAME|QUESTÃO EM DISCUSSÃO|RAZÕES DE DECIDIR|DISPOSITIVO)\s*/gi, '')
    .replace(/\s+[–—]\s+/g, '. ')
    .trim()
  const letters = text.replace(/[^A-Za-zÀ-ÖØ-öø-ÿ]/g, '')
  const uppercase = letters.replace(/[^A-ZÀ-ÖØ-Þ]/g, '').length
  if (letters.length > 20 && uppercase / letters.length > 0.72) {
    text = text.toLocaleLowerCase('pt-BR').replace(
      /(^|[.!?]\s+)([a-zá-ú])/g,
      (_, boundary: string, letter: string) => boundary + letter.toLocaleUpperCase('pt-BR'),
    )
  }
  return text.length > 420 ? `${text.slice(0, 417).trimEnd()}…` : text
}

const cardSummary = (document: SearchDocument) =>
  document.llm_summary?.trim() || formatDecisionSummary(document.summary || document.citation)

function highlight(text: string, query: string) {
  const terms = query.trim().split(/\s+/).filter((term) => term.length > 2)
  if (!terms.length) return text
  const escaped = terms.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const chunks = text.split(new RegExp(`(${escaped.join('|')})`, 'gi'))
  return chunks.map((chunk, index) =>
    terms.some((term) => chunk.toLocaleLowerCase('pt-BR') === term.toLocaleLowerCase('pt-BR'))
      ? <mark key={index}>{chunk}</mark> : chunk,
  )
}

function App() {
  const [input, setInput] = useState('')
  const [query, setQuery] = useState('')
  const [filters, setFilters] = useState<SearchFilters>(emptyFilters)
  const [result, setResult] = useState<SearchResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [hasSearched, setHasSearched] = useState(false)
  const [error, setError] = useState('')
  const [demoMode, setDemoMode] = useState(false)
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<SearchDocument | null>(null)
  const [drawerLoading, setDrawerLoading] = useState(false)
  const [advancedOpen, setAdvancedOpen] = useState(false)
  const [recentSearches, setRecentSearches] = useState(loadRecentSearches)
  const searchRef = useRef<HTMLInputElement>(null)
  const resultsRef = useRef<HTMLElement>(null)

  useEffect(() => {
    if (!hasSearched) return
    const controller = new AbortController()
    setLoading(true)
    setError('')
    if (demoMode) {
      setResult(searchDemo(query, filters)); setLoading(false); return () => controller.abort()
    }
    searchDocuments(query, filters, page)
      .then(setResult)
      .catch((reason: unknown) => {
        if (reason instanceof ApiUnavailableError) {
          setDemoMode(true)
          setResult(searchDemo(query, filters))
        } else setError(reason instanceof Error ? reason.message : 'Ocorreu um erro inesperado.')
      })
      .finally(() => setLoading(false))
    return () => controller.abort()
  }, [query, filters, page, demoMode, hasSearched])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === '/' && document.activeElement?.tagName !== 'INPUT') {
        event.preventDefault(); searchRef.current?.focus()
      }
      if (event.key === 'Escape') setSelected(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    if (!hasSearched) return
    window.setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 0)
  }, [hasSearched, query])

  function submit(event: React.FormEvent) {
    event.preventDefault(); runSearch(input)
  }

  function runSearch(value: string) {
    const term = value.trim()
    setPage(1); setQuery(term); setHasSearched(true)
    if (!term) return
    setRecentSearches((current) => {
      const next = [term, ...current.filter((item) => item.toLocaleLowerCase('pt-BR') !== term.toLocaleLowerCase('pt-BR'))].slice(0, MAX_RECENT_SEARCHES)
      window.localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(next))
      return next
    })
  }

  async function openDocument(document: SearchDocument) {
    setSelected(document)
    if (demoMode || document.full_text) return
    setDrawerLoading(true)
    try { setSelected(await getDocument(document.id)) } catch { /* retain search result */ }
    finally { setDrawerLoading(false) }
  }

  function updateFilter(key: keyof SearchFilters, value: string) {
    setPage(1); setFilters((current) => ({ ...current, [key]: value }))
  }

  function setDateRange(start: Date, end: Date) {
    setPage(1)
    setFilters((current) => ({ ...current, dateFrom: formatIsoDate(start), dateTo: formatIsoDate(end) }))
  }

  function setRecentDays(days: number) {
    const end = new Date()
    const start = new Date(end)
    start.setDate(end.getDate() - days + 1)
    setDateRange(start, end)
  }

  function setCurrentMonth() {
    const today = new Date()
    setDateRange(new Date(today.getFullYear(), today.getMonth(), 1), today)
  }

  const totalPages = Math.max(1, Math.ceil((result?.total ?? 0) / (result?.page_size ?? 10)))
  const activeFilterCount = Object.values(filters).filter(Boolean).length

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Início">
          <span className="brand-mark"><Gavel size={20} strokeWidth={1.8} /></span>
          <span><strong>Jurisprudência</strong><small>Tribunal de Justiça de São Paulo</small></span>
        </a>
        <button className="mobile-menu" aria-label="Abrir menu"><Menu /></button>
      </header>

      <main>
        <section className="hero" id="pesquisa">
          <div className="hero-intro">
            <div className="eyebrow"><span /> ACERVO DE DECISÕES JUDICIAIS</div>
            <h1>Encontre precedentes.<br /><em>Construa argumentos.</em></h1>
            <p>Pesquisa textual em decisões e acórdãos do TJSP, com acesso direto às fontes oficiais.</p>
          </div>
          <form className="search-box" onSubmit={submit}>
            <Search aria-hidden="true" />
            <input ref={searchRef} value={input} onChange={(event) => setInput(event.target.value)}
              placeholder="Busque por tema, tese ou número do processo" aria-label="Termo de pesquisa" />
            <kbd>/</kbd>
            <button type="submit">Pesquisar</button>
          </form>
          <div className="advanced-controls">
            <button type="button" className="advanced-toggle" onClick={() => setAdvancedOpen((open) => !open)}><SlidersHorizontal size={15} /> Busca avançada {activeFilterCount > 0 && <b>{activeFilterCount}</b>}</button>
          </div>
          {!input.trim() && recentSearches.length > 0 && <div className="recent-searches">
            <span>Pesquisas recentes</span>
            {recentSearches.map((term) => <button type="button" key={term} onClick={() => { setInput(term); runSearch(term) }}><Search size={12} />{term}</button>)}
          </div>}
          {advancedOpen && <section className="advanced-search" aria-label="Busca avançada">
            <div className="advanced-group">
              <span>Tipo de documento</span>
              <div className="type-options">
                {['', 'Acórdão', 'Decisão monocrática'].map((type) => <button type="button" key={type || 'all'} className={filters.documentType === type ? 'selected' : ''} onClick={() => updateFilter('documentType', type)}>{type || 'Todos'}</button>)}
              </div>
            </div>
            <div className="advanced-group date-range">
              <span><CalendarDays size={15} /> Julgamento</span>
              <div className="date-inputs">
                <label>De<input type="date" value={filters.dateFrom} onChange={(event) => updateFilter('dateFrom', event.target.value)} /></label>
                <span>até</span>
                <label>Até<input type="date" value={filters.dateTo} onChange={(event) => updateFilter('dateTo', event.target.value)} /></label>
              </div>
              <div className="date-presets"><button type="button" onClick={() => setRecentDays(7)}>Últimos 7 dias</button><button type="button" onClick={setCurrentMonth}>Este mês</button><button type="button" onClick={() => setFilters((current) => ({ ...current, dateFrom: '', dateTo: '' }))}>Limpar datas</button></div>
            </div>
            {activeFilterCount > 0 && <button type="button" className="clear" onClick={() => { setFilters(emptyFilters); setPage(1) }}><RotateCcw size={15} /> Limpar filtros</button>}
          </section>}
        </section>

        {hasSearched && <section className="workspace" ref={resultsRef}>
          <aside className="filters filters-results">
            <div className="filter-heading"><h2>Refinar pesquisa</h2></div>
            <div className="filter-group">
              <label>Tipo de documento</label>
              {['', 'Acórdão', 'Decisão monocrática'].map((type) => <label className="radio-row" key={type || 'all'}>
                <input type="radio" name="result-type" checked={filters.documentType === type} onChange={() => updateFilter('documentType', type)} />
                <span>{type || 'Todos os documentos'}</span>
              </label>)}
            </div>
            <div className="filter-group">
              <label><CalendarDays size={15} /> Data do julgamento</label>
              <div className="date-field"><span>De</span><input type="date" value={filters.dateFrom} onChange={(event) => updateFilter('dateFrom', event.target.value)} /></div>
              <div className="date-field"><span>Até</span><input type="date" value={filters.dateTo} onChange={(event) => updateFilter('dateTo', event.target.value)} /></div>
              <div className="date-presets"><button type="button" onClick={() => setRecentDays(7)}>7 dias</button><button type="button" onClick={setCurrentMonth}>Este mês</button></div>
            </div>
            {activeFilterCount > 0 && <button type="button" className="clear" onClick={() => { setFilters(emptyFilters); setPage(1) }}><RotateCcw size={15} /> Limpar filtros</button>}
          </aside>
          <div className="results">
            <div className="results-head">
              <div>{hasSearched ? <><h2>Resultados para “{query || 'todos os documentos'}”</h2>
                <p>{loading ? 'Pesquisando no acervo…' : `${result?.total ?? 0} documentos encontrados`}{result?.query_time_ms ? ` em ${result.query_time_ms} ms` : ''}</p></> : <><h2>Pronto para pesquisar</h2><p>Use um tema, tese ou número de processo para consultar o acervo.</p></>}</div>
              {demoMode && <span className="demo-badge">Prévia com dados demonstrativos</span>}
            </div>

            {hasSearched && error && <div className="state-card"><strong>Não foi possível pesquisar</strong><p>{error}</p><button onClick={() => setQuery(`${query} `)}>Tentar novamente</button></div>}
            {hasSearched && loading && <div className="loading-list">{[1, 2, 3].map((n) => <div className="skeleton" key={n}><i /><i /><i /></div>)}</div>}
            {hasSearched && !loading && !error && result?.items.length === 0 && <div className="state-card"><BookOpen /><strong>Nenhum documento encontrado</strong><p>Tente termos mais amplos ou remova alguns filtros.</p></div>}

            {hasSearched && !loading && !error && <div className="result-list">
              {result?.items.map((doc, index) => (
                <article className="result-card" key={doc.id} onClick={() => openDocument(doc)}>
                  <div className="rank">{String((page - 1) * 10 + index + 1).padStart(2, '0')}</div>
                  <div className="card-content">
                    <div className="tags"><span>{doc.document_type || 'Documento'}</span>{doc.case_class && <span>{doc.case_class}</span>}{doc.llm_summary && <span className="ai-tag">Resumo IA</span>}{doc.full_text_url && <span className="full-text-tag">Inteiro teor</span>}</div>
                    <div className="card-summary"><ReactMarkdown remarkPlugins={[remarkGfm]} allowedElements={['p', 'strong', 'em']} unwrapDisallowed>{cardSummary(doc)}</ReactMarkdown></div>
                    <p className="snippet">{highlight(doc.snippet || doc.decision_text || 'Sem trecho disponível.', query)}</p>
                    <dl className="card-metadata">
                      <div className="meta-process"><dt>Processo</dt><dd>{doc.process_number || 'Não informado'}</dd></div>
                      <div className="meta-court"><dt>Órgão julgador</dt><dd>{doc.judging_body || 'Não informado'}</dd></div>
                      <div className="meta-judge"><dt>Relator(a)</dt><dd>{doc.judge || 'Não informado'}</dd></div>
                      <div><dt>Julgamento</dt><dd>{formatDate(doc.decision_date)}</dd></div>
                      <div><dt>Publicação</dt><dd>{formatDate(doc.publication_date)}</dd></div>
                      {doc.score != null && <div><dt>Relevância</dt><dd className="relevance"><span style={{ width: `${Math.min(100, Math.max(18, doc.score * 12))}%` }} />{doc.score.toFixed(2)}</dd></div>}
                    </dl>
                  </div>
                  <ChevronRight className="card-arrow" />
                </article>
              ))}
            </div>}

            {hasSearched && !loading && totalPages > 1 && <div className="pagination">
              <button disabled={page === 1} onClick={() => setPage((p) => p - 1)}><ArrowLeft /> Anterior</button>
              <span>Página <b>{page}</b> de {totalPages}</span>
              <button disabled={page === totalPages} onClick={() => setPage((p) => p + 1)}>Próxima <ArrowRight /></button>
            </div>}
          </div>
        </section>}
      </main>

      {selected && <ReaderErrorBoundary key={selected.id} onClose={() => setSelected(null)}><DocumentReader document={selected} loading={drawerLoading} initialQuery={query} onClose={() => setSelected(null)} summary={cardSummary(selected)} formatDate={formatDate} /></ReaderErrorBoundary>}
    </div>
  )
}

export default App
