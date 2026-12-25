"use client";

import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

const SERVICES = [
  { key: "records", label: "Medical records", detail: "Open it after legal review of storing health documents, with a tested backup and the encryption key saved in a safe place. Closing it stops new uploads and shares. Patients keep access to their documents." },
  { key: "lab_ai", label: "Lab report explanations", detail: "Open it only after a clinician reviewed the wording and the list of urgent values. It needs medical records to be open. It sends reports to the AI provider, each time with the patient's consent." },
  { key: "prescriptions", label: "Prescriptions", detail: "Open it only after legal and clinical review of electronic prescriptions in Bangladesh. Closing it stops new prescriptions. Doctors can still correct and cancel earlier ones." },
];

function Service({ item, data, onChanged }) {
  const { t, te } = useI18n();
  const open = data[`${item.key}_open`];
  const { busy, error, run } = useSubmit(async () => {
    await apiFetch("/api/admin/health/switch", { method: "PUT", body: JSON.stringify({ service: item.key, open: !open }) });
    onChanged();
  });
  return (
    <section className={CARD} data-service={item.key}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl">
          <h2 className="flex flex-wrap items-center gap-2 text-base font-bold text-[#111111]">{t(item.label)} <Badge tone={open ? "good" : "bad"}>{open ? t("Open now") : t("Closed")}</Badge></h2>
          <p className="mt-1 text-sm text-[#666666]">{t(item.detail)}</p>
        </div>
        <button type="button" disabled={busy || (!open && !data.key_set)} onClick={run} className={open ? SECONDARY : PRIMARY}>{open ? t("Close the service") : t("Open the service")}</button>
      </div>
      <Notice>{te(error)}</Notice>
    </section>
  );
}

export default function AdminHealthPage() {
  const { t, te } = useI18n();
  const { data, error, reload } = useAdminData("/api/admin/health");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const full = data.megabytes > data.max_megabytes * 0.8;
  const TOTALS = [["Documents", data.records], ["Patients with documents", data.patients], ["Documents shared now", data.shares], ["Prescriptions", data.prescriptions]];
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {!data.key_set && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("RECORDS_ENCRYPTION_KEY is not set on the server, so these services cannot be opened. The deployment guide explains how.")}</p>}
      {full && <p role="alert" className="rounded-2xl border border-[#E9432E]/40 bg-[#E9432E]/10 p-4 text-sm font-semibold text-[#A52A1C]">{t("The space for documents is almost full. New uploads will be refused.")}</p>}
      <section className={CARD}>
        <p className="text-sm text-[#666666]">{t("Only totals are shown. No admin page can open a patient's document, its title, a lab value or a prescription.")}</p>
        <dl className="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
          {TOTALS.map(([label, value]) => <div key={label}><dt className="text-xs text-[#666666]">{t(label)}</dt><dd className="text-2xl font-bold text-[#111111]">{t("{0}", value)}</dd></div>)}
        </dl>
        <p className="mt-4 text-xs text-[#666666]">{t("Space used: {0} of {1} MB", data.megabytes, data.max_megabytes)} · {t(data.scanner_set ? "Virus scanner: connected" : "Virus scanner: not connected. Files are still checked and dangerous PDFs refused.")}</p>
      </section>
      {SERVICES.map((item) => <Service key={item.key} item={item} data={data} onChanged={reload} />)}
    </div>
  );
}
