import {
  Menu,
  ChevronRight,
  RefreshCw,
  Activity,
} from "lucide-react"

import { ThemeToggle } from "@/components/shared/ThemeToggle"

interface Props {
  title: string
  online: boolean
  refreshing: boolean
  onMenu: () => void
  onRefresh: () => void
}

export function Header({
  title,
  online,
  refreshing,
  onMenu,
  onRefresh,
}: Props) {
  return (
    <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between gap-3 border-b bg-background/90 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
      <div className="flex items-center gap-3">
        <button
          onClick={onMenu}
          aria-label="Open menu"
          className="rounded-lg border p-2 lg:hidden"
        >
          <Menu className="size-4" />
        </button>

        <div className="hidden items-center gap-2 text-sm sm:flex">
          <span className="text-muted-foreground">
            Workspace
          </span>

          <ChevronRight className="size-3.5 text-muted-foreground" />

          <span className="font-medium">
            {title}
          </span>
        </div>

        <span className="text-sm font-semibold sm:hidden">
          {title}
        </span>
      </div>

      <div className="flex items-center gap-3">
        <div
          className={`hidden items-center gap-2 text-xs font-medium md:flex ${
            online
              ? "text-emerald-600 dark:text-emerald-400"
              : "text-red-500"
          }`}
        >
          <Activity className="size-4" />

          {online ? "API connected" : "API offline"}
        </div>

        <button
          onClick={onRefresh}
          title="Refresh data"
          aria-label="Refresh data"
          className="rounded-lg border bg-card p-2 transition-colors hover:bg-muted"
        >
          <RefreshCw
            className={`size-4 ${
              refreshing ? "animate-spin" : ""
            }`}
          />
        </button>

        <ThemeToggle />
      </div>
    </header>
  )
}