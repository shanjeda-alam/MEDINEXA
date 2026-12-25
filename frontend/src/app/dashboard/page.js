"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Ambulance,
  ArrowRight,
  Brain,
  Droplet,
  FileText,
  FolderHeart,
  ImagePlus,
  CalendarClock,
  MapPin,
  MessageSquareText,
  Siren,
  Stethoscope,
  UserCog,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useDates } from "@/components/admin/ui";
import { useDashboardUser } from "@/components/dashboard/DashboardContext";
import { useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

const FEATURE_SHORTCUTS = [
  {
    title: "Emergency SOS",
    description: "Call 999, see your location, and read the first steps.",
    href: "/dashboard/emergency",
    icon: Siren,
  },
  {
    title: "Ambulance",
    description: "Find ambulance services that a person has checked.",
    href: "/dashboard/ambulance",
    icon: Ambulance,
  },
  {
    title: "AI Chatbot",
    description: "Ask health questions and get simple, careful guidance.",
    href: "/dashboard/chatbot",
    icon: Brain,
  },
  {
    title: "Location & Nearby Care",
    description: "Set your area or use browser location when you click to share it.",
    href: "/dashboard/location",
    icon: MapPin,
  },
  {
    title: "Doctor Search",
    description: "Filter specialists by specialization, location, and doctor name.",
    href: "/dashboard/doctors",
    icon: Stethoscope,
  },
  {
    title: "Blood Bank",
    description: "Demo donor search with sample records. Not real donors.",
    href: "/dashboard/blood-bank",
    icon: Droplet,
  },
  {
    title: "Medical Image Analysis",
    description: "Upload a photo of an injury or skin problem for careful first observations.",
    href: "/dashboard/image-analysis",
    icon: ImagePlus,
  },
  {
    title: "My Profile",
    description: "View and update your blood group, location, and date of birth.",
    href: "/dashboard/profile",
    icon: UserCog,
  },
];

const BLOOD_SHORTCUT = {
  title: "Blood Bank",
  description: "Ask volunteer donors for blood, or become a donor.",
  href: "/dashboard/blood-bank",
  icon: Droplet,
};

const HEALTH_SHORTCUTS = [
  { flag: "records", title: "Medical Records", description: "Keep your documents private, and share one with a doctor when you choose.", href: "/dashboard/records", icon: FolderHeart },
  { flag: "prescriptions", title: "Prescriptions", description: "Read and download prescriptions from your doctor.", href: "/dashboard/prescriptions", icon: FileText },
];

// Offered only while booking is open.
const BOOKING_SHORTCUT = {
  title: "Book an appointment",
  description: "Choose a verified doctor and a free time.",
  href: "/dashboard/appointments",
  icon: CalendarClock,
};

export default function DashboardOverviewPage() {
  const options = useSiteOptions();
  const features = options?.blood ? FEATURE_SHORTCUTS.map((item) => (item.title === "Blood Bank" ? BLOOD_SHORTCUT : item)) : FEATURE_SHORTCUTS;
  const health = HEALTH_SHORTCUTS.filter((item) => options?.[item.flag]);
  const shortcuts = [...(options?.booking ? [BOOKING_SHORTCUT] : []), ...health, ...features];
  const { t, te } = useI18n();
  const { user } = useDashboardUser();
  const { date } = useDates();
  const [recentChats, setRecentChats] = useState([]);
  const [loadingActivity, setLoadingActivity] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadRecent() {
      try {
        const data = await apiFetch("/api/chat/history");
        if (active) setRecentChats((data || []).slice(-4).reverse());
      } catch {
        if (active) setRecentChats([]);
      } finally {
        if (active) setLoadingActivity(false);
      }
    }
    loadRecent();
    return () => {
      active = false;
    };
  }, []);

  if (!user) return null;

  const firstName = user.full_name?.split(" ")[0] || t("Patient");
  const locationSummary = [
    user.profile?.area,
    user.profile?.district,
    user.profile?.division,
  ]
    .filter(Boolean)
    .map((place) => t(place))
    .join(", ");

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <section className="grid gap-6 lg:grid-cols-12">
        <div className="rounded-[2rem] bg-[#FFFFFF] p-7 shadow-sm ring-1 ring-black/5 lg:col-span-8">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">{t("Welcome Back")}</p>
          <h2 className="font-editorial mt-2 text-4xl font-extrabold uppercase leading-[0.98] text-[#111111] sm:text-5xl">{t("HELLO,")}{" "}<span className="text-[#E9432E]">{firstName}.</span>
          </h2>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#666666]">{t("Use the shortcuts below or the left sidebar to open the AI Chatbot, search doctors, check blood bank options, or manage your profile.")}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              href="/dashboard/chatbot"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-6 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[#FF6333]"
            >{t("Open AI Chatbot")}<ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
            <Link
              href="/dashboard/profile"
              className="inline-flex items-center gap-2 rounded-full border border-black/15 px-6 py-2.5 text-xs font-semibold text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E]"
            >{t("Update Profile")}</Link>
          </div>
        </div>

        {/* Quick Patient Snapshot */}
        <div className="flex flex-col justify-between rounded-[2rem] bg-[#111111] p-7 text-white shadow-sm lg:col-span-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#FF6333]">{t("Patient Snapshot")}</p>
            <p className="mt-2 text-lg font-bold">{user.full_name}</p>
            <p className="text-xs text-white/70">{user.email}</p>
          </div>
          <div className="mt-6 grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-2xl bg-white/10 p-3">
              <span className="block text-white/60">{t("Blood Group")}</span>
              <span className="mt-1 block text-base font-bold text-[#FF6333]">
                {user.profile?.blood_group || t("Not set")}
              </span>
            </div>
            <div className="rounded-2xl bg-white/10 p-3">
              <span className="block text-white/60">{t("Location")}</span>
              <span className="mt-1 block truncate font-semibold text-white">
                {locationSummary || t("Not set")}
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Shortcuts */}
      <section>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="font-editorial text-2xl font-bold uppercase text-[#111111]">{t("Quick Actions")}</h3>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {shortcuts.map((card) => {
            const Icon = card.icon;
            return (
              <Link
                key={card.href}
                href={card.href}
                className="card-3d-hover group flex flex-col justify-between rounded-[1.75rem] bg-[#FFFFFF] p-6 shadow-sm ring-1 ring-black/5 hover:ring-[#E9432E]/40"
              >
                <div>
                  <span className="flex h-11 w-11 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E] transition-colors group-hover:bg-[#E9432E] group-hover:text-white">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h4 className="font-editorial mt-4 text-xl font-bold uppercase text-[#111111]">
                    {t(card.title)}
                  </h4>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#666666]">
                    {t(card.description)}
                  </p>
                </div>
                <span className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-[#E9432E]">{t("Open")}<ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Recent Activity */}
      <section className="rounded-[2rem] bg-[#FFFFFF] p-6 sm:p-7 shadow-sm ring-1 ring-black/5">
        <div className="flex items-center justify-between border-b border-black/5 pb-4">
          <div className="flex items-center gap-2.5">
            <MessageSquareText className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
            <h3 className="font-editorial text-2xl font-bold uppercase text-[#111111]">{t("Recent Activity")}</h3>
          </div>
          <Link
            href="/dashboard/chatbot"
            className="text-xs font-semibold text-[#E9432E] hover:text-[#FF6333]"
          >{t("Go to AI Chatbot →")}</Link>
        </div>

        <div className="mt-4">
          {loadingActivity ? (
            <p className="text-sm text-[#666666]">{t("Loading recent activity...")}</p>
          ) : recentChats.length === 0 ? (
            <p className="text-sm text-[#666666]">{t("No recent chat activity yet. Start a conversation in the AI Chatbot.")}</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {recentChats.map((item) => (
                <div
                  key={item.id}
                  className="rounded-2xl bg-[#F8F7F4] p-4 text-xs"
                >
                  <div className="flex items-center justify-between font-bold uppercase tracking-wider text-[#E9432E]">
                    <span>{item.sender === "user" ? t("You") : t("AI Assistant")}</span>
                    <span className="font-normal text-[#666666]">
                      {date(item.created_at)}
                    </span>
                  </div>
                  <p className="mt-1.5 line-clamp-2 text-[#111111]">
                    {item.message}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
