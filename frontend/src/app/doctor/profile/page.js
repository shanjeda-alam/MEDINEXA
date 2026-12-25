"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import ChangeList from "@/components/doctor/ChangeList";
import { ContactFields, detailsProblem, emptyDetails, ReviewedFields, toBody } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { BMDC_TYPES } from "@/lib/doctor";

const REVIEWED = ["full_name", "specialization", "qualifications", "experience_years", "workplace"];
const CONTACT = ["phone", "workplace_address"];
const pick = (form, keys) => Object.fromEntries(keys.map((key) => [key, form[key]]));

function ContactForm({ profile }) {
  const { t, te } = useI18n();
  const [form, setForm] = useState(() => emptyDetails(profile));
  const set = (next) => setForm((current) => ({ ...current, ...next }));
  const { busy, error, done, run } = useSubmit(async () => {
    const problem = detailsProblem(form, CONTACT);
    if (problem) throw new Error(problem);
    await apiFetch("/api/doctor/contact", { method: "PUT", body: JSON.stringify(pick(form, [...CONTACT, "bio"])) });
  });
  return (
    <section className={CARD}>
      <h2 className="text-lg font-bold text-[#111111]">{t("Contact and introduction")}</h2>
      <p className="mt-1 text-sm text-[#666666]">{t("You can change these at any time.")}</p>
      <form noValidate className="mt-4 grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); run(); }}>
        <ContactFields form={form} set={set} />
        <div className="sm:col-span-2">
          <button type="submit" disabled={busy} className={PRIMARY}>{t("Save")}</button>
          <Notice>{te(error)}</Notice>
          <Notice kind="success">{te(done)}</Notice>
        </div>
      </form>
    </section>
  );
}

function VerifiedForm({ profile, onChanged }) {
  const { t, te } = useI18n();
  const [form, setForm] = useState(() => emptyDetails({ ...profile, ...profile.pending_changes }));
  const set = (next) => setForm((current) => ({ ...current, ...next }));
  const send = useSubmit(async () => {
    const problem = detailsProblem(form, REVIEWED);
    if (problem) throw new Error(problem);
    await apiFetch("/api/doctor/changes", { method: "PUT", body: toBody(pick(form, REVIEWED)) });
    onChanged();
  });
  const cancel = useSubmit(async () => {
    await apiFetch("/api/doctor/changes", { method: "DELETE" });
    onChanged();
  });
  return (
    <section className={CARD}>
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-bold text-[#111111]">{t("Professional information")}</h2>
        <Badge tone="good">{t("Verified")}</Badge>
      </div>
      <p className="mt-1 text-sm text-[#666666]">{t("An admin checked these. Changes are sent for review and take effect only after approval.")}</p>
      <p className="mt-2 text-sm text-[#444444]">{t("BMDC registration")}: <strong>{t(BMDC_TYPES[profile.bmdc_type])} · <span data-source-text>{profile.bmdc_number}</span></strong></p>
      {profile.pending_changes && (
        <div className="mt-4 rounded-2xl border border-amber-300 bg-amber-50 p-4">
          <p className="text-sm font-bold text-amber-900">{t("Waiting for review")}</p>
          <ChangeList profile={profile} />
          <button type="button" disabled={cancel.busy} onClick={cancel.run} className={`mt-3 ${SECONDARY}`}>{t("Cancel these changes")}</button>
        </div>
      )}
      {!profile.pending_changes && profile.decision_reason && (
        <p className="mt-3 rounded-2xl bg-[#F8F7F4] p-3 text-sm text-[#A52A1C]">{t("Your last changes were not approved: {0}", profile.decision_reason)}</p>
      )}
      <form noValidate className="mt-4 grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); send.run(); }}>
        <ReviewedFields form={form} set={set} />
        <div className="sm:col-span-2">
          <button type="submit" disabled={send.busy} className={PRIMARY}>{t("Send changes for review")}</button>
          <Notice>{te(send.error || cancel.error)}</Notice>
        </div>
      </form>
    </section>
  );
}

export default function DoctorProfilePage() {
  const { te } = useI18n();
  const { data, error, reload } = useAdminData("/api/doctor/overview");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <VerifiedForm key={data.profile.version} profile={data.profile} onChanged={reload} />
      <ContactForm profile={data.profile} />
    </div>
  );
}
