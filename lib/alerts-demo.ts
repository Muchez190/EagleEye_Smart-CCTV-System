export type DemoAlert = {
  id: string
  label: string
  type: "fighting" | "sleeping" | "trespassing" | "loitering" | "distress" | "unknown"
  confidence: number
  camera: string
  at: string
  threat: number
  level: "normal" | "caution" | "danger"
}

function rand<T>(arr: T[]) {
  return arr[Math.floor(Math.random() * arr.length)]
}

function scoreForType(t: DemoAlert["type"]) {
  // Provide a realistic score range per type
  switch (t) {
    case "fighting":
      return 85 + Math.random() * 13 // 85-98
    case "trespassing":
      return 70 + Math.random() * 20 // 70-90
    case "distress":
      return 68 + Math.random() * 18 // 68-86
    case "loitering":
      return 40 + Math.random() * 25 // 40-65
    case "sleeping":
      return 35 + Math.random() * 25 // 35-60
    default:
      return 15 + Math.random() * 20 // 15-35
  }
}

function levelFromThreat(score: number): DemoAlert["level"] {
  if (score >= 67) return "danger"
  if (score >= 33) return "caution"
  return "normal"
}

export async function* demoAlertsGenerator(): AsyncGenerator<DemoAlert> {
  const types = ["fighting", "sleeping", "trespassing", "loitering", "distress"] as const
  const cameras = ["Classroom 3A", "Dorm South", "Lab 1", "Corridor A", "Gate East"]
  while (true) {
    await new Promise((r) => setTimeout(r, 2200 + Math.random() * 3000))
    const t = rand(types)
    const threat = Math.round(scoreForType(t))
    yield {
      id: crypto.randomUUID(),
      type: t,
      label:
        t === "fighting"
          ? "🚨 Fighting detected"
          : t === "sleeping"
          ? "😴 Sleeping detected"
          : t === "trespassing"
          ? "🚧 Trespassing detected"
          : t === "loitering"
          ? "⏳ Loitering detected"
          : "🆘 Distress detected",
      confidence: 0.7 + Math.random() * 0.3,
      camera: rand(cameras),
      at: new Date().toISOString(),
      threat,
      level: levelFromThreat(threat),
    }
  }
}
