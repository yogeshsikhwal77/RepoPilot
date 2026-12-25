export type RepairStatus =
  | "queued"
  | "running"
  | "verified"
  | "rejected"
  | "failed"
  | "cancelled"

export interface Health {
  status: string
  database: string
  version: string
}

export interface Repository {
  name: string
  available: boolean
}

export interface DashboardStats {
  total_repairs: number
  verified_repairs: number
  rejected_repairs: number
  failed_repairs: number
  running_repairs: number
  queued_repairs: number
  cancelled_repairs: number
  success_rate: number | null
  total_tokens: number
  average_execution_time: number | null
}

export interface Repair {
  id: string
  repo_name: string
  issue: string
  status: RepairStatus
  current_agent: string | null

  tokens_used: number
  tool_calls: number
  llm_calls: number
  reflection_loops: number

  tests_executed: number
  tests_passed: boolean | null
  network_isolated: boolean | null
  full_suite: boolean | null

  execution_time: number | null

  created_at: string
  started_at: string | null
  completed_at: string | null
}

export interface RepairDetail extends Repair {
  patch: string | null
  verification_reason: string | null
  error_message: string | null
}

export interface RepairRequest {
  folder_token?: string
  repo_name: string
  issue: string
}

export interface RepairAccepted {
  id: string
  status: RepairStatus
  message: string
}

export interface AgentEvent {
  id: number
  job_id: string
  agent: string
  event_type: string
  message: string
  tokens_used: number
  tool_calls: number
  created_at: string
}

export interface BenchmarkReport {
  retrieval: {
    config: string
    tasks: number
    runs: number
    recall_at_5: number
    recall_at_10: number
  }[]

  synthetic: {
    task: string
    resolved: boolean
    regressed: boolean | null
    tokens: number | null
    seconds: number | null
    status: string
  }[]

  independent: {
    instance: string
    generated: boolean
    resolved: boolean
  }[]

  feedback: {
    attempt: string
    instance: string
    resolved: boolean
  }[]
}