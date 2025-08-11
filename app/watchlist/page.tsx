export default function WatchlistPage() {
  return (
    <div className="p-6 grid gap-4">
      <div className="space-y-2">
        <h1 className="text-lg font-semibold neon-text">Missing Student Watchlist</h1>
        <p className="text-sm text-muted-foreground">
          Upload ID photos with a name. The engine will notify when a watchlist face appears. Runs offline on CPU.
        </p>
      </div>
      <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted">
        <iframe
          src="http://127.0.0.1:7860"
          title="Eagle Eye Engine – Watchlist"
          className="w-full h-full"
          sandbox="allow-scripts allow-forms allow-same-origin"
        />
      </div>
    </div>
  )
}
