"use client";

import Link from "next/link";
import LanguageSwitch from "@/components/LanguageSwitch";
import { useI18n } from "@/i18n/I18nProvider";

export default function NotFound() {
  const { t } = useI18n();
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-5 bg-[#F4D8CC] p-6 text-center">
      <LanguageSwitch />
      <h1 className="font-editorial text-4xl font-extrabold text-[#111111]">{t("Page not found")}</h1>
      <Link href="/" className="rounded-full bg-[#E9432E] px-7 py-3 text-sm font-semibold text-white hover:bg-[#FF6333]">
        {t("Back to Home")}
      </Link>
    </main>
  );
}
