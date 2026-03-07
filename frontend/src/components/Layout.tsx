import { NavLink, Outlet } from 'react-router-dom'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/pool', label: '选品库' },
  { to: '/jobs', label: '任务日志' },
  { to: '/select', label: '选品' },
  { to: '/history', label: '历史' },
]

export default function Layout() {
  return (
    <div className="flex min-h-screen bg-gray-50">
      <aside className="w-44 border-r bg-white p-4 flex flex-col gap-1 shrink-0">
        <div className="text-lg font-bold mb-6 px-2 text-gray-900">FitAgent</div>
        {NAV.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'rounded-md px-3 py-2 text-sm transition-colors hover:bg-gray-100',
                isActive ? 'bg-gray-100 font-semibold text-gray-900' : 'text-gray-500'
              )
            }
          >
            {label}
          </NavLink>
        ))}
      </aside>
      <main className="flex-1 p-6 overflow-auto">
        <Outlet />
      </main>
    </div>
  )
}
