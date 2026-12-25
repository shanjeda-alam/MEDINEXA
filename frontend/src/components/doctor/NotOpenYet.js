"use client";

import { CalendarClock } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";

export default function NotOpenYet() {
  const { t } = useI18n();
  return (
    <div role="note" className="flex gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
      <CalendarClock className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
      <div>
        <p className="font-bold">{t("Appointment booking is not open yet")}</p>
        <p className="mt-1">{t("Patients cannot see your profile or hours, and cannot send requests. You can prepare your schedule now.")}</p>
      </div>
    </div>
  );
}
