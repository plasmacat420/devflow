import { clsx } from 'clsx'

const STAGES = [
  { key: 'idea',     label: 'Think',    icon: '🧠' },
  { key: 'build',    label: 'Build',    icon: '🔨' },
  { key: 'validate', label: 'Validate', icon: '✅' },
  { key: 'deploy',   label: 'Deploy',   icon: '🚀' },
  { key: 'capture',  label: 'Capture',  icon: '📸' },
  { key: 'post',     label: 'Post',     icon: '📝' },
]

const STATUS_STYLE = {
  pending:  'border-slate-700 text-slate-600',
  running:  'border-amber-500 text-amber-400 shadow-amber-500/20 shadow-lg animate-pulse',
  success:  'border-emerald-500 text-emerald-400 shadow-emerald-500/10 shadow-md',
  failed:   'border-red-500 text-red-400 shadow-red-500/10 shadow-md',
  skipped:  'border-slate-700 text-slate-500',
}

const STATUS_ICON = {
  pending:  '○',
  running:  '◉',
  success:  '✓',
  failed:   '✗',
  skipped:  '—',
}

export default function StageTracker({ stageStatuses = {}, onStageClick }) {
  return (
    <div className="flex items-center gap-1 overflow-x-auto pb-1">
      {STAGES.map((stage, idx) => {
        const status = stageStatuses[stage.key] || 'pending'
        return (
          <div key={stage.key} className="flex items-center gap-1">
            <button
              onClick={() => onStageClick?.(stage.key)}
              className={clsx(
                'flex flex-col items-center gap-1 px-3 py-2 rounded-lg border transition-all min-w-[80px]',
                'bg-slate-900 hover:bg-slate-800',
                STATUS_STYLE[status] || STATUS_STYLE.pending
              )}
            >
              <span className="text-lg leading-none">{stage.icon}</span>
              <span className="text-xs font-medium text-slate-300">{stage.label}</span>
              <span className="text-xs font-mono">{STATUS_ICON[status] || '?'}</span>
            </button>
            {idx < STAGES.length - 1 && (
              <div className="w-4 h-px bg-slate-700 flex-shrink-0" />
            )}
          </div>
        )
      })}
    </div>
  )
}
