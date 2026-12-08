import { useParams } from 'react-router-dom'
import AuditTable from '../components/AuditTable'
import { PageHeader } from '../components/ui'
import { adminApi, documentsApi } from '../services/documents'

const DOC_ACTIONS = ['DOCUMENT_UPLOAD', 'DOCUMENT_VIEW', 'DOCUMENT_DOWNLOAD', 'DOCUMENT_SHARE', 'DOCUMENT_PERMISSION_UPDATE', 'DOCUMENT_ACCESS_REVOKE',
  'DOCUMENT_REPLACE', 'DOCUMENT_METADATA_UPDATE', 'DOCUMENT_VERSION_RESTORE', 'DOCUMENT_DELETE', 'DOCUMENT_INTEGRITY_FAILURE',
  'UNAUTHORIZED_DOCUMENT_MODIFICATION', 'UNAUTHORIZED_DOCUMENT_DELETION', 'UNAUTHORIZED_DOCUMENT_ACCESS', 'UNAUTHORIZED_PERMISSION_CHANGE']

export default function DocumentAudit({ admin = false }) {
  const { id } = useParams()
  return (
    <>
      <PageHeader title="Audit history" subtitle="Who did what to this document. Each entry is signed, and tampering shows as “Tampered”." back={admin ? { to: '/app/admin/documents', label: 'All documents' } : { to: `/app/documents/${id}`, label: 'Document details' }} />
      <AuditTable fetcher={(p) => admin ? adminApi.documentAudit(id, p) : documentsApi.audit(id, p)} actions={[...DOC_ACTIONS, 'DOCUMENT_RESTORE', 'DOCUMENT_PURGE', 'DOCUMENT_DELETE_PASSWORD_FAILURE']} showDocument={false} />
    </>
  )
}
