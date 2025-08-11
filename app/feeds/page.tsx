export default function FeedsPage() {
  return (
    <div className="p-6 grid gap-4">
      <div className="space-y-2">
        <h1 className="text-lg font-semibold neon-text">Multi Feeds</h1>
        <p className="text-sm text-muted-foreground">
          Run multiple live feeds concurrently. Use the "Multi-Feed" tab inside the engine UI to start up to 4 cameras at once.
        </p>
      </div>
      <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted">
        <iframe
          src="http://127.0.0.1:7860"
          title="Eagle Eye Engine – Multi Feeds"
          className="w-full h-full"
          sandbox="allow-scripts allow-forms allow-same-origin"
        />
      </div>
    </div>
  )
}
