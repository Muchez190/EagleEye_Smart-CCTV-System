export default function TimelinePage() {
  return (
    <div className="p-6 grid gap-4">
      <div className="space-y-2">
        <h1 className="text-lg font-semibold neon-text">Timeline Playback</h1>
        <p className="text-sm text-muted-foreground">
          Review event-based clips saved around alerts (10s before and after). Use the embedded engine tabs to browse and play clips.
        </p>
      </div>
      <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted">
        <iframe
          src="http://127.0.0.1:7860"
          title="Eagle Eye Engine – Clips"
          className="w-full h-full"
          sandbox="allow-scripts allow-forms allow-same-origin"
        />
      </div>
    </div>
  )
}
