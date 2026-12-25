"use client";

import { useState } from "react";
import Link from "next/link";
import { Menu, Plus, Siren, X } from "lucide-react";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

const NAV_LINKS = [
  { label: "Home", href: "#home" },
  { label: "AI Assistant", href: "#ai-assistant" },
  { label: "Find Doctors", href: "#doctor-search" },
  { label: "Blood Donors", href: "#blood-donors" },
  { label: "About", href: "#healthcare-feature" },
];

export default function Navbar() {
  const { t, te } = useI18n();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-black/5 bg-[#FFFFFF]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-4 py-4 sm:px-6 lg:px-12">
        {/* Logo */}
        <Link
          href="#home"
          className="flex items-center gap-2.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E9432E] rounded-lg"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E9432E] text-white shadow-sm">
            <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
          </span>
          <span className="font-editorial text-2xl font-extrabold tracking-tight text-[#111111]">Medinexa{" "}<span className="text-[#E9432E]">AI</span>
          </span>
        </Link>

        {/* Center Desktop Navigation */}
        <nav aria-label={t("Main navigation")} className="hidden items-center gap-5 md:flex lg:gap-8">
          {NAV_LINKS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="text-sm font-medium text-[#111111]/80 transition-colors hover:text-[#E9432E]"
            >
              {t(item.label)}
            </Link>
          ))}
        </nav>

        {/* Right Actions */}
        <div className="hidden items-center gap-5 md:flex">
          <Link href="/emergency" className="inline-flex items-center gap-1.5 rounded-full bg-[#C62F1C] px-4 py-2 text-sm font-bold text-white hover:bg-[#A52A1C]"><Siren className="h-4 w-4" aria-hidden="true" />{t("SOS")}</Link>
          <LanguageSwitch />
          <Link
            href="/login"
            className="text-sm font-semibold text-[#111111] transition-colors hover:text-[#E9432E]"
          >{t("Login")}</Link>
          <Link
            href="/register"
            className="rounded-full bg-[#E9432E] px-6 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333] hover:shadow-md active:scale-[0.98]"
          >{t("Get Started")}</Link>
        </div>

        {/* Mobile language switch and hamburger */}
        <div className="flex items-center gap-1.5 md:hidden">
        <Link href="/emergency" aria-label={t("Emergency SOS")} className="inline-flex items-center rounded-full bg-[#C62F1C] p-2 text-white"><Siren className="h-4 w-4" aria-hidden="true" /></Link>
        <LanguageSwitch />
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-label={mobileOpen ? t("Close navigation menu") : t("Open navigation menu")}
          className="inline-flex items-center justify-center rounded-full p-2 text-[#111111] transition-colors hover:bg-[#F8F7F4] md:hidden"
        >
          {mobileOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
        </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t border-black/5 bg-[#FFFFFF] px-6 py-6 md:hidden">
          <nav aria-label={t("Mobile navigation")} className="flex flex-col gap-4">
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="text-base font-medium text-[#111111] transition-colors hover:text-[#E9432E]"
              >
                {t(item.label)}
              </Link>
            ))}
            <Link href="/ambulance" onClick={() => setMobileOpen(false)} className="text-base font-medium text-[#111111] hover:text-[#E9432E]">{t("Ambulance")}</Link>
            <Link href="/help" onClick={() => setMobileOpen(false)} className="text-base font-medium text-[#111111] hover:text-[#E9432E]">{t("Help Center")}</Link>
            <div className="mt-3 flex items-center gap-4 border-t border-black/5 pt-4">
              <Link
                href="/login"
                onClick={() => setMobileOpen(false)}
                className="text-sm font-semibold text-[#111111]"
              >{t("Login")}</Link>
              <Link
                href="/register"
                onClick={() => setMobileOpen(false)}
                className="flex-1 rounded-full bg-[#E9432E] px-5 py-2.5 text-center text-sm font-semibold text-white transition-colors hover:bg-[#FF6333]"
              >{t("Get Started")}</Link>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
