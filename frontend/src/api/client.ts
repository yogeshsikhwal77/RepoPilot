import axios from "axios"

import type {
  Health,
  Repository,
  DashboardStats,
  Repair,
  RepairDetail,
  RepairRequest,
  RepairAccepted,
  RepairStatus,
  BenchmarkReport,
} from "@/types"

const api = axios.create({
  baseURL: "/api",
  timeout: 15000,
})

export async function getHealth(): Promise<Health> {
  const response = await api.get<Health>("/health")
  return response.data
}

export async function getStats(excludeDemo = false): Promise<DashboardStats> {
  const response = await api.get<DashboardStats>(
    "/dashboard/stats", { params: { exclude_demo: excludeDemo } },
  )

  return response.data
}

export type LocalFolder = { name: string, token: string }

export async function pickFolder(): Promise<LocalFolder | null> {
  const response = await api.post<LocalFolder | null>(
    "/repositories/pick", {}, { timeout: 130000 },
  )
  return response.data
}

export async function getRepositories(): Promise<Repository[]> {
  const response = await api.get<Repository[]>(
    "/repositories",
  )

  return response.data
}

export async function getRepairs(
  limit = 100,
  offset = 0,
  status?: RepairStatus,
  projects = false,
  archived?: boolean,
  excludeDemo = false,
): Promise<Repair[]> {
  const response = await api.get<Repair[]>("/repairs", {
    params: {
      limit,
      offset,
      projects,
      archived,
      exclude_demo: excludeDemo,
      status,
    },
  })

  return response.data
}

export async function setArchived({ id, archived }: { id: string, archived: boolean }) {
  await api.post("/repairs/" + id + "/archive", null, { params: { archived } })
}

export async function getRepair(
  id: string,
): Promise<RepairDetail> {
  const response = await api.get<RepairDetail>(
    `/repairs/${encodeURIComponent(id)}`,
  )

  return response.data
}

export async function createRepair(
  payload: RepairRequest,
): Promise<RepairAccepted> {
  const response = await api.post<RepairAccepted>(
    "/repairs",
    payload,
  )

  return response.data
}

export function getApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail

    if (typeof detail === "string") {
      return detail
    }

    return error.message
  }

  return "Unexpected error. Please try again."
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-US").format(value)
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  })
}

export function formatDuration(
  value: number | null,
): string {
  if (value === null) return "—"

  if (value < 60) {
    return `${value.toFixed(1)}s`
  }

  return `${Math.floor(value / 60)}m ${Math.floor(
    value % 60,
  )}s`
}

export async function getBenchmarks(): Promise<BenchmarkReport> {
  const response = await api.get<BenchmarkReport>(
    "/benchmarks",
  )

  return response.data
}