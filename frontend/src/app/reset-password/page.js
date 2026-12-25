"use client";

import { useEffect, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import AuthCard, { BUTTON_CLASS, Notice } from "@/components/AuthCard";
import { PasswordField, passwordProblem } from "@/components/NewPasswordFields";
import { useI18n } from "@/i18n/I18nProvider";
import { takeLinkToken, useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

export default function ResetPasswordPage() {
  const { t, te } = useI18n();
  const token = useRef("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const { busy, error, done, run } = useSubmit(async () => {
    if (!token.current) throw new Error("This link is incomplete. Please open the link from your email again.");
    const problem = passwordProblem(password, confirm);
    if (problem) throw new Error(problem);
    return apiFetch("/api/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token: token.current, password }),
    });
  });

  useEffect(() => {
    token.current = takeLinkToken() || token.current;
  }, []);

  return (
    <AuthCard title="Choose a new password">
      <Notice>{te(error)}</Notice>
      <Notice kind="success">{te(done)}</Notice>
      {!done && (
        <form
          className="mt-6 space-y-5"
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            run();
          }}
        >
          <PasswordField id="new-password" label="New password" value={password} onChange={setPassword} />
          <PasswordField id="confirm-password" label="Confirm new password" value={confirm} onChange={setConfirm} />
          <p className="text-xs text-[#666666]">{t("Minimum 8 characters")}</p>
          <button type="submit" disabled={busy} className={BUTTON_CLASS}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
            {busy ? t("Saving...") : t("Save new password")}
          </button>
        </form>
      )}
    </AuthCard>
  );
}
