import { Monitor, Moon, Sun } from "lucide-react"
import { useTheme } from "next-themes"

import { Button } from "@/components/ui/button"

export function ThemeToggle() {
  const { theme, setTheme } = useTheme()

  const themes = [
    { value: "light", icon: Sun, label: "Light" },
    { value: "dark", icon: Moon, label: "Dark" },
    { value: "system", icon: Monitor, label: "System" },
  ]

  return (
    <div
      className="flex items-center gap-1 rounded-lg border bg-muted/50 p-1"
      role="group"
      aria-label="Appearance"
    >
      {themes.map(({ value, icon: Icon, label }) => (
        <Button
          key={value}
          variant="ghost"
          size="icon"
          title={label}
          aria-label={label}
          aria-pressed={theme === value}
          onClick={() => setTheme(value)}
          className={`size-8 rounded-md ${
            theme === value
              ? "bg-background text-violet-500 shadow-sm"
              : "text-muted-foreground"
          }`}
        >
          <Icon className="size-4" />
        </Button>
      ))}
    </div>
  )
}