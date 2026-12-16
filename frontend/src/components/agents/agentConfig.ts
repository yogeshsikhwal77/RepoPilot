import {
  BrainCircuit,
  Search,
  Network,
  CodeXml,
  FlaskConical,
  RefreshCw,
  ShieldCheck,
} from "lucide-react"

export const AGENTS = {
  planner: {
    name: "Planner",
    description: "Creates the repair strategy",
    icon: BrainCircuit,
    color: "#818cf8",
    background: "bg-indigo-500/10",
    text: "text-indigo-600 dark:text-indigo-400",
    position: { x: 0, y: 0 },
  },

  retriever: {
    name: "Retriever",
    description: "Finds relevant source code",
    icon: Search,
    color: "#06b6d4",
    background: "bg-cyan-500/10",
    text: "text-cyan-600 dark:text-cyan-400",
    position: { x: 310, y: 0 },
  },

  navigator: {
    name: "Navigator",
    description: "Analyzes dependencies",
    icon: Network,
    color: "#3b82f6",
    background: "bg-blue-500/10",
    text: "text-blue-600 dark:text-blue-400",
    position: { x: 620, y: 0 },
  },

  coder: {
    name: "Coder",
    description: "Generates candidate patches",
    icon: CodeXml,
    color: "#8b5cf6",
    background: "bg-violet-500/10",
    text: "text-violet-600 dark:text-violet-400",
    position: { x: 620, y: 215 },
  },

  tester: {
    name: "Tester",
    description: "Runs Docker-isolated tests",
    icon: FlaskConical,
    color: "#14b8a6",
    background: "bg-teal-500/10",
    text: "text-teal-600 dark:text-teal-400",
    position: { x: 310, y: 215 },
  },

  reflector: {
    name: "Reflector",
    description: "Analyzes failed attempts",
    icon: RefreshCw,
    color: "#f97316",
    background: "bg-orange-500/10",
    text: "text-orange-600 dark:text-orange-400",
    position: { x: 465, y: 430 },
  },

  verifier: {
    name: "Verifier",
    description: "Reviews patch correctness",
    icon: ShieldCheck,
    color: "#22c55e",
    background: "bg-emerald-500/10",
    text: "text-emerald-600 dark:text-emerald-400",
    position: { x: 0, y: 215 },
  },
}

export type AgentId = keyof typeof AGENTS

export const AGENT_IDS = Object.keys(AGENTS) as AgentId[]

export type AgentStatus =
  | "waiting"
  | "running"
  | "completed"
  | "failed"
  | "skipped"

export interface AgentMetrics {
  status: AgentStatus
  tokens: number
  tools: number
  duration: number
  attempts: number
  message: string
  startedAt: number | null
}

export const STATUS_CONFIG = {
  waiting: {
    label: "Waiting",
    color: "text-muted-foreground",
    background: "bg-muted",
  },

  running: {
    label: "Running",
    color: "text-blue-600 dark:text-blue-400",
    background: "bg-blue-500/10",
  },

  completed: {
    label: "Completed",
    color: "text-emerald-600 dark:text-emerald-400",
    background: "bg-emerald-500/10",
  },

  failed: {
    label: "Failed",
    color: "text-red-600 dark:text-red-400",
    background: "bg-red-500/10",
  },

  skipped: {
    label: "Skipped",
    color: "text-muted-foreground",
    background: "bg-muted",
  },
}