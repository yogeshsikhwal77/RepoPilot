import { useState } from "react"

import {
  FolderOpen,
  GitBranch,
  ShieldCheck,
  Sparkles,
  LoaderCircle,
  Container,
} from "lucide-react"

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"

import { useNavigate } from "react-router-dom"
import { toast } from "sonner"

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

import {
  pickFolder,
  type LocalFolder,
  createRepair,
  getRepositories,
  getApiError,
} from "@/api/client"

interface Props {
  open: boolean
  onOpenChange: (value: boolean) => void
}

export function NewRepair({
  open,
  onOpenChange,
}: Props) {
  const [repo, setRepo] = useState("")
  const [issue, setIssue] = useState("")

  const [folder, setFolder] = useState<LocalFolder | null>(null)
  const picker = useMutation({
    mutationFn: pickFolder,
    onSuccess: (selection) => {
      if (selection) {
        setFolder(selection)
        setRepo("@local/")
      }
    },
    onError: (error) => toast.error(getApiError(error)),
  })

  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const repositories = useQuery({
    queryKey: ["repositories"],
    queryFn: getRepositories,
    enabled: open,
  })

  const mutation = useMutation({
    mutationFn: createRepair,

    onSuccess: (job) => {
      toast.success("Repair submitted successfully")

      void queryClient.invalidateQueries({
        queryKey: ["repairs"],
      })

      void queryClient.invalidateQueries({
        queryKey: ["stats"],
      })

      setIssue("")
      setRepo("")
      setFolder(null)
      onOpenChange(false)

      navigate(`/repairs/${job.id}`)
    },

    onError: (error) => {
      toast.error(getApiError(error))
    },
  })

  const available = repositories.data?.filter(
    (item) => item.available,
  ) ?? []

  const selectedRepo = repo
  const local = selectedRepo === "@local/" ? folder : null
  const busy = mutation.isPending || picker.isPending

  const valid =
    (local || available.some((item) => item.name === selectedRepo)) &&
    issue.trim().length >= 5 &&
    !busy

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        if (!busy) {
          onOpenChange(value)
        }
      }}
    >
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded-2xl sm:max-w-[580px]">
        <DialogHeader>
          <div className="mb-3 flex size-12 items-center justify-center rounded-2xl bg-violet-500/10">
            <Sparkles className="size-6 text-violet-500" />
          </div>

          <DialogTitle className="text-xl">
            New repair
          </DialogTitle>

          <DialogDescription>
            Describe a bug and let RepoPilot generate and verify
            a candidate patch.
          </DialogDescription>
        </DialogHeader>

        <form
          className="mt-2 space-y-5"
          onSubmit={(event) => {
            event.preventDefault()

            if (!valid) return

            mutation.mutate({
              repo_name: local?.name ?? selectedRepo,
              folder_token: local?.token,
              issue: issue.trim(),
            })
          }}
        >
          <div className="space-y-2">
            <label
              htmlFor="repository"
              className="flex items-center gap-2 text-sm font-medium"
            >
              <GitBranch className="size-4 text-violet-500" />
              Repository
            </label>

            <div className="flex flex-col gap-2 sm:flex-row">
              <select
                id="repository"
                className="field min-w-0 sm:flex-1"
                value={selectedRepo}
                onChange={(event) => setRepo(event.target.value)}
                disabled={busy}
              >
                <option value="">Select a project</option>
                {folder && <option value="@local/">{folder.name} (local)</option>}
                {available.filter(item => item.name !== "demo_repo").map(item => (
                  <option key={item.name} value={item.name}>{item.name}</option>
                ))}
                {available.some(item => item.name === "demo_repo") && (
                  <option value="demo_repo">Demo · demo_repo</option>
                )}
              </select>
              <button type="button" className="secondary-button shrink-0"
                disabled={busy} onClick={() => picker.mutate()}>
                {picker.isPending
                  ? <LoaderCircle className="size-4 animate-spin" />
                  : <FolderOpen className="size-4" />}
                {picker.isPending ? "Choosing…" : "Browse folder"}
              </button>
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {local ? "Local folder selected for 30 minutes. No files are changed."
                : "Select a workspace or browse for a trusted Python project with pytest tests."}
            </p>

            {repositories.isError && (
              <p className="text-xs text-red-500">
                {getApiError(repositories.error)}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label htmlFor="issue" className="text-sm font-medium">
                Issue description
              </label>

              <span className="text-xs text-muted-foreground">
                {issue.length}/10000
              </span>
            </div>

            <textarea
              id="issue"
              className="field min-h-36 resize-y leading-relaxed"
              placeholder="Describe the problem, expected behavior and any constraints..."
              value={issue}
              maxLength={10000}
              disabled={mutation.isPending}
              onChange={(event) => setIssue(event.target.value)}
            />
          </div>

          <div className="space-y-3 rounded-xl border bg-muted/40 p-4">
            <div className="flex items-center gap-2 text-xs">
              <Container className="size-4 text-blue-500" />
              Docker-isolated test execution
            </div>

            <div className="flex items-center gap-2 text-xs">
              <ShieldCheck className="size-4 text-emerald-500" />
              Original repository remains unchanged
            </div>

            <p className="text-xs leading-relaxed text-muted-foreground">
              Selected source code and issue details are sent to
              your configured LLM provider.
            </p>
          </div>

          <div className="flex justify-end gap-3 border-t pt-5">
            <button
              type="button"
              className="secondary-button"
              disabled={busy}
              onClick={() => onOpenChange(false)}
            >
              Cancel
            </button>

            <button
              type="submit"
              className="primary-button"
              disabled={!valid}
            >
              {mutation.isPending ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Sparkles className="size-4" />
              )}

              {mutation.isPending
                ? "Submitting..."
                : "Start repair"}
            </button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  )
}