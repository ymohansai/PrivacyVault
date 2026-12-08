import { AlertCircle, CheckCircle2 } from 'lucide-react'

export default function Alert({ kind = 'error', children }) {
  const ok = kind === 'success'
  const Icon = ok ? CheckCircle2 : AlertCircle
  return (
    <div role={ok ? 'status' : 'alert'} className={`flex items-start gap-2.5 rounded-lg px-3.5 py-3 text-sm ${ok ? 'bg-mint-50 text-mint' : 'bg-rose-50 text-rose'}`}>
      <Icon size={18} className="mt-0.5 shrink-0" aria-hidden="true" /><div>{children}</div>
    </div>
  )
}
