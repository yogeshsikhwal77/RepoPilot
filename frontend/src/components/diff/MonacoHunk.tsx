import { DiffEditor, loader } from "@monaco-editor/react"
import { useTheme } from "next-themes"

import * as monaco from "monaco-editor"
import EditorWorker from "monaco-editor/editor/editor.worker?worker"

import type { Hunk } from "./patch"

self.MonacoEnvironment = {
  getWorker() {
    return new EditorWorker()
  },
}

loader.config({ monaco })

interface Props {
  hunk: Hunk
  path: string
}

export default function MonacoHunk({ hunk, path }: Props) {
  const { resolvedTheme } = useTheme()

  const height = Math.min(
    600,
    Math.max(
      240,
      Math.max(hunk.before.length, hunk.after.length) * 23 + 60,
    ),
  )

  return (
    <DiffEditor
      height={`${height}px`}
      language={path.endsWith(".py") ? "python" : "plaintext"}
      theme={resolvedTheme === "dark" ? "vs-dark" : "light"}
      original={hunk.before.join("\n")}
      modified={hunk.after.join("\n")}
      loading={
        <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
          Loading code editor...
        </div>
      }
      onMount={(editor) => {
        editor.getOriginalEditor().updateOptions({
          lineNumbers: line =>
            hunk.before.length
              ? String(hunk.oldStart + line - 1)
              : "",
        })

        editor.getModifiedEditor().updateOptions({
          lineNumbers: line =>
            hunk.after.length
              ? String(hunk.newStart + line - 1)
              : "",
        })
      }}
      options={{
        readOnly: true,
        originalEditable: false,
        domReadOnly: true,
        renderSideBySide: true,
        automaticLayout: true,
        ignoreTrimWhitespace: false,
        scrollBeyondLastLine: false,
        renderOverviewRuler: false,
        renderMarginRevertIcon: false,
        renderGutterMenu: false,
        minimap: { enabled: false },
        fontSize: 13,
        lineHeight: 23,
        fontFamily: "Geist Mono Variable, monospace",
        wordWrap: "off",
        contextmenu: false,
        padding: {
          top: 12,
          bottom: 12,
        },
      }}
    />
  )
}