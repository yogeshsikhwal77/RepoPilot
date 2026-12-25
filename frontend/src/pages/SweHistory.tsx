import rows from "./sweV3.json"

export default function SweHistory() {
  return (
    <div className="space-y-5">
      {["Development", "Held-out"].map((group) => {
        const tasks = rows.filter(
          (r) => r.group === group,
        )

        return (
          <section
            key={group}
            className="panel overflow-hidden"
          >
            <div className="p-5">
              <h2 className="section-heading">
                {group} · V3
              </h2>

              <p className="section-description">
                {
                  tasks.filter(
                    (r) => r.status === "Resolved",
                  ).length
                }
                /{tasks.length} resolved
                {" · "}
                {
                  tasks.filter(
                    (r) => r.patch,
                  ).length
                } patches
              </p>
            </div>

            {tasks.map((r) => (
              <details
                key={r.id}
                className="border-t"
              >
                <summary className="cursor-pointer p-4 hover:bg-muted/40">
                  <span className="break-all text-sm font-medium">
                    {r.id}
                  </span>

                  <span
                    className={
                      "ml-3 text-xs font-semibold " +
                      (
                        r.status === "Resolved"
                          ? "text-emerald-600"
                          : r.patch
                            ? "text-rose-500"
                            : "text-muted-foreground"
                      )
                    }
                  >
                    {r.status}
                  </span>

                  <p className="mt-1 truncate text-sm text-muted-foreground">
                    {r.issue.split("\n")[0]}
                  </p>
                </summary>

                <div className="space-y-4 px-5 pb-5 text-sm">
                  <p className="whitespace-pre-wrap break-words">
                    {r.issue}
                  </p>

                  {r.patch ? (
                    <>
                      <p>
                        {r.tokens?.toLocaleString()} tokens
                        {" · "}
                        {r.seconds}s generation
                      </p>

                      <pre className="max-h-96 overflow-auto rounded-xl border bg-muted/30 py-3 text-xs leading-5">
                        {r.patch.split("\n").map(
                          (line, i) => (
                            <span
                              key={i}
                              className={
                                "block min-h-5 w-max min-w-full px-3 " +
                                (
                                  line.startsWith("+")
                                    ? "bg-emerald-500/15"
                                    : line.startsWith("-")
                                      ? "bg-rose-500/15"
                                      : ""
                                )
                              }
                            >
                              {line}
                            </span>
                          ),
                        )}
                      </pre>
                    </>
                  ) : (
                    <p>
                      No patch submitted. Counts as unresolved.
                    </p>
                  )}
                </div>
              </details>
            ))}
          </section>
        )
      })}
    </div>
  )
}