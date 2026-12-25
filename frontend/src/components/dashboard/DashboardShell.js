"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Ambulance,
  BadgeCheck,
  Bell,
  Brain,
  CalendarClock,
  ChartColumn,
  CircleHelp,
  ClipboardList,
  CreditCard,
  Droplet,
  FileText,
  FlaskConical,
  FolderHeart,
  ImagePlus,
  Inbox,
  LayoutDashboard,
  Loader2,
  LogOut,
  MapPin,
  Menu,
  Plus,
  ShieldCheck,
  Siren,
  Stethoscope,
  UserCog,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { DashboardContext } from "@/components/dashboard/DashboardContext";
import VerifyEmailBanner from "@/components/dashboard/VerifyEmailBanner";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Emergency SOS", href: "/dashboard/emergency", icon: Siren },
  { label: "Ambulance", href: "/dashboard/ambulance", icon: Ambulance },
  { label: "AI Chatbot", href: "/dashboard/chatbot", icon: Brain },
  { label: "Location & Nearby Care", href: "/dashboard/location", icon: MapPin },
  { label: "Doctor Search", href: "/dashboard/doctors", icon: Stethoscope },
  { label: "Appointments", href: "/dashboard/appointments", icon: CalendarClock },
  { label: "Payments", href: "/dashboard/payments", icon: CreditCard },
  { label: "Medical Records", href: "/dashboard/records", icon: FolderHeart },
  { label: "Lab Reports", href: "/dashboard/lab-reports", icon: FlaskConical },
  { label: "Prescriptions", href: "/dashboard/prescriptions", icon: FileText },
  { label: "Blood Bank", href: "/dashboard/blood-bank", icon: Droplet },
  { label: "Medical Image Analysis", href: "/dashboard/image-analysis", icon: ImagePlus },
  { label: "Notifications", href: "/dashboard/notifications", icon: Bell },
  { label: "My Profile", href: "/dashboard/profile", icon: UserCog },
  { label: "Help Center", href: "/dashboard/help", icon: CircleHelp },
];

const ADMIN_ITEMS = [
  { label: "Admin Overview", href: "/admin", icon: ChartColumn },
  { label: "Accounts", href: "/admin/accounts", icon: Users },
  { label: "Doctor Verification", href: "/admin/doctors", icon: BadgeCheck },
  { label: "Appointments", href: "/admin/appointments", icon: CalendarClock },
  { label: "Payments", href: "/admin/payments", icon: CreditCard },
  { label: "Ambulances", href: "/admin/ambulances", icon: Ambulance },
  { label: "Blood Donation", href: "/admin/blood", icon: Droplet },
  { label: "Health Records", href: "/admin/health", icon: FolderHeart },
  { label: "Doctor Listings", href: "/admin/directory", icon: Stethoscope },
  { label: "Audit Log", href: "/admin/audit", icon: ClipboardList },
  { label: "Patient Portal", href: "/dashboard", icon: LayoutDashboard },
];
const ADMIN_LINK = { label: "Admin Panel", href: "/admin", icon: ShieldCheck };

const DOCTOR_ITEMS = [
  { label: "Doctor Home", href: "/doctor", icon: LayoutDashboard },
  { label: "Doctor Profile", href: "/doctor/profile", icon: UserRound },
  { label: "Schedule", href: "/doctor/schedule", icon: CalendarClock },
  { label: "Appointments", href: "/doctor/appointments", icon: Inbox },
  { label: "Shared Records", href: "/doctor/shared-records", icon: FolderHeart },
  { label: "Prescriptions", href: "/doctor/prescriptions", icon: FileText },
  { label: "Notifications", href: "/doctor/notifications", icon: Bell },
  { label: "Account Security", href: "/doctor/security", icon: ShieldCheck },
  { label: "Patient Portal", href: "/dashboard", icon: UserCog },
];
const DOCTOR_LINK = { label: "Doctor Dashboard", href: "/doctor", icon: Stethoscope };
const APPLICATION_LINK = { label: "Doctor Application", href: "/doctor-register", icon: BadgeCheck };
const AREAS = {
  patient: { portal: "Patient Portal", nav: "Patient dashboard navigation" },
  admin: { portal: "Admin Panel", nav: "Admin navigation", elsewhere: "/dashboard" },
  doctor: { portal: "Doctor Dashboard", nav: "Doctor navigation", elsewhere: "/doctor-register" },
};

function menuFor(area, user) {
  if (area === "admin") return ADMIN_ITEMS;
  if (area === "doctor") return DOCTOR_ITEMS;
  if (user.role === "admin") return [...NAV_ITEMS, ADMIN_LINK];
  if (user.role === "doctor") return [...NAV_ITEMS, DOCTOR_LINK];
  return user.doctor_status ? [...NAV_ITEMS, APPLICATION_LINK] : NAV_ITEMS;
}


export default function DashboardShell({ children, area = "patient" }) {
  const { t, te } = useI18n();
  const pathname = usePathname();
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [unread, setUnread] = useState(0);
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
        if (!active) return;
        if (area !== "patient" && me.role !== area) {
          // Only for a tidy page: the server refuses every admin and doctor request by itself.
          window.location.replace(AREAS[area].elsewhere);
          return;
        }
        setUser(me);
      } catch {
        if (active) window.location.replace("/login");
      } finally {
        if (active) setLoading(false);
      }
    }
    verifyAuth();
    return () => {
      active = false;
    };
  }, [area]);

  useEffect(() => {
    // The Back button can restore a saved copy of the page. Load it again, so it checks the session.
    function onPageShow(event) {
      if (event.persisted) window.location.reload();
    }
    window.addEventListener("pageshow", onPageShow);
    return () => window.removeEventListener("pageshow", onPageShow);
  }, []);

  useEffect(() => {
    if (!user || area === "admin") return undefined;
    let active = true;
    const count = () => apiFetch("/api/notifications").then((data) => active && setUnread(data.unread)).catch(() => {});
    count();
    window.addEventListener("medinexa:notifications", count);
    // Once a minute, and only while the person looks at this tab.
    const timer = setInterval(() => document.visibilityState === "visible" && count(), 60000);
    return () => {
      active = false;
      clearInterval(timer);
      window.removeEventListener("medinexa:notifications", count);
    };
  }, [user, area, pathname]);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
      // A full page load, not a client navigation: Next.js keeps visited pages in memory,
      // and the next person on this device must not see this patient's details.
      window.location.replace("/login");
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F4D8CC]">
        <div className="flex items-center gap-3 rounded-full bg-[#FFFFFF] px-6 py-3.5 shadow-lg">
          <Loader2 className="h-5 w-5 animate-spin text-[#E9432E]" />
          <span className="text-sm font-semibold text-[#111111]">{t(area === "patient" ? "Verifying patient session..." : "Loading...")}</span>
        </div>
      </div>
    );
  }

  if (!user) return null;

  const items = menuFor(area, user);
  const activeItem = items.find((item) => item.href === pathname) || items[0];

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
            aria-label={t(AREAS[area].nav)}
            className={`fixed inset-y-0 left-0 z-50 flex w-72 shrink-0 flex-col border-r border-black/5 bg-[#FFFFFF] transition-transform duration-200 lg:static lg:translate-x-0 ${
              sidebarOpen ? "translate-x-0" : "-translate-x-full"
            }`}
          >
            <div className="flex items-center justify-between border-b border-black/5 px-6 py-5">
              <Link href="/" className="inline-flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E9432E] text-white">
                  <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
                </span>
                <span className="font-editorial text-2xl font-extrabold tracking-tight text-[#111111]">Medinexa{" "}<span className="text-[#E9432E]">AI</span>
                </span>
              </Link>
              <button
                type="button"
                onClick={() => setSidebarOpen(false)}
                aria-label={t("Close sidebar")}
                className="rounded-full p-1.5 text-[#666666] hover:bg-[#F8F7F4] lg:hidden"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <nav className="flex-1 space-y-1.5 overflow-y-auto px-4 py-6">
              {items.map((item) => {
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
                    <span>{t(item.label)}</span>
                    {item.icon === Bell && unread > 0 && (
                      <span className={`ml-auto rounded-full px-2 py-0.5 text-[11px] font-bold ${isActive ? "bg-white text-[#E9432E]" : "bg-[#E9432E] text-white"}`}>{t("{0}", unread)}</span>
                    )}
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
                  aria-label={t("Open sidebar")}
                  className="inline-flex shrink-0 items-center justify-center rounded-full p-2 text-[#111111] hover:bg-[#F8F7F4] lg:hidden"
                >
                  <Menu className="h-5 w-5" />
                </button>
                <div className="min-w-0">
                  <p className="hidden sm:block sm:text-[11px] font-bold uppercase tracking-[0.16em] text-[#E9432E]">{t(AREAS[area].portal)}</p>
                  <h1 className="font-editorial line-clamp-3 text-base sm:text-2xl font-extrabold uppercase leading-tight sm:leading-none text-[#111111]">
                    {t(activeItem.label)}
                  </h1>
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-2 sm:gap-3">
                {area === "patient" && (
                  <Link href="/dashboard/emergency" aria-label={t("Emergency SOS")} className="inline-flex items-center gap-1.5 rounded-full bg-[#C62F1C] px-3 py-2 text-xs font-bold text-white hover:bg-[#A52A1C]">
                    <Siren className="h-4 w-4" aria-hidden="true" /><span className="hidden sm:inline">{t("SOS")}</span>
                  </Link>
                )}
                <LanguageSwitch />
                <Link
                  href={area === "doctor" ? "/doctor/profile" : "/dashboard/profile"}
                  className="hidden items-center gap-2 rounded-full bg-[#F8F7F4] px-4 py-2 text-xs font-semibold text-[#111111] transition-colors hover:bg-[#F4D8CC]/60 md:inline-flex"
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
                  className="inline-flex items-center gap-2 rounded-full bg-[#111111] px-3 py-2 text-xs sm:px-4 font-semibold text-white transition-colors hover:bg-[#E9432E] disabled:opacity-60"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  <span className="sr-only sm:not-sr-only">{loggingOut ? t("Signing out...") : t("Logout")}</span>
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
              {!isChatbotPage && area === "patient" && <VerifyEmailBanner />}
              {children}
            </main>
          </div>
        </div>
      </div>
    </DashboardContext.Provider>
  );
}
