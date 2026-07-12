import { Children, cloneElement, isValidElement, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  BookOpen, Check, ChevronDown, Clipboard, ExternalLink, FileDown, FileText,
  Link as LinkIcon, Minus, Plus, Search, Settings2, X,
} from 'lucide-react'
import type { SearchDocument } from './types'

interface Props {
  document: SearchDocument
  loading: boolean
  initialQuery: string
  onClose: () => void
  summary: string
  formatDate: (value?: string | null) => string
}

type Theme = 'paper' | 'white' | 'dark'

const escapeRegex = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

function DocumentReader({ document, loading, initialQuery, onClose, summary, formatDate }: Props) {
  const [find, setFind] = useState(initialQuery)
  const [activeMatch, setActiveMatch] = useState(0)
  const [fontSize, setFontSize] = useState(17)
  const [lineHeight, setLineHeight] = useState(1.9)
  const [serif, setSerif] = useState(true)
  const [theme, setTheme] = useState<Theme>('paper')
  const [wide, setWide] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [copied, setCopied] = useState('')
  const [openSections, setOpenSections] = useState(() => new Set(
    (document.sections || []).filter((section) => !/relatório/i.test(section.title)).map((section) => section.id),
  ))
  const bodyRef = useRef<HTMLDivElement>(null)

  const sections = document.sections?.length
    ? document.sections
    : [{ id: 'inteiro-teor-1', title: 'Inteiro teor', markdown: document.content_markdown || '_Inteiro teor indisponível._' }]
  const searchableText = sections.map((section) => section.markdown).join('\n')
  const matchCount = useMemo(() => {
    const term = find.trim()
    return term ? (searchableText.match(new RegExp(escapeRegex(term), 'gi')) || []).length : 0
  }, [find, searchableText])
  const sectionMatchCounts = useMemo(() => {
    const term = find.trim()
    if (!term) return Object.fromEntries(sections.map((section) => [section.id, 0]))
    const pattern = new RegExp(escapeRegex(term), 'gi')
    return Object.fromEntries(
      sections.map((section) => [section.id, (section.markdown.match(pattern) || []).length]),
    )
  }, [find, sections])

  useEffect(() => setActiveMatch((value) => matchCount ? Math.min(value, matchCount - 1) : 0), [matchCount])
  useEffect(() => {
    const matches = bodyRef.current?.querySelectorAll<HTMLElement>('[data-search-hit]')
    matches?.forEach((match, index) => match.classList.toggle('current', index === activeMatch))
    const target = matches?.[activeMatch]
    const sectionId = target?.dataset.sectionId
    if (sectionId) setOpenSections((current) => current.has(sectionId) ? current : new Set(current).add(sectionId))
    window.setTimeout(() => target?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 30)
  }, [activeMatch, find, document.id])

  let hitIndex = 0
  const annotate = (children: ReactNode, sectionId: string): ReactNode => Children.map(children, (child) => {
    if (typeof child === 'string') {
      const query = find.trim()
      const patterns = [
        query && escapeRegex(query),
        'R\\$\\s*[\\d.]+(?:,\\d{2})?',
        '(?:art(?:igo)?\\.?\\s*\\d+[A-Za-zº°-]*(?:\\s*,?\\s*(?:§|parágrafo|inciso)\\s*[\\dIVXLCDMº°-]+)?(?:\\s+(?:do|da)\\s+(?:CPC|CC|CDC|CF|CPP|CP))?)',
        '(?:Súmula|Tema)\\s+(?:n[º°]\\s*)?\\d+',
      ].filter(Boolean).join('|')
      if (!patterns) return child
      return child.split(new RegExp(`(${patterns})`, 'gi')).map((part, index) => {
        if (!part) return null
        if (query && part.toLocaleLowerCase('pt-BR') === query.toLocaleLowerCase('pt-BR')) {
          const current = hitIndex++
          return <mark data-search-hit={current} data-section-id={sectionId} key={index}>{part}</mark>
        }
        if (/^R\$/i.test(part)) return <span className="semantic semantic-money" key={index}>{part}</span>
        if (/^(art|artigo)/i.test(part)) return <span className="semantic semantic-law" key={index}>{part}</span>
        if (/^(súmula|tema)/i.test(part)) return <span className="semantic semantic-precedent" key={index}>{part}</span>
        return part
      })
    }
    if (isValidElement<{ children?: ReactNode }>(child) && child.props.children) {
      return cloneElement(child, {}, annotate(child.props.children, sectionId))
    }
    return child
  })

  const markdownComponents = (sectionId: string) => ({
    p: ({ children }: { children?: ReactNode }) => <p>{annotate(children, sectionId)}</p>,
    li: ({ children }: { children?: ReactNode }) => <li>{annotate(children, sectionId)}</li>,
    blockquote: ({ children }: { children?: ReactNode }) => <blockquote>{annotate(children, sectionId)}</blockquote>,
  })

  function moveMatch(direction: number) {
    if (matchCount) setActiveMatch((current) => (current + direction + matchCount) % matchCount)
  }

  function goToSection(sectionId: string) {
    if (!sectionId) return
    setOpenSections((current) => new Set(current).add(sectionId))
    window.setTimeout(() => bodyRef.current?.querySelector<HTMLElement>(`#${sectionId}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 30)
  }

  async function copy(value: string, label: string) {
    await navigator.clipboard.writeText(value)
    setCopied(label); window.setTimeout(() => setCopied(''), 1500)
  }

  function jumpToEvidence(evidence: string) {
    setOpenSections(new Set(sections.map((section) => section.id)))
    setFind(evidence.trim())
    setActiveMatch(0)
    window.setTimeout(() => bodyRef.current?.querySelector<HTMLElement>('[data-search-hit]')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 50)
  }

  function exportMarkdown() {
    const metadata = `# ${document.process_number || 'Decisão judicial'}\n\n**Órgão julgador:** ${document.judging_body || 'Não informado'}  \n**Relator(a):** ${document.judge || 'Não informado'}  \n**Julgamento:** ${formatDate(document.decision_date)}\n\n> ${summary}\n\n`
    const blob = new Blob([metadata, document.content_markdown || searchableText], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const anchor = window.document.createElement('a'); anchor.href = url; anchor.download = `${document.process_number || document.id}.md`; anchor.click()
    URL.revokeObjectURL(url)
  }

  const sourceUrl = document.full_text_url || document.process_url || document.source_url
  const readerStyle = { '--reader-size': `${fontSize}px`, '--reader-leading': String(lineHeight) } as CSSProperties

  return <div className="drawer-scrim" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
    <aside className={`document-drawer theme-${theme} ${wide ? 'reader-wide' : ''}`} role="dialog" aria-modal="true" aria-label="Documento" style={readerStyle}>
      <div className="drawer-top">
        <div className="reader-actions">
          <label className="section-jump"><BookOpen /><span>Ir para</span><select defaultValue="" onChange={(event) => { goToSection(event.target.value); event.target.value = '' }} aria-label="Ir para seção"><option value="" disabled>Seção…</option>{sections.map((section) => <option value={section.id} key={section.id}>{section.title}{find.trim() ? ` (${sectionMatchCounts[section.id] || 0})` : ''}</option>)}</select></label>
          <button title="Copiar citação" onClick={() => copy(`${document.process_number || document.id} — ${document.judging_body || 'TJSP'}, j. ${formatDate(document.decision_date)}.`, 'citation')}><Clipboard /> <span>Citação</span></button>
          <button title="Copiar trecho selecionado" onClick={() => copy(window.getSelection()?.toString() || summary, 'selection')}><Clipboard /> <span>Trecho</span></button>
          {sourceUrl && <button title="Copiar link" onClick={() => copy(sourceUrl, 'link')}><LinkIcon /> <span>Link</span></button>}
          <button title="Exportar Markdown" onClick={exportMarkdown}><FileDown /> <span>Markdown</span></button>
          <button title="Preferências de leitura" onClick={() => setSettingsOpen((open) => !open)}><Settings2 /></button>
          {copied && <small><Check /> Copiado</small>}
        </div>
        <button className="close-reader" onClick={onClose} aria-label="Fechar"><X /></button>
      </div>

      {settingsOpen && <div className="reading-settings">
        <label>Tamanho <button onClick={() => setFontSize(Math.max(14, fontSize - 1))}><Minus /></button><b>{fontSize}</b><button onClick={() => setFontSize(Math.min(23, fontSize + 1))}><Plus /></button></label>
        <label>Entrelinha <input type="range" min="1.5" max="2.2" step="0.1" value={lineHeight} onChange={(e) => setLineHeight(Number(e.target.value))} /></label>
        <label>Fonte <button className={serif ? 'selected' : ''} onClick={() => setSerif(true)}>Serif</button><button className={!serif ? 'selected' : ''} onClick={() => setSerif(false)}>Sans</button></label>
        <label>Tema <select value={theme} onChange={(e) => setTheme(e.target.value as Theme)}><option value="paper">Papel</option><option value="white">Claro</option><option value="dark">Escuro</option></select></label>
        <label><input type="checkbox" checked={wide} onChange={(e) => setWide(e.target.checked)} /> Coluna larga</label>
      </div>}

      <div className="drawer-layout">
        <div className="drawer-body" ref={bodyRef}>
          <div className="document-icon"><FileText /></div>
          <div className="tags"><span>{document.document_type || 'Documento'}</span>{document.case_class && <span>{document.case_class}</span>}{document.llm_summary && <span className="ai-tag">Resumo IA</span>}</div>
          <div className="drawer-summary"><ReactMarkdown remarkPlugins={[remarkGfm]}>{summary}</ReactMarkdown></div>
          <div className="metadata">
            <div><span>Processo</span><strong>{document.process_number || 'Não informado'}</strong></div>
            <div><span>Relator(a)</span><strong>{document.judge || 'Não informado'}</strong></div>
            <div><span>Órgão julgador</span><strong>{document.judging_body || 'Não informado'}</strong></div>
            <div><span>Julgamento</span><strong>{formatDate(document.decision_date)}</strong></div>
          </div>

          <section className="insight-section" id="visao-geral">
            <div className="section-label"><BookOpen /> Visão geral da decisão</div>
            {document.insights?.length ? <div className="insight-grid">{document.insights.map((insight) => <button key={insight.field} className={`insight insight-${insight.field}`} onClick={() => insight.evidence && jumpToEvidence(insight.evidence)} disabled={!insight.evidence}>
              <span>{insight.label}{insight.confidence != null && <small>{Math.round(insight.confidence * 100)}%</small>}</span>
              <strong>{insight.value}</strong>
              {insight.evidence && <em>Ver evidência no texto →</em>}
            </button>)}</div> : <p className="no-insights">Os dados estruturados aparecerão aqui após a execução do extrator LLM.</p>}
          </section>

          {document.document_header && <details className="original-header"><summary>Cabeçalho original do tribunal <ChevronDown /></summary><p>{document.document_header}</p></details>}

          <div className="find-bar"><Search /><input value={find} onChange={(e) => { setFind(e.target.value); setActiveMatch(0) }} placeholder="Localizar neste documento" />
            <span>{matchCount ? `${activeMatch + 1}/${matchCount}` : '0/0'}</span><button onClick={() => moveMatch(-1)}>↑</button><button onClick={() => moveMatch(1)}>↓</button>
          </div>

          {loading ? <div className="text-loading" /> : <div className={`legal-markdown ${serif ? 'font-serif' : 'font-sans'}`}>
            {sections.map((section) => <details className="legal-section" id={section.id} key={section.id} open={openSections.has(section.id)} onToggle={(event) => { const isOpen = event.currentTarget.open; setOpenSections((current) => { if (current.has(section.id) === isOpen) return current; const next = new Set(current); isOpen ? next.add(section.id) : next.delete(section.id); return next }) }}>
              <summary><span>{section.title}</span><span className="section-summary-actions">{find.trim() && <b className={sectionMatchCounts[section.id] ? 'has-matches' : ''}>{sectionMatchCounts[section.id] || 0} {sectionMatchCounts[section.id] === 1 ? 'ocorrência' : 'ocorrências'}</b>}<ChevronDown /></span></summary>
              <div className="section-content"><ReactMarkdown components={markdownComponents(section.id)} remarkPlugins={[remarkGfm]}>{section.markdown}</ReactMarkdown></div>
            </details>)}
          </div>}
        </div>
      </div>
      {sourceUrl && <a className="official-link" href={sourceUrl} target="_blank" rel="noreferrer">Abrir fonte oficial <ExternalLink /></a>}
    </aside>
  </div>
}

export default DocumentReader
