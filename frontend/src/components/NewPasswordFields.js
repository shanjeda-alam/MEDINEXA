"use client";

import { INPUT_CLASS } from "@/components/AuthCard";
import { useI18n } from "@/i18n/I18nProvider";

export function passwordProblem(password, confirm) {
  if (password.length < 8) return "Password must be at least 8 characters long.";
  if (password !== confirm) return "Passwords do not match.";
  return "";
}

export function PasswordField({ id, label, value, onChange, autoComplete = "new-password" }) {
  const { t } = useI18n();
  return (
    <div>
      <label htmlFor={id} className="block text-xs font-bold uppercase tracking-wider text-[#111111]">{t(label)}</label>
      <input
        id={id}
        type="password"
        required
        autoComplete={autoComplete}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={INPUT_CLASS}
      />
    </div>
  );
}
