import { NextResponse } from "next/server"
import { generateText } from "ai"
import { openai } from "@ai-sdk/openai"
// Optional Google Gemini provider (install is inferred in Next.js)
let googleProvider: any
try {
  // Dynamically import to avoid bundling if unused
  // @ts-ignore
  const { google } = await import("@ai-sdk/google")
  googleProvider = google
} catch {
  // leave undefined; we’ll return a helpful message if used without the package
}

type AnalyzeBody = {
  imageBase64: string // JPEG/PNG base64 without prefix
  provider: "openai" | "gemini"
  model?: string // e.g. "gpt-4o" | "gpt-4o-mini" | "gemini-1.5-flash" | "gemini-1.5-pro"
  context?: {
    camera?: string
  }
}

function parseResultText(text: string) {
  // Expect a JSON object in the text. If not, attempt to extract JSON.
  try {
    return JSON.parse(text)
  } catch {
    const match = text.match(/\{[\s\S]*\}/)
    if (match) {
      try {
        return JSON.parse(match[0])
      } catch {
        // fall through
      }
    }
  }
  // Fallback: simple structure
  return { label: "unknown", type: "unknown", confidence: 0.5 }
}

export async function POST(req: Request) {
  try {
    const body = (await req.json()) as AnalyzeBody
    const { imageBase64, provider, model, context } = body
    if (!imageBase64 || !provider) {
      return NextResponse.json(
        { error: "[ANTICIPATED] Provide imageBase64 and provider" },
        { status: 400 }
      )
    }

    const dataUrl = `data:image/jpeg;base64,${imageBase64}`

    if (provider === "openai") {
      // Requires OPENAI_API_KEY at runtime.
      // Using AI SDK to call OpenAI for a structured response [^2]
      const { text } = await generateText({
        model: openai(model || "gpt-4o"),
        // Prompt asks the model to analyze the image and return strict JSON.
        prompt: `You are an action recognizer for school CCTV.
Analyze the following image and classify the most likely action among:
- fighting, sleeping, trespassing, loitering, distress, tampering, normal

Rules:
- Return ONLY a JSON object with keys: "label" (string), "type" (one of: fighting|sleeping|trespassing|loitering|distress|tampering|normal|unknown), "confidence" (0..1).
- If unsure, use "normal" and confidence 0.5.

Camera: ${context?.camera ?? "unknown"}
Image (data URL): ${dataUrl}`,
      })
      const json = parseResultText(text)
      return NextResponse.json(json)
    }

    if (provider === "gemini") {
      if (!googleProvider) {
        return NextResponse.json(
          { error: "[ANTICIPATED] @ai-sdk/google not installed or unavailable. Use OpenAI or install the Google provider." },
          { status: 501 }
        )
      }
      // Requires GOOGLE_GENERATIVE_AI_API_KEY at runtime.
      // Using AI SDK to call Gemini for a structured response [^2]
      const { text } = await generateText({
        model: googleProvider(model || "gemini-1.5-flash"),
        prompt: `You are an action recognizer for school CCTV.
Analyze the following image and classify the most likely action among:
- fighting, sleeping, trespassing, loitering, distress, tampering, normal

Rules:
- Return ONLY a JSON object with keys: "label" (string), "type" (one of: fighting|sleeping|trespassing|loitering|distress|tampering|normal|unknown), "confidence" (0..1).
- If unsure, use "normal" and confidence 0.5.

Camera: ${context?.camera ?? "unknown"}
Image (data URL): ${dataUrl}`,
      })
      const json = parseResultText(text)
      return NextResponse.json(json)
    }

    return NextResponse.json({ error: "[ANTICIPATED] Unsupported provider" }, { status: 400 })
  } catch (e: any) {
    return NextResponse.json(
      { error: `[ANTICIPATED] Vision analyze failed: ${e?.message || String(e)}` },
      { status: 503 }
    )
  }
}
