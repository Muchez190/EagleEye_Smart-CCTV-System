export default function TrainingPage() {
  return (
    <div className="p-6 grid gap-4">
      <div className="space-y-2">
        <h1 className="text-lg font-semibold neon-text">Training Assistant</h1>
        <p className="text-sm text-muted-foreground">
          Upload videos and label them (e.g., “bullying”, “sleeping”). The engine stores them for later fine-tuning.
        </p>
      </div>
      <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted">
        <iframe
          src="http://127.0.0.1:7860"
          title="Eagle Eye Engine – Training"
          className="w-full h-full"
          sandbox="allow-scripts allow-forms allow-same-origin"
        />
      </div>
    </div>
  )
}
