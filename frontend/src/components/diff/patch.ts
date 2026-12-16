export interface Hunk {
  header: string
  oldStart: number
  newStart: number
  before: string[]
  after: string[]
  added: number
  removed: number
  noFinalNewline: boolean
}

export interface ChangedFile {
  path: string
  hunks: Hunk[]
}

export function parsePatch(patch: string): ChangedFile[] {
  const lines = patch
    .split("\n")
    .map(line => line.replace(/\r$/, ""))

  const files: ChangedFile[] = []

  let file: ChangedFile | undefined
  let i = 0

  while (i < lines.length) {
    const line = lines[i]!

    if (
      line.startsWith("--- ") &&
      lines[i + 1]?.startsWith("+++ ")
    ) {
      const oldPath = line.slice(4).split("\t")[0]!
      const newPath = lines[i + 1]!.slice(4).split("\t")[0]!

      file = {
        path: (
          newPath === "/dev/null" ? oldPath : newPath
        ).replace(/^[ab]\//, ""),
        hunks: [],
      }

      files.push(file)
      i += 2
      continue
    }

    const match =
      /^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@/.exec(line)

    if (!match) {
      if (
        !line ||
        line.startsWith("diff --git ") ||
        line.startsWith("index ")
      ) {
        i++
        continue
      }

      throw new Error("Unsupported patch format")
    }

    if (!file) {
      throw new Error("Missing file header")
    }

    const oldCount = Number(match[2] ?? 1)
    const newCount = Number(match[4] ?? 1)

    const hunk: Hunk = {
      header: line,
      oldStart: Number(match[1]),
      newStart: Number(match[3]),
      before: [],
      after: [],
      added: 0,
      removed: 0,
      noFinalNewline: false,
    }

    i++

    while (i < lines.length) {
      const row = lines[i]!

      if (row === "\\ No newline at end of file") {
        hunk.noFinalNewline = true
        i++
        continue
      }

      if (
        hunk.before.length === oldCount &&
        hunk.after.length === newCount
      ) {
        break
      }

      if (row.startsWith(" ")) {
        hunk.before.push(row.slice(1))
        hunk.after.push(row.slice(1))
      } else if (row.startsWith("-")) {
        hunk.before.push(row.slice(1))
        hunk.removed++
      } else if (row.startsWith("+")) {
        hunk.after.push(row.slice(1))
        hunk.added++
      } else {
        throw new Error("Invalid hunk content")
      }

      if (
        hunk.before.length > oldCount ||
        hunk.after.length > newCount
      ) {
        throw new Error("Invalid hunk length")
      }

      i++
    }

    if (
      hunk.before.length !== oldCount ||
      hunk.after.length !== newCount
    ) {
      throw new Error("Incomplete hunk")
    }

    file.hunks.push(hunk)
  }

  if (!files.length || files.some(f => !f.hunks.length)) {
    throw new Error("No supported text hunks")
  }

  return files
}