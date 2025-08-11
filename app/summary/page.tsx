import { EventSummarizer } from "@/components/event-summarizer"

export default function SummaryPage() {
  return (
    <div className="p-6 grid gap-4">
      <div className="space-y-2">
        <h1 className="text-lg font-semibold neon-text">Daily Behavior Summary</h1>
        <p className="text-sm text-muted-foreground">
          Generate a human-readable summary of today’s alerts. Paste events from the engine or use your own data, then
          select DeepSeek and paste your API key to summarize.
        </p>
      </div>

      <EventSummarizer />

      <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted">
        <iframe
          src="http://127.0.0.1:7860"
          title="Eagle Eye Engine – Daily Summary"
          className="w-full h-full"
          sandbox="allow-scripts allow-forms allow-same-origin"
        />
      </div>
    </div>
  )
}
