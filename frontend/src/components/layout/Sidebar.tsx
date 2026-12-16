import {
  LayoutDashboard,
  Plus,
  History,
  PanelLeftClose,
  PanelLeftOpen,
  GitPullRequest,
  Server,
  X,
  Database,
  BookOpen,
  ChevronRight,
  BarChart3,
  Settings,
} from "lucide-react"

import { NavLink } from "react-router-dom"

interface Props {
  collapsed: boolean
  mobileOpen: boolean
  online: boolean
  version?: string
  onCollapse: () => void
  onClose: () => void
  onNew: () => void
}

export function Sidebar({
  collapsed,
  mobileOpen,
  online,
  version,
  onCollapse,
  onClose,
  onNew,
}: Props) {
  const compact = collapsed && !mobileOpen

  const links = [
    {
      title: "Dashboard",
      icon: LayoutDashboard,
      path: "/",
    },
    {
      title: "Repair history",
      icon: History,
      path: "/history",
    },

    {
      title: "Benchmarks",
      icon: BarChart3,
      path: "/benchmarks",
    },
    {
      title: "Settings",
      icon: Settings,
      path: "/settings",
    },
  ]

  return (
    <>
      {mobileOpen && (
        <button
          aria-label="Close navigation"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm lg:hidden"
        />
      )}

      <aside
        className={`
          fixed inset-y-0 left-0 z-50 flex flex-col
          border-r bg-sidebar transition-all duration-300
          ${compact ? "lg:w-[78px]" : "lg:w-[246px]"}
          ${
            mobileOpen
              ? "w-[260px] translate-x-0"
              : "w-[246px] -translate-x-full lg:translate-x-0"
          }
        `}
      >
        <div className="flex h-[72px] items-center gap-3 px-5">
          <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-lg shadow-violet-500/20">
            <GitPullRequest className="size-5" />
          </div>

          {!compact && (
            <div className="flex-1">
              <div className="text-lg font-bold tracking-tight">
                RepoPilot
              </div>

              <div className="text-[10px] font-medium tracking-wide text-muted-foreground">
                AI REPAIR WORKSPACE
              </div>
            </div>
          )}

          <button
            onClick={onClose}
            aria-label="Close navigation"
            className="lg:hidden"
          >
            <X className="size-5" />
          </button>
        </div>

        <div className="px-3 py-4">
          <button
            title="New repair"
            onClick={onNew}
            className="primary-button w-full"
          >
            <Plus className="size-4 shrink-0" />
            {!compact && "New repair"}
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3">
          {!compact && (
            <p className="mb-3 mt-4 px-3 text-[10px] font-semibold tracking-[0.15em] text-muted-foreground">
              WORKSPACE
            </p>
          )}

          {links.map(({ icon: Icon, title, path }) => (
            <NavLink
              key={path}
              to={path}
              end
              title={title}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-3
                text-sm font-medium transition-colors
                ${compact ? "justify-center" : ""}
                ${
                  isActive
                    ? "bg-sidebar-accent text-sidebar-accent-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`
              }
            >
              <Icon className="size-[18px] shrink-0" />

              {!compact && title}
            </NavLink>
          ))}

          {!compact && (
            <p className="mb-3 mt-8 px-3 text-[10px] font-semibold tracking-[0.15em] text-muted-foreground">
              RESOURCES
            </p>
          )}

          <a
            href="http://127.0.0.1:8000/docs"
            target="_blank"
            rel="noreferrer"
            title="API documentation"
            className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground ${
              compact ? "justify-center" : ""
            }`}
          >
            <BookOpen className="size-[18px]" />

            {!compact && (
              <>
                <span className="flex-1">API documentation</span>
                <ChevronRight className="size-3.5" />
              </>
            )}
          </a>
        </nav>

        <div className="space-y-4 p-3">
          {!compact && (
            <div className="rounded-xl border bg-muted/40 p-3.5">
              <div className="flex items-center gap-2">
                <Server className="size-4 text-muted-foreground" />

                <span className="text-xs font-medium">
                  Local backend
                </span>

                <span
                  className={`ml-auto size-2 rounded-full ${
                    online
                      ? "bg-emerald-500"
                      : "bg-red-500"
                  }`}
                />
              </div>

              <div className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
                <Database className="size-3.5" />
                {online ? "Database connected" : "Unavailable"}
              </div>

              {version && (
                <p className="mt-2 font-mono text-[11px] text-muted-foreground">
                  API v{version}
                </p>
              )}
            </div>
          )}

          <button
            onClick={onCollapse}
            aria-label="Toggle sidebar"
            className="hidden w-full items-center justify-center gap-2 rounded-lg py-2 text-xs text-muted-foreground transition-colors hover:bg-muted lg:flex"
          >
            {compact ? (
              <PanelLeftOpen className="size-4" />
            ) : (
              <>
                <PanelLeftClose className="size-4" />
                Collapse sidebar
              </>
            )}
          </button>
        </div>
      </aside>
    </>
  )
}