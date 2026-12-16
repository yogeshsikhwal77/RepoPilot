import { useQuery } from "@tanstack/react-query"
import {
  FlaskConical,
  Trophy,
  Search,
  Timer,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  XCircle,
  GitBranch,
  Coins,
  Info,
} from "lucide-react"

import {
  getBenchmarks,
  getApiError,
  formatNumber,
} from "@/api/client"

function Status({ resolved }: { resolved: boolean }) {
  const Icon = resolved ? CheckCircle2 : XCircle

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full
        px-2.5 py-1 text-xs font-medium ${
          resolved
            ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
            : "bg-red-500/10 text-red-600 dark:text-red-400"
        }`}
    >
      <Icon className="size-3.5" />
      {resolved ? "Resolved" : "Unresolved"}
    </span>
  )
}

export function BenchmarksPage() {
  const query = useQuery({
    queryKey: ["benchmarks"],
    queryFn: getBenchmarks,
    staleTime: 60000,
    retry: 1,
  })

  if (query.isLoading) {
    return (
      <div className="space-y-5">
        <div className="h-10 w-56 animate-pulse rounded-lg bg-muted" />
        <div className="panel h-40 animate-pulse bg-muted" />
        <div className="panel h-96 animate-pulse bg-muted" />
      </div>
    )
  }

  if (query.isError || !query.data) {
    return (
      <div className="panel space-y-4 p-12 text-center">
        <AlertCircle className="mx-auto size-10 text-red-500" />

        <h2 className="font-semibold">
          Benchmark reports unavailable
        </h2>

        <p className="text-sm text-muted-foreground">
          {getApiError(query.error)}
        </p>

        <button
          className="secondary-button"
          onClick={() => void query.refetch()}
        >
          <RefreshCw className="size-4" />
          Retry
        </button>
      </div>
    )
  }

  const { synthetic, independent, retrieval, feedback } =
    query.data

  const syntheticResolved =
    synthetic.filter((item) => item.resolved).length

  const independentResolved =
    independent.filter((item) => item.resolved).length

  const generated =
    independent.filter((item) => item.generated).length

  const tokens = synthetic.reduce(
    (sum, item) => sum + (item.tokens ?? 0),
    0,
  )

  const timings = synthetic.flatMap(
    (item) => item.seconds === null ? [] : [item.seconds],
  )

  const average = timings.length
    ? timings.reduce((sum, value) => sum + value, 0) /
      timings.length
    : null

  const rate = independent.length
    ? independentResolved / independent.length * 100
    : 0

  const cards = [
    {
      title: "Synthetic repairs",
      value: `${syntheticResolved}/${synthetic.length}`,
      description: "Controlled Python tasks",
      icon: FlaskConical,
      color: "text-emerald-500 bg-emerald-500/10",
    },
    {
      title: "SWE-bench resolution",
      value: `${rate.toFixed(1)}%`,
      description: `${independentResolved}/${independent.length} independent tasks`,
      icon: Trophy,
      color: "text-violet-500 bg-violet-500/10",
    },
    {
      title: "Patch generation",
      value: `${generated}/${independent.length}`,
      description: "Independent candidates",
      icon: GitBranch,
      color: "text-blue-500 bg-blue-500/10",
    },
    {
      title: "Synthetic runtime",
      value: average === null ? "—" : `${average.toFixed(2)}s`,
      description: "Average CLI execution",
      icon: Timer,
      color: "text-orange-500 bg-orange-500/10",
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            Benchmarks
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Retrieval accuracy and autonomous repair evaluation.
          </p>
        </div>

        <button
          className="secondary-button"
          disabled={query.isFetching}
          onClick={() => void query.refetch()}
        >
          <RefreshCw className={`size-4 ${
            query.isFetching ? "animate-spin" : ""
          }`} />
          Refresh reports
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map(({ title, value, description, icon: Icon, color }) => (
          <div key={title} className="panel p-5">
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm text-muted-foreground">
                {title}
              </span>
              <span className={`rounded-xl p-3 ${color}`}>
                <Icon className="size-5" />
              </span>
            </div>

            <div className="mt-5 text-3xl font-semibold tracking-tight">
              {value}
            </div>

            <p className="mt-2 text-xs text-muted-foreground">
              {description}
            </p>
          </div>
        ))}
      </div>

      <div className="panel flex items-start gap-3 border-violet-500/20 bg-violet-500/5 p-4">
        <Info className="mt-0.5 size-4 shrink-0 text-violet-500" />
        <p className="text-xs leading-relaxed text-muted-foreground">
          These are historical evaluation results on selected tasks,
          not a full SWE-bench Lite score. Subsequent agent improvements
          have not yet been independently re-evaluated. The Flask
          feedback-assisted experiment is excluded from the independent score.
        </p>
      </div>

      <section className="panel p-6">
        <h2 className="section-heading flex items-center gap-2">
          <Search className="size-5 text-violet-500" />
          Retrieval performance
        </h2>

        <p className="section-description">
          Comparison of source-code retrieval configurations
        </p>

        <div className="mt-6 flex gap-5 text-xs text-muted-foreground">
          <span className="flex items-center gap-2">
            <span className="size-2.5 rounded-full bg-violet-500" />
            Recall@5
          </span>
          <span className="flex items-center gap-2">
            <span className="size-2.5 rounded-full bg-cyan-500" />
            Recall@10
          </span>
        </div>

        <div className="mt-7 space-y-6">
          {retrieval.map((row) => (
            <div key={row.config}>
              <div className="mb-2 flex justify-between gap-3 text-sm">
                <span className="font-medium capitalize">
                  {row.config.replaceAll("_", " ")}
                </span>
                <span className="text-xs text-muted-foreground">
                  {row.tasks} tasks · {row.runs} run
                </span>
              </div>

              {[
                { value: row.recall_at_5, color: "bg-violet-500" },
                { value: row.recall_at_10, color: "bg-cyan-500" },
              ].map(({ value, color }) => (
                <div key={color} className="mb-2 flex items-center gap-3">
                  <div
                    className="h-2.5 flex-1 overflow-hidden rounded-full bg-muted"
                    role="progressbar"
                    aria-label={`${row.config} ${color === "bg-violet-500" ? "Recall at 5" : "Recall at 10"}`}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={value}
                  >
                    <div
                      className={`h-full rounded-full ${color}`}
                      style={{ width: `${value}%` }}
                    />
                  </div>
                  <span className="w-14 text-right font-mono text-xs">
                    {value.toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </section>

      <section className="panel overflow-hidden">
        <div className="p-6">
          <h2 className="section-heading flex items-center gap-2">
            <FlaskConical className="size-5 text-emerald-500" />
            Synthetic repair benchmark
          </h2>

          <p className="section-description">
            Controlled defects evaluated using visible and hidden tests
          </p>

          <div className="mt-4 flex flex-wrap gap-3 text-xs">
            <span className="flex items-center gap-2 rounded-lg bg-pink-500/10 px-3 py-2">
              <Coins className="size-4 text-pink-500" />
              {formatNumber(tokens)} recorded tokens
            </span>
            <span className="rounded-lg bg-muted px-3 py-2">
              {synthetic.filter((item) => item.regressed === true).length}
              {" observed regressions"}
            </span>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-y bg-muted/50 text-xs text-muted-foreground">
              <tr>
                <th className="px-6 py-3">Task</th>
                <th className="px-6 py-3">Result</th>
                <th className="px-6 py-3">Tokens</th>
                <th className="px-6 py-3">Runtime</th>
              </tr>
            </thead>

            <tbody className="divide-y">
              {synthetic.map((row) => (
                <tr key={row.task} className="hover:bg-muted/30">
                  <td className="px-6 py-4 font-medium capitalize">
                    {row.task.replaceAll("_", " ")}
                  </td>
                  <td className="px-6 py-4">
                    <Status resolved={row.resolved} />
                  </td>
                  <td className="px-6 py-4 font-mono text-xs">
                    {row.tokens === null ? "—" : formatNumber(row.tokens)}
                  </td>
                  <td className="px-6 py-4 font-mono text-xs">
                    {row.seconds === null ? "—" : `${row.seconds.toFixed(2)}s`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel overflow-hidden">
        <div className="p-6">
          <h2 className="section-heading flex items-center gap-2">
            <Trophy className="size-5 text-amber-500" />
            SWE-bench Lite — Independent results
          </h2>
          <p className="section-description">
            Real-world repository issues evaluated independently
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] text-left text-sm">
            <thead className="border-y bg-muted/50 text-xs text-muted-foreground">
              <tr>
                <th className="px-6 py-3">Instance</th>
                <th className="px-6 py-3">Candidate</th>
                <th className="px-6 py-3">Result</th>
              </tr>
            </thead>

            <tbody className="divide-y">
              {independent.map((row) => (
                <tr key={row.instance} className="hover:bg-muted/30">
                  <td className="px-6 py-4 font-mono text-xs">
                    {row.instance}
                  </td>

                  <td className="px-6 py-4">
                    {row.generated ? (
                      <span className="text-emerald-600 dark:text-emerald-400">
                        Generated
                      </span>
                    ) : (
                      <span className="text-muted-foreground">
                        No candidate
                      </span>
                    )}
                  </td>

                  <td className="px-6 py-4">
                    <Status resolved={row.resolved} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel p-6">
        <h2 className="section-heading flex items-center gap-2">
          <RefreshCw className="size-5 text-orange-500" />
          Feedback-assisted repair
        </h2>

        <p className="section-description">
          Development experiment using official evaluation feedback
        </p>

        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {feedback.map((item) => (
            <div key={item.attempt} className="rounded-xl border p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-semibold">
                  {item.attempt}
                </h3>
                <Status resolved={item.resolved} />
              </div>

              <p className="mt-3 font-mono text-xs text-muted-foreground">
                {item.instance}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}