import { forwardRef, useId } from 'react'

const FormField = forwardRef(function FormField({ label, error, hint, type = 'text', right, ...props }, ref) {
  const id = useId()
  const describedBy = error ? `${id}-err` : hint ? `${id}-hint` : undefined
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between">
        <label htmlFor={id} className="text-sm font-medium">{label}</label>
        {right}
      </div>
      <input id={id} ref={ref} type={type} aria-invalid={error ? 'true' : 'false'} aria-describedby={describedBy}
        className={`block w-full rounded-lg border bg-white px-3.5 py-2.5 text-[15px] shadow-sm transition-colors placeholder:text-muted/60 focus:border-brand ${error ? 'border-rose' : 'border-line'}`}
        {...props} />
      {error ? <p id={`${id}-err`} role="alert" className="mt-1.5 text-sm text-rose">{error}</p>
        : hint ? <p id={`${id}-hint`} className="mt-1.5 text-sm text-muted">{hint}</p> : null}
    </div>
  )
})

export default FormField
