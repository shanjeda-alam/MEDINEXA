"use client";

import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import AuthCard, { BUTTON_CLASS, Notice } from "@/components/AuthCard";
import { useI18n } from "@/i18n/I18nProvider";
import { takeLinkToken, useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

// A button, not an automatic call: mail scanners open links and would use up the token.
export default function VerifyEmailPage() {
  const { t, te } = useI18n();
  const token = useRef("");
  const { busy, error, done, run } = useSubmit(async () => {
    if (!token.current) throw new Error("This link is incomplete. Please open the link from your email again.");
    return apiFetch("/api/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token: token.current }),
    });
  });

  useEffect(() => {
    token.current = takeLinkToken() || token.current;
  }, []);

  return (
    <AuthCard title="Confirm your email" intro={done ? "" : "Press the button to confirm that this email address is yours."}>
      <Notice>{te(error)}</Notice>
      <Notice kind="success">{te(done)}</Notice>
      {!done && (
        <button type="button" onClick={run} disabled={busy} className={`mt-6 ${BUTTON_CLASS}`}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          {t("Confirm email address")}
        </button>
      )}
    </AuthCard>
  );
}
