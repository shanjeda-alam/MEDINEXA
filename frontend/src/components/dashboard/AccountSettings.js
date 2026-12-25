"use client";

import { useState } from "react";
import { Download, KeyRound, Loader2, Trash2 } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { PasswordField, passwordProblem } from "@/components/NewPasswordFields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

const CARD = "rounded-[2rem] bg-[#FFFFFF] p-7 shadow-sm ring-1 ring-black/5";
const TITLE = "font-editorial text-2xl font-bold uppercase text-[#111111]";
const PRIMARY =
  "inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3 text-sm font-semibold text-white transition-colors hover:bg-[#FF6333] disabled:opacity-60";
const SECONDARY =
  "inline-flex items-center gap-2 rounded-full border border-black/15 bg-white px-6 py-2.5 text-sm font-semibold text-[#111111] transition-colors hover:border-[#E9432E] hover:text-[#E9432E] disabled:opacity-60";

function ChangePassword() {
  const { t, te } = useI18n();
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const { busy, error, done, run } = useSubmit(async () => {
    const problem = passwordProblem(password, confirm);
    if (problem) throw new Error(problem);
    const data = await apiFetch("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: current, new_password: password }),
    });
    setCurrent("");
    setPassword("");
    setConfirm("");
    return data;
  });

  return (
    <section className={CARD}>
      <div className="flex items-center gap-2.5">
        <KeyRound className="h-5 w-5 text-[#E9432E]" aria-hidden="true" />
        <h2 className={TITLE}>{t("Password and security")}</h2>
      </div>
      <p className="mt-2 text-sm text-[#666666]">{t("Changing your password signs you out on every other device.")}</p>
      <Notice>{te(error)}</Notice>
      <Notice kind="success">{te(done)}</Notice>
      <form
        className="mt-5 space-y-5"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <div className="grid gap-4 sm:grid-cols-3">
          <PasswordField id="current-password" label="Current password" value={current} onChange={setCurrent} autoComplete="current-password" />
          <PasswordField id="change-new-password" label="New password" value={password} onChange={setPassword} />
          <PasswordField id="change-confirm-password" label="Confirm new password" value={confirm} onChange={setConfirm} />
        </div>
        <button type="submit" disabled={busy || !current || !password} className={PRIMARY}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          {t("Change password")}
        </button>
      </form>
    </section>
  );
}

function YourData() {
  const { t, te } = useI18n();
  const [confirming, setConfirming] = useState(false);
  const [password, setPassword] = useState("");
  const [exportError, setExportError] = useState("");
  const { busy, error, run } = useSubmit(() =>
    apiFetch("/api/account/delete", { method: "POST", body: JSON.stringify({ password }) })
  );

  async function download() {
    setExportError("");
    try {
      const data = await apiFetch("/api/account/export");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = "medinexa-my-data.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setExportError(err.message || "Could not download your data.");
    }
  }

  return (
    <section className={CARD}>
      <h2 className={TITLE}>{t("Your data")}</h2>
      <p className="mt-2 text-sm text-[#666666]">{t("Download a copy of everything saved in your account: profile, chats, donor details, blood requests, record details, lab values and prescriptions. Your uploaded files are on the Medical Records page.")}</p>
      <Notice>{te(exportError)}</Notice>
      <button type="button" onClick={download} className={`mt-4 ${SECONDARY}`}>
        <Download className="h-4 w-4" aria-hidden="true" />
        {t("Download my data")}
      </button>

      <div className="mt-7 border-t border-black/10 pt-6">
        <h3 className="text-sm font-bold text-[#A52A1C]">{t("Delete account")}</h3>
        <p className="mt-1 text-sm text-[#666666]">{t("This permanently deletes your account, profile, chats, donor details, blood requests, medical records, lab values and prescriptions. Download what you want to keep first. It cannot be undone.")}</p>
        {!confirming ? (
          <button type="button" onClick={() => setConfirming(true)} className={`mt-4 ${SECONDARY}`}>
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            {t("Delete account")}
          </button>
        ) : (
          <form
            className="mt-4 max-w-sm space-y-4"
            onSubmit={async (e) => {
              e.preventDefault();
              if (await run()) window.location.replace("/");
            }}
          >
            <PasswordField id="delete-password" label="Enter your password to confirm" value={password} onChange={setPassword} autoComplete="current-password" />
            <Notice>{te(error)}</Notice>
            <div className="flex flex-wrap gap-3">
              <button type="submit" disabled={busy || !password} className={PRIMARY}>
                {busy ? t("Deleting...") : t("Delete my account permanently")}
              </button>
              <button
                type="button"
                className={SECONDARY}
                onClick={() => {
                  setConfirming(false);
                  setPassword("");
                }}
              >
                {t("Cancel")}
              </button>
            </div>
          </form>
        )}
      </div>
    </section>
  );
}

export default function AccountSettings() {
  return (
    <>
      <ChangePassword />
      <YourData />
    </>
  );
}
