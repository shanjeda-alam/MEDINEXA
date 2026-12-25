"use client";

import Link from "next/link";
import { Phone, Plus } from "lucide-react";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

/** A page that also works without an account. */
export default function PublicPage({ title, children }) {
  const { t } = useI18n();
  return (
    <div className="min-h-screen bg-[#F4D8CC] sm:p-6">
      <div className="mx-auto max-w-5xl bg-[#F8F7F4] shadow-2xl sm:rounded-[2.25rem]">
        <header className="flex flex-wrap items-center justify-between gap-3 rounded-t-[2.25rem] border-b border-black/5 bg-white px-4 py-4 sm:px-8">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E9432E] text-white">
              <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
            </span>
            <span className="font-editorial text-2xl font-extrabold tracking-tight text-[#111111]">Medinexa <span className="text-[#E9432E]">AI</span></span>
          </Link>
          <LanguageSwitch />
        </header>
        <main className="space-y-6 p-4 sm:p-8">
          <h1 className="font-editorial text-4xl font-extrabold uppercase text-[#111111]">{t(title)}</h1>
          {children}
        </main>
        <footer className="flex flex-wrap gap-x-6 gap-y-2 border-t border-black/5 px-4 py-5 text-sm font-semibold text-[#444444] sm:px-8">
          <Link href="/emergency" className="hover:text-[#E9432E]">{t("Emergency SOS")}</Link>
          <Link href="/ambulance" className="hover:text-[#E9432E]">{t("Ambulance")}</Link>
          <Link href="/help" className="hover:text-[#E9432E]">{t("Help Center")}</Link>
          <Link href="/privacy" className="hover:text-[#E9432E]">{t("Privacy")}</Link>
          <Link href="/login" className="hover:text-[#E9432E]">{t("Login")}</Link>
        </footer>
      </div>
    </div>
  );
}

export function Call999({ compact = false }) {
  const { t } = useI18n();
  return (
    <section role="note" className={`rounded-[2rem] bg-[#C62F1C] text-white shadow-sm ${compact ? "p-5" : "p-6 sm:p-8"}`}>
      <div className="flex flex-wrap items-center justify-between gap-5">
        <div className="max-w-xl">
          <p className={`font-bold ${compact ? "text-base" : "text-xl"}`}>{t("Is someone in danger? Call 999 now.")}</p>
          <p className="mt-1 text-sm text-white/95">{t("Bangladesh's national emergency number for ambulance, fire service and police. Free from any phone, day and night.")}</p>
        </div>
        <a href="tel:999" className="inline-flex min-h-14 items-center gap-3 rounded-full bg-white px-8 py-3 text-xl font-extrabold text-[#A52A1C] shadow hover:bg-[#F4D8CC] focus-visible:ring-4 focus-visible:ring-white/60">
          <Phone className="h-6 w-6" aria-hidden="true" />{t("Call 999")}
        </a>
      </div>
    </section>
  );
}
