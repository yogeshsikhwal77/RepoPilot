import { lazy, Suspense, useState } from "react"

import {
  Routes,
  Route,
  Navigate,
  useLocation,
  useSearchParams,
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

// Lazy-loaded components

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

const SweHistory = lazy(() =>
  import("@/pages/SweHistory"),
)

// Loading state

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

// Error state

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

// Repair history navigation

const tabs = [
  {
    id: "projects",
    label: "Projects",
    description: "Verified and active projects.",
  },
  {
    id: "all",
    label: "All attempts",
    description:
      "Unarchived repairs, including failures and demos.",
  },
  {
    id: "archived",
    label: "Archived",
    description:
      "Restore a repair to return it to history.",
  },
  {
    id: "swe",
    label: "SWE-bench",
    description:
      "Saved SWE-bench Lite results, separate from live repairs.",
  },
]

// Repair history page

function HistoryPage() {
  const [params, setParams] = useSearchParams()

  const active =
    tabs.find(
      (tab) => tab.id === params.get("view"),
    ) ?? tabs[0]

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Repair history
          </h1>

          <p className="mt-1 text-sm text-muted-foreground">
            {active.description}
          </p>
        </div>

        <div className="inline-flex flex-wrap rounded-xl border bg-muted/50 p-1">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              aria-pressed={active.id === tab.id}
              onClick={() =>
                setParams(
                  tab.id === "projects"
                    ? {}
                    : { view: tab.id },
                )
              }
              className="rounded-lg px-3 py-2 text-sm font-medium aria-pressed:bg-background aria-pressed:text-violet-600 aria-pressed:shadow-sm dark:aria-pressed:text-violet-400"
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {active.id === "swe" ? (
        <SweHistory />
      ) : (
        <LiveHistory />
      )}
    </div>
  )
}

// Live repair history

function LiveHistory() {
  const [params, setParams] = useSearchParams()

  const view = params.get("view")

  const archived = view === "archived"
  const projects = !archived && view !== "all"

  const page = Math.max(
    0,
    Math.floor(Number(params.get("page")) || 0),
  )

  const setPage = (value: number) => {
    const next = new URLSearchParams(params)

    next.set("page", String(value))

    setParams(next)
  }

  const limit = 25

  const repairs = useQuery({
    queryKey: [
      "repairs",
      "history",
      page,
      projects,
      archived,
    ],

    queryFn: () =>
      getRepairs(
        limit + 1,
        page * limit,
        undefined,
        projects,
        archived,
      ),

    refetchInterval: 10000,
  })

  if (repairs.isLoading) {
    return <LoadingDashboard />
  }

  if (repairs.isError) {
    return (
      <ErrorPanel
        onRetry={() => void repairs.refetch()}
      />
    )
  }

  const hasNext =
    (repairs.data?.length ?? 0) > limit

  return (
    <div className="space-y-5">
      <RepairTable
        key={view ?? "projects"}
        repairs={
          repairs.data?.slice(0, limit) ?? []
        }
        history
        projects={projects}
        archived={archived}
        onMoved={() => {
          if (
            page &&
            repairs.data?.length === 1
          ) {
            setPage(page - 1)
          }
        }}
      />

      <div className="flex items-center justify-between">
        <button
          className="secondary-button"
          disabled={page === 0}
          onClick={() => setPage(page - 1)}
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
          onClick={() => setPage(page + 1)}
        >
          Next
          <ArrowRight className="size-4" />
        </button>
      </div>
    </div>
  )
}

// Main application

export default function App() {
  const [collapsed, setCollapsed] = useState(
    () =>
      localStorage.getItem(
        "repopilot-sidebar",
      ) === "true",
  )

  const [mobileOpen, setMobileOpen] =
    useState(false)

  const [newRepairOpen, setNewRepairOpen] =
    useState(false)

  const [includeDemo, setIncludeDemo] =
    useState(false)

  const location = useLocation()

  const queryClient = useQueryClient()

  const dashboard = location.pathname === "/"

  // Backend health

  const health = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: 15000,
    retry: 1,
  })

  // Dashboard statistics

  const stats = useQuery({
    queryKey: ["stats", includeDemo],

    queryFn: () => getStats(!includeDemo),

    enabled: dashboard,

    refetchInterval: 10000,
  })

  // Dashboard analytics

  const repairs = useQuery({
    queryKey: [
      "repairs",
      "dashboard",
      includeDemo,
    ],

    queryFn: () =>
      getRepairs(
        100,
        0,
        undefined,
        false,
        undefined,
        !includeDemo,
      ),

    enabled: dashboard,

    refetchInterval: 10000,
  })

  // Recent project repairs

  const recent = useQuery({
    queryKey: [
      "repairs",
      "recent-projects",
    ],

    queryFn: () =>
      getRepairs(
        6,
        0,
        undefined,
        true,
        false,
      ),

    enabled: dashboard,

    refetchInterval: 10000,
  })

  const online =
    health.data?.status === "healthy" &&
    health.data.database === "connected" &&
    !health.isError

  // Refresh application data

  function refresh() {
    void queryClient.invalidateQueries()
  }

  // Sidebar controls

  function toggleSidebar() {
    const next = !collapsed

    setCollapsed(next)

    localStorage.setItem(
      "repopilot-sidebar",
      String(next),
    )
  }

  // New repair modal

  function openRepair() {
    setMobileOpen(false)
    setNewRepairOpen(true)
  }

  // Current page title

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

  // Dashboard content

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

        <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
          <span className="text-muted-foreground">
            {includeDemo
              ? "All repair statistics"
              : "Project statistics"}
            {" · "}
            Includes failures and archived attempts
          </span>

          <label className="inline-flex cursor-pointer items-center gap-2 font-medium">
            <input
              type="checkbox"
              className="size-4 accent-violet-600"
              checked={includeDemo}
              onChange={(event) =>
                setIncludeDemo(
                  event.target.checked,
                )
              }
            />

            Include demo runs
          </label>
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

        {recent.isError ? (
          <ErrorPanel onRetry={refresh} />
        ) : (
          recent.data && (
            <RepairTable
              projects
              repairs={recent.data}
            />
          )
        )}
      </div>
    )

  // Application layout and routing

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
                  <RepairDetails
                    key={location.pathname}
                  />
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
                element={
                  <Navigate to="/" replace />
                }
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