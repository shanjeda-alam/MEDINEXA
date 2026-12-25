"use client";

import { useEffect, useState } from "react";
import { Mail } from "lucide-react";
import { useDashboardUser } from "@/components/dashboard/DashboardContext";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

export default function VerifyEmailBanner() {
  const { t, te, language } = useI18n();
  const { user } = useDashboardUser();
  const [available, setAvailable] = useState(false);
  const { busy, error, done, run } = useSubmit(() =>
    apiFetch("/api/auth/resend-verification", { method: "POST", body: JSON.stringify({ language }) })
  );

  useEffect(() => {
    let active = true;
    if (user?.email_verified) return undefined;
    apiFetch("/api/auth/options")
      .then((data) => active && setAvailable(data.email_enabled))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user?.email_verified]);

  if (!available || user?.email_verified) return null;
  return (
    <div role="status" className="mx-auto mb-5 flex max-w-6xl flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-medium text-amber-900">
      <span className="flex items-center gap-2">
        <Mail className="h-4 w-4 shrink-0" aria-hidden="true" />
        {te(error || done) || t("Your email address is not confirmed yet.")}
      </span>
      {!done && (
        <button type="button" onClick={run} disabled={busy} className="rounded-full bg-[#111111] px-4 py-1.5 font-semibold text-white hover:bg-[#E9432E] disabled:opacity-60">
          {busy ? t("Sending...") : t("Send confirmation link")}
        </button>
      )}
    </div>
  );
}
