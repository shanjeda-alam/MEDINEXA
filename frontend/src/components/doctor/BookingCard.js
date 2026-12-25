"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import NotOpenYet from "@/components/doctor/NotOpenYet";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

/** The doctor's own choice to be shown to patients. Off until they agree. */
export default function BookingCard() {
  const { t, te } = useI18n();
  const { data, reload } = useAdminData("/api/doctor/overview");
  const [agreed, setAgreed] = useState(false);
  const { busy, error, run } = useSubmit(async (accepting) => {
    await apiFetch("/api/doctor/booking", { method: "PUT", body: JSON.stringify({ accepting, consent: agreed }) });
    setAgreed(false);
    reload();
  });
  if (!data) return null;
  const { accepting_bookings: on, bookings_blocked: blocked, bookings_blocked_reason: why } = data.profile;
  return (
    <>
      {!data.booking_open && <NotOpenYet />}
      <section className={CARD}>
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-lg font-bold text-[#111111]">{t("Appointments from patients")}</h2>
          <Badge tone={on ? "good" : "plain"}>{on ? t("Your profile is on") : t("Your profile is off")}</Badge>
        </div>
        {blocked ? (
          <Notice>{t("An admin has stopped bookings for your account: {0}", why)}</Notice>
        ) : on ? (
          <>
            <p className="mt-2 text-sm text-[#444444]">{data.booking_open ? t("Patients can see your profile and send requests for your free times.") : t("Patients will see your profile when booking opens.")}</p>
            <button type="button" disabled={busy} onClick={() => run(false)} className={`mt-4 ${SECONDARY}`}>{t("Stop new requests and hide my profile")}</button>
          </>
        ) : (
          <>
            <p className="mt-2 text-sm text-[#444444]">{t("Save your weekly hours first. Then you can switch your profile on.")}</p>
            <label className="mt-3 flex gap-3 text-sm text-[#333333]">
              <input id="booking-consent" type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]" />
              {t("I agree that signed-in patients can see my name, BMDC number, specialization, qualifications, experience, workplace, address, introduction, fee and free times. My phone number and email are not shown.")}
            </label>
            <button type="button" disabled={busy || !agreed} onClick={() => run(true)} className={`mt-4 ${PRIMARY}`}>{t("Show my profile and take requests")}</button>
          </>
        )}
        <Notice>{te(error)}</Notice>
      </section>
    </>
  );
}
