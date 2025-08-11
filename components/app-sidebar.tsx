"use client"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarSeparator,
  SidebarRail,
} from "@/components/ui/sidebar"
import Link from "next/link"
import { Activity, Bell, Camera, Cog, Home, Rows } from 'lucide-react'

// Sidebar structure per shadcn/sidebar docs. We rely on CSS variables for neon theming [^1]
export function AppSidebar() {
  const items = [
    { title: "Live Monitor", href: "/", icon: Home },
    { title: "Feeds", href: "/feeds", icon: Camera }, // New entry inserted here
    { title: "Timeline", href: "/timeline", icon: Rows },
    { title: "Watchlist", href: "/watchlist", icon: Bell },
    { title: "Training", href: "/training", icon: Activity },
    { title: "Analytics", href: "/analytics", icon: Camera },
    { title: "Summary", href: "/summary", icon: Cog },
    { title: "Cameras", href: "/cameras", icon: Camera },
    { title: "Logs", href: "/logs", icon: Rows },
    { title: "Settings", href: "/settings", icon: Cog },
  ]

  return (
    <Sidebar variant="inset" collapsible="icon" className="neon-sidebar">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton asChild isActive className="neon-glow">
              <Link href="/">
                <Activity />
                <span>Eagle Eye</span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarSeparator />

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Navigation</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {items.map((item) => (
                <SidebarMenuItem key={item.title}>
                  <SidebarMenuButton asChild className="hover:neon-ring">
                    <Link href={item.href}>
                      <item.icon />
                      <span>{item.title}</span>
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarSeparator />
      <SidebarFooter>
        <div className="text-xs text-sidebar-foreground/70 px-2 pb-2">
          Built for Kenyan schools. Offline. Private. Affordable.
        </div>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
