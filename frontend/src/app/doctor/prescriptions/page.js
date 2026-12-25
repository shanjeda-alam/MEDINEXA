"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { Check, post } from "@/components/blood/shared";
import { SelectField, TextField } from "@/components/doctor/fields";
import PrescriptionCard from "@/components/records/PrescriptionCard";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { FORMS, MEALS } from "@/lib/records";

const MEDICINE = { name: "", strength: "", form: "", dose: "", frequency: "", duration: "", meal: "", instructions: "" };
const UNITS = [["years", "Years"], ["months", "Months"]];

function Password({ id, value, onChange }) {
  const { t } = useI18n();
  return (
    <label htmlFor={id} className="block max-w-sm text-xs font-bold text-[#111111]">
      {t("Your password, to sign this")}
      <input id={id} type="password" required autoComplete="current-password" maxLength={128} value={value} onChange={(e) => onChange(e.target.value)} className={`mt-1.5 ${FIELD}`} />
    </label>
  );
}

function MedicineFields({ n, item, set, onRemove }) {
  const { t } = useI18n();
  const id = (key) => `rx-${n}-${key}`;
  const text = (key, label, hint, maxLength) => <TextField id={id(key)} label={label} hint={hint} value={item[key]} onChange={(v) => set({ [key]: v })} maxLength={maxLength} autoComplete="off" />;
  return (
    <fieldset className="rounded-2xl border border-black/10 bg-[#F8F7F4] p-4">
      <legend className="px-1 text-sm font-bold text-[#111111]">{t("Medicine {0}", n + 1)}</legend>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {text("name", "Medicine name", "Type the full name. The app suggests nothing.", 120)}
        {text("strength", "Strength", "With the unit, for example 500 mg", 60)}
        <SelectField id={id("form")} label="Form" value={item.form} onChange={(v) => set({ form: v })} options={FORMS} />
        {text("dose", "Dose", "Each time, for example 1 tablet or 5 ml", 80)}
        {text("frequency", "How often", "For example 1+0+1, or every 8 hours", 80)}
        {text("duration", "For how long", "For example 7 days, or to be continued", 60)}
        <SelectField id={id("meal")} label="Meals" value={item.meal} onChange={(v) => set({ meal: v })} options={MEALS} />
        <div className="sm:col-span-2"><TextField id={id("instructions")} label="Instructions" optional value={item.instructions} onChange={(v) => set({ instructions: v })} maxLength={300} /></div>
      </div>
      {onRemove && <button type="button" onClick={onRemove} className={`mt-4 ${SECONDARY}`}>{t("Remove this medicine")}</button>}
    </fieldset>
  );
}

/** A new prescription, or a correction of `old`. */
function Write({ visits, old, onDone, onBack }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const [form, setForm] = useState({
    appointment_id: "", patient_name: old?.patient_name || "", patient_age: old?.patient_age ?? "", age_unit: old?.age_unit || "years",
    medicines: old ? old.medicines.map((m) => ({ ...m, instructions: m.instructions || "" })) : [MEDICINE], advice: old?.advice || "", reason: "", checked: false, password: "",
  });
  const set = (change) => setForm((now) => ({ ...now, ...change }));
  const change = (n, part) => set({ medicines: form.medicines.map((m, i) => (i === n ? { ...m, ...part } : m)) });
  const { busy, error, run } = useSubmit(async () => {
    const { appointment_id, reason, ...rest } = form;
    const body = { ...rest, patient_age: Number(form.patient_age) };
    if (old) await post(`/api/doctor/prescriptions/${old.id}/correct`, { ...body, reason });
    else await post("/api/doctor/prescriptions", { ...body, appointment_id: Number(appointment_id) });
    onDone(old ? "The correction was sent. The old prescription is marked as replaced." : "The prescription was sent to the patient.");
  });
  return (
    <form className={`space-y-5 ${CARD}`} onSubmit={(e) => { e.preventDefault(); run(); }}>
      <h2 className="text-base font-bold text-[#111111]">{t(old ? "Correct a prescription" : "New prescription")}</h2>
      <p className="text-sm text-[#666666]">{t("You are responsible for every word. A sent prescription cannot be changed, only corrected or cancelled, and the old one stays visible.")}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        {!old && (
          <div className="sm:col-span-2">
            <SelectField id="rx-visit" label="Visit" value={form.appointment_id} options={visits.map((v) => [String(v.appointment_id), `${dateTime(v.starts_at)}${v.patient_name ? ` · ${v.patient_name}` : ""}`])}
              onChange={(v) => set({ appointment_id: v, patient_name: visits.find((x) => String(x.appointment_id) === v)?.patient_name || "" })} />
          </div>
        )}
        <TextField id="rx-patient" label="Patient's full name" value={form.patient_name} onChange={(v) => set({ patient_name: v })} maxLength={150} />
        <div className="grid grid-cols-2 gap-3">
          <TextField id="rx-age" label="Age" type="number" min={0} max={120} inputMode="numeric" value={form.patient_age} onChange={(v) => set({ patient_age: v })} />
          <SelectField id="rx-unit" label="Years or months" value={form.age_unit} onChange={(v) => set({ age_unit: v })} options={UNITS} />
        </div>
      </div>
      {form.medicines.map((m, n) => <MedicineFields key={n} n={n} item={m} set={(part) => change(n, part)} onRemove={form.medicines.length > 1 ? () => set({ medicines: form.medicines.filter((_, i) => i !== n) }) : null} />)}
      {form.medicines.length < 20 && <button type="button" onClick={() => set({ medicines: [...form.medicines, MEDICINE] })} className={SECONDARY}>{t("Add a medicine")}</button>}
      <TextField id="rx-advice" label="Advice" optional area value={form.advice} onChange={(v) => set({ advice: v })} maxLength={1000} />
      {old && <TextField id="rx-reason" label="Reason for the correction (the patient will see this)" value={form.reason} onChange={(v) => set({ reason: v })} maxLength={300} />}
      <Check checked={form.checked} onChange={(v) => set({ checked: v })}>{t("I examined or consulted this patient. I checked the name, age, allergies, other medicines, pregnancy where it matters, and every dose.")}</Check>
      <Password id="rx-password" value={form.password} onChange={(v) => set({ password: v })} />
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={PRIMARY}>{t(old ? "Send correction" : "Sign and send")}</button>
        <button type="button" onClick={onBack} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}

function Written({ item, onCorrect, onChanged }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ reason: "", password: "" });
  const { busy, error, run } = useSubmit(async () => { await post(`/api/doctor/prescriptions/${item.id}/cancel`, form); onChanged(); });
  return (
    <PrescriptionCard item={item} error={error}>
      {item.status === "active" && !open && (
        <>
          <button type="button" onClick={() => onCorrect(item)} className={SECONDARY}>{t("Correct")}</button>
          <button type="button" onClick={() => setOpen(true)} className={SECONDARY}>{t("Cancel this prescription")}</button>
        </>
      )}
      {item.status === "active" && open && (
        <form className="w-full space-y-4 rounded-2xl border border-black/10 bg-white p-4" onSubmit={(e) => { e.preventDefault(); run(); }}>
          <p className="text-sm text-[#444444]">{t("The patient is told at once. If they may already have taken the medicine, contact them yourself as well.")}</p>
          <TextField id={`cancel-${item.number}`} label="Reason (the patient will see this)" value={form.reason} onChange={(v) => setForm({ ...form, reason: v })} maxLength={300} />
          <Password id={`cancel-password-${item.number}`} value={form.password} onChange={(v) => setForm({ ...form, password: v })} />
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={busy} className={PRIMARY}>{t("Cancel this prescription")}</button>
            <button type="button" onClick={() => setOpen(false)} className={SECONDARY}>{t("Back")}</button>
          </div>
        </form>
      )}
    </PrescriptionCard>
  );
}

export default function DoctorPrescriptionsPage() {
  const { t, te } = useI18n();
  const [page, setPage] = useState(1);
  const [writing, setWriting] = useState(null);
  const [said, setSaid] = useState("");
  const visits = useAdminData("/api/doctor/prescriptions/visits");
  const { data, error, reload } = useAdminData(`/api/doctor/prescriptions?page=${page}`);
  if (error || visits.error) return <Notice>{te(error || visits.error)}</Notice>;
  if (!data || !visits.data) return <Loading />;
  if (writing) return <div className="mx-auto max-w-5xl"><Write visits={visits.data} old={writing === "new" ? null : writing} onDone={(text) => { setWriting(null); setSaid(text); setPage(1); reload(); }} onBack={() => setWriting(null)} /></div>;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {!data.open && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("New prescriptions are not open right now. You can still correct or cancel earlier ones.")}</p>}
      {data.open && (
        <section className={CARD}>
          <p className="text-sm text-[#444444]">{t("You can prescribe for a patient whose visit with you has begun, up to 90 days after it.")}</p>
          {visits.data.length
            ? <button type="button" onClick={() => { setSaid(""); setWriting("new"); }} className={`mt-4 ${PRIMARY}`}>{t("Write a prescription")}</button>
            : <p className="mt-2 text-sm font-semibold text-[#444444]">{t("There is no such visit right now.")}</p>}
        </section>
      )}
      {said && <div className={`!p-5 ${CARD}`}><Notice kind="success">{t(said)}</Notice></div>}
      {!data.items.length && <p className="text-sm font-semibold text-[#444444]">{t("You have not written any prescription here.")}</p>}
      <ul className="space-y-5">{data.items.map((item) => <Written key={`${item.id}-${item.status}`} item={item} onCorrect={(old) => { setSaid(""); setWriting(old); }} onChanged={reload} />)}</ul>
      <Pager page={data.page} totalPages={data.total_pages} onChange={setPage} />
    </div>
  );
}
