import type { AgentEvent, RepairStatus } from "@/types"

import {
  AGENT_IDS,
  type AgentId,
  type AgentMetrics,
} from "./agentConfig"

export function buildAgentMetrics(
  events: AgentEvent[],
  jobStatus: RepairStatus,
  now: number,
): Record<AgentId, AgentMetrics> {
  const result = {} as Record<AgentId, AgentMetrics>

  for (const id of AGENT_IDS) {
    result[id] = {
      status: "waiting",
      tokens: 0,
      tools: 0,
      duration: 0,
      attempts: 0,
      message: "Waiting for execution",
      startedAt: null,
    }
  }

  for (const event of events) {
    if (!AGENT_IDS.includes(event.agent as AgentId)) {
      continue
    }

    const id = event.agent as AgentId
    const agent = result[id]

    const timestamp = new Date(
      event.created_at,
    ).getTime()

    agent.message = event.message

    if (event.event_type === "agent_started") {
      agent.status = "running"
      agent.startedAt = timestamp
      agent.attempts += 1
    }

    if (
      event.event_type === "agent_completed" ||
      event.event_type === "agent_failed"
    ) {
      agent.status =
        event.event_type === "agent_completed"
          ? "completed"
          : "failed"

      agent.tokens += event.tokens_used
      agent.tools += event.tool_calls

      if (agent.startedAt !== null) {
        agent.duration += Math.max(
          0,
          (timestamp - agent.startedAt) / 1000,
        )
      }

      agent.startedAt = null
    }
  }

  const finished = [
    "verified",
    "rejected",
    "failed",
    "cancelled",
  ].includes(jobStatus)

  const lastEvent = events[events.length - 1]

  const endTime = lastEvent
    ? new Date(lastEvent.created_at).getTime()
    : now

  for (const id of AGENT_IDS) {
    const agent = result[id]

    if (agent.startedAt !== null) {
      agent.duration += Math.max(
        0,
        ((finished ? endTime : now) - agent.startedAt) / 1000,
      )

      if (finished) {
        agent.status = "failed"
        agent.message = "Execution ended before completion"
        agent.startedAt = null
      }
    }

    if (finished && agent.status === "waiting") {
      agent.status = "skipped"
      agent.message = "No execution recorded"
    }
  }

  return result
}

export function formatAgentDuration(
  seconds: number,
): string {
  if (seconds <= 0) return "—"

  if (seconds < 1) {
    return `${Math.round(seconds * 1000)}ms`
  }

  if (seconds < 60) {
    return `${seconds.toFixed(2)}s`
  }

  return `${Math.floor(seconds / 60)}m ${Math.floor(
    seconds % 60,
  )}s`
}