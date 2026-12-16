import { memo } from "react"

import {
  Handle,
  Position,
  type Node,
  type NodeProps,
} from "@xyflow/react"

import {
  CheckCircle2,
  CircleDashed,
  LoaderCircle,
  XCircle,
  SkipForward,
  Coins,
  Timer,
} from "lucide-react"

import {
  AGENTS,
  STATUS_CONFIG,
  type AgentId,
  type AgentMetrics,
} from "./agentConfig"

import { formatAgentDuration } from "./agentUtils"

export type WorkflowNode = Node<
  {
    agentId: AgentId
    metrics: AgentMetrics
    inspected: boolean
  },
  "agent"
>

const statusIcons = {
  waiting: CircleDashed,
  running: LoaderCircle,
  completed: CheckCircle2,
  failed: XCircle,
  skipped: SkipForward,
}

function AgentNodeComponent({
  data,
}: NodeProps<WorkflowNode>) {
  const agent = AGENTS[data.agentId]

  const metrics = data.metrics

  const Icon = agent.icon
  const StatusIcon = statusIcons[metrics.status]
  const status = STATUS_CONFIG[metrics.status]

  const running = metrics.status === "running"
  const failed = metrics.status === "failed"

  return (
    <div
      className={`
        relative w-[234px] cursor-pointer rounded-2xl
        border bg-card p-4 shadow-sm
        transition-all duration-300
        hover:-translate-y-0.5 hover:shadow-lg
        ${metrics.status === "skipped" ? "opacity-60" : ""}
        ${failed ? "border-red-500/60" : ""}
        ${data.inspected ? "ring-2 ring-violet-500/40" : ""}
      `}
      style={{
        borderColor: running
          ? agent.color
          : undefined,

        boxShadow: running
          ? `0 0 24px ${agent.color}30`
          : undefined,
      }}
    >
      {running && (
        <div
          className="absolute left-4 right-4 top-0 h-[2px] rounded-full"
          style={{
            backgroundColor: agent.color,
          }}
        />
      )}

      <Handle
        id="left-in"
        type="target"
        position={Position.Left}
        className="agent-handle"
      />

      <Handle
        id="right-in"
        type="target"
        position={Position.Right}
        className="agent-handle"
      />

      <Handle
        id="top-in"
        type="target"
        position={Position.Top}
        className="agent-handle"
      />

      <Handle
        id="bottom-in"
        type="target"
        position={Position.Bottom}
        className="agent-handle"
      />

      <Handle
        id="right-out"
        type="source"
        position={Position.Right}
        className="agent-handle"
      />

      <Handle
        id="left-out"
        type="source"
        position={Position.Left}
        className="agent-handle"
      />

      <Handle
        id="bottom-out"
        type="source"
        position={Position.Bottom}
        className="agent-handle"
      />

      <Handle
        id="top-out"
        type="source"
        position={Position.Top}
        className="agent-handle"
      />

      <div className="flex items-center gap-3">
        <div
          className={`flex size-10 items-center justify-center rounded-xl ${agent.background}`}
        >
          <Icon className={`size-5 ${agent.text}`} />
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold">
            {agent.name}
          </h3>

          <div
            className={`mt-1 flex items-center gap-1 text-[11px] font-medium ${status.color}`}
          >
            <StatusIcon
              className={`size-3.5 ${
                running ? "animate-spin" : ""
              }`}
            />

            {status.label}
          </div>
        </div>

        {metrics.attempts > 1 && (
          <span className="rounded-md bg-orange-500/10 px-2 py-1 text-[10px] font-medium text-orange-500">
            ×{metrics.attempts}
          </span>
        )}
      </div>

      <p className="mt-3 text-[11px] text-muted-foreground">
        {agent.description}
      </p>

      <div className="mt-3 flex items-center justify-between border-t pt-3">
        <div className="flex items-center gap-1.5">
          <Coins className="size-3.5 text-pink-500" />

          <span className="font-mono text-[11px] text-muted-foreground">
            {metrics.tokens.toLocaleString()}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <Timer className="size-3.5 text-orange-500" />

          <span className="font-mono text-[11px] text-muted-foreground">
            {formatAgentDuration(metrics.duration)}
          </span>
        </div>
      </div>
    </div>
  )
}

export const AgentNode = memo(AgentNodeComponent)