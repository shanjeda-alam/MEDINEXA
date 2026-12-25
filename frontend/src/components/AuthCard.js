"use client";

import Link from "next/link";
import { Plus } from "lucide-react";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

export const CONTACT_EMAIL = (process.env.NEXT_PUBLIC_CONTACT_EMAIL || "").trim();
export const INPUT_CLASS =
  "mt-2 w-full rounded-full border border-black/10 bg-[#FFFFFF] px-5 py-3 text-sm text-[#111111] placeholder:text-[#666666]/70 focus:border-[#E9432E] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E9432E]/25";
export const BUTTON_CLASS =
  "inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333] disabled:cursor-not-allowed disabled:opacity-70";

export function Notice({ kind = "error", children }) {
  if (!children) return null;
  return kind === "error" ? (
    <div role="alert" className="mt-4 rounded-2xl border border-[#E9432E]/30 bg-[#E9432E]/10 px-4 py-3 text-sm font-medium text-[#A52A1C]">
      {children}
    </div>
  ) : (
    <div role="status" className="mt-4 rounded-2xl border border-emerald-600/20 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
      {children}
    </div>
  );
}

const SIGN_IN = { href: "/login", label: "Back to sign in" };

export default function AuthCard({ title, intro, children, wide = false, back = SIGN_IN }) {
  const { t } = useI18n();
  return (
    <div className="flex min-h-screen items-center justify-center bg-[#F4D8CC] px-4 py-8 sm:p-8">
      <main className={`w-full ${wide ? "max-w-3xl" : "max-w-md"} rounded-[2.25rem] bg-[#F8F7F4] p-7 shadow-2xl sm:p-10`}>
        <div className="flex items-center justify-between gap-3">
          <Link href="/" className="inline-flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#E9432E] text-white">
              <Plus className="h-4 w-4 stroke-[2.75]" aria-hidden="true" />
            </span>
            <span className="font-editorial text-xl font-extrabold text-[#111111]">
              Medinexa <span className="text-[#E9432E]">AI</span>
            </span>
          </Link>
          <LanguageSwitch />
        </div>
        <h1 className="font-editorial mt-7 text-3xl font-extrabold uppercase text-[#111111]">{t(title)}</h1>
        {intro && <p className="mt-2 text-sm leading-relaxed text-[#666666]">{t(intro)}</p>}
        {children}
        <p className="mt-7 text-center text-sm">
          <Link href={back.href} className="font-semibold text-[#E9432E] hover:text-[#FF6333]">{t(back.label)}</Link>
        </p>
      </main>
    </div>
  );
}
