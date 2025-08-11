"use client"

import { useEffect, useState } from "react"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

type AlertItem = {
  id: string
  label: string
  type: "fighting" | "sleeping" | "trespassing" | "loitering" | "distress" | "unknown"
  confidence: number
  camera: string
  at: string // ISO
  threat: number
  level: "normal" | "caution" | "danger"
}

export function AlertFeed({ source }: { source: null | AsyncGenerator<AlertItem> }) {
  const [items, setItems] = useState<AlertItem[]>([])
  useEffect(() => {
    let cancelled = false
    async function run() {
      if (!source) return
      for await (const a of source) {
        if (cancelled) break
        setItems((prev) => [a, ...prev].slice(0, 20))
      }
    }
    run()
    return () => {
      cancelled = true
    }
  }, [source])

  if (items.length === 0) {
    return <div className="text-sm text-muted-foreground">No alerts yet.</div>
  }

  return (
    <div className="space-y-2">
      {items.map((a) => (
        <div
          key={a.id}
          className={cn(
            "flex flex-col gap-1 rounded border px-3 py-2 bg-background/50",
            a.level === "danger" && "border-red-500/40",
            a.level === "caution" && "border-amber-500/40",
            a.level === "normal" && "border-emerald-500/30"
          )}
        >
          <div className="flex items-center justify-between">
            <div className="space-y-0.5">
              <div className="text-sm font-medium">{a.label}</div>
              <div className="text-xs text-muted-foreground">
                {new Date(a.at).toLocaleString()} • {a.camera} • {a.confidence.toFixed(2)}
              </div>
            </div>
            <Badge
              variant="outline"
              className={cn(
                "min-w-24 justify-center",
                a.level === "danger" && "bg-red-50/10 text-red-400 border-red-400/40",
                a.level === "caution" && "bg-amber-50/10 text-amber-300 border-amber-300/40",
                a.level === "normal" && "bg-emerald-50/10 text-emerald-300 border-emerald-300/40"
              )}
            >
              <span className="mr-1" aria-hidden>
                {a.level === "danger" ? "🔴" : a.level === "caution" ? "🟡" : "🟢"}
              </span>
              {a.level}
            </Badge>
          </div>
          {/* Threat bar */}
          <div className="h-2 w-full rounded bg-muted overflow-hidden">
            <div
              className={cn(
                "h-2 transition-all duration-500",
                a.level === "danger" && "bg-red-500",
                a.level === "caution" && "bg-amber-400",
                a.level === "normal" && "bg-emerald-500"
              )}
              style={{ width: `${Math.min(100, Math.max(0, a.threat))}%` }}
              aria-valuenow={a.threat}
              aria-valuemin={0}
              aria-valuemax={100}
              role="progressbar"
            />
          </div>
          <div className="text-[10px] text-muted-foreground text-right">{`${Math.round(a.threat)}%`}</div>
        </div>
      ))}
    </div>
  )
}
