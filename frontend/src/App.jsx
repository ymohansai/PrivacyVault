import { Navigate, Route, Routes } from 'react-router-dom'
import AdminRoute from './components/AdminRoute'
import ProtectedRoute from './components/ProtectedRoute'
import AppLayout from './layouts/AppLayout'
import { Profile, SecuritySettings } from './pages/Account'
import Dashboard from './pages/Dashboard'
import DocumentAudit from './pages/DocumentAudit'
import DocumentDetails from './pages/DocumentDetails'
import DocumentPreview from './pages/DocumentPreview'
import DocumentVersions from './pages/DocumentVersions'
import { MyActivities } from './pages/MyActivities'
import { MyDocuments, SharedWithMe } from './pages/MyDocuments'
import Upload from './pages/Upload'
import { AdminAuditLogs, AdminAuditVerify, AdminDashboard, AdminDocuments, AdminIntegrity, AdminSecurityEvents, AdminUnauthorized, AdminUsers } from './pages/admin/AdminPages'
import AdminUserDetails from './pages/admin/AdminUserDetails'
import Landing from './pages/Landing'
import Login from './pages/Login'
import NotFound from './pages/NotFound'
import { Privacy, Terms } from './pages/Legal'
import Register from './pages/Register'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/privacy" element={<Privacy />} />
      <Route path="/terms" element={<Terms />} />
      <Route path="/app" element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
        <Route index element={<Dashboard />} />
        <Route path="documents" element={<MyDocuments />} />
        <Route path="activities" element={<MyActivities />} />
        <Route path="shared" element={<SharedWithMe />} />
        <Route path="upload" element={<Upload />} />
        <Route path="documents/:id" element={<DocumentDetails />} />
        <Route path="documents/:id/preview" element={<DocumentPreview />} />
        <Route path="documents/:id/versions" element={<DocumentVersions />} />
        <Route path="documents/:id/audit" element={<DocumentAudit />} />
        <Route path="admin/documents/:id/audit" element={<AdminRoute><DocumentAudit admin /></AdminRoute>} />
        <Route path="profile" element={<Profile />} />
        <Route path="security" element={<SecuritySettings />} />
        <Route path="admin">
          <Route index element={<AdminRoute><AdminDashboard /></AdminRoute>} />
          <Route path="users" element={<AdminRoute><AdminUsers /></AdminRoute>} />
          <Route path="users/:id" element={<AdminRoute><AdminUserDetails /></AdminRoute>} />
          <Route path="documents" element={<AdminRoute><AdminDocuments /></AdminRoute>} />
          <Route path="audit" element={<AdminRoute><AdminAuditLogs /></AdminRoute>} />
          <Route path="security" element={<AdminRoute><AdminSecurityEvents /></AdminRoute>} />
          <Route path="unauthorized" element={<AdminRoute><AdminUnauthorized /></AdminRoute>} />
          <Route path="integrity" element={<AdminRoute><AdminIntegrity /></AdminRoute>} />
          <Route path="verify" element={<AdminRoute><AdminAuditVerify /></AdminRoute>} />
        </Route>
      </Route>
      <Route path="/dashboard" element={<Navigate to="/app" replace />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
