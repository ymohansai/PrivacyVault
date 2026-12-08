import { Link } from 'react-router-dom'

const base = 'inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60'
const variants = {
  primary: 'bg-brand text-white hover:bg-brand-700',
  dark: 'bg-ink text-white hover:bg-ink-700',
  outline: 'border border-line bg-white text-ink hover:border-brand hover:text-brand',
  ghost: 'text-ink hover:bg-brand-50',
  light: 'bg-white text-ink hover:bg-brand-50',
  danger: 'bg-rose text-white hover:bg-[#a82c41]',
}

export default function Button({ to, href, variant = 'primary', size = 'md', className = '', children, ...props }) {
  const cls = `${base} ${variants[variant]} ${size === 'lg' ? '!px-6 !py-3 !text-base' : ''} ${className}`
  if (to) return <Link to={to} className={cls} {...props}>{children}</Link>
  if (href) return <a href={href} className={cls} {...props}>{children}</a>
  return <button className={cls} {...props}>{children}</button>
}
