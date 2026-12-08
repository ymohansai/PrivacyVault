import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

/** UI convenience only. The API enforces the admin role on every /admin endpoint. */
export default function AdminRoute({ children }) {
  const { user } = useAuth()
  return user?.role === 'ADMIN' ? children : <Navigate to="/app" replace />
}
