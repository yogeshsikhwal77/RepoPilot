import { useEffect, useState } from "react"

import {
  ArrowLeft,
  Download,
  ShieldCheck,
  Activity,
  CheckCircle2,
  XCircle,
  Circle,
  FileCode2,
} from "lucide-react"

import { Link, useParams } from "react-router-dom"

import {
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"

import { StatusBadge } from "@/components/shared/StatusBadge"

import {
  getRepair,
  formatDuration,
  formatNumber,
  getApiError,
} from "@/api/client"

import type { AgentEvent } from "@/types"

const agentColors: Record<string, string> = {
  pipeline: "text-zinc-500 dark:text-zinc-400",
  planner: "text-indigo-600 dark:text-indigo-400",
  retriever: "text-cyan-600 dark:text-cyan-400",
  navigator: "text-blue-600 dark:text-blue-400",
  coder: "text-violet-600 dark:text-violet-400",
  tester: "text-teal-600 dark:text-teal-400",
  reflector: "text-orange-600 dark:text-orange-400",
  verifier: "text-emerald-600 dark:text-emerald-400",
}

export function RepairDetails() {
  const { id = "" } = useParams()

  const queryClient = useQueryClient()

  const [events, setEvents] = useState<AgentEvent[]>([])
  const [connection, setConnection] = useState("Connecting")

  const repair = useQuery({
    queryKey: ["repair", id],
    queryFn: () => getRepair(id),
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status

      return status === "queued" || status === "running"
        ? 2000
        : false
    },
  })

  useEffect(() => {
    if (!id) return

    const source = new EventSource(
      `/api/repairs/${encodeURIComponent(id)}/stream`,
    )

    source.onopen = () => {
      setConnection("Connected")
    }

    source.addEventListener("agent_event", (message) => {
      try {
        const event = JSON.parse(
          (message as MessageEvent).data,
        ) as AgentEvent

        setEvents((previous) => {
          if (previous.some((item) => item.id === event.id)) {
            return previous
          }

          return [...previous, event]
        })
      } catch {
        setConnection("Invalid event received")
      }
    })

    source.addEventListener("complete", () => {
      source.close()

      setConnection("Completed")

      void queryClient.invalidateQueries({
        queryKey: ["repair", id],
      })

      void queryClient.invalidateQueries({
        queryKey: ["repairs"],
      })

      void queryClient.invalidateQueries({
        queryKey: ["stats"],
      })
    })

    source.onerror = () => {
      setConnection(
        source.readyState === EventSource.CLOSED
          ? "Disconnected"
          : "Reconnecting",
      )
    }

    return () => source.close()
  }, [id, queryClient])

  if (repair.isLoading) {
    return (
      <div className="panel h-72 animate-pulse bg-muted" />
    )
  }

  if (!repair.data || repair.isError) {
    return (
      <div className="panel p-8">
        <p className="text-red-500">
          {getApiError(repair.error)}
        </p>

        <Link to="/" className="secondary-button mt-5">
          Back to dashboard
        </Link>
      </div>
    )
  }

  const job = repair.data

  function downloadPatch() {
    if (!job.patch) return

    const blob = new Blob([job.patch], {
      type: "text/x-diff;charset=utf-8",
    })

    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")

    link.href = url
    link.download = `${job.repo_name}-${job.id.slice(0, 8)}.patch`

    document.body.appendChild(link)
    link.click()
    link.remove()

    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  const liveTokens = events.reduce(
    (total, event) => total + event.tokens_used,
    0,
  )

  const liveTools = events.reduce(
    (total, event) => total + event.tool_calls,
    0,
  )

  const active =
    job.status === "queued" || job.status === "running"

  return (
    <div className="space-y-6">
      <Link
        to="/"
        className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" />
        Dashboard
      </Link>

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {job.repo_name}
          </h1>

          <p className="mt-1 font-mono text-xs text-muted-foreground">
            {job.id}
          </p>
        </div>

        <StatusBadge status={job.status} />
      </div>

      <section className="panel p-6">
        <h2 className="section-heading">
          Issue description
        </h2>

        <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-muted-foreground">
          {job.issue}
        </p>
      </section>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          {
            label: "Tokens",
            value: formatNumber(
              active ? liveTokens : job.tokens_used,
            ),
            color: "text-pink-500",
          },
          {
            label: "Tool calls",
            value: active ? liveTools : job.tool_calls,
            color: "text-blue-500",
          },
          {
            label: "Tests executed",
            value: job.tests_executed,
            color: "text-emerald-500",
          },
          {
            label: "Execution time",
            value: formatDuration(job.execution_time),
            color: "text-orange-500",
          },
        ].map((item) => (
          <div key={item.label} className="panel p-5">
            <p className="text-xs text-muted-foreground">
              {item.label}
            </p>

            <p className={`mt-2 text-2xl font-semibold ${item.color}`}>
              {item.value}
            </p>
          </div>
        ))}
      </div>

      <section className="panel p-5 sm:p-6">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Activity className="size-5 text-violet-500" />

            <h2 className="section-heading">
              Execution timeline
            </h2>
          </div>

          <span className="text-xs text-muted-foreground">
            {connection}
          </span>
        </div>

        <div className="mt-6 max-h-[440px] overflow-y-auto">
          {events.length === 0 && (
            <p className="text-sm text-muted-foreground">
              {active
                ? "Waiting for agent events..."
                : "No execution events recorded."}
            </p>
          )}

          {events.map((event, index) => {
            const failed = event.event_type.includes("failed")

            const completed =
              event.event_type.includes("completed") ||
              event.event_type.includes("ready")

            const Icon = failed
              ? XCircle
              : completed
                ? CheckCircle2
                : Circle

            return (
              <div
                key={event.id}
                className="relative flex gap-4 pb-5"
              >
                {index < events.length - 1 && (
                  <div className="absolute bottom-0 left-[9px] top-5 w-px bg-border" />
                )}

                <Icon
                  className={`relative z-10 mt-0.5 size-5 shrink-0 bg-card ${
                    failed
                      ? "text-red-500"
                      : completed
                        ? "text-emerald-500"
                        : "text-blue-500"
                  }`}
                />

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-3">
                    <span
                      className={`text-sm font-semibold capitalize ${
                        agentColors[event.agent] ?? ""
                      }`}
                    >
                      {event.agent}
                    </span>

                    <span className="font-mono text-[11px] text-muted-foreground">
                      {new Date(event.created_at).toLocaleTimeString()}
                    </span>
                  </div>

                  <p className="mt-1 text-sm text-muted-foreground">
                    {event.message}
                  </p>
                </div>

                {event.tokens_used > 0 && (
                  <span className="font-mono text-xs text-pink-500">
                    {formatNumber(event.tokens_used)} tokens
                  </span>
                )}
              </div>
            )
          })}
        </div>
      </section>

      {job.verification_reason && (
        <section className="panel p-6">
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-5 text-emerald-500" />

            <h2 className="section-heading">
              Verification report
            </h2>
          </div>

          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
            {job.verification_reason}
          </p>

          <div className="mt-4 flex flex-wrap gap-3 text-xs">
            <span className="rounded-lg bg-muted px-3 py-2">
              Docker isolation: {job.network_isolated ? "Yes" : "Unconfirmed"}
            </span>

            <span className="rounded-lg bg-muted px-3 py-2">
              Full suite: {job.full_suite ? "Yes" : "Unconfirmed"}
            </span>

            <span className="rounded-lg bg-muted px-3 py-2">
              Reflection loops: {job.reflection_loops}
            </span>
          </div>
        </section>
      )}

      {job.error_message && (
        <div className="rounded-xl border border-red-500/20 bg-red-500/10 p-5 text-sm text-red-600 dark:text-red-400">
          {job.error_message}
        </div>
      )}

      {job.patch && job.status === "verified" && (
        <section className="panel overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 p-5">
            <div className="flex items-center gap-2">
              <FileCode2 className="size-5 text-violet-500" />

              <h2 className="section-heading">
                Verified patch
              </h2>
            </div>

            <button
              onClick={downloadPatch}
              className="secondary-button"
            >
              <Download className="size-4" />
              Download patch
            </button>
          </div>

          <pre className="overflow-x-auto border-t bg-muted/30 py-4 font-mono text-xs leading-6">
            {job.patch.split("\n").map((line, index) => (
              <div
                key={index}
                className={`min-w-max px-5 ${
                  line.startsWith("+++")
                    || line.startsWith("---")
                    ? "font-semibold text-foreground"
                    : line.startsWith("+")
                      ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                      : line.startsWith("-")
                        ? "bg-red-500/10 text-red-700 dark:text-red-400"
                        : line.startsWith("@@")
                          ? "bg-blue-500/10 text-blue-600 dark:text-blue-400"
                          : "text-muted-foreground"
                }`}
              >
                {line || " "}
              </div>
            ))}
          </pre>
        </section>
      )}
    </div>
  )
}