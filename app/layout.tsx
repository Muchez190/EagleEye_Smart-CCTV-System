import "@/app/globals.css"
import "@/app/neon.css"
import { SidebarProvider, SidebarTrigger, SidebarInset } from "@/components/ui/sidebar"
import { AppSidebar } from "@/components/app-sidebar"
import { ThemeProvider } from "@/components/theme-provider"
import { ThemeToggle } from "@/components/theme-toggle"
import { cn } from "@/lib/utils"
import type { Metadata } from "next"

export const metadata: Metadata = {
  title: "Eagle Eye – Smart CCTV for Schools",
  description:
    "AI-powered, offline-capable CCTV automation for Kenyan schools. Real-time detection, alerts, and privacy-first monitoring.",
    generator: 'v0.dev'
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={cn("min-h-screen antialiased bg-background")}>
        {/* Theming with dark mode + neon and animated background */}
        <ThemeProvider attribute="class" defaultTheme="dark" enableSystem>
          <div className="neon-bg" aria-hidden="true" />
          {/* shadcn SidebarProvider and structure per docs [^1] */}
          <SidebarProvider>
            <AppSidebar />
            <SidebarInset>
              <header className="flex h-14 shrink-0 items-center gap-2 border-b px-4 backdrop-blur supports-[backdrop-filter]:bg-background/70">
                <SidebarTrigger className="-ml-1" />
                <div className="flex items-center gap-2">
                  <div className="font-semibold tracking-tight neon-text">Eagle Eye</div>
                  <span className="text-xs text-muted-foreground">Smart CCTV Automation</span>
                </div>
                <div className="ml-auto flex items-center gap-2">
                  <span className="text-xs text-muted-foreground hidden sm:inline">
                    Offline • Privacy-First
                  </span>
                  <ThemeToggle />
                </div>
              </header>
              <main className="flex-1">{children}</main>
            </SidebarInset>
          </SidebarProvider>
        </ThemeProvider>
      </body>
    </html>
  )
}
