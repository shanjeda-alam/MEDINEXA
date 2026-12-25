"use client";

import { useI18n } from "@/i18n/I18nProvider";

export default function ErrorPage({ reset }) {
  const { t } = useI18n();
  return (
    <main role="alert" className="flex min-h-screen flex-col items-center justify-center gap-5 bg-[#F4D8CC] p-6 text-center">
      <h1 className="font-editorial text-3xl font-extrabold text-[#111111]">{t("Something went wrong. Please try again.")}</h1>
      <button type="button" onClick={reset} className="rounded-full bg-[#E9432E] px-7 py-3 text-sm font-semibold text-white hover:bg-[#FF6333]">
        {t("Try again")}
      </button>
    </main>
  );
}
