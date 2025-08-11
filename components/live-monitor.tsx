"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { motion } from "framer-motion"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { AlertOctagon, Camera, PlugZap, RefreshCcw, Sparkles } from 'lucide-react'
import { AlertFeed } from "./recent-alerts"
import { demoAlertsGenerator } from "@/lib/alerts-demo"

type Health = { ok: boolean; backendUrl?: string }

const DET_MODELS = [
  { id: "yolov8n.pt", label: "YOLOv8n (fastest CPU)" },
  { id: "yolov8s.pt", label: "YOLOv8s (balanced)" },
  { id: "yolov10n.pt", label: "YOLOv10n (latest, may be heavier)" },
]
const POSE_MODELS = [
  { id: "yolov8n-pose.pt", label: "YOLOv8n-pose (fastest CPU)" },
  { id: "yolov8s-pose.pt", label: "YOLOv8s-pose (balanced)" },
]

export function LiveMonitor() {
  const [backendUrl, setBackendUrl] = useState<string>("http://127.0.0.1:7860")
  const [health, setHealth] = useState<Health>({ ok: false })
  const [checking, setChecking] = useState(false)
  const [useDemo, setUseDemo] = useState(true)

  const [detModel, setDetModel] = useState<string>(DET_MODELS[0].id)
  const [poseModel, setPoseModel] = useState<string>(POSE_MODELS[0].id)

  const iframeRef = useRef<HTMLIFrameElement>(null)
  const demo = useMemo(() => demoAlertsGenerator(), [])

  async function ping() {
    setChecking(true)
    try {
      // Best-effort reachability check
      await fetch(backendUrl, { method: "GET", mode: "no-cors" as RequestMode })
      setHealth({ ok: true, backendUrl })
      setUseDemo(false)
    } catch {
      setHealth({ ok: false })
      setUseDemo(true)
    } finally {
      setChecking(false)
    }
  }

  useEffect(() => {
    // Attempt auto-connect once
    ping()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="p-4 md:p-6 grid gap-4 md:gap-6 grid-cols-1 xl:grid-cols-12">
      <motion.div
        className="xl:col-span-8 space-y-4"
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ type: "spring", stiffness: 100, damping: 18 }}
      >
        <Card className="overflow-hidden neon-card">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Camera className="h-4 w-4 text-cyan-300" />
                <span className="neon-text">Live Monitor</span>
              </CardTitle>
              <CardDescription>Live video with AI overlays, alerts, and neon UI.</CardDescription>
            </div>
            <motion.div
              animate={{ opacity: [0.6, 1, 0.6] }}
              transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
              className="flex items-center gap-2"
            >
              {health.ok ? (
                <Badge variant="outline" className="border-emerald-500 text-emerald-400 shadow-[0_0_20px_rgba(16,185,129,0.35)]">
                  Connected
                </Badge>
              ) : (
                <Badge variant="outline" className="border-amber-500 text-amber-400 shadow-[0_0_20px_rgba(245,158,11,0.35)]">
                  Demo mode
                </Badge>
              )}
            </motion.div>
          </CardHeader>
          <CardContent className="pt-0 space-y-3">
            <div className="flex flex-wrap items-center gap-2 py-3">
              <Input
                value={backendUrl}
                onChange={(e) => setBackendUrl(e.target.value)}
                placeholder="http://127.0.0.1:7860"
                aria-label="Backend URL"
                className="max-w-[260px]"
              />
              <Button onClick={ping} disabled={checking} variant="secondary" className="hover:neon-ring">
                <RefreshCcw className="mr-2 h-4 w-4" />
                {checking ? "Checking..." : "Check"}
              </Button>

              <div className="w-px h-6 bg-border mx-2" />

              {/* Model selectors are reflected in the engine UI when you start or change models there. */}
              <Select value={detModel} onValueChange={setDetModel}>
                <SelectTrigger className="w-[220px] hover:neon-ring">
                  <SelectValue placeholder="Detection Model" />
                </SelectTrigger>
                <SelectContent>
                  {DET_MODELS.map((m) => (
                    <SelectItem key={m.id} value={m.id}>
                      {m.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={poseModel} onValueChange={setPoseModel}>
                <SelectTrigger className="w-[220px] hover:neon-ring">
                  <SelectValue placeholder="Pose Model" />
                </SelectTrigger>
                <SelectContent>
                  {POSE_MODELS.map((m) => (
                    <SelectItem key={m.id} value={m.id}>
                      {m.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Button
                variant="outline"
                className="ml-auto hover:neon-ring"
                onClick={() => alert(instructions(detModel, poseModel))}
              >
                <Sparkles className="mr-2 h-4 w-4" />
                Start Engine
              </Button>
            </div>

            <div className="aspect-video w-full border rounded-md overflow-hidden bg-muted relative neon-frame">
              {useDemo ? (
                <AnimatedBanner text={"🚨 DEMO: FIGHTING DETECTED (0.91) – Corridor A"} color="red" />
              ) : null}
              {useDemo ? (
                <DemoLiveVideo />
              ) : (
                <iframe
                  ref={iframeRef}
                  src={backendUrl}
                  title="Eagle Eye Engine (Gradio)"
                  className="w-full h-full"
                  sandbox="allow-scripts allow-forms allow-same-origin"
                />
              )}
            </div>
          </CardContent>
        </Card>
      </motion.div>

      <motion.div
        className="xl:col-span-4 space-y-4"
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ type: "spring", stiffness: 100, damping: 18, delay: 0.05 }}
      >
        <Card className="neon-card">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2">
              <PlugZap className="h-4 w-4 text-cyan-300" />
              Connection
            </CardTitle>
            <CardDescription>Connect to local Gradio backend</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="text-muted-foreground">
              1. Run the Python engine locally (CPU-only). 2. Use the dropdowns in the engine to switch models or enable learning.
            </div>
            <div className="rounded-md bg-muted p-3 text-xs space-y-2 neon-glow-soft">
              <div className="font-mono">python scripts/eagle_eye_backend.py</div>
              <div>Open: {backendUrl}</div>
              <div className="text-muted-foreground">
                Choose Detection: <b>{detModel}</b> • Pose: <b>{poseModel}</b>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="neon-card">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2">
              <AlertOctagon className="h-4 w-4 text-cyan-300" />
              Recent Alerts
            </CardTitle>
            <CardDescription>Live from backend or demo mode</CardDescription>
          </CardHeader>
          <CardContent>
            <AlertFeed source={useDemo ? demo : null} />
          </CardContent>
        </Card>
      </motion.div>
    </div>
  )
}

function instructions(detModel: string, poseModel: string) {
  return `To start the Python engine with your chosen models:

1) Ensure Python 3.10+ is installed.

2) Create venv and install deps:
   python -m venv .venv && source .venv/bin/activate    # Windows: .venv\\Scripts\\activate
   pip install --upgrade pip
   pip install -r scripts/requirements.txt

3) Start the backend:
   python scripts/eagle_eye_backend.py

4) In the engine UI (Gradio):
   - Select Detection Model: ${detModel}
   - Select Pose Model: ${poseModel}
   - Optionally Enable Self-Training, and give feedback on alerts.

5) Return here and click "Check" to embed the UI.`
}

function AnimatedBanner({ text, color }: { text: string; color: "red" | "amber" | "purple" | "cyan" }) {
  const classMap: Record<string, string> = {
    red: "from-red-600/90 to-pink-600/90",
    amber: "from-amber-600/90 to-yellow-600/90",
    purple: "from-fuchsia-600/90 to-purple-600/90",
    cyan: "from-cyan-600/90 to-blue-600/90",
  }
  return (
    <motion.div
      className={`absolute top-0 left-0 right-0 text-white text-center py-2 bg-gradient-to-r ${classMap[color]} z-10`}
      initial={{ y: -36, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: "spring", stiffness: 120, damping: 16 }}
    >
      {text}
    </motion.div>
  )
}

function DemoLiveVideo() {
  return (
    <div className="relative flex items-center justify-center w-full h-full bg-[url('/classroom-cctv-frame.png')] bg-cover">
      <div className="absolute bottom-2 left-2 bg-black/70 text-white text-xs px-2 py-1 rounded">
        {"YOLOv8: person(2), bag(1) • Pose: active • Engine: offline demo"}
      </div>
    </div>
  )
}
