"use client";

import Link from "next/link";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import NotOpenYet from "@/components/doctor/NotOpenYet";
import { useI18n } from "@/i18n/I18nProvider";
import { BMDC_TYPES } from "@/lib/doctor";

export default function DoctorHomePage() {
  const { t, te } = useI18n();
  const { date } = useDates();
  const { data, error } = useAdminData("/api/doctor/overview");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const p = data.profile;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <section className={CARD}>
        <Badge tone="good">{t("Verified")}</Badge>
        <h2 data-source-text className="mt-3 text-2xl font-bold text-[#111111]">{p.full_name}</h2>
        <p className="mt-1 text-sm text-[#444444]">{t(p.specialization)} · <span data-source-text>{p.qualifications}</span></p>
        <dl className="mt-5 grid gap-4 text-sm sm:grid-cols-3">
          <div><dt className="text-xs text-[#666666]">{t("BMDC registration")}</dt><dd className="font-semibold">{t(BMDC_TYPES[p.bmdc_type])} · <span data-source-text>{p.bmdc_number}</span></dd></div>
          <div><dt className="text-xs text-[#666666]">{t("Checked by an admin on")}</dt><dd className="font-semibold">{date(p.reviewed_at)}</dd></div>
          <div><dt className="text-xs text-[#666666]">{t("Hospital or clinic")}</dt><dd data-source-text className="font-semibold">{p.workplace}</dd></div>
        </dl>
        {p.pending_changes && <p className="mt-4 text-sm font-semibold text-amber-900">{t("Your changes are waiting for an admin. The old details stay in use until then.")}</p>}
      </section>
      {!data.booking_open && <NotOpenYet />}
      <div className="flex flex-wrap gap-3">
        {data.requests > 0 && <Link href="/doctor/appointments" className={PRIMARY}>{t("Requests waiting for your answer: {0}", data.requests)}</Link>}
        <Link href="/doctor/schedule" className={SECONDARY}>{data.weekly_hours ? t("Edit weekly hours") : t("Add your weekly hours")}</Link>
        <Link href="/doctor/profile" className={SECONDARY}>{t("Edit profile")}</Link>
        {data.unread > 0 && <Link href="/doctor/notifications" className={SECONDARY}>{t("New notifications: {0}", data.unread)}</Link>}
      </div>
    </div>
  );
}
