"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { FIELD, PRIMARY, SECONDARY } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";

/** A button that first asks for a reason. */
export default function ReasonForm({ label, note, reasonLabel = "Reason (the doctor will see this)", busy, error = "", onSend }) {
  const { t, te } = useI18n();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  if (!open) return <button type="button" onClick={() => setOpen(true)} className={SECONDARY}>{t(label)}</button>;
  return (
    <form className="w-full space-y-3 rounded-2xl border border-black/10 bg-white p-4" onSubmit={(e) => { e.preventDefault(); onSend(reason); }}>
      <p className="text-sm text-[#444444]">{t(note)}</p>
      <label className="block text-xs font-bold text-[#111111]">
        {t(reasonLabel)}
        <input type="text" required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} className={`mt-1.5 ${FIELD}`} />
      </label>
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy || !reason.trim()} className={PRIMARY}>{t(label)}</button>
        <button type="button" onClick={() => setOpen(false)} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}
