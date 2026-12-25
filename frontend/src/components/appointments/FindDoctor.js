"use client";

import { useState } from "react";
import { BadgeCheck } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { Taka } from "@/components/payments/ui";
import SlotPicker from "@/components/appointments/SlotPicker";
import { TextField } from "@/components/doctor/fields";
import { useDashboardUser } from "@/components/dashboard/DashboardContext";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { BMDC_TYPES, WEEKDAYS } from "@/lib/doctor";

function DoctorFacts({ doctor }) {
  const { t } = useI18n();
  return (
    <>
      <p data-source-text className="text-base font-bold text-[#111111]">{doctor.full_name}</p>
      <p className="mt-0.5 text-sm text-[#444444]">{t(doctor.specialization)} · <span data-source-text>{doctor.qualifications}</span></p>
      <p data-source-text className="mt-1 text-sm text-[#666666]">{doctor.workplace}, {doctor.workplace_address}</p>
      <p className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-[#666666]">
        <BadgeCheck className="h-4 w-4 text-emerald-700" aria-hidden="true" />
        <span>{t("Checked by an admin")}</span>
        <span>· {t("BMDC registration")}: {t(BMDC_TYPES[doctor.bmdc_type])} <span data-source-text>{doctor.bmdc_number}</span></span>
        <span>· {t("Experience: {0} years", doctor.experience_years)}</span>
        <span className="font-semibold text-[#111111]">· {doctor.fee ? <>{t("Doctor's fee")}: <Taka amount={doctor.fee} /></> : t("Ask the clinic about the fee")}</span>
      </p>
    </>
  );
}

function BookingForm({ doctorId, onBack, onBooked }) {
  const { t, te } = useI18n();
  const { user } = useDashboardUser();
  const { clock, dateTime } = useDates();
  const { data, error, reload } = useAdminData(`/api/booking/doctors/${doctorId}`);
  const [slot, setSlot] = useState(null);
  const [form, setForm] = useState({ shared_name: user.full_name, contact_phone: "", note: "" });
  const [agreed, setAgreed] = useState(false);
  const set = (next) => setForm((current) => ({ ...current, ...next }));
  const send = useSubmit(async () => {
    try {
      await apiFetch("/api/appointments", { method: "POST", body: JSON.stringify({ doctor_id: doctorId, starts_at: slot, ...form, fee: data.doctor.fee, consent: agreed }) });
    } catch (err) {
      if (err.status === 409) { // the time may have been taken a moment ago
        setSlot(null);
        reload();
      }
      throw err;
    }
    onBooked();
  });
  return (
    <section className={CARD}>
      <button type="button" onClick={onBack} className={SECONDARY}>{t("Back to the doctors")}</button>
      <Notice>{te(error)}</Notice>
      {!data && !error && <Loading />}
      {data && (
        <>
          <div className="mt-5"><DoctorFacts doctor={data.doctor} /></div>
          {data.doctor.bio && <p data-source-text className="mt-3 text-sm text-[#444444]">{data.doctor.bio}</p>}
          <h3 className="mt-6 text-sm font-bold text-[#111111]">{t("Weekly hours")}</h3>
          <ul className="mt-1 text-sm text-[#444444]">
            {WEEKDAYS.map(({ day, label }) => {
              const ranges = data.hours.filter((h) => h.weekday === day);
              return ranges.length > 0 && <li key={day}><span className="font-semibold">{t(label)}</span>: {ranges.map((h) => `${clock(h.start_time)} – ${clock(h.end_time)}`).join(", ")}</li>;
            })}
          </ul>
          <h3 className="mt-6 text-sm font-bold text-[#111111]">{t("Choose a day and time")}</h3>
          <SlotPicker slots={data.slots} value={slot} onChange={setSlot} />
          <Notice>{te(send.error)}</Notice>
          {slot && (
            <form noValidate className="mt-6 space-y-4 border-t border-black/10 pt-5" onSubmit={(e) => { e.preventDefault(); send.run(); }}>
              <p className="text-sm font-bold text-[#111111]">{t("Your appointment: {0}", dateTime(slot))}</p>
              <div className="grid gap-4 sm:grid-cols-2">
                <TextField id="visit-name" label="Patient's name" value={form.shared_name} onChange={(v) => set({ shared_name: v })} maxLength={150} autoComplete="name" />
                <TextField id="visit-phone" label="Mobile number" hint="So the clinic can call you if something changes." optional value={form.contact_phone} onChange={(v) => set({ contact_phone: v })} maxLength={30} inputMode="tel" autoComplete="tel" />
              </div>
              <TextField id="visit-note" label="Note for the doctor" hint="Write only what you want this doctor to know." area optional value={form.note} onChange={(v) => set({ note: v })} maxLength={500} />
              <label className="flex gap-3 text-sm text-[#333333]">
                <input id="visit-consent" type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]" />
                {t("I agree to share this name, phone number and note with this doctor for this appointment. My chats, photos and health profile are not shared.")}
              </label>
              <p className="text-xs text-[#666666]">{t("The doctor has to accept your request. This is not for emergencies: call 999.")}</p>
              <button type="submit" disabled={send.busy || !agreed || !form.shared_name.trim()} className={PRIMARY}>{t("Send request")}</button>
            </form>
          )}
        </>
      )}
    </section>
  );
}

export default function FindDoctor({ onBooked }) {
  const { t, te } = useI18n();
  const [draft, setDraft] = useState("");
  const [filters, setFilters] = useState({ q: "", specialization: "", page: 1 });
  const [doctorId, setDoctorId] = useState(null);
  const { data, error, loading } = useAdminData(`/api/booking/doctors?${new URLSearchParams(filters)}`);
  const change = (next) => setFilters((current) => ({ ...current, page: 1, ...next }));
  if (doctorId) return <BookingForm key={doctorId} doctorId={doctorId} onBack={() => setDoctorId(null)} onBooked={onBooked} />;
  return (
    <section className={CARD}>
      <p className="text-sm text-[#666666]">{t("Only doctors whose BMDC registration was checked by an admin, and who chose to take bookings here.")}</p>
      <form className="mt-4 grid gap-3 sm:grid-cols-[1fr_auto_auto]" onSubmit={(e) => { e.preventDefault(); change({ q: draft }); }}>
        <input type="search" value={draft} maxLength={100} onChange={(e) => setDraft(e.target.value)} aria-label={t("Search by doctor or hospital")} placeholder={t("Search by doctor or hospital")} className={FIELD} />
        <select aria-label={t("Specialization")} value={filters.specialization} onChange={(e) => change({ specialization: e.target.value })} className={FIELD}>
          <option value="">{t("All specialties")}</option>
          {(data?.specializations || []).map((s) => <option key={s} value={s}>{t(s)}</option>)}
        </select>
        <button type="submit" className={PRIMARY}>{t("Search")}</button>
      </form>
      <Notice>{te(error)}</Notice>
      {!data && loading && <Loading />}
      {data && (
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          {!data.items.length && <p role="status" className="mt-5 text-sm text-[#666666]">{filters.q || filters.specialization ? t("No doctor matched.") : t("No verified doctor is taking appointments yet.")}</p>}
          <ul className="mt-3 divide-y divide-black/10">
            {data.items.map((doctor) => (
              <li key={doctor.id} className="flex flex-wrap items-center justify-between gap-4 py-5">
                <div className="min-w-0 flex-1 basis-72"><DoctorFacts doctor={doctor} /></div>
                <button type="button" onClick={() => setDoctorId(doctor.id)} className={PRIMARY}>{t("See free times")}</button>
              </li>
            ))}
          </ul>
          <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => change({ page })} />
        </div>
      )}
    </section>
  );
}
