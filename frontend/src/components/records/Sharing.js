"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { Check, post } from "@/components/blood/shared";
import { SelectField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { DAYS, labelOf, PURPOSES, SHARE_STATE } from "@/lib/records";

export function ShareForm({ recordId, records, onDone, onBack }) {
  const { t, te } = useI18n();
  const doctors = useAdminData("/api/records/sharing/doctors");
  const [chosen, setChosen] = useState(() => new Set([recordId]));
  const [form, setForm] = useState({ doctor: "", purpose: "", days: "", consent: false });
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  const toggle = (id) => setChosen((old) => { const next = new Set(old); if (!next.delete(id)) next.add(id); return next; });
  const { busy, error, run } = useSubmit(async () => {
    await post("/api/records/sharing", { record_ids: [...chosen], doctor_id: Number(form.doctor), purpose: form.purpose, days: Number(form.days), consent: form.consent });
    onDone();
  });
  if (doctors.error) return <Notice>{te(doctors.error)}</Notice>;
  if (!doctors.data) return <Loading />;
  const doctor = doctors.data.find((d) => String(d.id) === form.doctor);
  return (
    <form className={`space-y-5 ${CARD}`} onSubmit={(e) => { e.preventDefault(); run(); }}>
      <h2 className="text-base font-bold text-[#111111]">{t("Share with a doctor")}</h2>
      {!doctors.data.length
        ? <p className="text-sm text-[#444444]">{t("There is no doctor you can share with yet. You can share with a verified doctor after you ask for an appointment.")}</p>
        : (
          <>
            <fieldset>
              <legend className="text-xs font-bold text-[#111111]">{t("Documents to share")}</legend>
              <ul className="mt-2 space-y-2">
                {records.filter((r) => r.readable).map((r) => (
                  <li key={r.id}><label className="flex items-start gap-3 text-sm text-[#444444]"><input type="checkbox" checked={chosen.has(r.id)} onChange={() => toggle(r.id)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#E9432E]" /><span data-source-text>{r.title}</span></label></li>
                ))}
              </ul>
            </fieldset>
            <div className="grid gap-4 sm:grid-cols-3">
              <SelectField id="share-doctor" label="Doctor" value={form.doctor} onChange={(v) => set({ doctor: v })} options={doctors.data.map((d) => [String(d.id), d.name])} />
              <SelectField id="share-purpose" label="Why" value={form.purpose} onChange={(v) => set({ purpose: v })} options={PURPOSES} />
              <SelectField id="share-days" label="For how long" value={form.days} onChange={(v) => set({ days: v })} options={DAYS} />
            </div>
            {doctor && <p className="text-xs text-[#666666]"><span data-source-text>{doctor.name}</span> · {t(doctor.specialization)} · <span data-source-text>{doctor.workplace}</span></p>}
            <ul className="list-disc space-y-1 pl-5 text-sm text-[#666666]">
              <li>{t("The doctor sees your account name, the title, date, hospital and pages of these documents. Not your private note.")}</li>
              <li>{t("You can stop at any time, and you see when the doctor opened a document.")}</li>
              <li>{t("We cannot take back what the doctor has already seen or copied.")}</li>
            </ul>
            <Check checked={form.consent} onChange={(v) => set({ consent: v })}>{t("I agree that this doctor may see these documents for the purpose and time I chose.")}</Check>
          </>
        )}
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        {doctors.data.length > 0 && <button type="submit" disabled={busy || !chosen.size} className={PRIMARY}>{t("Share")}</button>}
        <button type="button" onClick={onBack} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}

export function Shares({ onChanged }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const { data, error, reload } = useAdminData("/api/records/sharing/list");
  const stop = useSubmit(async (id) => { await apiFetch(`/api/records/sharing/${id}`, { method: "DELETE" }); reload(); onChanged(); });
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <section className={CARD}>
      <h2 className="text-base font-bold text-[#111111]">{t("Who can see my documents")}</h2>
      <Notice>{te(stop.error)}</Notice>
      {!data.length && <p className="mt-3 text-sm text-[#666666]">{t("You have not shared anything.")}</p>}
      <ul className="divide-y divide-black/10">
        {data.map((share) => (
          <li key={share.id} className="py-4 text-sm" data-share={share.id}>
            <div className="flex flex-wrap items-center gap-2">
              <span data-source-text className="font-bold text-[#111111]">{share.title || "—"}</span>
              <Badge tone={SHARE_STATE[share.state].tone}>{t(SHARE_STATE[share.state].label)}</Badge>
            </div>
            <p className="mt-1 text-[#444444]"><span data-source-text>{share.doctor_name || "—"}</span> · {t(labelOf(PURPOSES, share.purpose))}</p>
            <p className="text-xs text-[#666666]">{t("Until {0}", dateTime(share.expires_at))} · {share.opened_at ? t("Pages opened: {0}. Last time: {1}.", share.opened_count, dateTime(share.opened_at)) : t("Not opened yet")}</p>
            {share.state === "active" && <button type="button" disabled={stop.busy} onClick={() => stop.run(share.id)} className={`mt-3 ${SECONDARY}`}>{t("Stop sharing")}</button>}
          </li>
        ))}
      </ul>
    </section>
  );
}
