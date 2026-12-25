"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import ReasonForm from "@/components/ReasonForm";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { CLOSED_BY, VISIT_STATUS } from "@/lib/appointments";

function BookingSwitch({ data, onChanged }) {
  const { t, te } = useI18n();
  const { busy, error, run } = useSubmit(async () => {
    await apiFetch("/api/admin/appointments/booking", { method: "PUT", body: JSON.stringify({ open: !data.booking_open }) });
    onChanged();
  });
  return (
    <section className={CARD}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl">
          <h2 className="text-base font-bold text-[#111111]">{t("Appointment booking")}</h2>
          <p className="mt-1 text-sm text-[#666666]">{t("Open it only when real, verified doctors have saved their hours and someone answers support messages. Closing it stops new bookings. Appointments already made stay.")}</p>
          <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#666666]">
            <Badge tone={data.booking_open ? "good" : "bad"}>{data.booking_open ? t("Open now") : t("Closed")}</Badge>
            {t("Doctors taking requests: {0}", data.doctors_visible)}
          </p>
        </div>
        <button type="button" disabled={busy} onClick={run} className={data.booking_open ? SECONDARY : PRIMARY}>{data.booking_open ? t("Close booking") : t("Open booking")}</button>
      </div>
      <Notice>{te(error)}</Notice>
    </section>
  );
}

function Visit({ visit, onChanged }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const [account, setAccount] = useState(null);
  const { busy, error, run } = useSubmit(async (path, body = {}) => {
    const answer = await apiFetch(`/api/admin/appointments/${path}`, { method: "POST", body: JSON.stringify(body) });
    if (answer.account_id) setAccount(answer.account_id);
    else onChanged();
  });
  const status = VISIT_STATUS[visit.status];
  return (
    <li className="py-5 text-sm" data-visit={visit.id}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-bold text-[#111111]">{t("Appointment #{0}", visit.id)} · {dateTime(visit.starts_at)}</p>
        <Badge tone={status.tone}>{t(status.label)}</Badge>
      </div>
      <p data-source-text className="mt-1 text-[#444444]">{visit.doctor_name}</p>
      {visit.status === "cancelled" && visit.closed_by && <p className="text-xs text-[#666666]">{t(CLOSED_BY[visit.closed_by])}</p>}
      {account && <p role="status" className="mt-2 font-semibold">{t("Patient: account #{0}", account)}</p>}
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        {visit.can_cancel && <ReasonForm label="Cancel appointment" note="The patient and the doctor are told at once." reasonLabel="Reason (both will see this)" busy={busy} onSend={(reason) => run(`${visit.id}/cancel`, { version: visit.version, reason })} />}
        {!account && <button type="button" disabled={busy} onClick={() => run(`${visit.id}/patient-account`)} className={SECONDARY}>{t("Find patient account")}</button>}
        {visit.doctor_id && (visit.bookings_blocked
          ? <button type="button" disabled={busy} onClick={() => run(`doctors/${visit.doctor_id}/unblock`)} className={SECONDARY}>{t("Allow this doctor's bookings")}</button>
          : <ReasonForm label="Stop this doctor's bookings" note="The doctor is hidden from booking. Appointments already made stay." busy={busy} onSend={(reason) => run(`doctors/${visit.doctor_id}/block`, { reason })} />)}
      </div>
    </li>
  );
}

export default function AdminAppointmentsPage() {
  const { t, te } = useI18n();
  const [filter, setFilter] = useState({ state: "", page: 1 });
  const { data, error, loading, reload } = useAdminData(`/api/admin/appointments?${new URLSearchParams(filter)}`);
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Notice>{te(error)}</Notice>
      {!data && loading && <Loading />}
      {data && (
        <>
          <BookingSwitch data={data} onChanged={reload} />
          <section className={CARD}>
            <p className="text-sm text-[#666666]">{t("Patients' names, notes and phone numbers are not shown here. Looking up a patient's account number is recorded in the audit log.")}</p>
            <select aria-label={t("Status")} value={filter.state} onChange={(e) => setFilter({ state: e.target.value, page: 1 })} className={`mt-4 sm:w-auto ${FIELD}`}>
              <option value="">{t("Any status")} ({t("{0}", Object.values(data.counts).reduce((a, b) => a + b, 0))})</option>
              {Object.entries(VISIT_STATUS).map(([key, { label }]) => <option key={key} value={key}>{t(label)}</option>)}
            </select>
            <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
              {!data.items.length && <p className="mt-5 text-sm text-[#666666]">{t("Nothing here.")}</p>}
              <ul className="mt-2 divide-y divide-black/10">{data.items.map((visit) => <Visit key={`${visit.id}-${visit.version}-${visit.bookings_blocked}`} visit={visit} onChanged={reload} />)}</ul>
              <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((current) => ({ ...current, page }))} />
            </div>
          </section>
        </>
      )}
    </div>
  );
}
