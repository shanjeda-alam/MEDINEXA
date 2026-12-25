"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, Pager, PRIMARY, useAdminData, useDates } from "@/components/admin/ui";
import { PaymentBadge, Taka } from "@/components/payments/ui";
import NotOpenYet from "@/components/doctor/NotOpenYet";
import ReasonForm from "@/components/ReasonForm";
import Tabs from "@/components/Tabs";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { CLOSED_BY, VISIT_STATUS } from "@/lib/appointments";

const TABS = [
  { key: "requests", label: "Requests" },
  { key: "upcoming", label: "Confirmed" },
  { key: "previous", label: "Previous" },
];
const EMPTY = { requests: "There are no requests.", upcoming: "There are no confirmed appointments.", previous: "Nothing here yet." };

function Visit({ visit, onChanged }) {
  const { t, te } = useI18n();
  const { dateTime, time } = useDates();
  const { busy, error, run } = useSubmit(async (what, body) => {
    try {
      await apiFetch(`/api/doctor/appointments/${visit.id}/${what}`, { method: "POST", body: JSON.stringify({ version: visit.version, ...body }) });
    } finally {
      onChanged();
    }
  });
  const status = VISIT_STATUS[visit.status];
  const reasonLabel = "Reason (the patient will see this)";
  return (
    <li className="py-5 text-sm" data-visit={visit.id}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-base font-bold text-[#111111]">{dateTime(visit.starts_at)} – {time(visit.ends_at)}</p>
        <Badge tone={status.tone}>{visit.status === "requested" ? t("Waiting for your answer") : t(status.label)}</Badge>
        {visit.payment && ["paid", "refund_pending", "refunded", "review"].includes(visit.payment.status) && <PaymentBadge payment={visit.payment} />}
        {visit.moved && <Badge>{t("Time was changed")}</Badge>}
      </div>
      {visit.patient_name
        ? <p className="mt-1 text-[#444444]"><strong data-source-text>{visit.patient_name}</strong>{visit.contact_phone && <> · <a data-source-text href={`tel:${visit.contact_phone}`} className="font-semibold text-[#E9432E]">{visit.contact_phone}</a></>}</p>
        : <p className="mt-1 text-[#666666]">{t("The patient's details are no longer shared.")}</p>}
      {visit.note && <p data-source-text className="mt-2 whitespace-pre-wrap rounded-2xl bg-[#F8F7F4] p-3">{visit.note}</p>}
      <p className="mt-1 text-xs text-[#666666]">{t("Appointment #{0}", visit.id)}{visit.fee && <> · {t("Doctor's fee")}: <Taka amount={visit.fee} /></>}</p>
      {visit.status === "cancelled" && visit.closed_by && <p className="mt-2 text-[#444444]">{t(CLOSED_BY[visit.closed_by])}</p>}
      {visit.reason && <p className="mt-2 text-[#A52A1C]">{t("Reason: {0}", t(visit.reason))}</p>}
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        {visit.status === "requested" && (
          <>
            <button type="button" disabled={busy} onClick={() => run("accept")} className={PRIMARY}>{t("Accept")}</button>
            <ReasonForm label="Decline" note="The time becomes free for others." reasonLabel={reasonLabel} busy={busy} onSend={(reason) => run("decline", { reason })} />
          </>
        )}
        {visit.can_complete && <button type="button" disabled={busy} onClick={() => run("complete")} className={PRIMARY}>{t("Mark as completed")}</button>}
        {visit.can_cancel && <ReasonForm label="Cancel appointment" note="The patient is told at once." reasonLabel={reasonLabel} busy={busy} onSend={(reason) => run("cancel", { reason })} />}
      </div>
    </li>
  );
}

export default function DoctorAppointmentsPage() {
  const { t, te } = useI18n();
  const [filter, setFilter] = useState({ view: "requests", page: 1 });
  const { data, error, loading, reload } = useAdminData(`/api/doctor/appointments?${new URLSearchParams(filter)}`);
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {!data.booking_open && <NotOpenYet />}
      <section className={CARD}>
        <Tabs name="Appointments" items={TABS} value={filter.view} counts={data.counts} onChange={(view) => setFilter({ view, page: 1 })} />
        <p className="mt-4 text-sm text-[#666666]">{t("You see only the name, phone number and note that a patient agreed to share with you, never their chats, photos or health profile.")}</p>
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          {!data.items.length && <p className="mt-4 text-sm font-semibold text-[#444444]">{t(EMPTY[filter.view])}</p>}
          <ul className="mt-2 divide-y divide-black/10">{data.items.map((visit) => <Visit key={`${visit.id}-${visit.version}`} visit={visit} onChanged={reload} />)}</ul>
          <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((current) => ({ ...current, page }))} />
        </div>
      </section>
    </div>
  );
}
