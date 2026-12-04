import { Truck } from 'lucide-react'

import { TripAnalysisPage } from '@/features/trip-analysis/components/TripAnalysisPage'
import { cn } from '@/lib/utils'

import { useBackendHealth } from './useBackendHealth'

function BackendStatus() {
  const { isPending, isError } = useBackendHealth()
  const label = isPending ? 'Connecting to server…' : isError ? 'Server unreachable' : 'Server ready'
  return (
    <span role="status" className="flex items-center gap-2 text-xs text-slate-500">
      <span
        aria-hidden
        className={cn(
          'size-2 rounded-full',
          isPending && 'animate-pulse bg-amber-400',
          isError && 'bg-red-500',
          !isPending && !isError && 'bg-emerald-500',
        )}
      />
      {label}
    </span>
  )
}

export function App() {
  return (
    <div className="flex min-h-full flex-col lg:h-full">
      <header className="flex shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3">
        <div className="flex items-center gap-2">
          <Truck aria-hidden className="size-5 text-slate-700" />
          <h1 className="text-sm font-semibold sm:text-base">Weather-Aware Truck Routing</h1>
        </div>
        <BackendStatus />
      </header>
      {/* Desktop scrolls inside <main> so the map can stay sticky; mobile uses normal page scroll. */}
      <main className="flex-1 lg:overflow-y-auto">
        <TripAnalysisPage />
      </main>
    </div>
  )
}
