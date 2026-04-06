import { clsx } from 'clsx'

const STATUS_CONFIG = {
  pending:    { label: 'Pending',    classes: 'bg-slate-800 text-slate-400' },
  running:    { label: 'Running',    classes: 'bg-amber-500/20 text-amber-400 animate-pulse' },
  success:    { label: 'Success',    classes: 'bg-emerald-500/20 text-emerald-400' },
  failed:     { label: 'Failed',     classes: 'bg-red-500/20 text-red-400' },
  skipped:    { label: 'Skipped',    classes: 'bg-slate-700 text-slate-500' },
  completed:  { label: 'Completed',  classes: 'bg-emerald-500/20 text-emerald-400' },
  needs_review: { label: 'Review',   classes: 'bg-orange-500/20 text-orange-400' },
  pending_approval: { label: 'Awaiting Approval', classes: 'bg-violet-500/20 text-violet-400' },
  approved:   { label: 'Approved',   classes: 'bg-emerald-500/20 text-emerald-400' },
  posted:     { label: 'Posted',     classes: 'bg-emerald-500/20 text-emerald-400' },
  discarded:  { label: 'Discarded',  classes: 'bg-slate-700 text-slate-500' },
}

export default function StatusBadge({ status, className }) {
  const config = STATUS_CONFIG[status] || { label: status, classes: 'bg-slate-800 text-slate-400' }
  return (
    <span className={clsx('badge', config.classes, className)}>
      {config.label}
    </span>
  )
}
