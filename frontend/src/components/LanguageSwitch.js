"use client";

import { useI18n } from "@/i18n/I18nProvider";

const OPTIONS = [
  { code: "bn", label: "বাংলা" },
  { code: "en", label: "English" },
];

export default function LanguageSwitch({ className = "" }) {
  const { language, setLanguage, t } = useI18n();
  return (
    <div
      role="group"
      aria-label={t("Language")}
      data-language-switch
      className={`inline-flex shrink-0 items-center rounded-full border border-black/10 bg-white p-0.5 text-xs font-semibold ${className}`}
    >
      {OPTIONS.map(({ code, label }) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-pressed={language === code}
          onClick={() => setLanguage(code)}
          className={`rounded-full px-2.5 py-1 leading-5 transition-colors ${
            language === code ? "bg-[#111111] text-white" : "text-[#444444] hover:text-[#E9432E]"
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}
