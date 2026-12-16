import {
  GitPullRequest,
  CircleCheckBig,
  Activity,
  Coins,
  Timer,
} from "lucide-react"

import { motion } from "motion/react"

import {
  formatDuration,
  formatNumber,
} from "@/api/client"

import type { DashboardStats } from "@/types"

interface Props {
  stats: DashboardStats
}

export function StatCards({ stats }: Props) {
  const cards = [
    {
      title: "Total repairs",
      value: formatNumber(stats.total_repairs),
      description: "All submitted jobs",
      icon: GitPullRequest,
      color: "text-violet-600 dark:text-violet-400",
      background: "bg-violet-500/10",
      glow: "bg-violet-500/10",
    },
    {
      title: "Success rate",
      value:
        stats.success_rate === null
          ? "—"
          : `${stats.success_rate}%`,
      description: `${stats.verified_repairs} verified repairs`,
      icon: CircleCheckBig,
      color: "text-emerald-600 dark:text-emerald-400",
      background: "bg-emerald-500/10",
      glow: "bg-emerald-500/10",
    },
    {
      title: "Active jobs",
      value: formatNumber(
        stats.running_repairs + stats.queued_repairs,
      ),
      description: `${stats.running_repairs} running · ${stats.queued_repairs} queued`,
      icon: Activity,
      color: "text-blue-600 dark:text-blue-400",
      background: "bg-blue-500/10",
      glow: "bg-blue-500/10",
    },
    {
      title: "Tokens used",
      value: formatNumber(stats.total_tokens),
      description: "Recorded LLM usage",
      icon: Coins,
      color: "text-pink-600 dark:text-pink-400",
      background: "bg-pink-500/10",
      glow: "bg-pink-500/10",
    },
    {
      title: "Avg. runtime",
      value: formatDuration(
        stats.average_execution_time,
      ),
      description: "Per completed job",
      icon: Timer,
      color: "text-orange-600 dark:text-orange-400",
      background: "bg-orange-500/10",
      glow: "bg-orange-500/10",
    },
  ]

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
      {cards.map((card, index) => {
        const Icon = card.icon

        return (
          <motion.article
            key={card.title}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: 0.3,
              delay: index * 0.05,
            }}
            className="panel group relative overflow-hidden p-5 transition-shadow hover:shadow-md"
          >
            <div
              className={`pointer-events-none absolute -right-8 -top-8 size-28 rounded-full blur-2xl ${card.glow}`}
            />

            <div className="relative flex items-center justify-between gap-2">
              <p className="text-sm font-medium text-muted-foreground">
                {card.title}
              </p>

              <div
                className={`flex size-9 shrink-0 items-center justify-center rounded-xl ${card.background}`}
              >
                <Icon
                  className={`size-[18px] ${card.color}`}
                />
              </div>
            </div>

            <p className="relative mt-5 text-[28px] font-semibold tracking-[-0.045em] tabular-nums">
              {card.value}
            </p>

            <p className="mt-1.5 text-xs text-muted-foreground">
              {card.description}
            </p>
          </motion.article>
        )
      })}
    </div>
  )
}