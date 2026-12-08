import { Camera, Clock, Cookie, KeyRound, LogOut, Moon, ShieldCheck, ShieldHalf, Sun, UserRound } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Button from '../components/Button'
import FormField from '../components/FormField'
import { Badge, Card, ErrorState, PageHeader, Spinner } from '../components/ui'
import Modal from '../components/Modal'
import { useToast } from '../components/Toast'
import { useAuth } from '../context/AuthContext'
import { useApi } from '../hooks/useApi'
import { parseApiError } from '../services/api'
import { authService } from '../services/auth'
import { calculateAge, formatDateTime, timeRemaining } from '../utils/format'

const Row = ({ label, children }) => <div className="flex flex-wrap justify-between gap-2 border-b border-line py-3 last:border-0"><dt className="text-sm text-muted">{label}</dt><dd className="text-sm font-medium">{children}</dd></div>

const EMPTY_DETAILS = { phone_number: '', gender: '', location: '', date_of_birth: '' }
const EMPTY_PASSWORDS = { current: '', next: '', confirm: '' }
const GENDERS = [
  ['male', 'Male'],
  ['female', 'Female'],
  ['prefer_not_to_say', 'Prefer not to say'],
]

function detailsFromProfile(profile) {
  return Object.fromEntries(Object.keys(EMPTY_DETAILS).map((field) => [field, profile[field] || '']))
}

export function Profile() {
  const { user, refresh } = useAuth()
  const toast = useToast()
  const { data: profile, loading, error, reload } = useApi(authService.profile, [])
  const [details, setDetails] = useState(null)
  const [saving, setSaving] = useState(false)
  const [themeSaving, setThemeSaving] = useState(false)
  const [pictureSaving, setPictureSaving] = useState(false)
  const [hasPicture, setHasPicture] = useState(false)
  const [pictureUrl, setPictureUrl] = useState(null)
  const [pictureVersion, setPictureVersion] = useState(0)
  const [pictureError, setPictureError] = useState('')
  const [passwordOpen, setPasswordOpen] = useState(false)
  const [passwords, setPasswords] = useState(EMPTY_PASSWORDS)
  const [passwordSaving, setPasswordSaving] = useState(false)
  const pictureInput = useRef(null)

  useEffect(() => {
    if (!profile) return
    setDetails(detailsFromProfile(profile))
    setHasPicture(profile.has_profile_picture)
  }, [profile])

  useEffect(() => {
    let active = true
    let url
    if (!hasPicture) {
      setPictureUrl(null)
      return undefined
    }
    authService.profilePicture().then((blob) => {
      url = URL.createObjectURL(blob)
      if (active) setPictureUrl(url)
      else URL.revokeObjectURL(url)
    }).catch((err) => {
      if (active) setPictureError(parseApiError(err).message)
    })
    return () => {
      active = false
      if (url) URL.revokeObjectURL(url)
    }
  }, [hasPicture, pictureVersion])

  const saveDetails = async (event) => {
    event.preventDefault()
    setSaving(true)
    try {
      const saved = await authService.updateProfile({
        phone_number: details.phone_number.trim() || null,
        gender: details.gender || null,
        location: details.location.trim() || null,
        date_of_birth: details.date_of_birth || null,
      })
      setDetails(detailsFromProfile(saved))
      toast.success('Profile details saved.')
    } catch (err) {
      toast.error(parseApiError(err).message)
    } finally {
      setSaving(false)
    }
  }

  const saveTheme = async (theme) => {
    setThemeSaving(true)
    try {
      await authService.updateProfile({ theme })
      await refresh()
      toast.success(`Theme changed to ${theme === 'DARK' ? 'dark' : 'light'} mode.`)
    } catch (err) {
      toast.error(parseApiError(err).message)
    } finally {
      setThemeSaving(false)
    }
  }

  const uploadPicture = async (event) => {
    const file = event.target.files?.[0]
    if (!file) return
    setPictureSaving(true)
    setPictureError('')
    try {
      const saved = await authService.uploadProfilePicture(file)
      setHasPicture(saved.has_profile_picture)
      setPictureVersion((version) => version + 1)
      toast.success('Profile picture updated.')
    } catch (err) {
      const message = parseApiError(err).message
      setPictureError(message)
      toast.error(message)
    } finally {
      setPictureSaving(false)
      event.target.value = ''
    }
  }

  const changePassword = async (event) => {
    event.preventDefault()
    if (passwords.next !== passwords.confirm) {
      toast.error('The new passwords do not match.')
      return
    }
    setPasswordSaving(true)
    try {
      await authService.changePassword({ current_password: passwords.current, new_password: passwords.next })
      setPasswords(EMPTY_PASSWORDS)
      setPasswordOpen(false)
      toast.success('Password changed successfully.')
    } catch (err) {
      toast.error(parseApiError(err).message)
    } finally {
      setPasswordSaving(false)
    }
  }

  const closePasswordDialog = () => {
    if (passwordSaving) return
    setPasswordOpen(false)
    setPasswords(EMPTY_PASSWORDS)
  }

  if (loading && !profile) return <Spinner />
  if (error) return <ErrorState error={error} onRetry={reload} />
  if (!profile || !details) return <Spinner />

  const savedDetails = detailsFromProfile(profile)
  const hasDetailsChanges = Object.keys(EMPTY_DETAILS).some((field) => details[field] !== savedDetails[field])
  const age = calculateAge(details.date_of_birth)
  const darkTheme = user.theme === 'DARK'
  return (
    <>
      <PageHeader title="Profile" subtitle="Manage your account and personal preferences." />
      <div className="max-w-4xl">
        <Card title="Personal details" icon={UserRound}>
          <div className="mb-6 flex flex-wrap items-center gap-4">
            {pictureUrl ? <img src={pictureUrl} alt="Your profile" className="h-20 w-20 rounded-full object-cover" />
              : <div className="grid h-20 w-20 place-items-center rounded-full bg-paper text-muted"><UserRound size={32} aria-hidden="true" /></div>}
            <div>
              <p className="font-medium">Profile picture</p>
              <p className="text-sm text-muted">PNG or JPEG, up to 2 MB.</p>
              <Button type="button" variant="outline" className="mt-2" disabled={pictureSaving} onClick={() => pictureInput.current?.click()}>
                <Camera size={16} aria-hidden="true" />{pictureSaving ? 'Uploading…' : hasPicture ? 'Change picture' : 'Upload picture'}
              </Button>
              <input ref={pictureInput} type="file" accept="image/png,image/jpeg" className="hidden" onChange={uploadPicture} />
              {pictureError && <p role="alert" className="mt-2 text-sm text-rose">{pictureError}</p>}
            </div>
          </div>
          <dl>
            <Row label="Name">{user.full_name}</Row>
            <Row label="Email">{user.email}</Row>
            <Row label="Role">{user.role === 'ADMIN' ? <Badge tone="dark">Administrator</Badge> : 'User'}</Row>
            <Row label="Member since">{formatDateTime(user.created_at)}</Row>
          </dl>
          <p className="mt-4 text-xs text-muted">Name, email, and role cannot be changed here.</p>
          <div className="my-6 border-t border-line" />
          <form onSubmit={saveDetails} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField label="Mobile number" type="tel" autoComplete="tel" maxLength={32} placeholder="Enter mobile number" value={details.phone_number}
                onChange={(event) => setDetails({ ...details, phone_number: event.target.value })} />
              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">Gender</span>
                <select value={details.gender} onChange={(event) => setDetails({ ...details, gender: event.target.value })}
                  className="block w-full rounded-lg border border-line bg-white px-3.5 py-2.5 text-[15px] shadow-sm focus:border-brand">
                  <option value="" disabled>Select gender</option>
                  {GENDERS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              </label>
              <FormField label="Location" autoComplete="address-level2" maxLength={120} placeholder="Enter your location" value={details.location}
                onChange={(event) => setDetails({ ...details, location: event.target.value })} />
              <FormField label="Date of birth" type="date" value={details.date_of_birth}
                onChange={(event) => setDetails({ ...details, date_of_birth: event.target.value })}
                hint={age == null ? 'Age will be calculated from your date of birth.' : `Age: ${age}`} />
            </div>
            <div className="flex gap-2">
              <Button type="submit" disabled={!hasDetailsChanges || saving}>{saving ? 'Saving…' : 'Save changes'}</Button>
              <Button type="button" variant="outline" disabled={!hasDetailsChanges || saving}
                onClick={() => setDetails(savedDetails)}>Reset</Button>
            </div>
          </form>
          <div className="my-6 border-t border-line" />
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-sm font-medium">Theme</p>
              <p className="mt-1 text-xs text-muted">Saved to your account and used across devices.</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-sm text-muted">{darkTheme ? 'Dark mode' : 'Light mode'}</span>
              <button type="button" role="switch" aria-label="Dark mode" aria-checked={darkTheme}
                disabled={themeSaving} onClick={() => saveTheme(darkTheme ? 'LIGHT' : 'DARK')}
                className={`relative inline-flex h-10 w-[76px] items-center rounded-full border-2 p-1 transition-colors disabled:opacity-60 ${darkTheme ? 'justify-end border-brand bg-brand' : 'justify-start border-line bg-paper'}`}>
                <span className="grid h-7 w-7 place-items-center rounded-full bg-white text-brand shadow-sm">
                  {darkTheme ? <Moon size={16} aria-hidden="true" /> : <Sun size={16} aria-hidden="true" />}
                </span>
              </button>
            </div>
          </div>
          <div className="my-6 border-t border-line" />
          <Button type="button" variant="outline" className="border-2 border-brand/40 shadow-sm hover:bg-brand-50"
            onClick={() => setPasswordOpen(true)}>
            <KeyRound size={16} aria-hidden="true" />Change password
          </Button>
        </Card>
      </div>
      <Modal open={passwordOpen} onClose={passwordSaving ? () => {} : closePasswordDialog} title="Change password" size="sm"
        footer={<>
          <Button type="button" variant="outline" onClick={closePasswordDialog} disabled={passwordSaving}>Cancel</Button>
          <Button type="submit" form="change-password-form" disabled={passwordSaving} data-autofocus>
            {passwordSaving ? 'Changing…' : 'Change password'}
          </Button>
        </>}>
        <form id="change-password-form" onSubmit={changePassword} className="space-y-4">
          <FormField label="Current password" type="password" autoComplete="current-password" required value={passwords.current}
            onChange={(event) => setPasswords({ ...passwords, current: event.target.value })} />
          <FormField label="New password" type="password" autoComplete="new-password" required minLength={12}
            hint="At least 12 characters with uppercase, lowercase, number, and symbol." value={passwords.next}
            onChange={(event) => setPasswords({ ...passwords, next: event.target.value })} />
          <FormField label="Confirm new password" type="password" autoComplete="new-password" required value={passwords.confirm}
            onChange={(event) => setPasswords({ ...passwords, confirm: event.target.value })} />
        </form>
      </Modal>
    </>
  )
}

export function SecuritySettings() {
  const { expiresAt, logout } = useAuth()
  const navigate = useNavigate()
  const [now, setNow] = useState(Date.now())
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30_000); return () => clearInterval(t) }, [])
  return (
    <>
      <PageHeader title="Security settings" subtitle="How your session and account are protected." />
      <div className="grid max-w-3xl gap-6">
        <Card title="Current session" icon={Clock}>
          <dl>
            <Row label="Ends at">{formatDateTime(expiresAt)}</Row>
            <Row label="Time remaining">{timeRemaining(expiresAt, now)}</Row>
          </dl>
          <p className="mt-3 text-sm text-muted">Sessions last exactly 24 hours from sign-in. Activity never extends them, and the server enforces the deadline.</p>
          <Button variant="outline" className="mt-4" onClick={async () => { await logout(); navigate('/login', { replace: true }) }}><LogOut size={16} aria-hidden="true" />Sign out now</Button>
        </Card>
        <Card title="What protects your account" icon={ShieldCheck}>
          <ul className="space-y-3 text-sm">
            {[[KeyRound, 'Password stored as an Argon2id hash. Never readable by anyone, including administrators.'],
              [Cookie, 'Session cookie is HttpOnly, SameSite and never stored in browser storage.'],
              [ShieldHalf, 'Every request is checked on the server. Hidden buttons are never a security control.']].map(([Icon, t]) => (
              <li key={t} className="flex gap-3"><Icon size={18} className="mt-0.5 shrink-0 text-brand" aria-hidden="true" /><span className="text-muted">{t}</span></li>
            ))}
          </ul>
          <p className="mt-4 text-xs text-muted">Change your password anytime from your <Link to="/app/profile" className="font-semibold text-brand hover:underline">Profile</Link>.</p>
        </Card>
      </div>
    </>
  )
}
