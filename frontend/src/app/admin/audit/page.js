"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, FIELD, Loading, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { apiFetch } from "@/lib/api";
import { DOCUMENTS } from "@/lib/doctor";

const ACTION_LABELS = {
  "payment.opened": "Online payment opened",
  "payment.closed": "Online payment closed",
  "payment.started": "Payment started",
  "payment.paid": "Payment confirmed by the gateway",
  "payment.demo_finished": "DEMO payment finished",
  "payment.failed": "Payment failed",
  "payment.cancelled": "Payment cancelled",
  "payment.needs_review": "Payment held for a check",
  "payment.accepted": "Held payment accepted",
  "payment.refund_started": "Refund started",
  "payment.refund_failed": "Refund refused by the gateway",
  "payment.refunded": "Payment refunded",
  "doctor.fee_changed": "Doctor's fee changed",
  "ambulance.added": "Ambulance service added",
  "ambulance.changed": "Ambulance service changed",
  "ambulance.verified": "Ambulance service checked",
  "ambulance.unverified": "Ambulance service hidden",
  "ambulance.removed": "Ambulance service removed",
  "ambulance.demo_added": "Ambulance DEMO examples added",
  "ambulance.demo_removed": "Ambulance DEMO examples removed",
  "admin.signed_in": "Admin signed in",
  "user.viewed": "Account opened by an admin",
  "user.suspended": "Account suspended",
  "user.reactivated": "Account reactivated",
  "user.sessions_ended": "Signed out everywhere",
  "user.role_changed": "Role changed",
  "account.password_changed": "Password changed",
  "account.password_reset": "Password reset by email",
  "account.deleted": "Account deleted by its owner",
  "doctor.applied": "Doctor application sent",
  "doctor.withdrawn": "Doctor application withdrawn",
  "doctor.application_viewed": "Doctor application opened by an admin",
  "doctor.document_viewed": "Doctor document opened by an admin",
  "doctor.approved": "Doctor approved",
  "doctor.rejected": "Doctor application rejected",
  "doctor.revoked": "Doctor verification ended",
  "doctor.changes_requested": "Doctor asked to change verified details",
  "doctor.changes_cancelled": "Doctor cancelled the changes",
  "doctor.changes_approved": "Doctor changes approved",
  "doctor.changes_rejected": "Doctor changes rejected",
  "doctor.documents_expired": "Old doctor documents deleted",
  "doctor.profile_shown": "Doctor showed their profile to patients",
  "doctor.profile_hidden": "Doctor hid their profile from patients",
  "doctor.bookings_blocked": "Bookings stopped for a doctor",
  "doctor.bookings_unblocked": "Bookings allowed again for a doctor",
  "booking.opened": "Appointment booking opened",
  "booking.closed": "Appointment booking closed",
  "donor.registered": "Joined the donor list",
  "donor.paused": "Donor paused",
  "donor.resumed": "Donor available again",
  "donor.withdrawn": "Left the donor list",
  "donor.accepted": "Donor accepted a blood request",
  "donor.sharing_stopped": "Donor stopped sharing their number",
  "donor.stopped_by_admin": "Donor stopped by an admin",
  "donor.allowed_by_admin": "Donor allowed again by an admin",
  "blood.requested": "Blood request made",
  "blood.closed_by_requester": "Blood request closed",
  "blood.removed_by_admin": "Blood request removed by an admin",
  "blood.account_looked_up": "Requester account looked up",
  "blood.opened": "Blood donor service opened",
  "blood.closed": "Blood donor service closed",
  "blood.details_expired": "Old blood contact details erased",
  "report.created": "Person reported",
  "report.handled": "Report handled",
  "record.added": "Medical record added",
  "record.deleted": "Medical record deleted",
  "record.downloaded": "Medical record downloaded by its owner",
  "record.all_downloaded": "All own records downloaded",
  "record.file_refused": "Unsafe file refused",
  "record.shared": "Medical record shared with a doctor",
  "record.sharing_stopped": "Sharing of a record stopped",
  "record.opened_by_doctor": "Shared record opened by a doctor",
  "lab.read": "Values read from a lab report",
  "lab.explained": "Lab report explained",
  "lab.deleted": "Lab values deleted",
  "prescription.issued": "Prescription issued",
  "prescription.corrected": "Prescription corrected",
  "prescription.cancelled": "Prescription cancelled",
  "prescription.downloaded": "Prescription downloaded",
  "health.opened": "Health record service opened",
  "health.closed": "Health record service closed",
  "appointment.requested": "Appointment requested",
  "appointment.accepted": "Appointment accepted",
  "appointment.declined": "Appointment declined",
  "appointment.cancelled": "Appointment cancelled",
  "appointment.moved": "Appointment moved",
  "appointment.completed": "Appointment completed",
  "appointment.sharing_stopped": "Patient stopped sharing details",
  "appointment.patient_looked_up": "Patient account number looked up by an admin",
  "appointment.details_expired": "Old appointment notes deleted",
  "listing.hidden": "Doctor listing hidden",
  "listing.restored": "Doctor listing restored",
  "listings.hidden": "All doctor listings hidden",
  "listings.shown": "Doctor listings shown",
};
const ROLE_LABELS = { patient: "Patient", doctor: "Doctor", admin: "Admin", server: "Server console", system: "System" };

function Entry({ item }) {
  const { t } = useI18n();
  const { dateTime } = useDates();
  const about =
    item.target_type === "user" ? t("Account #{0}", Number(item.target_id))
      : item.target_type === "appointment" ? t("Appointment #{0}", Number(item.target_id))
      : item.target_type === "directory" ? t("All doctor listings")
        : item.target_id;
  return (
    <li className="grid gap-1 py-4 text-sm sm:grid-cols-[1.2fr_1.6fr_1.2fr] sm:gap-4">
      <span className="text-xs text-[#666666] sm:text-sm">{dateTime(item.created_at)}</span>
      <span>
        <strong className="text-[#111111]">{t(ACTION_LABELS[item.action] || item.action)}</strong>
        <span className="block text-xs text-[#666666]">
          {about && <>{t("Affects")}: <span data-source-text className="break-all">{about}</span></>}
          {item.details.document && <> · {t(DOCUMENTS.find((d) => d.kind === item.details.document)?.label)}</>}
          {item.details.count && <> · {t("Total: {0}", item.details.count)}</>}
          {item.details.after && <> · {t("{0} to {1}", t(ROLE_LABELS[item.details.before]), t(ROLE_LABELS[item.details.after]))}</>}
        </span>
      </span>
      <span className="text-xs text-[#444444] sm:text-sm">
        {t(ROLE_LABELS[item.actor_role])}
        {item.actor_id && <> · {t("Account #{0}", item.actor_id)}</>}
        {item.ip && <span className="block text-xs text-[#666666]">{t("IP address {0}", item.ip)}</span>}
      </span>
    </li>
  );
}

export default function AdminAuditPage() {
  const { t, te } = useI18n();
  const [action, setAction] = useState("");
  const { data, error, loading } = useAdminData(`/api/admin/audit?${new URLSearchParams({ action })}`);
  const [older, setOlder] = useState({ items: [], next: undefined, error: "" });

  const next = older.next === undefined ? data?.next_before : older.next;
  async function loadOlder() {
    try {
      const more = await apiFetch(`/api/admin/audit?${new URLSearchParams({ action, before: next })}`);
      setOlder((current) => ({ items: [...current.items, ...more.items], next: more.next_before, error: "" }));
    } catch (err) {
      setOlder((current) => ({ ...current, error: err.message }));
    }
  }

  return (
    <section className={`mx-auto max-w-5xl ${CARD}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-[#666666]">{t("Entries cannot be changed or deleted, not even by an admin.")}</p>
        <select
          aria-label={t("Action")}
          value={action}
          onChange={(e) => {
            setOlder({ items: [], next: undefined, error: "" });
            setAction(e.target.value);
          }}
          className={`sm:w-auto ${FIELD}`}
        >
          <option value="">{t("All actions")}</option>
          {(data?.actions || (action ? [action] : [])).map((name) => <option key={name} value={name}>{t(ACTION_LABELS[name] || name)}</option>)}
        </select>
      </div>
      <Notice>{te(error || older.error)}</Notice>
      {!data && loading && <Loading />}
      {data && (
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          {!data.items.length && <p className="py-6 text-sm text-[#666666]">{t("No entries yet.")}</p>}
          <ul className="mt-3 divide-y divide-black/10">
            {[...data.items, ...older.items].map((item) => <Entry key={item.id} item={item} />)}
          </ul>
          {next && <button type="button" onClick={loadOlder} className={`mt-3 ${SECONDARY}`}>{t("Show older entries")}</button>}
        </div>
      )}
    </section>
  );
}
