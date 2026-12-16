import { GitPullRequest } from "lucide-react"

import { ThemeToggle } from "@/components/shared/ThemeToggle"
import { Button } from "@/components/ui/button"

export default function App() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="flex h-16 items-center justify-between border-b px-6">
        <div className="flex items-center gap-3">
          <div className="flex size-9 items-center justify-center rounded-xl bg-violet-600 text-white">
            <GitPullRequest className="size-5" />
          </div>

          <span className="text-lg font-semibold tracking-tight">
            RepoPilot
          </span>
        </div>

        <ThemeToggle />
      </header>

      <main className="mx-auto max-w-5xl px-6 py-16">
        <p className="mb-3 text-sm font-medium text-violet-500">
          Developer workspace
        </p>

        <h1 className="text-4xl font-semibold tracking-tight">
          Repository repairs
        </h1>

        <p className="mt-3 text-muted-foreground">
          Generate, test and verify code changes with AI agents.
        </p>

        <div className="mt-8 rounded-xl border bg-card p-6 text-card-foreground">
          <h2 className="text-lg font-semibold">
            Appearance preview
          </h2>

          <p className="mt-2 text-sm text-muted-foreground">
            Switch between light, dark and system themes using
            the controls above.
          </p>

          <Button
            className="mt-5 bg-violet-600 text-white hover:bg-violet-700"
            disabled
          >
            New repair
          </Button>
        </div>
      </main>
    </div>
  )
}