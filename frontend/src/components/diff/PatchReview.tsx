import { lazy, Suspense, useMemo, useState } from "react"

import {
  FileCode2,
  Download,
  Copy,
  Columns2,
  CodeXml,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
} from "lucide-react"

import { toast } from "sonner"

import { parsePatch } from "./patch"

const MonacoHunk = lazy(() => import("./MonacoHunk"))

interface Props {
  patch: string
  onDownload: () => void
}

export function PatchReview({ patch, onDownload }: Props) {
  const [fileIndex, setFileIndex] = useState(0)
  const [hunkIndex, setHunkIndex] = useState(0)
  const [mode, setMode] = useState<"split" | "raw">("split")

  const files = useMemo(() => {
    try {
      return parsePatch(patch)
    } catch {
      return []
    }
  }, [patch])

  const file = files[fileIndex]
  const hunk = file?.hunks[hunkIndex]

  const totals = files
    .flatMap(item => item.hunks)
    .reduce(
      (total, item) => ({
        added: total.added + item.added,
        removed: total.removed + item.removed,
      }),
      { added: 0, removed: 0 },
    )

  async function copyPatch() {
    try {
      await navigator.clipboard.writeText(patch)
      toast.success("Patch copied")
    } catch {
      toast.error("Unable to copy patch")
    }
  }

  return (
    <section className="panel min-w-0 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b p-6">
        <div className="flex items-center gap-3">
          <div className="flex size-11 items-center justify-center rounded-xl bg-emerald-500/10">
            <ShieldCheck className="size-6 text-emerald-500" />
          </div>

          <div>
            <h2 className="section-heading">Verified patch</h2>

            <p className="section-description">
              {files.length
                ? `${files.length} changed file(s)`
                : "Unified diff available"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {files.length > 0 && (
            <>
              <span className="rounded-lg bg-emerald-500/10 px-2.5 py-1.5 font-mono text-xs text-emerald-600 dark:text-emerald-400">
                +{totals.added}
              </span>

              <span className="rounded-lg bg-red-500/10 px-2.5 py-1.5 font-mono text-xs text-red-600 dark:text-red-400">
                -{totals.removed}
              </span>
            </>
          )}

          <button
            onClick={copyPatch}
            className="secondary-button"
          >
            <Copy className="size-4" />
            Copy
          </button>

          <button
            onClick={onDownload}
            className="primary-button"
          >
            <Download className="size-4" />
            Download patch
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-b bg-muted/30 px-5 py-3">
        <span className="text-xs text-muted-foreground">
          Read-only code review
        </span>

        <div className="flex gap-1 rounded-lg border bg-background p-1">
          <button
            disabled={!hunk}
            aria-pressed={mode === "split" && Boolean(hunk)}
            onClick={() => setMode("split")}
            className={`flex items-center gap-2 rounded-md px-3 py-1.5 text-xs font-medium ${
              mode === "split" && hunk
                ? "bg-accent text-accent-foreground"
                : "text-muted-foreground"
            }`}
          >
            <Columns2 className="size-4" />
            Split
          </button>

          <button
            aria-pressed={mode === "raw" || !hunk}
            onClick={() => setMode("raw")}
            className={`flex items-center gap-2 rounded-md px-3 py-1.5 text-xs font-medium ${
              mode === "raw" || !hunk
                ? "bg-accent text-accent-foreground"
                : "text-muted-foreground"
            }`}
          >
            <CodeXml className="size-4" />
            Raw diff
          </button>
        </div>
      </div>

      {mode === "split" && file && hunk ? (
        <div className="grid min-w-0 lg:grid-cols-[220px_minmax(0,1fr)]">
          <aside className="border-b bg-muted/20 p-3 lg:border-b-0 lg:border-r">
            <p className="px-2 py-2 text-[10px] font-semibold tracking-widest text-muted-foreground">
              CHANGED FILES
            </p>

            {files.map((item, index) => (
              <button
                key={`${item.path}-${index}`}
                title={item.path}
                onClick={() => {
                  setFileIndex(index)
                  setHunkIndex(0)
                }}
                className={`mb-1 flex w-full items-center gap-2 rounded-lg px-3 py-3 text-left text-xs transition-colors ${
                  index === fileIndex
                    ? "bg-violet-500/10 text-violet-600 dark:text-violet-400"
                    : "hover:bg-muted"
                }`}
              >
                <FileCode2 className="size-4 shrink-0" />

                <span className="flex-1 truncate font-medium">
                  {item.path}
                </span>

                <span className="text-muted-foreground">
                  {item.hunks.length}
                </span>
              </button>
            ))}
          </aside>

          <div className="min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b p-4">
              <div className="min-w-0">
                <p className="break-all text-sm font-semibold">
                  {file.path}
                </p>

                <p className="mt-1 text-xs text-muted-foreground">
                  Changed section {hunkIndex + 1} of {file.hunks.length}
                </p>
              </div>

              <div className="flex gap-2">
                <button
                  aria-label="Previous change"
                  className="secondary-button"
                  disabled={hunkIndex === 0}
                  onClick={() => setHunkIndex(i => i - 1)}
                >
                  <ChevronLeft className="size-4" />
                </button>

                <button
                  aria-label="Next change"
                  className="secondary-button"
                  disabled={hunkIndex === file.hunks.length - 1}
                  onClick={() => setHunkIndex(i => i + 1)}
                >
                  <ChevronRight className="size-4" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 border-b text-xs font-medium">
              <div className="border-r bg-red-500/5 px-4 py-3 text-red-600 dark:text-red-400">
                Original
              </div>

              <div className="bg-emerald-500/5 px-4 py-3 text-emerald-600 dark:text-emerald-400">
                Proposed
              </div>
            </div>

            <Suspense
              fallback={
                <div className="h-64 animate-pulse bg-muted/30" />
              }
            >
              <MonacoHunk
                key={`${fileIndex}-${hunkIndex}`}
                hunk={hunk}
                path={file.path}
              />
            </Suspense>

            <div className="flex flex-wrap justify-between gap-3 border-t px-4 py-3 font-mono text-[11px] text-muted-foreground">
              <span>{hunk.header}</span>

              <span>
                {hunk.noFinalNewline
                  ? "No-final-newline marker present"
                  : "Source excerpt"}
              </span>
            </div>
          </div>
        </div>
      ) : (
        <>
          {!files.length && (
            <p className="border-b p-4 text-xs text-muted-foreground">
              Split preview is unavailable for this patch format.
              The original unified diff is shown below.
            </p>
          )}

          <pre className="max-h-[600px] overflow-auto bg-muted/20 py-4 font-mono text-xs leading-6">
            {patch.split("\n").map((line, index) => (
              <span
                key={index}
                className={`block min-w-max px-5 ${
                  line.startsWith("+++") ||
                  line.startsWith("---")
                    ? "font-semibold"
                    : line.startsWith("+")
                      ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                      : line.startsWith("-")
                        ? "bg-red-500/10 text-red-600 dark:text-red-400"
                        : line.startsWith("@@")
                          ? "bg-blue-500/10 text-blue-600 dark:text-blue-400"
                          : "text-muted-foreground"
                }`}
              >
                {line || " "}
              </span>
            ))}
          </pre>
        </>
      )}

      <div className="border-t bg-emerald-500/5 px-5 py-3 text-xs text-emerald-700 dark:text-emerald-400">
        <ShieldCheck className="mr-2 inline size-4" />
        Verified candidate. Original repository unchanged.
      </div>
    </section>
  )
}