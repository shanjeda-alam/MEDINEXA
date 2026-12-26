"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Brain,
  Cpu,
  Droplet,
  LayoutDashboard,
  Loader2,
  LogOut,
  MapPin,
  Menu,
  Plus,
  Stethoscope,
  UserCog,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { getSupabaseClient } from "@/lib/supabase";
import { DashboardContext } from "@/components/dashboard/DashboardContext";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "AI Chatbot", href: "/dashboard/chatbot", icon: Brain },
  { label: "Location & Nearby Care", href: "/dashboard/location", icon: MapPin },
  { label: "Doctor Search", href: "/dashboard/doctors", icon: Stethoscope },
  { label: "Blood Bank", href: "/dashboard/blood-bank", icon: Droplet },
  { label: "Medical Image Analysis", href: "/dashboard/industrial-defect", icon: Cpu },
  { label: "My Profile", href: "/dashboard/profile", icon: UserCog },
];

export default function DashboardShell({ children }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const isChatbotPage = pathname === "/dashboard/chatbot";

  const refreshUser = useCallback(async () => {
    const me = await apiFetch("/api/auth/me");
    setUser(me);
    return me;
  }, []);

  useEffect(() => {
    let active = true;
    async function verifyAuth() {
      try {
        const me = await apiFetch("/api/auth/me");
        if (active) setUser(me);
      } catch {
        if (active) router.replace("/login");
      } finally {
        if (active) setLoading(false);
      }
    }
    verifyAuth();
    return () => {
      active = false;
    };
  }, [router]);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      const supabase = getSupabaseClient();
      if (supabase) {
        await supabase.auth.signOut().catch(() => {});
      }
      await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4D8CC]">
        <div className="flex items-center gap-3 rounded-full bg-[#FFFFFF] px-6 py-3.5 shadow-lg">
          <Loader2 className="h-5 w-5 animate-spin text-[#E9432E]" />
          <span className="text-sm font-semibold text-[#111111]">
            Verifying patient session...
          </span>
        </div>
      </div>
    );
  }

  if (!user) return null;

  const activeItem =
    NAV_ITEMS.find((item) => item.href === pathname) || NAV_ITEMS[0];

  return (
    <DashboardContext.Provider value={{ user, setUser, refreshUser }}>
      <div
        className={`min-h-screen bg-[#F4D8CC] ${
          isChatbotPage
            ? "h-dvh overflow-hidden sm:h-[calc(100dvh-2rem)] lg:h-[calc(100dvh-3rem)]"
            : ""
        } sm:p-4 lg:p-6`}
      >
        <div
          className={`mx-auto flex ${
            isChatbotPage ? "h-full min-h-0" : "min-h-[calc(100vh-3rem)]"
          } max-w-[1440px] overflow-hidden bg-[#F8F7F4] shadow-2xl sm:rounded-[2.25rem]`}
        >
          {/* Mobile Overlay */}
          {sidebarOpen && (
            <div
              className="fixed inset-0 z-40 bg-black/40 backdrop-blur-xs lg:hidden"
              onClick={() => setSidebarOpen(false)}
              aria-hidden="true"
            />
          )}

          {/* Left Sidebar (Persistent on Desktop, Collapsible on Mobile) */}
          <aside
            aria-label="Patient dashboard navigation"
            className={`fixed inset-y-0 left-0 z-50 flex w-72 shrink-0 flex-col border-r border-black/5 bg-[#FFFFFF] transition-transform duration-200 lg:static lg:translate-x-0 ${
              sidebarOpen ? "translate-x-0" : "-translate-x-full"
            }`}
          >
            <div className="flex items-center justify-between border-b border-black/5 px-6 py-5">
              <Link href="/" className="inline-flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E9432E] text-white">
                  <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
                </span>
                <span className="font-editorial text-2xl font-extrabold tracking-tight text-[#111111]">
                  Medinexa<span className="text-[#E9432E]">AI</span>
                </span>
              </Link>
              <button
                type="button"
                onClick={() => setSidebarOpen(false)}
                aria-label="Close sidebar"
                className="rounded-full p-1.5 text-[#666666] hover:bg-[#F8F7F4] lg:hidden"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <nav className="flex-1 space-y-1.5 overflow-y-auto px-4 py-6">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const isActive = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setSidebarOpen(false)}
                    className={`flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-semibold transition-all ${
                      isActive
                        ? "bg-[#E9432E] text-white shadow-sm"
                        : "text-[#111111]/80 hover:bg-[#F8F7F4] hover:text-[#E9432E]"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>

            <div className="border-t border-black/5 p-4">
              <div className="rounded-2xl bg-[#F8F7F4] p-3.5">
                <p className="truncate text-xs font-bold text-[#111111]">
                  {user.full_name}
                </p>
                <p className="truncate text-[11px] text-[#666666]">{user.email}</p>
              </div>
            </div>
          </aside>

          {/* Main Content Area */}
          <div className="flex min-w-0 flex-1 flex-col">
            {/* Top Navigation Bar */}
            <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-black/5 bg-[#FFFFFF]/95 px-4 py-3.5 sm:px-5 sm:py-4 backdrop-blur-md lg:px-8">
              <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
                <button
                  type="button"
                  onClick={() => setSidebarOpen(true)}
                  aria-label="Open sidebar"
                  className="inline-flex shrink-0 items-center justify-center rounded-full p-2 text-[#111111] hover:bg-[#F8F7F4] lg:hidden"
                >
                  <Menu className="h-5 w-5" />
                </button>
                <div className="min-w-0">
                  <p className="text-[10px] sm:text-[11px] font-bold uppercase tracking-[0.16em] text-[#E9432E]">
                    Patient Portal
                  </p>
                  <h1 className="font-editorial truncate text-xl sm:text-2xl font-extrabold uppercase leading-none text-[#111111]">
                    {activeItem.label}
                  </h1>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <Link
                  href="/dashboard/profile"
                  className="hidden items-center gap-2 rounded-full bg-[#F8F7F4] px-4 py-2 text-xs font-semibold text-[#111111] transition-colors hover:bg-[#F4D8CC]/60 sm:inline-flex"
                >
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#E9432E] text-[11px] font-bold text-white">
                    {user.full_name?.charAt(0)?.toUpperCase() || "P"}
                  </span>
                  <span className="max-w-[140px] truncate">{user.full_name}</span>
                </Link>

                <button
                  type="button"
                  onClick={handleLogout}
                  disabled={loggingOut}
                  className="inline-flex items-center gap-2 rounded-full bg-[#111111] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-60"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{loggingOut ? "Signing out..." : "Logout"}</span>
                </button>
              </div>
            </header>

            <main
              className={
                isChatbotPage
                  ? "flex min-h-0 flex-1 flex-col overflow-hidden p-0"
                  : "flex-1 p-5 sm:p-8"
              }
            >
              {children}
            </main>
          </div>
        </div>
      </div>
    </DashboardContext.Provider>
  );
}
