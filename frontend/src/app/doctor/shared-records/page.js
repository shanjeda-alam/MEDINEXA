"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import Viewer from "@/components/records/Viewer";
import { useI18n } from "@/i18n/I18nProvider";
import { CATEGORIES, labelOf, PURPOSES } from "@/lib/records";

function Shared({ item }) {
  const { t } = useI18n();
  const { date, dateTime } = useDates();
  const [open, setOpen] = useState(false);
  return (
    <li className="py-5 text-sm" data-shared={item.share_id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 data-source-text className="font-bold text-[#111111]">{item.title || "—"}</h3>
        <Badge>{t(labelOf(CATEGORIES, item.category))}</Badge>
      </div>
      <p className="mt-1 text-[#444444]">{t("Patient")}: <strong data-source-text>{item.patient_name}</strong> · {t("Shared for")}: {t(labelOf(PURPOSES, item.purpose))}</p>
      <p className="text-[#444444]">{item.record_date && date(`${item.record_date}T06:00:00Z`)}{item.hospital && <> · <span data-source-text>{item.hospital}</span></>}{item.doctor && <> · <span data-source-text>{item.doctor}</span></>}</p>
      <p className="text-xs text-[#666666]">{t("You can open it until {0}", dateTime(item.expires_at))}</p>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className={`mt-3 ${SECONDARY}`}>{t(open ? "Close" : "Open document")}</button>
      {open && <Viewer path={`/api/doctor/shared-records/${item.share_id}`} pages={item.pages} title={item.title} />}
    </li>
  );
}

export default function SharedRecordsPage() {
  const { t, te } = useI18n();
  const { data, error } = useAdminData("/api/doctor/shared-records");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <section className={`mx-auto max-w-5xl ${CARD}`}>
      <p className="text-sm text-[#666666]">{t("You see only documents that a patient shared with you, until the end date or until they stop. Each page you open is recorded, and the patient sees it. Use them only for this patient's care, and do not copy or pass them on without permission.")}</p>
      {!data.length && <p className="mt-4 text-sm font-semibold text-[#444444]">{t("Nobody is sharing a document with you right now.")}</p>}
      <ul className="divide-y divide-black/10">{data.map((item) => <Shared key={item.share_id} item={item} />)}</ul>
    </section>
  );
}
