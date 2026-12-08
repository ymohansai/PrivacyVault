import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import Alert from '../components/Alert'
import Button from '../components/Button'
import FormField from '../components/FormField'
import { useAuth } from '../context/AuthContext'
import AuthLayout from '../layouts/AuthLayout'
import { parseApiError } from '../services/api'

export default function Login() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [serverError, setServerError] = useState('')
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm({ defaultValues: { email: '', password: '' } })

  if (user) return <Navigate to="/app" replace />

  const onSubmit = async ({ email, password }) => {
    setServerError('')
    try {
      await login(email.trim(), password)
      navigate(location.state?.from || '/app', { replace: true })
    } catch (err) {
      const { message, code } = parseApiError(err)
      setServerError(code === 'RATE_LIMITED' ? 'Too many sign-in attempts. Wait a minute and try again.' : message)
    }
  }

  return (
    <AuthLayout title="Sign in" subtitle="Welcome back. Enter your details to continue."
      footer={<>New to PrivacyVault? <Link to="/register" className="font-semibold text-brand hover:underline">Create an account</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5">
        {location.state?.registered && <Alert kind="success">Account created. Sign in to continue.</Alert>}
        {serverError && <Alert>{serverError}</Alert>}
        <FormField label="Email" type="email" autoComplete="email" error={errors.email?.message}
          {...register('email', { required: 'Enter your email address.', pattern: { value: /^\S+@\S+\.\S+$/, message: 'Enter a valid email address.' } })} />
        <FormField label="Password" type="password" autoComplete="current-password" error={errors.password?.message}
          {...register('password', { required: 'Enter your password.' })} />
        <Button type="submit" className="w-full" disabled={isSubmitting}>{isSubmitting ? 'Signing in…' : 'Sign in'}</Button>
      </form>
    </AuthLayout>
  )
}
