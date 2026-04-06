import { Zap, Loader2 } from 'lucide-react'

export default function PipelineButton({ onClick, loading, disabled }) {
  return (
    <button
      onClick={onClick}
      disabled={loading || disabled}
      className="btn-primary flex items-center gap-2 text-base px-8 py-4 shadow-lg shadow-violet-500/25 hover:shadow-violet-500/40 transition-shadow"
    >
      {loading ? (
        <Loader2 size={20} className="animate-spin" />
      ) : (
        <Zap size={20} className="fill-current" />
      )}
      {loading ? 'Pipeline Running...' : 'Run Pipeline'}
    </button>
  )
}
