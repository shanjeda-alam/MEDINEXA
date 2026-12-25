"use client";

import Link from "next/link";
import { Plus } from "lucide-react";
import LanguageSwitch from "@/components/LanguageSwitch";
import { CONTACT_EMAIL } from "@/components/AuthCard";
import { useI18n } from "@/i18n/I18nProvider";

export function ContactEmail() {
  const { t } = useI18n();
  if (!CONTACT_EMAIL) return <strong>{t("[contact email not set yet]")}</strong>;
  return (
    <a href={`mailto:${CONTACT_EMAIL}`} className="font-semibold text-[#E9432E] underline">
      {CONTACT_EMAIL}
    </a>
  );
}

export function Section({ title, children }) {
  return (
    <section>
      <h2 className="text-lg font-bold text-[#111111]">{title}</h2>
      <div className="mt-2 space-y-2 [&_ul]:list-disc [&_ul]:space-y-1.5 [&_ul]:pl-5">{children}</div>
    </section>
  );
}

export default function LegalPage({ title, updated, updatedBn, english, bangla }) {
  const { t, language } = useI18n();
  const bn = language === "bn";
  return (
    <div className="min-h-screen bg-[#F4D8CC] px-4 py-8 sm:p-8">
      <main className="mx-auto max-w-3xl rounded-[2rem] bg-[#FFFFFF] p-6 shadow-2xl sm:p-10">
        <div className="flex items-center justify-between gap-3">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E9432E] text-white">
              <Plus className="h-5 w-5 stroke-[2.75]" aria-hidden="true" />
            </span>
            <span className="font-editorial text-xl font-extrabold tracking-tight text-[#111111] sm:text-2xl">
              Medinexa <span className="text-[#E9432E]">AI</span>
            </span>
          </Link>
          <LanguageSwitch />
        </div>
        <h1 className="font-editorial mt-6 text-4xl font-extrabold uppercase text-[#111111]">{t(title)}</h1>
        <p className="mt-1 text-xs text-[#666666]">{t("Last updated: {0}", bn ? updatedBn : updated)}</p>
        <div
          role="note"
          className="mt-5 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 p-4 text-sm font-medium text-[#A52A1C]"
        >
          {t("In an emergency, call 999 or go to the nearest hospital. Do not wait for this app.")}
        </div>
        <div className="mt-6 space-y-6 text-sm leading-relaxed text-[#333333]">{bn ? bangla : english}</div>
      </main>
    </div>
  );
}
