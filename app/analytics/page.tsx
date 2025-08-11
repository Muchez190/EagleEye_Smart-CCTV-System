export default function AnalyticsPage() {
  return (
    <div className="p-6 grid gap-4">
      <div className="space-y-2">
        <h1 className="text-lg font-semibold neon-text">Activity Heatmap</h1>
        <p className="text-sm text-muted-foreground">
          See when and where activities occur most often. Heatmap and charts are generated in the engine.
        </p>
      </div>
      <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted">
        <iframe
          src="http://127.0.0.1:7860"
          title="Eagle Eye Engine – Analytics"
          className="w-full h-full"
          sandbox="allow-scripts allow-scripts allow-forms allow-same-origin"
        />
      </div>
    </div>
  )
}
