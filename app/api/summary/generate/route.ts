import { NextResponse } from "next/server"
import { generateText } from "ai"
import { openai } from "@ai-sdk/openai"

type AlertItem = {
  id?: string
  label: string
  type: "fighting" | "sleeping" | "trespassing" | "loitering" | "distress" | "tampering" | "watchlist" | "unknown"
  confidence?: number
  camera?: string
  at?: string
  threat?: number
  level?: "normal" | "caution" | "danger"
}

type Body = {
  provider: "deepseek" | "openai"
  model?: string
  apiKey: string
  events: AlertItem[]
}

function eventsToBullets(events: AlertItem[]) {
  if (!events?.length) return "No events."
  const lines = events.slice(0, 200).map((e, i) => {
    const ts = e.at || ""
    const cam = e.camera || "UnknownCam"
    const typ = e.type
    const lvl = e.level || "normal"
    const thr = typeof e.threat === "number" ? `${Math.round(e.threat)}%` : "n/a"
    return `${i + 1}. [${ts}] ${cam} • ${typ} • level=${lvl} • threat=${thr}`
  })
  return lines.join("\n")
}

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as Body
    const { provider, model, apiKey, events } = body || {}

    if (!provider || !apiKey) {
      return NextResponse.json({ error: "[ANTICIPATED] Missing provider or apiKey" }, { status: 400 })
    }

    const modelName = model || (provider === "deepseek" ? "deepseek-chat" : "gpt-4o")
    const bullets = eventsToBullets(Array.isArray(events) ? events : [])

    // Use AI SDK to call an OpenAI-compatible endpoint.
    // DeepSeek is OpenAI-compatible at https://api.deepseek.com so we set baseURL accordingly. [^2]
    const client =
      provider === "deepseek"
        ? openai(modelName, { baseURL: "https://api.deepseek.com", apiKey })
        : openai(modelName, { apiKey })

    const { text } = await generateText({
      model: client,
      system:
        "You are a campus safety analyst. Summarize incidents for school staff with clear, actionable insights. Be concise.",
      prompt: `Summarize the following CCTV alert events for today.
Return 4 sections:
- Executive Summary (2-4 sentences),
- Key Incidents with counts per type,
- Cameras of Concern,
- Recommended Actions (3-6 bullets).

Events:
${bullets}`,
    })

    return NextResponse.json({ summary: text })
  } catch (e: any) {
    return NextResponse.json(
      { error: `[ANTICIPATED] LLM summarization failed: ${e?.message || String(e)}` },
      { status: 500 }
    )
  }
}
