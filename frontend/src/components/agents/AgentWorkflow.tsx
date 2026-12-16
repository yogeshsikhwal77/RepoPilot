import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react"

import {
  ReactFlow,
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  type Edge,
  type NodeTypes,
} from "@xyflow/react"

import {
  Workflow,
  Play,
  Pause,
  RotateCcw,
  Radio,
  Maximize2,
  Minimize2,
} from "lucide-react"

import { useTheme } from "next-themes"

import type {
  AgentEvent,
  RepairStatus,
} from "@/types"

import {
  AGENTS,
  AGENT_IDS,
  type AgentId,
} from "./agentConfig"

import {
  AgentNode,
  type WorkflowNode,
} from "./AgentNode"

import { AgentInspector } from "./AgentInspector"

import { buildAgentMetrics } from "./agentUtils"

import "@xyflow/react/dist/style.css"

interface Props {
  events: AgentEvent[]
  status: RepairStatus
  connection: string
}

const nodeTypes: NodeTypes = {
  agent: AgentNode,
}

interface Connection {
  source: AgentId
  target: AgentId
  sourceHandle: string
  targetHandle: string
  retry?: boolean
}

const connections: Connection[] = [
  {
    source: "planner",
    target: "retriever",
    sourceHandle: "right-out",
    targetHandle: "left-in",
  },
  {
    source: "retriever",
    target: "navigator",
    sourceHandle: "right-out",
    targetHandle: "left-in",
  },
  {
    source: "navigator",
    target: "coder",
    sourceHandle: "bottom-out",
    targetHandle: "top-in",
  },
  {
    source: "coder",
    target: "tester",
    sourceHandle: "left-out",
    targetHandle: "right-in",
  },
  {
    source: "tester",
    target: "verifier",
    sourceHandle: "left-out",
    targetHandle: "right-in",
  },
  {
    source: "tester",
    target: "reflector",
    sourceHandle: "bottom-out",
    targetHandle: "left-in",
    retry: true,
  },
  {
    source: "reflector",
    target: "coder",
    sourceHandle: "right-out",
    targetHandle: "bottom-in",
    retry: true,
  },
]

export default function AgentWorkflow({
  events,
  status,
  connection,
}: Props) {
  const { resolvedTheme } = useTheme()

  const [selected, setSelected] =
    useState<AgentId | null>(null)

  const [expanded, setExpanded] = useState(false)

  const [now, setNow] = useState(() => Date.now())

  const [replayIndex, setReplayIndex] =
    useState<number | null>(null)

  const [playing, setPlaying] = useState(false)

  const isLive =
    status === "running" || status === "queued"

  const replayMode = replayIndex !== null

  useEffect(() => {
    if (!isLive) return

    const timer = window.setInterval(() => {
      setNow(Date.now())
    }, 500)

    return () => window.clearInterval(timer)
  }, [isLive])

  useEffect(() => {
    if (!playing || replayIndex === null) return

    if (replayIndex >= events.length) {
      return
    }

    const timer = window.setTimeout(() => {
      const next = replayIndex + 1

      setReplayIndex(next)

      if (next >= events.length) {
        setPlaying(false)
      }
    }, 700)

    return () => window.clearTimeout(timer)
  }, [playing, replayIndex, events.length])

  useEffect(() => {
    if (!expanded) return

    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setExpanded(false)
      }
    }

    window.addEventListener("keydown", handleKey)

    return () => {
      window.removeEventListener("keydown", handleKey)
    }
  }, [expanded])

  const visibleEvents = useMemo(() => {
    if (replayIndex === null) {
      return events
    }

    return events.slice(0, replayIndex)
  }, [events, replayIndex])

  const metrics = useMemo(() => {
    const last = visibleEvents[visibleEvents.length - 1]

    const replayTime = last
      ? new Date(last.created_at).getTime()
      : 0

    const effectiveStatus =
      replayMode && replayIndex < events.length
        ? "running"
        : status

    return buildAgentMetrics(
      visibleEvents,
      effectiveStatus,
      replayMode ? replayTime : now,
    )
  }, [
    visibleEvents,
    replayMode,
    replayIndex,
    events.length,
    status,
    now,
  ])

  const nodes = useMemo<WorkflowNode[]>(() => {
    return AGENT_IDS.map((id) => ({
      id,
      type: "agent",
      position: AGENTS[id].position,

      data: {
        agentId: id,
        metrics: metrics[id],
        inspected: selected === id,
      },

      draggable: false,
      connectable: false,
      selectable: true,
    }))
  }, [metrics, selected])

  const edges = useMemo<Edge[]>(() => {
    const starts = visibleEvents.filter(
      (event) => event.event_type === "agent_started",
    )

    const transitions = new Set<string>()

    for (let index = 1; index < starts.length; index++) {
      transitions.add(
        `${starts[index - 1].agent}-${starts[index].agent}`,
      )
    }

    const latest = starts[starts.length - 1]
    const previous = starts[starts.length - 2]

    return connections.map((edge) => {
      const target = metrics[edge.target]

      const id = `${edge.source}-${edge.target}`

      const traversed = transitions.has(id)

      const active =
        target.status === "running" &&
        previous?.agent === edge.source &&
        latest?.agent === edge.target

      const color = active
        ? AGENTS[edge.target].color
        : traversed
          ? edge.retry
            ? "#f97316"
            : "#10b981"
          : edge.retry
            ? "#f9731655"
            : resolvedTheme === "dark"
              ? "#3f3f46"
              : "#cbd5e1"

      return {
        id,

        source: edge.source,
        target: edge.target,

        sourceHandle: edge.sourceHandle,
        targetHandle: edge.targetHandle,

        type: "smoothstep",

        animated: active,

        style: {
          stroke: color,
          strokeWidth: active ? 2.8 : 2,
          strokeDasharray:
            edge.retry && !active ? "6 5" : undefined,
        },

        markerEnd: {
          type: MarkerType.ArrowClosed,
          color,
          width: 16,
          height: 16,
        },
      }
    })
  }, [metrics, resolvedTheme, visibleEvents])

  const handleNodeClick = useCallback(
    (_event: React.MouseEvent, node: WorkflowNode) => {
      setSelected((previous) =>
        previous === node.data.agentId
          ? null
          : node.data.agentId,
      )
    },
    [],
  )

  function toggleReplay() {
    if (playing) {
      setPlaying(false)
      return
    }

    if (
      replayIndex === null ||
      replayIndex >= events.length
    ) {
      setReplayIndex(0)
    }

    setPlaying(true)
  }

  function resetReplay() {
    setPlaying(false)
    setReplayIndex(null)
  }

  const completed = AGENT_IDS.filter(
    (id) => metrics[id].status === "completed",
  ).length

  const running = AGENT_IDS.filter(
    (id) => metrics[id].status === "running",
  )

  const retries = metrics.reflector.attempts

  return (
    <section
      className={`panel overflow-hidden ${
        expanded
          ? "fixed inset-3 z-[80] overflow-y-auto shadow-2xl"
          : ""
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-4 border-b p-5 sm:p-6">
        <div className="flex items-center gap-3">
          <div className="flex size-11 items-center justify-center rounded-xl bg-violet-500/10">
            <Workflow className="size-6 text-violet-500" />
          </div>

          <div>
            <h2 className="section-heading">
              Agent workflow
            </h2>

            <p className="section-description">
              {completed} completed · {retries} reflection
              {retries === 1 ? "" : "s"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isLive && (
            <div className="flex items-center gap-2 rounded-full bg-blue-500/10 px-3 py-2 text-xs font-medium text-blue-600 dark:text-blue-400">
              <Radio className="size-3.5 animate-pulse" />

              {connection === "Connected"
                ? "Live"
                : connection}
            </div>
          )}

          {!isLive && events.length > 0 && (
            <>
              <button
                onClick={toggleReplay}
                className="secondary-button"
              >
                {playing ? (
                  <Pause className="size-4" />
                ) : (
                  <Play className="size-4" />
                )}

                {playing
                  ? "Pause"
                  : replayMode && replayIndex < events.length
                    ? "Resume"
                    : "Replay"}
              </button>

              {replayMode && (
                <button
                  className="secondary-button"
                  onClick={resetReplay}
                  title="Return to final state"
                  aria-label="Return to final state"
                >
                  <RotateCcw className="size-4" />
                </button>
              )}
            </>
          )}

          <button
            onClick={() => setExpanded(!expanded)}
            className="secondary-button"
            aria-label={
              expanded ? "Minimize workflow" : "Expand workflow"
            }
          >
            {expanded ? (
              <Minimize2 className="size-4" />
            ) : (
              <Maximize2 className="size-4" />
            )}
          </button>
        </div>
      </div>

      {running.length > 0 && (
        <div className="flex items-center gap-2 border-b bg-blue-500/5 px-6 py-3">
          <span className="size-2 animate-pulse rounded-full bg-blue-500" />

          <span className="text-xs font-medium text-blue-600 dark:text-blue-400">
            {running.map((id) => AGENTS[id].name).join(", ")}
            {" "}executing
          </span>
        </div>
      )}

      {replayMode && (
        <div className="flex items-center gap-4 border-b px-6 py-4">
          <span className="text-xs font-medium text-muted-foreground">
            Replay
          </span>

          <input
            type="range"
            min={0}
            max={events.length}
            value={replayIndex}
            aria-label="Execution replay position"
            onChange={(event) => {
              setPlaying(false)
              setReplayIndex(Number(event.target.value))
            }}
            className="w-full accent-violet-500"
          />

          <span className="whitespace-nowrap font-mono text-xs text-muted-foreground">
            {replayIndex} / {events.length}
          </span>
        </div>
      )}

      <div
        className={`agent-workflow relative w-full ${
          expanded
            ? "h-[70vh]"
            : "h-[430px] sm:h-[520px] xl:h-[590px]"
        }`}
      >
        {events.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-3">
            <Workflow className="size-10 text-muted-foreground" />

            <p className="text-sm text-muted-foreground">
              {isLive
                ? "Waiting for execution events..."
                : "No workflow events recorded for this repair."}
            </p>
          </div>
        ) : (
          <ReactFlow<WorkflowNode>
            key={expanded ? "expanded" : "normal"}
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodeClick={handleNodeClick}
            onPaneClick={() => setSelected(null)}
            fitView
            fitViewOptions={{
              padding: 0.12,
              maxZoom: 1.2,
            }}
            minZoom={0.2}
            maxZoom={1.8}
            nodesDraggable={false}
            nodesConnectable={false}
            elementsSelectable
            zoomOnDoubleClick={false}
            zoomOnScroll={false}
            preventScrolling={false}
            className={
              resolvedTheme === "dark" ? "dark" : "light"
            }
          >
            <Background
              variant={BackgroundVariant.Dots}
              gap={20}
              size={1.2}
              color={
                resolvedTheme === "dark"
                  ? "#35353f"
                  : "#d5d8e3"
              }
            />

            <Controls
              showInteractive={false}
              position="bottom-left"
            />
          </ReactFlow>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 border-t px-6 py-4 text-xs text-muted-foreground">
        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-zinc-400" />
          Waiting
        </span>

        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-blue-500" />
          Running
        </span>

        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-emerald-500" />
          Completed
        </span>

        <span className="flex items-center gap-2">
          <span className="size-2 rounded-full bg-red-500" />
          Failed
        </span>

        <span className="flex items-center gap-2">
          <span className="w-5 border-t-2 border-dashed border-orange-500" />
          Retry path
        </span>

        <span className="ml-auto hidden sm:inline">
          Select an agent to inspect
        </span>
      </div>

      {selected && (
        <AgentInspector
          agentId={selected}
          metrics={metrics[selected]}
          events={visibleEvents}
          onClose={() => setSelected(null)}
        />
      )}
    </section>
  )
}