import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { toast } from "sonner"
import { Link } from "react-router-dom"

import {
  Archive,
  ArchiveRestore,
  Search,
  GitBranch,
  ArrowUpRight,
  ArrowRight,
  Inbox,
} from "lucide-react"

import { StatusBadge } from "@/components/shared/StatusBadge"

import {
  setArchived,
  getApiError,
  formatDate,
  formatDuration,
  formatNumber,
} from "@/api/client"

import type { Repair } from "@/types"

interface Props {
  repairs: Repair[]
  history?: boolean
  projects?: boolean
  archived?: boolean
  onMoved?: () => void
}

export function RepairTable({
  repairs,
  history = false,
  projects = false,
  archived = false,
  onMoved,
}: Props) {
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("all")

  const client = useQueryClient()
  const move = useMutation({
    mutationFn: setArchived,
    onSuccess: async (_, input) => {
      toast.success(input.archived ? "Repair archived" : "Repair restored")
      await client.invalidateQueries({ queryKey: ["repairs"] })
      onMoved?.()
    },
    onError: error => toast.error(getApiError(error)),
  })

  const filtered = repairs.filter((repair) => {
    const query = search.trim().toLowerCase()

    const matchesSearch =
      repair.issue.toLowerCase().includes(query) ||
      repair.repo_name.toLowerCase().includes(query) ||
      repair.id.toLowerCase().includes(query)

    const matchesStatus =
      status === "all" || repair.status === status

    return matchesSearch && matchesStatus
  })

  const visible = history ? filtered : filtered.slice(0, 6)

  return (
    <section className="panel overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-4 p-6">
        <div>
          <h2 className="section-heading">
            {history ? "Results" : "Recent project repairs"}
          </h2>

          <p className="section-description">
            {history
              ? `${filtered.length} matching ${filtered.length === 1 ? "job" : "jobs"} on this page`
              : "Verified and active projects"}
          </p>
        </div>

        {!history && (
          <Link
            to="/history?view=all"
            className="flex items-center gap-1.5 text-sm font-medium text-violet-600 dark:text-violet-400"
          >
            View all
            <ArrowRight className="size-4" />
          </Link>
        )}
      </div>

      {history && (
        <div className="flex flex-col gap-3 px-6 pb-5 sm:flex-row">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-3 size-4 text-muted-foreground" />

            <input
              className="field pl-10"
              placeholder="Search repairs..."
              aria-label="Search repairs"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            className="field sm:w-44"
            value={status}
            aria-label="Filter status"
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="all">All statuses</option>
            <option value="verified">Verified</option>
            <option value="running">Running</option>
            <option value="queued">Queued</option>
            {!projects && <>
              <option value="failed">Failed</option>
              <option value="rejected">Rejected</option>
              <option value="cancelled">Cancelled</option>
            </>}
          </select>
        </div>
      )}

      {visible.length === 0 ? (
        <div className="flex flex-col items-center gap-3 border-t py-16">
          <div className="rounded-2xl bg-muted p-4">
            <Inbox className="size-7 text-muted-foreground" />
          </div>

          <p className="text-sm font-medium">
            No repairs found
          </p>

          <p className="text-xs text-muted-foreground">
            {repairs.length
              ? "Try adjusting your filters."
              : archived ? "Archived repairs will appear here." : projects ? "See All attempts for demos and unsuccessful repairs." : "Submit your first repair to get started."}
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[850px] text-left">
            <thead>
              <tr className="border-y bg-muted/40 text-xs text-muted-foreground">
                {[
                  "Repository / Issue",
                  "Status",
                  "Tests",
                  "Tokens",
                  "Duration",
                  "Created",
                  "",
                ].map((heading) => (
                  <th
                    key={heading}
                    className="px-5 py-3 font-medium"
                  >
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody className="divide-y">
              {visible.map((repair) => (
                <tr
                  key={repair.id}
                  className="transition-colors hover:bg-muted/40"
                >
                  <td className="max-w-[340px] px-5 py-4">
                    <Link to={`/repairs/${repair.id}`}>
                      <div className="flex items-center gap-2">
                        <GitBranch className="size-4 text-violet-500" />

                        <span className="text-sm font-semibold">
                          {repair.repo_name}
                        </span>
                      </div>

                      <p
                        className="mt-1.5 truncate text-xs text-muted-foreground"
                        title={repair.issue}
                      >
                        {repair.issue}
                      </p>
                    </Link>
                  </td>

                  <td className="px-5 py-4">
                    <StatusBadge status={repair.status} />
                  </td>

                  <td className="px-5 py-4 text-sm">
                    {repair.tests_executed > 0
                      ? `${repair.tests_executed} run`
                      : "—"}
                  </td>

                  <td className="px-5 py-4 font-mono text-xs">
                    {formatNumber(repair.tokens_used)}
                  </td>

                  <td className="px-5 py-4 text-sm text-muted-foreground">
                    {formatDuration(repair.execution_time)}
                  </td>

                  <td className="whitespace-nowrap px-5 py-4 text-xs text-muted-foreground">
                    {formatDate(repair.created_at)}
                  </td>

                  <td className="whitespace-nowrap px-5 py-4">
                    {history && !["queued", "running"].includes(repair.status) && (
                      <button type="button" disabled={move.isPending}
                        className="inline-flex items-center gap-1 rounded-lg p-2 text-xs text-muted-foreground hover:bg-accent hover:text-foreground"
                        onClick={() => move.mutate({ id: repair.id, archived: !archived })}>
                        {archived ? <ArchiveRestore className="size-4" /> : <Archive className="size-4" />}
                        {archived ? "Restore" : "Archive"}
                      </button>
                    )}
                    <Link
                      to={`/repairs/${repair.id}`}
                      aria-label="View repair details"
                      className="inline-flex rounded-lg p-2 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                    >
                      <ArrowUpRight className="size-4" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}