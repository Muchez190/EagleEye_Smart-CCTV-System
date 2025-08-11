"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { Loader2, Sparkles } from 'lucide-react'

type AlertItem = {
  id?: string
  label: string
  type: "fighting" | "sleeping" | "trespassing" | "loitering" | "distress" | "tampering" | "watchlist" | "unknown"
  confidence?: number
  camera?: string
  at?: string
  threat?: number
  level?: "normal" | "caution" | "danger"
}

export function EventSummarizer() {
  const [provider, setProvider] = useState<"deepseek" | "openai">("deepseek")
  const [model, setModel] = useState<string>("deepseek-chat")
  const [apiKey, setApiKey] = useState<string>("")
  const [eventsText, setEventsText] = useState<string>("")
  const [summary, setSummary] = useState<string>("")
  const [pending, setPending] = useState<boolean>(false)
  const [error, setError] = useState<string>("")

  function loadSample() {
    const sample: AlertItem[] = [
      { label: "🚨 Fighting detected", type: "fighting", camera: "Corridor A", at: new Date().toISOString(), threat: 92, level: "danger" },
      { label: "😴 Sleeping detected", type: "sleeping", camera: "Classroom 3A", at: new Date().toISOString(), threat: 48, level: "caution" },
      { label: "🚧 Trespassing detected", type: "trespassing", camera: "Gate East", at: new Date().toISOString(), threat: 78, level: "danger" },
      { label: "⏳ Loitering detected", type: "loitering", camera: "Dorm South", at: new Date().toISOString(), threat: 58, level: "caution" },
    ]
    setEventsText(JSON.stringify(sample, null, 2))
  }

  async function onSummarize() {
    setError("")
    setSummary("")
    setPending(true)
    try {
      let events: AlertItem[] = []
      try {
        events = eventsText?.trim() ? JSON.parse(eventsText) : []
        if (!Array.isArray(events)) throw new Error("Events must be a JSON array.")
      } catch (e: any) {
        throw new Error(`Invalid events JSON: ${e?.message || String(e)}`)
      }
      if (!apiKey.trim()) {
        throw new Error("Please provide your API key.")
      }
      const res = await fetch("/api/summary/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider, model, apiKey, events }),
      })
      const json = await res.json()
      if (!res.ok) {
        throw new Error(json?.error || "Summarization failed")
      }
      setSummary(json.summary || "")
    } catch (e: any) {
      setError(e?.message || String(e))
    } finally {
      setPending(false)
    }
  }

  return (
    <Card className="neon-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-cyan-300" />
          LLM Event Summarizer
        </CardTitle>
        <CardDescription>Summarize today’s alerts using your own LLM API (DeepSeek supported).</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-3 md:grid-cols-3">
          <div className="space-y-2">
            <Label>Provider</Label>
            <Select value={provider} onValueChange={(v: "deepseek" | "openai") => setProvider(v)}>
              <SelectTrigger className="hover:neon-ring">
                <SelectValue placeholder="Choose provider" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="deepseek">DeepSeek (OpenAI-compatible)</SelectItem>
                <SelectItem value="openai">OpenAI</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label>Model</Label>
            <Input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder={provider === "deepseek" ? "deepseek-chat or deepseek-reasoner" : "gpt-4o or gpt-4o-mini"}
              className="hover:neon-ring"
            />
          </div>
          <div className="space-y-2">
            <Label>API Key</Label>
            <Input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder={provider === "deepseek" ? "sk-deepseek-..." : "sk-..."}
              className="hover:neon-ring"
            />
            <div className="text-[11px] text-muted-foreground">
              Key stays local during preview. For production, use server env vars.
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <Label>Events JSON</Label>
            <Button type="button" variant="secondary" size="sm" onClick={loadSample} className="hover:neon-ring">
              Load sample
            </Button>
          </div>
          <Textarea
            value={eventsText}
            onChange={(e) => setEventsText(e.target.value)}
            placeholder='Paste an array of alerts like: [{"label":"🚨 Fighting detected","type":"fighting","camera":"Corridor A","threat":92,"level":"danger"}]'
            rows={8}
            className="font-mono text-xs hover:neon-ring"
          />
        </div>

        <div className="flex items-center gap-2">
          <Button onClick={onSummarize} disabled={pending} className="hover:neon-ring">
            {pending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Sparkles className="mr-2 h-4 w-4" />}
            {pending ? "Summarizing..." : "Summarize"}
          </Button>
          {error ? <div className="text-xs text-red-400">{error}</div> : null}
        </div>

        {summary ? (
          <div className="rounded-md border p-3 bg-background/60 neon-glow-soft">
            <div className="text-xs uppercase tracking-wide text-muted-foreground mb-1">Summary</div>
            <div className="whitespace-pre-wrap text-sm">{summary}</div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  )
}
