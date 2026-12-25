"use client";

import { Badge } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { paymentStatus } from "@/lib/payments";

export function PaymentBadge({ payment }) {
  const { t } = useI18n();
  const { label, tone } = paymentStatus(payment);
  return <Badge tone={tone}>{t(label)}{payment.mode === "sandbox" && ` · ${t("TEST")}`}</Badge>;
}

/** "৳ 500". Bangla digits in Bangla. */
export function Taka({ amount }) {
  const { language } = useI18n();
  return <span className="whitespace-nowrap">৳ {Number(amount).toLocaleString(language === "bn" ? "bn-BD" : "en-BD")}</span>;
}

/** On every page where a simulated or test payment can appear. */
export function ModeNote({ mode }) {
  const { t } = useI18n();
  if (mode === "demo")
    return <p role="note" data-payment-demo className="rounded-2xl border-2 border-dashed border-amber-500 bg-amber-50 p-4 text-sm font-bold text-amber-950">{t("DEMO payment. Everything here is simulated. No real money moves, and no bank or wallet is contacted.")}</p>;
  if (mode === "sandbox")
    return <p role="note" className="rounded-2xl border-2 border-dashed border-amber-500 bg-amber-50 p-4 text-sm font-bold text-amber-950">{t("TEST payments. This uses the payment company's test system. No real money moves. Never type a real card.")}</p>;
  return null;
}
