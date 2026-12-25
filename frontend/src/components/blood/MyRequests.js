"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { SelectField, TextField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { dhakaDay } from "@/lib/appointments";
import { ANSWER_STATUS, BLOOD_GROUPS, RELATIONS, REQUEST_STATUS } from "@/lib/blood";
import { Check, ConfirmButton, PhoneLink, PlaceFields, post, ReportForm, Where } from "./shared";

const DAY = 86400000;
const EMPTY = {
  blood_group: "", units: 1, hospital: "", division: "", district: "", area: "", needed_on: "", relation: "",
  contact_name: "", contact_phone: "", note: "", authorized: false, consent: false,
};

function NewRequest({ onSaved, onBack }) {
  const { t, te } = useI18n();
  const [form, setForm] = useState(EMPTY);
  const [now] = useState(() => Date.now());
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  const { busy, error, run } = useSubmit(async () => {
    await post("/api/blood/requests", { ...form, units: Number(form.units), area: form.area || null, note: form.note || null });
    onSaved();
  });
  return (
    <form className={`space-y-5 ${CARD}`} onSubmit={(e) => { e.preventDefault(); run(); }}>
      <h2 className="text-base font-bold text-[#111111]">{t("New blood request")}</h2>
      <p className="text-sm text-[#666666]">{t("We ask up to 10 available donors with this blood group in the district. They see everything below except the contact name and phone number, which go only to a donor who accepts.")}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField id="need-group" label="Blood Group" value={form.blood_group} onChange={(v) => set({ blood_group: v })} options={BLOOD_GROUPS.map((g) => [g, g])} />
        <TextField id="need-units" label="Bags of blood needed" type="number" min={1} max={10} inputMode="numeric" value={form.units} onChange={(v) => set({ units: v })} />
        <TextField id="need-hospital" label="Hospital" value={form.hospital} onChange={(v) => set({ hospital: v })} maxLength={200} />
        <TextField id="need-date" label="Date needed" type="date" min={dhakaDay(now)} max={dhakaDay(now + 30 * DAY)} value={form.needed_on} onChange={(v) => set({ needed_on: v })} />
        <PlaceFields id="need" form={form} set={set} />
        <SelectField id="need-relation" label="Who needs the blood?" value={form.relation} onChange={(v) => set({ relation: v })} options={RELATIONS} />
        <TextField id="need-name" label="Contact name" value={form.contact_name} onChange={(v) => set({ contact_name: v })} maxLength={150} autoComplete="name" />
        <TextField id="need-phone" label="Contact mobile number" type="tel" autoComplete="tel" placeholder="01712345678" value={form.contact_phone} onChange={(v) => set({ contact_phone: v })} maxLength={30} />
      </div>
      <TextField id="need-note" label="Note for donors" hint="Do not write the patient's name, illness or a phone number." optional area value={form.note} onChange={(v) => set({ note: v })} maxLength={300} />
      <Check checked={form.authorized} onChange={(v) => set({ authorized: v })}>{t("This is a real need, and I am the patient or the patient (or their family) asked me to do this.")}</Check>
      <Check checked={form.consent} onChange={(v) => set({ consent: v })}>{t("I agree to share the contact name and phone number with donors who accept, and I have permission to share them.")}</Check>
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={PRIMARY}>{t("Ask donors")}</button>
        {onBack && <button type="button" onClick={onBack} className={SECONDARY}>{t("Back")}</button>}
      </div>
    </form>
  );
}

function BloodRequest({ request, onChanged, onFind }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const { busy, error, run } = useSubmit(async (result) => {
    await post(`/api/blood/requests/${request.id}/close`, { result });
    onChanged();
  });
  const status = REQUEST_STATUS[request.status];
  const open = request.status === "open";
  return (
    <li className={CARD} data-request={request.id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#111111]">{t("{0} · {1} bag(s)", request.blood_group, request.units)}</h3>
        <Badge tone={status.tone}>{t(status.label)}</Badge>
      </div>
      <p className="mt-1 text-sm text-[#444444]"><span data-source-text>{request.hospital}</span> · <Where {...request} /></p>
      <p className="text-sm text-[#444444]">{t("Needed on {0}", date(`${request.needed_on}T06:00:00Z`))}</p>
      {request.reason && <p className="mt-2 text-sm text-[#A52A1C]">{t("Reason")}: <span data-source-text>{request.reason}</span></p>}
      <h4 className="mt-4 text-xs font-bold uppercase text-[#666666]">{t("Donors asked: {0}", request.donors.length)}</h4>
      {open && !request.donors.length && <p className="mt-2 text-sm text-[#444444]">{t("No matching donor is available right now. Please contact hospital blood banks, or look in other districts.")}</p>}
      <ul className="divide-y divide-black/10">
        {request.donors.map((donor) => {
          const answer = ANSWER_STATUS[donor.status];
          return (
            <li key={donor.contact_id} className="py-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span data-source-text className="font-semibold">{donor.shown_name || "—"}</span>
                <Badge tone={answer.tone}>{t(answer.label)}</Badge>
              </div>
              {donor.phone && <PhoneLink name={donor.full_name} phone={donor.phone} />}
              {donor.status !== "asked" && donor.status !== "closed" && <div className="mt-2"><ReportForm contactId={donor.contact_id} /></div>}
            </li>
          );
        })}
      </ul>
      <Notice>{te(error)}</Notice>
      {open && (
        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" onClick={onFind} className={PRIMARY}>{t("Find more donors")}</button>
          <ConfirmButton label="Blood found" note="This ends the request. Phone numbers stop being shown to both sides." busy={busy} onConfirm={() => run("fulfilled")} />
          <ConfirmButton label="Cancel request" note="This ends the request. Phone numbers stop being shown to both sides." busy={busy} onConfirm={() => run("cancelled")} />
        </div>
      )}
    </li>
  );
}

export default function MyRequests({ onChanged, onFind }) {
  const { t, te } = useI18n();
  const { data, error, reload } = useAdminData("/api/blood/requests");
  const [adding, setAdding] = useState(false);
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const refresh = () => { setAdding(false); reload(); onChanged(); };
  const ready = data.open && data.email_verified;
  if (ready && (adding || !data.items.length)) return <NewRequest onSaved={refresh} onBack={data.items.length ? () => setAdding(false) : null} />;
  return (
    <div className="space-y-5">
      {ready && <button type="button" onClick={() => setAdding(true)} className={PRIMARY}>{t("New blood request")}</button>}
      {!data.items.length && <p className="text-sm text-[#666666]">{t("You have no blood requests.")}</p>}
      <ul className="space-y-5">{data.items.map((request) => <BloodRequest key={request.id} request={request} onChanged={refresh} onFind={onFind} />)}</ul>
    </div>
  );
}
