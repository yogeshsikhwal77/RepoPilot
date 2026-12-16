import { useQuery } from "@tanstack/react-query"
import {
  Monitor,
  Server,
  Database,
  ShieldCheck,
  FolderGit2,
  ExternalLink,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
} from "lucide-react"

import {
  getHealth,
  getRepositories,
  getApiError,
} from "@/api/client"

import { ThemeToggle } from "@/components/shared/ThemeToggle"

export function SettingsPage() {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: 15000,
    retry: 1,
  })

  const repositories = useQuery({
    queryKey: ["repositories"],
    queryFn: getRepositories,
  })

  const online =
    !health.isError &&
    health.data?.status === "healthy" &&
    health.data.database === "connected"

  const systemRows = [
    {
      label: "Backend API",
      value: health.isLoading
        ? "Checking..."
        : online ? "Connected" : "Unavailable",
      icon: Server,
    },
    {
      label: "Database",
      value: health.isError
        ? "Unavailable"
        : health.data?.database ?? "Checking...",
      icon: Database,
    },
    {
      label: "API version",
      value: health.data?.version ?? "—",
      icon: Server,
    },
  ]

  const policies = [
    ["Execution environment", "Docker sandbox"],
    ["Local execution fallback", "Disabled"],
    ["Network isolation for approval", "Required"],
    ["Full test suite for approval", "Required"],
    ["Original repository", "Not modified by repair generation"],
    ["Patch delivery", "Verified unified diff"],
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">
          Settings
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your appearance preferences and inspect workspace configuration.
        </p>
      </div>

      <div className="grid items-start gap-5 xl:grid-cols-2">
        <section className="panel p-6">
          <h2 className="section-heading flex items-center gap-2">
            <Monitor className="size-5 text-violet-500" />
            Appearance
          </h2>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-medium">
                Interface theme
              </h3>
              <p className="section-description">
                Saved in your browser
              </p>
            </div>
            <ThemeToggle />
          </div>

          <div className="mt-6 grid grid-cols-2 gap-3">
            {[
              { label: "Light", background: "bg-white", lines: "bg-zinc-200", text: "text-zinc-800" },
              { label: "Dark", background: "bg-zinc-950", lines: "bg-zinc-800", text: "text-zinc-200" },
            ].map(({ label, background, lines, text }) => (
              <div
                key={label}
                className={`rounded-xl border p-3 ${background}`}
              >
                <div className="flex gap-2">
                  <div className={`h-20 w-1/4 rounded-md ${lines}`} />
                  <div className="flex-1 space-y-2">
                    <div className={`h-3 w-3/4 rounded ${lines}`} />
                    <div className="grid grid-cols-2 gap-2">
                      <div className="h-8 rounded bg-violet-500/30" />
                      <div className="h-8 rounded bg-emerald-500/30" />
                    </div>
                    <div className={`h-6 rounded ${lines}`} />
                  </div>
                </div>
                <p className={`mt-3 text-xs font-medium ${text}`}>
                  {label}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="panel p-6">
          <div className="flex items-center justify-between gap-3">
            <h2 className="section-heading flex items-center gap-2">
              <Server className="size-5 text-blue-500" />
              System status
            </h2>

            <button
              className="secondary-button"
              aria-label="Refresh system status"
              disabled={health.isFetching}
              onClick={() => void health.refetch()}
            >
              <RefreshCw className={`size-4 ${
                health.isFetching ? "animate-spin" : ""
              }`} />
            </button>
          </div>

          <div className="mt-5 divide-y">
            {systemRows.map(({ label, value, icon: Icon }) => (
              <div
                key={label}
                className="flex items-center justify-between gap-4 py-4 text-sm"
              >
                <span className="flex items-center gap-3 text-muted-foreground">
                  <Icon className="size-4" />
                  {label}
                </span>

                <span className="font-medium capitalize">
                  {value}
                </span>
              </div>
            ))}
          </div>

          <a
            className="secondary-button mt-4"
            href="http://127.0.0.1:8000/docs"
            target="_blank"
            rel="noreferrer"
          >
            API documentation
            <ExternalLink className="size-3.5" />
          </a>
        </section>

        <section className="panel p-6">
          <h2 className="section-heading flex items-center gap-2">
            <ShieldCheck className="size-5 text-emerald-500" />
            Repair policy
          </h2>

          <p className="section-description">
            Read-only backend execution requirements
          </p>

          <div className="mt-5 divide-y">
            {policies.map(([label, value]) => (
              <div
                key={label}
                className="flex flex-wrap justify-between gap-2 py-3 text-sm"
              >
                <span className="text-muted-foreground">
                  {label}
                </span>
                <span className="font-medium">{value}</span>
              </div>
            ))}
          </div>

          <p className="mt-4 text-xs text-muted-foreground">
            These are configured policies, not live sandbox health checks.
          </p>
        </section>

        <section className="panel p-6">
          <div className="flex items-center justify-between gap-3">
            <h2 className="section-heading flex items-center gap-2">
              <FolderGit2 className="size-5 text-orange-500" />
              Registered repositories
            </h2>

            <button
              className="secondary-button"
              aria-label="Refresh repositories"
              disabled={repositories.isFetching}
              onClick={() => void repositories.refetch()}
            >
              <RefreshCw className={`size-4 ${
                repositories.isFetching ? "animate-spin" : ""
              }`} />
            </button>
          </div>

          <div className="mt-5 space-y-3">
            {repositories.isLoading ? (
              <div className="h-16 animate-pulse rounded-xl bg-muted" />
            ) : repositories.isError ? (
              <p className="text-sm text-destructive">
                {getApiError(repositories.error)}
              </p>
            ) : !repositories.data?.length ? (
              <p className="text-sm text-muted-foreground">
                No repositories registered.
              </p>
            ) : (
              repositories.data.map((repo) => (
                <div
                  key={repo.name}
                  className="flex items-center justify-between gap-3 rounded-xl border p-4"
                >
                  <span className="flex items-center gap-3 font-mono text-sm">
                    <FolderGit2 className="size-4 text-violet-500" />
                    {repo.name}
                  </span>

                  {repo.available ? (
                    <span className="flex items-center gap-1.5 text-xs text-emerald-600 dark:text-emerald-400">
                      <CheckCircle2 className="size-4" />
                      Available
                    </span>
                  ) : (
                    <span className="flex items-center gap-1.5 text-xs text-destructive">
                      <AlertCircle className="size-4" />
                      Unavailable
                    </span>
                  )}
                </div>
              ))
            )}
          </div>

          <p className="mt-5 text-xs leading-relaxed text-muted-foreground">
            Repository registration and credentials are managed by the backend.
            Secrets are not exposed through this dashboard.
          </p>
        </section>
      </div>
    </div>
  )
}