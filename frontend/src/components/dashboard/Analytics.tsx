import { useMemo, useState } from "react"

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  PieChart,
  Pie,
  Cell,
} from "recharts"

import { ChartNoAxesCombined, PieChartIcon } from "lucide-react"

import type { DashboardStats, Repair } from "@/types"

interface Props {
  repairs: Repair[]
  stats: DashboardStats
}

function dayKey(date: Date) {
  return [
    date.getFullYear(),
    date.getMonth(),
    date.getDate(),
  ].join("-")
}

export function Analytics({ repairs, stats }: Props) {
  const [days, setDays] = useState(7)
  const [today] = useState(() => new Date())

  const activity = useMemo(() => {

    return Array.from({ length: days }, (_, index) => {
      const date = new Date(today)

      date.setDate(
        today.getDate() - (days - index - 1),
      )

      const matching = repairs.filter(
        (repair) =>
          dayKey(new Date(repair.created_at)) ===
          dayKey(date),
      )

      return {
        date: date.toLocaleDateString("en-US", {
          month: "short",
          day: "numeric",
        }),

        Repairs: matching.length,

        Verified: matching.filter(
          (repair) => repair.status === "verified",
        ).length,
      }
    })
  }, [repairs, days,today])

  const distribution = [
    {
      name: "Verified",
      value: stats.verified_repairs,
      color: "#10b981",
    },
    {
      name: "Failed",
      value: stats.failed_repairs,
      color: "#ef4444",
    },
    {
      name: "Rejected",
      value: stats.rejected_repairs,
      color: "#f97316",
    },
    {
      name: "Running",
      value: stats.running_repairs,
      color: "#3b82f6",
    },
    {
      name: "Queued",
      value: stats.queued_repairs,
      color: "#eab308",
    },
    {
      name: "Cancelled",
      value: stats.cancelled_repairs,
      color: "#71717a",
    },
  ]

  const tooltipStyle = {
    background: "var(--popover)",
    border: "1px solid var(--border)",
    color: "var(--foreground)",
    borderRadius: "12px",
    fontSize: "12px",
    boxShadow: "0 8px 30px #00000012",
  }

  return (
    <div className="grid gap-5 xl:grid-cols-[1.8fr_1fr]">
      <section className="panel min-w-0 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <ChartNoAxesCombined className="size-5 text-violet-500" />

              <h2 className="section-heading">
                Repair activity
              </h2>
            </div>

            <p className="section-description">
              {stats.total_repairs > repairs.length
                ? `Based on the latest ${repairs.length} repairs`
                : "Submitted and verified repairs over time"}
            </p>
          </div>

          <div className="flex rounded-lg border bg-muted/50 p-1">
            {[7, 14, 30].map((value) => (
              <button
                key={value}
                onClick={() => setDays(value)}
                aria-pressed={days === value}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition-all ${
                  days === value
                    ? "bg-card text-foreground shadow-sm"
                    : "text-muted-foreground"
                }`}
              >
                {value}D
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 flex items-center gap-5 text-xs text-muted-foreground">
          <span className="flex items-center gap-2">
            <span className="size-2.5 rounded-full bg-violet-500" />
            Total repairs
          </span>

          <span className="flex items-center gap-2">
            <span className="size-2.5 rounded-full bg-emerald-500" />
            Verified
          </span>
        </div>

        <div className="mt-5 h-[250px]">
          {stats.total_repairs === 0 ? (
            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
              Your first repair will appear here.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={activity}
                margin={{
                  top: 10,
                  right: 10,
                  left: -20,
                  bottom: 0,
                }}
              >
                <defs>
                  <linearGradient
                    id="repairsFill"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop
                      offset="0%"
                      stopColor="#8b5cf6"
                      stopOpacity={0.25}
                    />

                    <stop
                      offset="100%"
                      stopColor="#8b5cf6"
                      stopOpacity={0}
                    />
                  </linearGradient>

                  <linearGradient
                    id="verifiedFill"
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="1"
                  >
                    <stop
                      offset="0%"
                      stopColor="#10b981"
                      stopOpacity={0.2}
                    />

                    <stop
                      offset="100%"
                      stopColor="#10b981"
                      stopOpacity={0}
                    />
                  </linearGradient>
                </defs>

                <CartesianGrid
                  stroke="var(--border)"
                  strokeDasharray="4 5"
                  vertical={false}
                />

                <XAxis
                  dataKey="date"
                  tickLine={false}
                  axisLine={false}
                  minTickGap={24}
                  tick={{
                    fill: "var(--muted-foreground)",
                    fontSize: 11,
                  }}
                />

                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                  tick={{
                    fill: "var(--muted-foreground)",
                    fontSize: 11,
                  }}
                />

                <Tooltip contentStyle={tooltipStyle} />

                <Area
                  type="monotone"
                  dataKey="Repairs"
                  stroke="#8b5cf6"
                  strokeWidth={2.5}
                  fill="url(#repairsFill)"
                  activeDot={{ r: 5 }}
                />

                <Area
                  type="monotone"
                  dataKey="Verified"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  fill="url(#verifiedFill)"
                  activeDot={{ r: 5 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </section>

      <section className="panel min-w-0 p-5 sm:p-6">
        <div className="flex items-center gap-2">
          <PieChartIcon className="size-5 text-pink-500" />

          <h2 className="section-heading">
            Repair outcomes
          </h2>
        </div>

        <p className="section-description">
          Outcomes in the selected scope
        </p>

        <div className="relative mx-auto mt-2 h-[200px]">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={
                  stats.total_repairs
                    ? distribution.filter((item) => item.value > 0)
                    : [{ name: "Empty", value: 1, color: "var(--muted)" }]
                }
                dataKey="value"
                innerRadius={64}
                outerRadius={84}
                cornerRadius={5}
                paddingAngle={3}
                stroke="none"
              >
                {(stats.total_repairs
                  ? distribution.filter((item) => item.value > 0)
                  : [{ name: "Empty", value: 1, color: "var(--muted)" }]
                ).map((item) => (
                  <Cell
                    key={item.name}
                    fill={item.color}
                  />
                ))}
              </Pie>

              {stats.total_repairs > 0 && (
                <Tooltip contentStyle={tooltipStyle} />
              )}
            </PieChart>
          </ResponsiveContainer>

          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-3xl font-semibold tracking-tight">
              {stats.total_repairs}
            </span>

            <span className="text-xs text-muted-foreground">
              Repairs
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-x-6 gap-y-3">
          {distribution.map((item) => (
            <div
              key={item.name}
              className="flex items-center gap-2 text-xs"
            >
              <span
                className="size-2.5 rounded-full"
                style={{ backgroundColor: item.color }}
              />

              <span className="flex-1 text-muted-foreground">
                {item.name}
              </span>

              <span className="font-semibold tabular-nums">
                {item.value}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}