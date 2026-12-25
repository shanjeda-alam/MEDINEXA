"use client";

import { useMemo, useState } from "react";
import { useDates } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { dhakaDay } from "@/lib/appointments";

const chip = (on) => `rounded-2xl border px-3.5 py-2.5 text-sm font-semibold ${on ? "border-[#E9432E] bg-[#E9432E] text-white" : "border-black/10 bg-[#F8F7F4] text-[#111111] hover:border-[#E9432E]"}`;

/** Free days, then free times on that day. All in Bangladesh time. */
export default function SlotPicker({ slots, value, onChange }) {
  const { t } = useI18n();
  const { weekday, time } = useDates();
  const days = useMemo(() => {
    const found = new Map();
    slots.forEach((slot) => found.set(dhakaDay(slot), [...(found.get(dhakaDay(slot)) || []), slot]));
    return found;
  }, [slots]);
  const [chosen, setChosen] = useState(null);
  const day = days.has(chosen) ? chosen : days.keys().next().value;
  if (!days.size) return <p className="mt-3 text-sm text-[#666666]">{t("There are no free times in the next 30 days.")}</p>;
  return (
    <div className="mt-3 space-y-4">
      <div role="group" aria-label={t("Day")} className="flex gap-2 overflow-x-auto pb-2">
        {[...days].map(([key, list]) => (
          <button key={key} type="button" data-day={key} aria-pressed={key === day} onClick={() => { setChosen(key); onChange(null); }} className={`shrink-0 ${chip(key === day)}`}>
            {weekday(list[0])}
          </button>
        ))}
      </div>
      <div role="group" aria-label={t("Time")} className="flex flex-wrap gap-2">
        {days.get(day).map((slot) => (
          <button key={slot} type="button" data-slot={slot} aria-pressed={slot === value} onClick={() => onChange(slot)} className={chip(slot === value)}>{time(slot)}</button>
        ))}
      </div>
      <p className="text-xs text-[#666666]">{t("Bangladesh time.")}</p>
    </div>
  );
}
