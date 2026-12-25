"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Loader2, Upload } from "lucide-react";
import AuthCard, { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, PRIMARY, SECONDARY, useDates } from "@/components/admin/ui";
import { ContactFields, detailsProblem, emptyDetails, ReviewedFields, SelectField, TextField, toBody } from "@/components/doctor/fields";
import { PasswordField, passwordProblem } from "@/components/NewPasswordFields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch, uploadWithProgress } from "@/lib/api";
import { BMDC_TYPES, DOCUMENTS, STATUS_LABELS } from "@/lib/doctor";

const REQUIRED = ["full_name", "phone", "bmdc_type", "bmdc_number", "specialization", "qualifications", "experience_years", "workplace", "workplace_address"];
const TITLE = "text-lg font-bold text-[#111111]";

function AccountStep({ onReady }) {
  const { t, te } = useI18n();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const set = (next) => setForm((current) => ({ ...current, ...next }));
  const { busy, error, run } = useSubmit(async () => {
    if (form.name.trim().length < 2) throw new Error("Full name must be at least 2 characters.");
    if (!form.email.trim()) throw new Error("Please enter a valid email address.");
    const problem = passwordProblem(form.password, form.confirm);
    if (problem) throw new Error(problem);
    await apiFetch("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name: form.name.trim(), email: form.email.trim(), password: form.password, confirm_password: form.confirm }),
    });
    await onReady();
  });
  return (
    <section className={`mt-6 ${CARD}`}>
      <h2 className={TITLE}>{t("Step 1: Create an account")}</h2>
      <p className="mt-1 text-sm text-[#666666]">
        {t("Already have an account?")} <Link href="/login" className="font-semibold text-[#E9432E]">{t("Sign in")}</Link>{" "}
        {t("first, then come back to this page.")}
      </p>
      <Notice>{te(error)}</Notice>
      <form
        noValidate
        className="mt-4 grid gap-4 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <TextField id="acc-name" label="Full Name" autoComplete="name" value={form.name} onChange={(v) => set({ name: v })} maxLength={150} />
        <TextField id="acc-email" label="Email Address" type="email" autoComplete="email" value={form.email} onChange={(v) => set({ email: v })} />
        <PasswordField id="acc-password" label="Password" value={form.password} onChange={(v) => set({ password: v })} />
        <PasswordField id="acc-confirm" label="Confirm Password" value={form.confirm} onChange={(v) => set({ confirm: v })} />
        <button type="submit" disabled={busy} className={`sm:col-span-2 ${PRIMARY}`}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
          {t("Create account and continue")}
        </button>
      </form>
    </section>
  );
}

function DetailsStep({ profile, name, onSaved }) {
  const { t, te } = useI18n();
  const [form, setForm] = useState(() => emptyDetails(profile, name));
  const set = (next) => setForm((current) => ({ ...current, ...next }));
  const { busy, error, done, run } = useSubmit(async () => {
    const problem = detailsProblem(form, REQUIRED);
    if (problem) throw new Error(problem);
    onSaved(await apiFetch("/api/doctor/application", { method: "PUT", body: toBody(form) }));
  });
  return (
    <section className={`mt-6 ${CARD}`}>
      <h2 className={TITLE}>{t("Step 2: Your professional details")}</h2>
      <p className="mt-1 text-sm text-[#666666]">{t("We compare these details with the official BMDC register and your documents.")}</p>
      <form
        noValidate
        className="mt-4 grid gap-4 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <SelectField id="doc-type" label="BMDC registration type" value={form.bmdc_type} onChange={(v) => set({ bmdc_type: v })} options={Object.entries(BMDC_TYPES)} />
        <TextField id="doc-bmdc" label="BMDC registration number" hint="Only the number on your certificate" value={form.bmdc_number} onChange={(v) => set({ bmdc_number: v })} maxLength={20} />
        <ReviewedFields form={form} set={set} />
        <ContactFields form={form} set={set} />
        <div className="sm:col-span-2">
          <button type="submit" disabled={busy} className={PRIMARY}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
            {t("Save details")}
          </button>
          <Notice>{te(error)}</Notice>
          <Notice kind="success">{te(done)}</Notice>
        </div>
      </form>
    </section>
  );
}

function DocumentRow({ item, uploaded, onSaved }) {
  const { t, te } = useI18n();
  const [progress, setProgress] = useState(null);
  const { busy, error, run } = useSubmit(async (file) => {
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type))
      throw new Error("Unsupported image format. Please upload a JPEG, PNG, or WebP file.");
    if (file.size > 5 * 1024 * 1024) throw new Error("Image file exceeds the 5 MB size limit.");
    const data = new FormData();
    data.append("kind", item.kind);
    data.append("file", file);
    onSaved(await uploadWithProgress("/api/doctor/documents", data, setProgress));
  });
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="flex min-w-0 items-center gap-2 text-sm font-semibold text-[#111111]">
          {uploaded && <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />}
          {t(item.label)}
          {uploaded && <Badge tone="good">{t("Uploaded")}</Badge>}
        </span>
        <label className={`cursor-pointer focus-within:ring-2 focus-within:ring-[#E9432E]/40 ${SECONDARY} ${busy ? "pointer-events-none opacity-60" : ""}`}>
          <Upload className="h-4 w-4" aria-hidden="true" />
          {busy ? t("Uploading {0}%", progress ?? 0) : uploaded ? t("Replace photo") : t("Choose photo")}
          <input
            type="file"
            className="sr-only"
            accept="image/jpeg,image/png,image/webp"
            aria-label={t(item.label)}
            disabled={busy}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) run(file);
            }}
          />
        </label>
      </div>
      <Notice>{te(error)}</Notice>
    </li>
  );
}

function SendStep({ ready, onSent }) {
  const { t, te } = useI18n();
  const [truthful, setTruthful] = useState(false);
  const [consent, setConsent] = useState(false);
  const { busy, error, run } = useSubmit(async () => {
    onSent(await apiFetch("/api/doctor/application/submit", { method: "POST", body: JSON.stringify({ truthful, consent }) }));
  });
  const box = "mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]";
  return (
    <section className={`mt-6 ${CARD}`}>
      <h2 className={TITLE}>{t("Step 4: Send for review")}</h2>
      <label className="mt-4 flex gap-3 text-sm text-[#333333]">
        <input id="doc-truthful" type="checkbox" checked={truthful} onChange={(e) => setTruthful(e.target.checked)} className={box} />
        {t("These details and documents are true and belong to me.")}
      </label>
      <label className="mt-3 flex gap-3 text-sm text-[#333333]">
        <input id="doc-consent" type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className={box} />
        {t("I agree that Medinexa admins may view my documents to verify me. They are stored encrypted. The ID photo is deleted 30 days after the decision.")}
      </label>
      <Notice>{te(error)}</Notice>
      <button type="button" disabled={busy || !ready || !truthful || !consent} onClick={run} className={`mt-5 ${PRIMARY}`}>
        {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
        {t("Send application")}
      </button>
      {!ready && <p className="mt-2 text-xs text-[#666666]">{t("Save your details and upload all three photos first.")}</p>}
    </section>
  );
}

function StatusCard({ user, profile, onChange }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const { busy, error, run } = useSubmit(async () => {
    onChange(await apiFetch("/api/doctor/application/withdraw", { method: "POST" }));
  });
  const tone = { approved: "good", rejected: "bad", revoked: "bad" }[profile.status] || "plain";
  return (
    <section className={`mt-6 ${CARD}`}>
      <div className="flex flex-wrap items-center gap-3">
        <h2 className={TITLE}>{t("Your application")}</h2>
        <Badge tone={tone}>{t(STATUS_LABELS[profile.status])}</Badge>
      </div>
      {profile.status === "pending" && (
        <>
          <p className="mt-2 text-sm text-[#444444]">{t("Sent {0}. An admin checks every application by hand. You will see the decision on this page.", dateTime(profile.submitted_at))}</p>
          {!user.email_verified && <p className="mt-2 text-sm font-semibold text-[#A52A1C]">{t("Please confirm your email address. We cannot approve an account without it.")}</p>}
          <button type="button" disabled={busy} onClick={run} className={`mt-4 ${SECONDARY}`}>{t("Withdraw and edit")}</button>
        </>
      )}
      {profile.status === "approved" && <a href="/doctor" className={`mt-4 ${PRIMARY}`}>{t("Open Doctor Dashboard")}</a>}
      {["rejected", "revoked"].includes(profile.status) && (
        <p className="mt-2 text-sm text-[#444444]">{t("Correct your details below and send the application again.")}</p>
      )}
      {profile.decision_reason && profile.status !== "approved" && (
        <p className="mt-2 rounded-2xl bg-[#F8F7F4] p-3 text-sm text-[#A52A1C]">{t("Reason from the admin: {0}", profile.decision_reason)}</p>
      )}
      <Notice>{te(error)}</Notice>
    </section>
  );
}

export default function DoctorRegisterPage() {
  const { t, te } = useI18n();
  const [state, setState] = useState({ loading: true, user: null, data: null, open: true, error: "" });

  const load = useCallback(async () => {
    try {
      const options = await apiFetch("/api/auth/options");
      const user = await apiFetch("/api/auth/me").catch((err) => {
        if (err.status === 401 || err.status === 403) return null;
        throw err;
      });
      const data = user ? await apiFetch("/api/doctor/application") : null;
      setState({ loading: false, user, data, open: options.doctor_registration, error: "" });
    } catch (err) {
      setState((current) => ({ ...current, loading: false, error: err.message }));
    }
  }, []);

  useEffect(() => {
    // Loads once from the server; the state is set after the answer arrives.
     
    load();
  }, [load]);

  const { user, data } = state;
  const setData = (next) => setState((current) => ({ ...current, data: next }));
  const profile = data?.profile;
  const editing = user && data?.registration_open && !["pending", "approved"].includes(profile?.status);
  const uploaded = new Set((data?.documents || []).map((d) => d.kind));

  return (
    <AuthCard
      wide
      title="Doctor registration"
      intro="For doctors registered with the Bangladesh Medical and Dental Council (BMDC). An admin checks every application before a doctor account opens."
      back={user ? { href: "/dashboard", label: "Go to dashboard" } : undefined}
    >
      <Notice>{te(state.error)}</Notice>
      {state.loading ? <Loading /> : (
        <>
          {user && <p className="mt-4 text-xs text-[#666666]">{t("Signed in as {0}", user.email)}</p>}
          {!state.open && <Notice>{t("Doctor registration is not open right now. Please try again later.")}</Notice>}
          {user?.role === "admin" && <Notice>{t("Admins cannot register as doctors. Please use a separate account.")}</Notice>}
          {state.open && !user && !state.error && <AccountStep onReady={load} />}
          {profile && profile.status !== "draft" && <StatusCard user={user} profile={profile} onChange={setData} />}
          {editing && (
            <>
              <DetailsStep profile={profile} name={user.full_name} onSaved={setData} />
              <section className={`mt-6 ${CARD}`}>
                <h2 className={TITLE}>{t("Step 3: Photos of your documents")}</h2>
                <p className="mt-1 text-sm text-[#666666]">{t("Clear photos where every word can be read. JPEG, PNG or WebP, up to 5 MB each.")}</p>
                {profile ? (
                  <ul className="mt-3 divide-y divide-black/10">
                    {DOCUMENTS.map((item) => <DocumentRow key={item.kind} item={item} uploaded={uploaded.has(item.kind)} onSaved={setData} />)}
                  </ul>
                ) : (
                  <p className="mt-3 text-sm font-semibold text-[#444444]">{t("Please save your details first.")}</p>
                )}
              </section>
              <SendStep ready={Boolean(profile) && uploaded.size === DOCUMENTS.length} onSent={setData} />
            </>
          )}
        </>
      )}
    </AuthCard>
  );
}
