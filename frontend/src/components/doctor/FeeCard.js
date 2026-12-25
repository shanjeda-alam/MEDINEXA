"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, PRIMARY, useAdminData } from "@/components/admin/ui";
import { TextField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

function Form({ initial }) {
  const { t, te } = useI18n();
  const [fee, setFee] = useState(initial ?? "");
  const { busy, error, done, run } = useSubmit(async () => {
    const value = String(fee).trim();
    if (value && !/^\d+$/.test(value)) throw new Error("Please enter the fee in whole taka, from 10 to 50,000, or leave it empty.");
    if (value && (Number(value) < 10 || Number(value) > 50000)) throw new Error("Please enter the fee in whole taka, from 10 to 50,000, or leave it empty.");
    await apiFetch("/api/doctor/fee", { method: "PUT", body: JSON.stringify({ fee: value ? Number(value) : null }) });
  });
  return (
    <section className={CARD}>
      <h2 className="text-lg font-bold text-[#111111]">{t("Consultation fee")}</h2>
      <p className="mt-1 text-sm text-[#666666]">{t("Patients see it before they book. A new fee applies to new bookings only.")}</p>
      <form noValidate className="mt-4 flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); run(); }}>
        <div className="w-48"><TextField id="doctor-fee" label="Fee in taka" optional inputMode="numeric" maxLength={5} value={fee} onChange={setFee} /></div>
        <button type="submit" disabled={busy} className={PRIMARY}>{t("Save fee")}</button>
      </form>
      <Notice>{te(error)}</Notice>
      <Notice kind="success">{te(done)}</Notice>
    </section>
  );
}

export default function FeeCard() {
  const { data } = useAdminData("/api/doctor/overview");
  return data ? <Form initial={data.profile.consultation_fee} /> : null;
}
