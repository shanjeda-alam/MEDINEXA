"use client";

import { Notice } from "@/components/AuthCard";
import { CARD, Loading, useAdminData, useDates } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";

const TILES = [
  { key: "accounts", label: "All accounts" },
  { key: "confirmed_emails", label: "Confirmed emails" },
  { key: "chat_users_7d", label: "Used AI chat in the last 7 days" },
  { key: "suspended", label: "Suspended accounts" },
  { key: "deleted_30d", label: "Deleted accounts in the last 30 days" },
  { key: "admins", label: "Admins" },
  { key: "doctors_waiting", label: "Doctor applications waiting" },
  { key: "doctors_verified", label: "Verified doctors" },
  { key: "visits_coming", label: "Confirmed appointments ahead" },
  { key: "blood_open", label: "Open blood requests" },
  { key: "reports_open", label: "Reports waiting" },
];

function DailyBars({ title, rows, field }) {
  const { t } = useI18n();
  const { date } = useDates();
  const values = rows.map((row) => row[field]);
  const highest = Math.max(...values);
  const label = (row) => `${date(`${row.day}T06:00:00Z`)}: ${t("{0}", row[field])}`;
  return (
    <section className={CARD}>
      <h2 className="text-base font-bold text-[#111111]">{t(title)}</h2>
      <p className="mt-1 text-xs text-[#666666]">
        {t("Total: {0}", values.reduce((sum, n) => sum + n, 0))} · {t("Highest day: {0}", highest)}
      </p>
      <ol className="mt-4 flex h-36 items-end gap-[2px] border-b border-black/15">
        {rows.map((row) => (
          <li key={row.day} title={label(row)} className="group flex h-full flex-1 items-end">
            <span className="sr-only">{label(row)}</span>
            <span
              aria-hidden="true"
              className="block w-full rounded-t bg-[#E9432E] group-hover:bg-[#111111]"
              style={{ height: highest ? `${(row[field] / highest) * 100}%` : 0 }}
            />
          </li>
        ))}
      </ol>
      <div aria-hidden="true" className="mt-1.5 flex justify-between text-[11px] text-[#666666]">
        <span>{date(`${rows[0].day}T06:00:00Z`)}</span>
        <span>{date(`${rows.at(-1).day}T06:00:00Z`)}</span>
      </div>
    </section>
  );
}

export default function AdminOverviewPage() {
  const { t, te } = useI18n();
  const { data, error } = useAdminData("/api/admin/overview");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <p className="text-sm text-[#666666]">{t("Only totals are shown here. Admins cannot open patients' chats, photos, health details or requests.")}</p>
      <dl className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {TILES.map((item) => (
          <div key={item.key} className="flex flex-col-reverse justify-end rounded-3xl bg-white p-5 shadow-sm ring-1 ring-black/5">
            <dt className="mt-1 text-xs text-[#666666]">{t(item.label)}</dt>
            <dd className="text-3xl font-bold text-[#111111]">{t("{0}", data.counts[item.key])}</dd>
          </div>
        ))}
      </dl>
      <div className="grid gap-6 lg:grid-cols-2">
        <DailyBars title="New accounts per day" rows={data.daily} field="new_accounts" />
        <DailyBars title="Questions to the AI per day" rows={data.daily} field="chat_questions" />
      </div>
      <p className="text-xs text-[#666666]">{t("Last 30 days, Bangladesh time. Deleted accounts and cleared chats are not counted.")}</p>
    </div>
  );
}
