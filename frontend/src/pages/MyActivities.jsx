import AuditTable from '../components/AuditTable'
import { PageHeader } from '../components/ui'
import { documentsApi } from '../services/documents'
import { MY_ACTIVITY_ACTIONS } from '../utils/format'

export function MyActivities() {
  return (
    <>
      <PageHeader title="My Activities" subtitle="A history of actions taken by your account. Deleted document recovery is managed in My documents." />
      <AuditTable fetcher={documentsApi.myActivity} actions={MY_ACTIVITY_ACTIONS} />
    </>
  )
}
