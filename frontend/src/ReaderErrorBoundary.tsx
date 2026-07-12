import { Component, type ErrorInfo, type ReactNode } from 'react'
import { AlertTriangle, X } from 'lucide-react'

interface Props {
  children: ReactNode
  onClose: () => void
}

interface State {
  failed: boolean
}

class ReaderErrorBoundary extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Document reader failed', error, info)
  }

  render() {
    if (!this.state.failed) return this.props.children
    return <div className="drawer-scrim">
      <aside className="reader-error" role="alert">
        <button onClick={this.props.onClose} aria-label="Fechar"><X /></button>
        <AlertTriangle />
        <h2>Não foi possível exibir este documento</h2>
        <p>A pesquisa continua disponível. Feche esta janela e tente abrir o documento novamente.</p>
        <button className="reader-error-close" onClick={this.props.onClose}>Voltar aos resultados</button>
      </aside>
    </div>
  }
}

export default ReaderErrorBoundary
