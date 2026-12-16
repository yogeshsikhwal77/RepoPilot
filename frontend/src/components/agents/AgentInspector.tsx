import {
  X,
  Coins,
  Timer,
  Wrench,
  Repeat2,
  Activity,
} from "lucide-react"

import type { AgentEvent } from "@/types"

import {
  AGENTS,
  STATUS_CONFIG,
  type AgentId,
  type AgentMetrics,
} from "./agentConfig"

import { formatAgentDuration } from "./agentUtils"

interface Props {
  agentId: AgentId
  metrics: AgentMetrics
  events: AgentEvent[]
  onClose: () => void
}

export function AgentInspector({
  agentId,
  metrics,
  events,
  onClose,
}: Props) {
  const agent = AGENTS[agentId]
  const Icon = agent.icon

  const status = STATUS_CONFIG[metrics.status]

  const agentEvents = events.filter(
    (event) => event.agent === agentId,
  )

  const cards = [
    {
      name: "Tokens",
      value: metrics.tokens.toLocaleString(),
      icon: Coins,
      color: "text-pink-500",
    },
    {
      name: "Duration",
      value: formatAgentDuration(metrics.duration),
      icon: Timer,
      color: "text-orange-500",
    },
    {
      name: "Tool calls",
      value: metrics.tools,
      icon: Wrench,
      color: "text-blue-500",
    },
    {
      name: "Attempts",
      value: metrics.attempts,
      icon: Repeat2,
      color: "text-violet-500",
    },
  ]

  return (
    <div className="border-t bg-card p-5 sm:p-6">
      <div className="flex items-center gap-3">
        <div
          className={`flex size-12 items-center justify-center rounded-2xl ${agent.background}`}
        >
          <Icon className={`size-6 ${agent.text}`} />
        </div>

        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-3">
            <h3 className="text-lg font-semibold">
              {agent.name}
            </h3>

            <span
              className={`rounded-full px-2.5 py-1 text-xs font-medium ${status.background} ${status.color}`}
            >
              {status.label}
            </span>
          </div>

          <p className="mt-1 text-xs text-muted-foreground">
            {agent.description}
          </p>
        </div>

        <button
          className="rounded-lg border p-2 transition-colors hover:bg-muted"
          onClick={onClose}
          aria-label="Close agent inspector"
        >
          <X className="size-4" />
        </button>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map((card) => {
          const MetricIcon = card.icon

          return (
            <div
              key={card.name}
              className="rounded-xl border bg-muted/30 p-4"
            >
              <div className="flex items-center gap-2">
                <MetricIcon
                  className={`size-4 ${card.color}`}
                />

                <span className="text-xs text-muted-foreground">
                  {card.name}
                </span>
              </div>

              <p className="mt-3 text-xl font-semibold tracking-tight">
                {card.value}
              </p>
            </div>
          )
        })}
      </div>

      <div className="mt-6">
        <div className="flex items-center gap-2">
          <Activity className="size-4 text-violet-500" />

          <h4 className="text-sm font-semibold">
            Agent activity
          </h4>
        </div>

        <div className="mt-3 space-y-2">
          {agentEvents.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {metrics.message}
            </p>
          ) : (
            agentEvents.map((event) => (
              <div
                key={event.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3"
              >
                <div className="flex items-center gap-3">
                  <span
                    className={`size-2 shrink-0 rounded-full ${
                      event.event_type === "agent_failed"
                        ? "bg-red-500"
                        : event.event_type === "agent_completed"
                          ? "bg-emerald-500"
                          : "bg-blue-500"
                    }`}
                  />

                  <span className="text-sm">
                    {event.message}
                  </span>
                </div>

                <span className="font-mono text-xs text-muted-foreground">
                  {new Date(
                    event.created_at,
                  ).toLocaleTimeString()}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}