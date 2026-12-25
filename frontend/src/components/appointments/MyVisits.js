"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import PayForVisit from "@/components/payments/PayForVisit";
import { PaymentBadge, Taka } from "@/components/payments/ui";
import SlotPicker from "@/components/appointments/SlotPicker";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { CLOSED_BY, VISIT_STATUS } from "@/lib/appointments";

function MoveForm({ visit, busy, onMove, onClose }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const { data, error } = useAdminData(`/api/booking/doctors/${visit.doctor_id}?moving=${visit.id}`);
  const [slot, setSlot] = useState(null);
  const free = data?.slots.filter((s) => new Date(s).getTime() !== new Date(visit.starts_at).getTime());
  return (
    <div className="mt-4 rounded-2xl border border-black/10 p-4">
      <p className="text-sm font-bold text-[#111111]">{t("Choose a new time")}</p>
      <p className="mt-1 text-xs text-[#666666]">{t("Your old time is given up at once, and the doctor has to accept the new one.")}</p>
      <Notice>{te(error)}</Notice>
      {!data && !error && <Loading />}
      {data && <SlotPicker slots={free} value={slot} onChange={setSlot} />}
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" disabled={busy || !slot} onClick={() => onMove(slot)} className={PRIMARY}>{slot ? t("Move to {0}", dateTime(slot)) : t("Move appointment")}</button>
        <button type="button" onClick={onClose} className={SECONDARY}>{t("Back")}</button>
      </div>
    </div>
  );
}

function Visit({ visit, mode, onChanged }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const [open, setOpen] = useState("");
  const { busy, error, run } = useSubmit(async (what, body) => {
    try {
      await apiFetch(`/api/appointments/${visit.id}/${what}`, { method: "POST", body: JSON.stringify({ version: visit.version, ...body }) });
      setOpen("");
    } finally {
      onChanged();
    }
  });
  const status = VISIT_STATUS[visit.status];
  const over = !["requested", "confirmed"].includes(visit.status) || new Date(visit.ends_at) < new Date();
  return (
    <li className="py-5" data-visit={visit.id}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-base font-bold text-[#111111]">{dateTime(visit.starts_at)}</p>
        <Badge tone={status.tone}>{t(status.label)}</Badge>
        {visit.payment && <PaymentBadge payment={visit.payment} />}
      </div>
      <p className="mt-1 text-sm text-[#444444]"><strong data-source-text>{visit.doctor_name}</strong>{visit.specialization && <> · {t(visit.specialization)}</>}</p>
      <p data-source-text className="text-sm text-[#666666]">{visit.workplace}, {visit.workplace_address}</p>
      <p className="mt-1 text-xs text-[#666666]">{t("Appointment #{0}", visit.id)}{visit.fee && <> · {t("Doctor's fee")}: <Taka amount={visit.fee} /></>}</p>
      {visit.status === "cancelled" && visit.closed_by && <p className="mt-2 text-sm text-[#444444]">{t(CLOSED_BY[visit.closed_by])}</p>}
      {visit.reason && <p className="mt-2 rounded-2xl bg-[#F8F7F4] p-3 text-sm text-[#A52A1C]">{t("Reason: {0}", t(visit.reason))}</p>}
      {visit.sharing ? (
        <dl className="mt-3 space-y-0.5 text-xs text-[#666666]">
          <div><dt className="inline font-semibold">{t("Shared with the doctor")}: </dt><dd data-source-text className="inline">{[visit.shared_name, visit.contact_phone, visit.note].filter(Boolean).join(" · ")}</dd></div>
        </dl>
      ) : <p className="mt-3 text-xs text-[#666666]">{t("You stopped sharing your details for this visit. They were erased.")}</p>}
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        {visit.can_pay && !open && <PayForVisit visit={visit} mode={mode} />}
        {visit.can_move && !open && <button type="button" onClick={() => setOpen("move")} className={SECONDARY}>{t("Change time")}</button>}
        {visit.can_cancel && !open && <button type="button" onClick={() => setOpen("cancel")} className={SECONDARY}>{t("Cancel appointment")}</button>}
        {over && visit.sharing && <button type="button" disabled={busy} onClick={() => run("stop-sharing")} className={SECONDARY}>{t("Stop sharing and erase my details")}</button>}
      </div>
      {!over && !visit.can_cancel && <p className="mt-2 text-xs text-[#666666]">{t("It is too late to change this here. Please contact the hospital or clinic.")}</p>}
      {open === "cancel" && (
        <div role="alertdialog" aria-label={t("Cancel appointment")} className="mt-3 rounded-2xl border border-black/10 p-4 text-sm">
          <p>{t("Cancel this appointment? The time will be given to someone else.")}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => run("cancel")} className={PRIMARY}>{t("Yes, cancel it")}</button>
            <button type="button" onClick={() => setOpen("")} className={SECONDARY}>{t("Keep it")}</button>
          </div>
        </div>
      )}
      {open === "move" && <MoveForm visit={visit} busy={busy} onMove={(starts_at) => run("reschedule", { starts_at })} onClose={() => setOpen("")} />}
    </li>
  );
}

export default function MyVisits({ data, onChanged }) {
  const { t } = useI18n();
  const block = (title, items, empty) => (
    <section className={CARD}>
      <h2 className="text-lg font-bold text-[#111111]">{t(title)}</h2>
      {!items.length && <p className="mt-3 text-sm text-[#666666]">{t(empty)}</p>}
      <ul className="divide-y divide-black/10">{items.map((visit) => <Visit key={`${visit.id}-${visit.version}`} visit={visit} mode={data.payment_mode} onChanged={onChanged} />)}</ul>
    </section>
  );
  return (
    <>
      <p className="text-xs text-[#666666]">{t("You can change or cancel a confirmed appointment until 2 hours before it starts.")}</p>
      {block("Upcoming appointments", data.upcoming, "You have no upcoming appointments.")}
      {block("Previous appointments", data.previous, "Nothing here yet.")}
    </>
  );
}
