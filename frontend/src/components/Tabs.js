"use client";

import { useI18n } from "@/i18n/I18nProvider";

export default function Tabs({ name, items, value, onChange, counts = {} }) {
  const { t } = useI18n();
  return (
    <div role="group" aria-label={t(name)} className="flex flex-wrap gap-2">
      {items.map((tab) => (
        <button
          key={tab.key}
          type="button"
          aria-pressed={value === tab.key}
          onClick={() => onChange(tab.key)}
          className={`rounded-full px-4 py-2 text-xs font-semibold ${value === tab.key ? "bg-[#111111] text-white" : "bg-[#F8F7F4] text-[#111111] hover:text-[#E9432E]"}`}
        >
          {t(tab.label)}{counts[tab.key] > 0 && ` (${t("{0}", counts[tab.key])})`}
        </button>
      ))}
    </div>
  );
}
