"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import AuthCard, { BUTTON_CLASS, CONTACT_EMAIL, INPUT_CLASS, Notice } from "@/components/AuthCard";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const { t, te, language } = useI18n();
  const [email, setEmail] = useState("");
  const [available, setAvailable] = useState(true);
  const { busy, error, done, run } = useSubmit(() =>
    apiFetch("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email: email.trim(), language }),
    })
  );

  useEffect(() => {
    let active = true;
    apiFetch("/api/auth/options")
      .then((data) => active && setAvailable(data.email_enabled))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  if (!available) {
    return (
      <AuthCard title="Reset your password">
        <Notice>
          {t("Password reset by email is not available right now.")}{" "}
          {CONTACT_EMAIL && t("To get help with your account, email {0}.", CONTACT_EMAIL)}
        </Notice>
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Reset your password"
      intro="Enter the email of your account and we will send you a link to choose a new password."
    >
      <Notice>{te(error)}</Notice>
      <Notice kind="success">{te(done)}</Notice>
      <form
        className="mt-6 space-y-5"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <div>
          <label htmlFor="forgot-email" className="block text-xs font-bold uppercase tracking-wider text-[#111111]">{t("Email Address")}</label>
          <input
            id="forgot-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="name@example.com"
            className={INPUT_CLASS}
          />
        </div>
        <button type="submit" disabled={busy || !email.trim()} className={BUTTON_CLASS}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          {busy ? t("Sending...") : t("Send reset link")}
        </button>
      </form>
    </AuthCard>
  );
}
