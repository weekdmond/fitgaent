import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from '@/components/Layout'
import PoolPage from '@/pages/PoolPage'
import JobsPage from '@/pages/JobsPage'
import SelectPage from '@/pages/SelectPage'
import HistoryPage from '@/pages/HistoryPage'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/pool" replace />} />
        <Route path="pool" element={<PoolPage />} />
        <Route path="jobs" element={<JobsPage />} />
        <Route path="select" element={<SelectPage />} />
        <Route path="history" element={<HistoryPage />} />
      </Route>
    </Routes>
  )
}
