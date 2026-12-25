"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, Loading, useAdminData } from "@/components/admin/ui";
import FindDoctor from "@/components/appointments/FindDoctor";
import MyVisits from "@/components/appointments/MyVisits";
import Tabs from "@/components/Tabs";
import { useI18n } from "@/i18n/I18nProvider";

const TABS = [{ key: "mine", label: "My appointments" }, { key: "find", label: "Book a doctor" }];

export default function AppointmentsPage() {
  const { t, te } = useI18n();
  const { data, error, reload } = useAdminData("/api/appointments");
  const [chosen, setChosen] = useState(null);
  const [sent, setSent] = useState(false);
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const tab = !data.booking_open ? "mine" : chosen || (data.upcoming.length ? "mine" : "find");
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {data.booking_open
        ? <Tabs name="Appointments" items={TABS} value={tab} onChange={(key) => { setChosen(key); setSent(false); }} />
        : <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("Appointment booking is not open right now.")}</p>}
      {sent && <div className={`!p-5 ${CARD}`}><Notice kind="success">{t("Your request was sent. We will tell you here when the doctor answers.")}</Notice></div>}
      {tab === "find"
        ? <FindDoctor onBooked={() => { setSent(true); setChosen("mine"); reload(); }} />
        : <MyVisits data={data} onChanged={reload} />}
    </div>
  );
}
