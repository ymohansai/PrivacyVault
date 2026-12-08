import { Check, Circle } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import Alert from '../components/Alert'
import Button from '../components/Button'
import FormField from '../components/FormField'
import { useAuth } from '../context/AuthContext'
import AuthLayout from '../layouts/AuthLayout'
import { parseApiError } from '../services/api'

export const PASSWORD_RULES = [
  ['At least 12 characters', (p) => p.length >= 12],
  ['A lowercase and an uppercase letter', (p) => /[a-z]/.test(p) && /[A-Z]/.test(p)],
  ['A number', (p) => /\d/.test(p)],
  ['A symbol', (p) => /[^A-Za-z0-9]/.test(p)],
]

export default function Register() {
  const { user, register: signUp } = useAuth()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState('')
  const { register, handleSubmit, watch, setError, formState: { errors, isSubmitting } } =
    useForm({ defaultValues: { full_name: '', email: '', password: '', confirm: '' } })
  const password = watch('password') || ''

  if (user) return <Navigate to="/app" replace />

  const onSubmit = async ({ full_name, email, password }) => {
    setServerError('')
    try {
      await signUp({ full_name: full_name.trim(), email: email.trim(), password })
      navigate('/login', { replace: true, state: { registered: true } })
    } catch (err) {
      const { message, fields, code } = parseApiError(err)
      const known = ['full_name', 'email', 'password']
      let shown = false
      for (const [name, msgs] of Object.entries(fields)) {
        if (known.includes(name)) { setError(name, { message: msgs[0] }); shown = true }
      }
      if (code === 'EMAIL_EXISTS') setError('email', { message: message })
      else if (!shown) setServerError(code === 'RATE_LIMITED' ? 'Too many attempts. Try again later.' : message)
    }
  }

  return (
    <AuthLayout title="Create your account" subtitle="It takes less than a minute."
      footer={<>Already registered? <Link to="/login" className="font-semibold text-brand hover:underline">Sign in</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
        {serverError && <Alert>{serverError}</Alert>}
        <FormField label="Full name" autoComplete="name" error={errors.full_name?.message}
          {...register('full_name', { required: 'Enter your name.', minLength: { value: 2, message: 'Use at least 2 characters.' }, maxLength: { value: 100, message: 'Use at most 100 characters.' } })} />
        <FormField label="Email" type="email" autoComplete="email" error={errors.email?.message}
          {...register('email', { required: 'Enter your email address.', pattern: { value: /^\S+@\S+\.\S+$/, message: 'Enter a valid email address.' } })} />
        <div>
          <FormField label="Password" type="password" autoComplete="new-password" error={errors.password?.message}
            {...register('password', { required: 'Choose a password.', validate: (p) => PASSWORD_RULES.every(([, ok]) => ok(p)) || 'Your password does not meet all the requirements below.' })} />
          <ul className="mt-3 space-y-1.5" aria-label="Password requirements">
            {PASSWORD_RULES.map(([label, ok]) => {
              const met = ok(password)
              return (
                <li key={label} className={`flex items-center gap-2 text-sm ${met ? 'text-mint' : 'text-muted'}`}>
                  {met ? <Check size={15} aria-hidden="true" /> : <Circle size={15} aria-hidden="true" />}
                  <span>{label}<span className="sr-only">{met ? ' (met)' : ' (not met yet)'}</span></span>
                </li>
              )
            })}
          </ul>
        </div>
        <FormField label="Confirm password" type="password" autoComplete="new-password" error={errors.confirm?.message}
          {...register('confirm', { required: 'Repeat your password.', validate: (v) => v === password || 'Passwords do not match.' })} />
        <Button type="submit" className="w-full" disabled={isSubmitting}>{isSubmitting ? 'Creating account…' : 'Create account'}</Button>
        <p className="text-center text-xs text-muted">By creating an account you agree to the <Link className="underline" to="/terms">Terms</Link> and <Link className="underline" to="/privacy">Privacy policy</Link>.</p>
      </form>
    </AuthLayout>
  )
}
