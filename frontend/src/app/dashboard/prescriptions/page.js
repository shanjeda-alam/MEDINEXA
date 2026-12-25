"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, Loading, Pager, SECONDARY, useAdminData } from "@/components/admin/ui";
import PrescriptionCard from "@/components/records/PrescriptionCard";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiBlob } from "@/lib/api";
import { saveFile } from "@/lib/records";

function Mine({ item }) {
  const { t, language } = useI18n();
  const { busy, error, run } = useSubmit(async () => saveFile(await apiBlob(`/api/prescriptions/${item.id}/pdf?language=${language}`), `prescription-${item.number}.pdf`));
  return (
    <PrescriptionCard item={item} error={error}>
      <button type="button" disabled={busy} onClick={run} className={SECONDARY}>{t("Download PDF")}</button>
    </PrescriptionCard>
  );
}

export default function PrescriptionsPage() {
  const { t, te } = useI18n();
  const [page, setPage] = useState(1);
  const { data, error } = useAdminData(`/api/prescriptions?page=${page}`);
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {!data.open && !data.total && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("Prescriptions are not open right now.")}</p>}
      {(data.open || data.total > 0) && (
        <section className={`${CARD} text-sm text-[#444444]`}>
          <p className="font-bold text-[#111111]">{t("Written by your doctor, not by AI")}</p>
          <p className="mt-1">{t("Only a verified doctor can write or change these. Answers from the AI chat, photo and lab pages are general information and never a prescription.")}</p>
          <p className="mt-1">{t("If you feel worse or have a reaction, contact your doctor. In an emergency, call 999.")}</p>
        </section>
      )}
      {data.open && !data.items.length && <p className="text-sm font-semibold text-[#444444]">{t("You have no prescriptions yet.")}</p>}
      <ul className="space-y-5">{data.items.map((item) => <Mine key={item.id} item={item} />)}</ul>
      <Pager page={data.page} totalPages={data.total_pages} onChange={setPage} />
    </div>
  );
}
