"use client";

import { Notice } from "@/components/AuthCard";
import { Badge, CARD, useDates } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { BMDC_TYPES } from "@/lib/doctor";
import { FORMS, labelOf, MEALS, PRESCRIPTION_STATUS } from "@/lib/records";

/** One prescription, exactly as the doctor wrote it. Buttons come from the page that shows it. */
export default function PrescriptionCard({ item, error, children }) {
  const { t, te } = useI18n();
  const { date, dateTime } = useDates();
  const status = PRESCRIPTION_STATUS[item.status];
  const dead = item.status !== "active";
  const line = (label, value) => <div><dt className="inline text-[#666666]">{t(label)}: </dt><dd data-source-text className="inline">{value}</dd></div>;
  return (
    <li className={`${CARD} ${dead ? "border-2 border-[#E9432E]/40" : ""}`} data-prescription={item.number}>
      {dead && (
        <div role="note" className="mb-4 rounded-2xl bg-[#E9432E]/10 p-4 text-sm font-bold text-[#A52A1C]">
          <p>{t(item.status === "cancelled" ? "The doctor cancelled this prescription. Do not use it." : "The doctor replaced this prescription with a newer one. Do not use it.")}</p>
          <p className="mt-1 font-normal">{t("Reason")}: <span data-source-text>{item.closed_reason}</span> · {dateTime(item.closed_at)}</p>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#111111]">{t("Prescription")} <span data-source-text>{item.number}</span></h3>
        <Badge tone={status.tone}>{t(status.label)}</Badge>
        <span className="text-xs text-[#666666]">{date(item.issued_at)}</span>
      </div>
      {item.replaces && !dead && <p className="mt-2 text-sm font-semibold text-[#A52A1C]">{t("This is a correction. Do not use the earlier one.")}</p>}
      <div className="mt-3 text-sm text-[#444444]">
        <p><span data-source-text className="font-bold text-[#111111]">{item.doctor_name}</span> · <span data-source-text>{item.qualifications}</span> · {t(item.specialization)}</p>
        <p>{t("BMDC registration")}: <span data-source-text>{item.bmdc_number}</span> ({t(BMDC_TYPES[item.bmdc_type])}) · <span data-source-text>{item.workplace}</span></p>
        <p className={item.doctor_verified_now ? "text-emerald-800" : "font-semibold text-[#A52A1C]"}>{t(item.doctor_verified_now ? "Verified doctor" : "This doctor was verified when it was issued, but is no longer verified here. Ask before you use it.")}</p>
        <p className="mt-2">{t("Patient")}: <strong data-source-text>{item.patient_name}</strong> · {t(item.age_unit === "months" ? "{0} months old" : "{0} years old", item.patient_age)}</p>
      </div>
      <ol className="mt-4 space-y-3">
        {item.medicines.map((m, i) => (
          <li key={i} className={`rounded-2xl bg-[#F8F7F4] p-4 text-sm text-[#444444] ${dead ? "opacity-60" : ""}`}>
            <p className="text-base font-bold text-[#111111]"><span data-source-text>{i + 1}. {m.name} {m.strength}</span> {m.form !== "other" && t(labelOf(FORMS, m.form))}</p>
            <dl className="mt-1 grid gap-x-6 gap-y-1 sm:grid-cols-2">
              {line("Dose", m.dose)}
              {line("How often", m.frequency)}
              {line("For how long", m.duration)}
              <div><dt className="inline text-[#666666]">{t("Meals")}: </dt><dd className="inline">{t(labelOf(MEALS, m.meal))}</dd></div>
              {m.instructions && <div className="sm:col-span-2"><dt className="inline text-[#666666]">{t("Instructions")}: </dt><dd data-source-text className="inline whitespace-pre-wrap">{m.instructions}</dd></div>}
            </dl>
          </li>
        ))}
      </ol>
      {item.advice && <p className="mt-3 text-sm text-[#444444]"><strong>{t("Advice from the doctor")}:</strong> <span data-source-text className="whitespace-pre-wrap">{item.advice}</span></p>}
      <Notice>{te(error)}</Notice>
      <div className="mt-4 flex flex-wrap gap-2">{children}</div>
    </li>
  );
}
