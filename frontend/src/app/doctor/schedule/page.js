"use client";

import { useState } from "react";
import { Plus, X } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { CARD, FIELD, Loading, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import BookingCard from "@/components/doctor/BookingCard";
import FeeCard from "@/components/doctor/FeeCard";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { WEEKDAYS } from "@/lib/doctor";

const TIMES = Array.from({ length: 24 * 4 }, (_, i) => `${String(Math.floor(i / 4)).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}`);
const SLOTS = [10, 15, 20, 30, 45, 60];

function TimeSelect({ value, onChange, label }) {
  const { t } = useI18n();
  const { clock } = useDates();
  const options = TIMES.includes(value) ? TIMES : [...TIMES, value].sort();
  return (
    <select aria-label={t(label)} value={value} onChange={(e) => onChange(e.target.value)} className={`!w-auto ${FIELD}`}>
      {options.map((time) => <option key={time} value={time}>{clock(time)}</option>)}
    </select>
  );
}

function WeeklyHours({ initial }) {
  const { t, te } = useI18n();
  const [rows, setRows] = useState(() => initial.map((row, id) => ({ ...row, id })));
  const change = (id, next) => setRows((current) => current.map((row) => (row.id === id ? { ...row, ...next } : row)));
  const add = (weekday) => setRows((current) => [...current, { id: Math.max(0, ...current.map((r) => r.id + 1)), weekday, start_time: "17:00", end_time: "20:00", slot_minutes: 20 }]);
  const { busy, error, done, run } = useSubmit(async () => {
    const hours = rows.map(({ weekday, start_time, end_time, slot_minutes }) => ({ weekday, start_time, end_time, slot_minutes }));
    await apiFetch("/api/doctor/schedule", { method: "PUT", body: JSON.stringify({ hours }) });
  });
  return (
    <section className={CARD}>
      <h2 className="text-lg font-bold text-[#111111]">{t("Weekly hours")}</h2>
      <p className="mt-1 text-sm text-[#666666]">{t("Bangladesh time.")} {t("Appointments you already have stay as they are when you change these.")}</p>
      <ul className="mt-3 divide-y divide-black/10">
        {WEEKDAYS.map(({ day, label }) => {
          const ranges = rows.filter((row) => row.weekday === day);
          return (
            <li key={day} className="grid gap-3 py-4 sm:grid-cols-[8rem_1fr_auto] sm:items-start">
              <span className="pt-2 text-sm font-bold text-[#111111]">{t(label)}</span>
              <div className="space-y-2">
                {!ranges.length && <p className="pt-2 text-sm text-[#666666]">{t("Closed")}</p>}
                {ranges.map((row) => (
                  <div key={row.id} className="flex flex-wrap items-center gap-2 text-sm">
                    <TimeSelect label="Start time" value={row.start_time} onChange={(v) => change(row.id, { start_time: v })} />
                    <span aria-hidden="true">–</span>
                    <TimeSelect label="End time" value={row.end_time} onChange={(v) => change(row.id, { end_time: v })} />
                    <select aria-label={t("Minutes per visit")} value={row.slot_minutes} onChange={(e) => change(row.id, { slot_minutes: Number(e.target.value) })} className={`!w-auto ${FIELD}`}>
                      {SLOTS.map((minutes) => <option key={minutes} value={minutes}>{t("{0} min per visit", minutes)}</option>)}
                    </select>
                    <button type="button" aria-label={t("Remove these hours")} onClick={() => setRows((current) => current.filter((r) => r.id !== row.id))} className="rounded-full p-2 text-[#666666] hover:bg-[#F8F7F4] hover:text-[#E9432E]">
                      <X className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
              <button type="button" onClick={() => add(day)} aria-label={`${t(label)}: ${t("Add hours")}`} className={`!px-3.5 !py-2 justify-self-start ${SECONDARY}`}>
                <Plus className="h-4 w-4" aria-hidden="true" />{t("Add hours")}
              </button>
            </li>
          );
        })}
      </ul>
      <button type="button" disabled={busy} onClick={run} className={`mt-3 ${PRIMARY}`}>{t("Save weekly hours")}</button>
      <Notice>{te(error)}</Notice>
      <Notice kind="success">{te(done)}</Notice>
    </section>
  );
}

function TimeOff({ items, onChanged }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const [range, setRange] = useState({ start_date: "", end_date: "" });
  const { busy, error, run } = useSubmit(async (remove) => {
    if (remove) await apiFetch(`/api/doctor/time-off/${remove}`, { method: "DELETE" });
    else {
      await apiFetch("/api/doctor/time-off", { method: "POST", body: JSON.stringify(range) });
      setRange({ start_date: "", end_date: "" });
    }
    onChanged();
  });
  return (
    <section className={CARD}>
      <h2 className="text-lg font-bold text-[#111111]">{t("Time off")}</h2>
      <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); run(); }}>
        {[["start_date", "First day"], ["end_date", "Last day"]].map(([key, label]) => (
          <label key={key} className="text-xs font-bold text-[#111111]">
            {t(label)}
            <input type="date" required value={range[key]} onChange={(e) => setRange((current) => ({ ...current, [key]: e.target.value }))} className={`mt-1.5 block ${FIELD}`} />
          </label>
        ))}
        <button type="submit" disabled={busy || !range.start_date || !range.end_date} className={PRIMARY}>{t("Add time off")}</button>
      </form>
      <Notice>{te(error)}</Notice>
      <ul className="mt-4 divide-y divide-black/10 text-sm">
        {!items.length && <li className="text-[#666666]">{t("No time off planned.")}</li>}
        {items.map((item) => (
          <li key={item.id} className="flex items-center justify-between gap-3 py-2.5">
            <span>{date(`${item.start_date}T06:00:00Z`)} – {date(`${item.end_date}T06:00:00Z`)}</span>
            <button type="button" disabled={busy} onClick={() => run(item.id)} className={SECONDARY}>{t("Remove")}</button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function DoctorSchedulePage() {
  const { te } = useI18n();
  const { data, error, reload } = useAdminData("/api/doctor/schedule");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <BookingCard />
      <FeeCard />
      <WeeklyHours initial={data.hours} />
      <TimeOff items={data.time_off} onChanged={reload} />
    </div>
  );
}
