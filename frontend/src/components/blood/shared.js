"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Loading, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import { SelectField, TextField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { REPORT_KINDS } from "@/lib/blood";

export const post = (path, body = {}) => apiFetch(path, { method: "POST", body: JSON.stringify(body) });

export function SafetyNote() {
  const { t } = useI18n();
  return (
    <section role="note" className="rounded-[2rem] bg-[#111111] p-5 text-sm leading-relaxed text-white sm:p-7">
      <p className="font-bold">{t("We cannot promise that blood will be found. In an emergency, call 999 or go to a hospital blood bank now.")}</p>
      <ul className="mt-3 list-disc space-y-1 pl-5 text-white/85">
        <li>{t("Donors are volunteers. We have not checked their blood group, health or identity.")}</li>
        <li>{t("The hospital must test the blood and decide who can donate.")}</li>
        <li>{t("Never pay or ask for money for blood. Report anyone who does.")}</li>
        <li>{t("Meet only at the hospital or blood bank.")}</li>
      </ul>
    </section>
  );
}

/** Division, district and a general area. `form` keys: division, district, area. */
export function PlaceFields({ id, form, set }) {
  const { te } = useI18n();
  const { data, error } = useAdminData("/api/blood/places");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const options = (names) => names.map((name) => [name, name]);
  return (
    <>
      <SelectField id={`${id}-division`} label="Division" value={form.division} onChange={(division) => set({ division, district: "" })} options={options(Object.keys(data))} />
      <SelectField id={`${id}-district`} label="District" value={form.district} onChange={(district) => set({ district })} options={options(data[form.division] || [])} />
      <TextField id={`${id}-area`} label="Area" hint="Only the area, such as Chashara. Not a house address." optional value={form.area} onChange={(area) => set({ area })} maxLength={60} />
    </>
  );
}

export function Check({ checked, onChange, children }) {
  return (
    <label className="flex items-start gap-3 text-sm text-[#444444]">
      <input type="checkbox" required checked={checked} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#E9432E]" />
      <span>{children}</span>
    </label>
  );
}

/** A button that asks "are you sure" first. */
export function ConfirmButton({ label, note, busy, onConfirm }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  if (!open) return <button type="button" onClick={() => setOpen(true)} className={SECONDARY}>{t(label)}</button>;
  return (
    <div className="w-full space-y-3 rounded-2xl border border-black/10 bg-white p-4">
      <p className="text-sm text-[#444444]">{t(note)}</p>
      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={onConfirm} className={PRIMARY}>{t(label)}</button>
        <button type="button" onClick={() => setOpen(false)} className={SECONDARY}>{t("Back")}</button>
      </div>
    </div>
  );
}

export function ReportForm({ contactId }) {
  const { t, te } = useI18n();
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState("");
  const [details, setDetails] = useState("");
  const { busy, error, done, run } = useSubmit(() => post("/api/blood/reports", { contact_id: contactId, kind, details }));
  if (done) return <Notice kind="success">{te(done)}</Notice>;
  if (!open) return <button type="button" onClick={() => setOpen(true)} className="text-xs font-semibold text-[#666666] underline hover:text-[#E9432E]">{t("Report this person")}</button>;
  return (
    <form className="w-full space-y-3 rounded-2xl border border-black/10 bg-white p-4" onSubmit={(e) => { e.preventDefault(); run(); }}>
      <p className="text-sm text-[#444444]">{t("An admin will read this. The other person is not told who reported them. If you are in danger, call 999.")}</p>
      <SelectField id={`report-kind-${contactId}`} label="What happened?" value={kind} onChange={setKind} options={REPORT_KINDS} />
      <TextField id={`report-details-${contactId}`} label="Details" area value={details} onChange={setDetails} minLength={5} maxLength={500} />
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={PRIMARY}>{t("Send report")}</button>
        <button type="button" onClick={() => setOpen(false)} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}

export function PhoneLink({ name, phone }) {
  const { t } = useI18n();
  return (
    <p className="mt-2 rounded-2xl bg-emerald-50 p-3 text-sm text-emerald-900">
      <strong data-source-text>{name}</strong>{" · "}
      <a href={`tel:${phone}`} className="font-bold underline" data-source-text>{phone}</a>
      <span className="mt-1 block text-xs">{t("Use this number only for this request. Do not share it.")}</span>
    </p>
  );
}

/** "Chashara, Narayanganj". The area is typed by people, the district is ours. */
export function Where({ area, district, division }) {
  const { t } = useI18n();
  return <>{area && <><span data-source-text>{area}</span>, </>}{t(district)}{division && division !== district && `, ${t(division)}`}</>;
}
