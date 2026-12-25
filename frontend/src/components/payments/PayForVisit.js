"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { CreditCard, Loader2 } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { FIELD, PRIMARY, SECONDARY } from "@/components/admin/ui";
import { ModeNote, Taka } from "@/components/payments/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

/** Shown on a confirmed visit with a price. Paying here is always a choice. */
export default function PayForVisit({ visit, mode }) {
  const { t, te } = useI18n();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [agreed, setAgreed] = useState(false);
  const [phone, setPhone] = useState(visit.contact_phone || "");
  const [leaving, setLeaving] = useState(false);
  const { busy, error, run } = useSubmit(async () => {
    const answer = await apiFetch("/api/payments", { method: "POST", body: JSON.stringify({ appointment_id: visit.id, phone: phone || null, consent: agreed }) });
    if (answer.gateway_url) {
      setLeaving(true);
      window.location.assign(answer.gateway_url);
    } else router.push(`/dashboard/payments#${answer.payment.reference}`);
  });
  if (!open) return <button type="button" onClick={() => setOpen(true)} className={PRIMARY}><CreditCard className="h-4 w-4" aria-hidden="true" />{mode === "demo" ? t("Try a DEMO payment") : t("Pay online")}</button>;
  return (
    <form noValidate className="w-full space-y-3 rounded-2xl border border-black/10 p-4 text-sm" onSubmit={(e) => { e.preventDefault(); run(); }}>
      <ModeNote mode={mode} />
      <p className="text-base font-bold text-[#111111]">{t("Doctor's fee")}: <Taka amount={visit.fee} /></p>
      <p className="text-xs text-[#666666]">{t("You can also pay at the clinic. If the visit is cancelled, an admin sends your money back.")}</p>
      {mode !== "demo" && (
        <label className="block max-w-sm text-xs font-bold text-[#111111]">{t("Mobile number for the payment company")}
          <input id={`pay-phone-${visit.id}`} type="tel" maxLength={30} value={phone} onChange={(e) => setPhone(e.target.value)} className={`mt-1.5 ${FIELD}`} />
        </label>
      )}
      <label className="flex gap-3 text-sm text-[#333333]">
        <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]" />
        {mode === "demo" ? t("I understand that this is a simulation and that the visit is not really paid.") : t("I agree to send my name, email, mobile number and the amount to the payment company SSLCOMMERZ. It does not learn which doctor I visit. I type my card or wallet details only on its own page.")}
      </label>
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy || leaving || !agreed} className={PRIMARY}>{(busy || leaving) && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}{mode === "demo" ? t("Continue to the DEMO") : t("Continue to payment")}</button>
        <button type="button" onClick={() => setOpen(false)} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}
