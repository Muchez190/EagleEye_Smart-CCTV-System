import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"

export default function CamerasPage() {
  return (
    <div className="p-6 grid gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Camera Sources</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="text-sm text-muted-foreground">
            Add a webcam index (0, 1, ...) or RTSP URL. Configure in the Python engine.
          </div>
          <div className="flex items-center gap-2">
            <Input placeholder="0 or rtsp://user:pass@ip:554/stream" className="max-w-xl" />
            <Button disabled variant="secondary" title="Configure via Python UI">
              Add
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
