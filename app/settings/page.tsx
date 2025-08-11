import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"

export default function SettingsPage() {
  return (
    <div className="p-6 grid gap-4">
      <Card>
        <CardHeader>
          <CardTitle>Processing Settings (CPU)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between">
            <Label htmlFor="pose">Enable Pose Estimation</Label>
            <Switch id="pose" defaultChecked />
          </div>
          <div className="flex items-center justify-between">
            <Label htmlFor="heuristics">Heuristic Action Rules</Label>
            <Switch id="heuristics" defaultChecked />
          </div>
          <div className="text-xs text-muted-foreground">
            Configure runtime options in the Python UI for production. This UI is for preview.
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
