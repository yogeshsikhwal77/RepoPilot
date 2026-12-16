import {
  CheckCircle2,
  XCircle,
  Clock3,
  LoaderCircle,
  Ban,
  ShieldX,
} from "lucide-react"

import type { RepairStatus } from "@/types"

const config = {
  verified: {
    icon: CheckCircle2,
    label: "Verified",
    color:
      "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20",
  },
  running: {
    icon: LoaderCircle,
    label: "Running",
    color:
      "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-blue-500/20",
  },
  queued: {
    icon: Clock3,
    label: "Queued",
    color:
      "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-500/20",
  },
  failed: {
    icon: XCircle,
    label: "Failed",
    color:
      "bg-red-500/10 text-red-700 dark:text-red-400 border-red-500/20",
  },
  rejected: {
    icon: ShieldX,
    label: "Rejected",
    color:
      "bg-orange-500/10 text-orange-700 dark:text-orange-400 border-orange-500/20",
  },
  cancelled: {
    icon: Ban,
    label: "Cancelled",
    color:
      "bg-zinc-500/10 text-zinc-600 dark:text-zinc-400 border-zinc-500/20",
  },
}

export function StatusBadge({
  status,
}: {
  status: RepairStatus
}) {
  const item = config[status]
  const Icon = item.icon

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${item.color}`}
    >
      <Icon
        className={`size-3.5 ${
          status === "running" ? "animate-spin" : ""
        }`}
      />

      {item.label}
    </span>
  )
}