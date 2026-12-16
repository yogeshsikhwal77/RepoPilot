import { lazy, Suspense, useState } from "react"

import {
  Routes,
  Route,
  Navigate,
  useLocation,
} from "react-router-dom"

import {
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"

import {
  Plus,
  AlertCircle,
  RefreshCw,
  ArrowLeft,
  ArrowRight,
} from "lucide-react"

import {
  getHealth,
  getStats,
  getRepairs,
} from "@/api/client"

import { Sidebar } from "@/components/layout/Sidebar"
import { Header } from "@/components/layout/Header"
import { StatCards } from "@/components/dashboard/StatCards"
import { RepairTable } from "@/components/dashboard/RepairTable"
import { NewRepair } from "@/components/repair/NewRepair"

// Lazy-loaded components for smaller initial bundles.

const Analytics = lazy(() =>
  import("@/components/dashboard/Analytics").then((module) => ({
    default: module.Analytics,
  })),
)

const RepairDetails = lazy(() =>
  import("@/components/repair/RepairDetails").then((module) => ({
    default: module.RepairDetails,
  })),
)

const BenchmarksPage = lazy(() =>
  import("@/pages/BenchmarksPage").then((module) => ({
    default: module.BenchmarksPage,
  })),
)

const SettingsPage = lazy(() =>
  import("@/pages/SettingsPage").then((module) => ({
    default: module.SettingsPage,
  })),
)

function LoadingDashboard() {
  return (
    <div className="space-y-6">
      <div className="h-9 w-52 animate-pulse rounded-lg bg-muted" />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {Array.from({ length: 5 }, (_, index) => (
          <div
            key={index}
            className="panel h-36 animate-pulse bg-muted"
          />
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.8fr_1fr]">
        <div className="panel h-96 animate-pulse bg-muted" />
        <div className="panel h-96 animate-pulse bg-muted" />
      </div>

      <div className="panel h-64 animate-pulse bg-muted" />
    </div>
  )
}

function ErrorPanel({
  onRetry,
}: {
  onRetry: () => void
}) {
  return (
    <div className="panel flex flex-col items-center gap-4 px-6 py-20 text-center">
      <div className="rounded-2xl bg-red-500/10 p-4">
        <AlertCircle className="size-8 text-red-500" />
      </div>

      <h2 className="text-xl font-semibold">
        Unable to load repair data
      </h2>

      <p className="max-w-md text-sm text-muted-foreground">
        Check that the RepoPilot FastAPI server is running
        on port 8000.
      </p>

      <button
        className="secondary-button"
        onClick={onRetry}
      >
        <RefreshCw className="size-4" />
        Try again
      </button>
    </div>
  )
}

function HistoryPage() {
  const [page, setPage] = useState(0)

  const limit = 25

  const repairs = useQuery({
    queryKey: ["repairs", "history", page],
    queryFn: () => getRepairs(limit, page * limit),
    refetchInterval: 10000,
  })

  const stats = useQuery({
    queryKey: ["stats"],
    queryFn: getStats,
    refetchInterval: 10000,
  })

  if (repairs.isLoading) {
    return <LoadingDashboard />
  }

  if (repairs.isError) {
    return (
      <ErrorPanel onRetry={() => void repairs.refetch()} />
    )
  }

  const total = stats.data?.total_repairs

  const hasNext =
    total !== undefined
      ? (page + 1) * limit < total
      : repairs.data?.length === limit

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Repair history
        </h1>

        <p className="mt-1 text-sm text-muted-foreground">
          Review previous repair attempts and their outcomes.
        </p>
      </div>

      <RepairTable
        repairs={repairs.data ?? []}
        history
      />

      <div className="flex items-center justify-between">
        <button
          className="secondary-button"
          disabled={page === 0}
          onClick={() => setPage((value) => value - 1)}
        >
          <ArrowLeft className="size-4" />
          Previous
        </button>

        <span className="text-sm text-muted-foreground">
          Page {page + 1}
        </span>

        <button
          className="secondary-button"
          disabled={!hasNext}
          onClick={() => setPage((value) => value + 1)}
        >
          Next
          <ArrowRight className="size-4" />
        </button>
      </div>
    </div>
  )
}

export default function App() {
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem("repopilot-sidebar") === "true",
  )

  const [mobileOpen, setMobileOpen] = useState(false)
  const [newRepairOpen, setNewRepairOpen] = useState(false)

  const location = useLocation()
  const queryClient = useQueryClient()

  const dashboard = location.pathname === "/"

  const health = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: 15000,
    retry: 1,
  })

  const stats = useQuery({
    queryKey: ["stats"],
    queryFn: getStats,
    enabled: dashboard,
    refetchInterval: 10000,
  })

  const repairs = useQuery({
    queryKey: ["repairs", "dashboard"],
    queryFn: () => getRepairs(100),
    enabled: dashboard,
    refetchInterval: 10000,
  })

  const online =
    health.data?.status === "healthy" &&
    health.data.database === "connected" &&
    !health.isError

  function refresh() {
    void queryClient.invalidateQueries()
  }

  function toggleSidebar() {
    const next = !collapsed

    setCollapsed(next)

    localStorage.setItem(
      "repopilot-sidebar",
      String(next),
    )
  }

  function openRepair() {
    setMobileOpen(false)
    setNewRepairOpen(true)
  }

  const title = dashboard
    ? "Dashboard"
    : location.pathname === "/history"
      ? "Repair history"
      : location.pathname === "/benchmarks"
        ? "Benchmarks"
        : location.pathname === "/settings"
          ? "Settings"
          : "Repair details"

  const [today] = useState(() =>
    new Date().toLocaleDateString("en-IN", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }),
  )

  const dashboardContent =
    stats.isLoading || repairs.isLoading ? (
      <LoadingDashboard />
    ) : stats.isError ||
      repairs.isError ||
      !stats.data ||
      !repairs.data ? (
      <ErrorPanel onRetry={refresh} />
    ) : (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-[-0.04em] sm:text-[30px]">
              Dashboard
            </h1>

            <p className="mt-1 text-sm text-muted-foreground">
              {today}
            </p>
          </div>

          <button
            className="primary-button"
            onClick={openRepair}
          >
            <Plus className="size-4" />
            New repair
          </button>
        </div>

        <StatCards stats={stats.data} />

        <Suspense
          fallback={
            <div className="grid gap-5 xl:grid-cols-[1.8fr_1fr]">
              <div className="panel h-96 animate-pulse bg-muted" />
              <div className="panel h-96 animate-pulse bg-muted" />
            </div>
          }
        >
          <Analytics
            stats={stats.data}
            repairs={repairs.data}
          />
        </Suspense>

        <RepairTable repairs={repairs.data} />
      </div>
    )

  return (
    <div className="min-h-screen bg-background">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        online={online}
        version={health.data?.version}
        onCollapse={toggleSidebar}
        onClose={() => setMobileOpen(false)}
        onNew={openRepair}
      />

      <div
        className={`min-h-screen transition-all duration-300 ${
          collapsed
            ? "lg:ml-[78px]"
            : "lg:ml-[246px]"
        }`}
      >
        <Header
          title={title}
          online={online}
          refreshing={
            health.isFetching ||
            stats.isFetching ||
            repairs.isFetching
          }
          onMenu={() => setMobileOpen(true)}
          onRefresh={refresh}
        />

        <main className="mx-auto max-w-[1800px] p-4 sm:p-6 lg:p-8">
          <Suspense fallback={<LoadingDashboard />}>
            <Routes>
              <Route
                path="/"
                element={dashboardContent}
              />

              <Route
                path="/history"
                element={<HistoryPage />}
              />

              <Route
                path="/repairs/:id"
                element={
                  <RepairDetails key={location.pathname} />
                }
              />

              <Route
                path="/benchmarks"
                element={<BenchmarksPage />}
              />

              <Route
                path="/settings"
                element={<SettingsPage />}
              />

              <Route
                path="*"
                element={<Navigate to="/" replace />}
              />
            </Routes>
          </Suspense>
        </main>
      </div>

      <NewRepair
        open={newRepairOpen}
        onOpenChange={setNewRepairOpen}
      />
    </div>
  )
}