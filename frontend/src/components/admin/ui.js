"use client";

import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { apiFetch } from "@/lib/api";

export const CARD = "rounded-[2rem] bg-[#FFFFFF] p-5 shadow-sm ring-1 ring-black/5 sm:p-7";
export const FIELD =
  "w-full rounded-full border border-black/10 bg-[#F8F7F4] px-4 py-2.5 text-sm text-[#111111] placeholder:text-[#666666] focus:border-[#E9432E] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E9432E]/25";
export const PRIMARY =
  "inline-flex items-center justify-center gap-2 rounded-full bg-[#E9432E] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#FF6333] disabled:opacity-60";
export const SECONDARY =
  "inline-flex items-center justify-center gap-2 rounded-full border border-black/15 bg-white px-5 py-2.5 text-sm font-semibold text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E] disabled:opacity-60";

/** Loads an admin address again whenever it changes. Late answers to an old search are ignored. */
export function useAdminData(path) {
  const [state, setState] = useState({ path: "", data: null, error: "" });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let active = true;
    apiFetch(path)
      .then((data) => active && setState({ path, data, error: "" }))
      .catch((err) => active && setState({ path, data: null, error: err.message }));
    return () => {
      active = false;
    };
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { data: state.data, error: state.error, loading: state.path !== path, reload };
}

export function Loading() {
  const { t } = useI18n();
  return (
    <p role="status" className="flex items-center gap-2 py-6 text-sm text-[#666666]">
      <Loader2 className="h-4 w-4 animate-spin text-[#E9432E]" aria-hidden="true" />
      {t("Loading...")}
    </p>
  );
}

export function Badge({ tone = "plain", children }) {
  const tones = {
    plain: "bg-[#F8F7F4] text-[#444444]",
    good: "bg-emerald-50 text-emerald-800",
    bad: "bg-[#E9432E]/10 text-[#A52A1C]",
    dark: "bg-[#111111] text-white",
  };
  return <span className={`inline-block rounded-full px-2.5 py-1 text-[11px] font-semibold ${tones[tone]}`}>{children}</span>;
}

export function Pager({ page, totalPages, onChange }) {
  const { t } = useI18n();
  if (totalPages < 2) return null;
  return (
    <div className="mt-5 flex items-center justify-center gap-3 text-sm">
      <button type="button" className={SECONDARY} disabled={page <= 1} onClick={() => onChange(page - 1)}>{t("Previous")}</button>
      <span>{t("Page {0} of {1}", page, totalPages)}</span>
      <button type="button" className={SECONDARY} disabled={page >= totalPages} onClick={() => onChange(page + 1)}>{t("Next")}</button>
    </div>
  );
}

/** Server times are UTC. Shown in Bangladesh time with am/pm. */
export function useDates() {
  const { language } = useI18n();
  const format = (value, options) =>
    new Date(/Z|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`).toLocaleString(language === "bn" ? "bn-BD" : "en-GB", {
      timeZone: "Asia/Dhaka", day: "numeric", month: "short", year: "numeric", ...options,
    }).replace(/\b[AP]M\b/, (mark) => (language === "bn" ? { AM: "এএম", PM: "পিএম" }[mark] : mark.toLowerCase()));
  return {
    date: (value) => format(value),
    // "17:30" becomes "5:30 pm". The date is only a carrier.
    clock: (value) => format(`2026-01-01T${value}:00+06:00`, {
      day: undefined, month: undefined, year: undefined, hour: "numeric", minute: "2-digit", hour12: true,
    }),
    time: (value) => format(value, {
      day: undefined, month: undefined, year: undefined, hour: "numeric", minute: "2-digit", hour12: true,
    }),
    weekday: (value) => format(value, { weekday: "short", year: undefined }),
    dateTime: (value) => format(value, { hour: "numeric", minute: "2-digit", hour12: true }),
  };
}
