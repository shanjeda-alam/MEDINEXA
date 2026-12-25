"use client";

import { useEffect, useState } from "react";
import { ExternalLink } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import ReasonForm from "@/components/ReasonForm";
import ChangeList from "@/components/doctor/ChangeList";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiBlob, apiFetch } from "@/lib/api";
import { BMDC_TYPES, DOCUMENTS, FIELD_LABELS, STATUS_LABELS } from "@/lib/doctor";

const TABS = [
  { state: "pending", label: "Waiting for review" },
  { state: "changes", label: "Changes to review" },
  { state: "approved", label: "Verified" },
  { state: "rejected", label: "Not approved" },
  { state: "revoked", label: "Verification ended" },
];
const CHECKS = [
  { key: "checked_bmdc", label: "I found this number, name and photo on the official BMDC website, and the registration is active." },
  { key: "checked_identity", label: "The ID document shows the same person." },
  { key: "checked_qualifications", label: "The certificates support the qualifications and specialization." },
];

function DocumentView({ userId, item }) {
  const { t, te } = useI18n();
  const [url, setUrl] = useState("");
  const { busy, error, run } = useSubmit(async () => {
    setUrl(URL.createObjectURL(await apiBlob(`/api/admin/doctors/${userId}/documents/${item.kind}`)));
  });
  useEffect(() => () => url && URL.revokeObjectURL(url), [url]);
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <span className="font-semibold">{t(item.label)}</span>
        <button type="button" disabled={busy} onClick={() => (url ? setUrl("") : run())} className={SECONDARY}>{url ? t("Close") : t("View")}</button>
      </div>
      <Notice>{te(error)}</Notice>
      {/* eslint-disable-next-line @next/next/no-img-element -- a private file, held only in this tab's memory */}
      {url && <img src={url} alt={t(item.label)} className="mt-3 w-full rounded-2xl border border-black/10" />}
    </li>
  );
}

function Decision({ item, onDone }) {
  const { t, te } = useI18n();
  const [checks, setChecks] = useState({});
  const { busy, error, run } = useSubmit(async (path, body) => {
    onDone(await apiFetch(`/api/admin/doctors/${item.user_id}/${path}`, { method: "POST", body: JSON.stringify({ version: item.version, ...body }) }));
  });
  const box = "mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]";
  const tick = (key, label) => (
    <label key={key} className="mt-3 flex gap-3 text-sm text-[#333333]">
      <input type="checkbox" checked={Boolean(checks[key])} onChange={(e) => setChecks((current) => ({ ...current, [key]: e.target.checked }))} className={box} />
      {t(label)}
    </label>
  );
  if (item.status === "pending") {
    const blocked = !item.email_verified || item.suspended;
    return (
      <div className="mt-5 border-t border-black/10 pt-4">
        <a href="https://verify.bmdc.org.bd/" target="_blank" rel="noopener noreferrer" className={SECONDARY}>
          <ExternalLink className="h-4 w-4" aria-hidden="true" />{t("Open the official BMDC search")}
        </a>
        {CHECKS.map(({ key, label }) => tick(key, label))}
        {blocked && <Notice>{t("Only an active, ordinary account with a confirmed email can be approved.")}</Notice>}
        <Notice>{te(error)}</Notice>
        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" disabled={busy || blocked || !CHECKS.every(({ key }) => checks[key])} onClick={() => run("approve", checks)} className={PRIMARY}>{t("Approve doctor")}</button>
          <ReasonForm label="Reject" note="The doctor can correct the application and send it again." busy={busy} error="" onSend={(reason) => run("reject", { reason })} />
        </div>
      </div>
    );
  }
  if (item.status !== "approved") return null;
  return (
    <div className="mt-5 space-y-4 border-t border-black/10 pt-4">
      {item.pending_changes && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4">
          <p className="text-sm font-bold text-amber-900">{t("Changes to review")}</p>
          <ChangeList profile={item} />
          {tick("checked_changes", "I checked these changes with the doctor or an official source.")}
          <div className="mt-4 flex flex-wrap gap-2">
            <button type="button" disabled={busy || !checks.checked_changes} onClick={() => run("changes/approve", { checked_changes: true })} className={PRIMARY}>{t("Approve changes")}</button>
            <ReasonForm label="Reject changes" note="The old verified details stay in place." busy={busy} error="" onSend={(reason) => run("changes/reject", { reason })} />
          </div>
        </div>
      )}
      <Notice>{te(error)}</Notice>
      <ReasonForm label="End verification" note="Doctor access stops at once and the account becomes a patient account again." busy={busy} error="" onSend={(reason) => run("revoke", { reason })} />
    </div>
  );
}

function Application({ userId, onChanged, onClose }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const { data, error } = useAdminData(`/api/admin/doctors/${userId}`);
  const [changed, setChanged] = useState(null);
  const item = changed || data;
  const has = new Set((item?.documents || []).map((d) => d.kind));
  return (
    <section className={CARD}>
      <button type="button" onClick={onClose} className={SECONDARY}>{t("Back to the list")}</button>
      <Notice>{te(error)}</Notice>
      {!item && !error && <Loading />}
      {item && (
        <>
          {changed && <Notice kind="success">{t("Done.")}</Notice>}
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <h2 data-source-text className="text-xl font-bold text-[#111111]">{item.full_name}</h2>
            <Badge tone={item.status === "approved" ? "good" : ["rejected", "revoked"].includes(item.status) ? "bad" : "plain"}>{t(STATUS_LABELS[item.status])}</Badge>
          </div>
          <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
            {[
              ["BMDC registration", <>{t(BMDC_TYPES[item.bmdc_type])} · <span data-source-text>{item.bmdc_number}</span></>],
              ["Sent", dateTime(item.submitted_at)],
              [FIELD_LABELS.specialization, t(item.specialization)],
              [FIELD_LABELS.qualifications, <span key="q" data-source-text>{item.qualifications}</span>],
              [FIELD_LABELS.experience_years, t("{0}", item.experience_years)],
              [FIELD_LABELS.workplace, <span key="w" data-source-text>{item.workplace}, {item.workplace_address}</span>],
              ["Mobile number", <span key="p" data-source-text>{item.phone}</span>],
              ["Account", <span key="e"><span data-source-text>{item.account_name}, {item.email}</span> · {item.email_verified ? t("Email confirmed") : t("Email not confirmed")}</span>],
            ].map(([label, value]) => (
              <div key={label}><dt className="text-xs text-[#666666]">{t(label)}</dt><dd className="break-words font-semibold text-[#111111]">{value}</dd></div>
            ))}
          </dl>
          {item.bio && <p data-source-text className="mt-4 text-sm text-[#444444]">{item.bio}</p>}
          {item.decision_reason && <p className="mt-4 rounded-2xl bg-[#F8F7F4] p-3 text-sm text-[#A52A1C]">{t("Last reason given: {0}", item.decision_reason)}</p>}
          <h3 className="mt-6 text-sm font-bold text-[#111111]">{t("Documents")}</h3>
          <p className="text-xs text-[#666666]">{t("Every document you open is recorded in the audit log.")}</p>
          <ul className="divide-y divide-black/10">
            {DOCUMENTS.filter(({ kind }) => has.has(kind)).map((doc) => <DocumentView key={doc.kind} userId={item.user_id} item={doc} />)}
            {!has.size && <li className="py-3 text-sm text-[#666666]">{t("The documents have been deleted, as our privacy policy says.")}</li>}
          </ul>
          <Decision key={`${item.version}-${item.status}`} item={item} onDone={(next) => { setChanged(next); onChanged(); }} />
        </>
      )}
    </section>
  );
}

export default function AdminDoctorsPage() {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const [filter, setFilter] = useState({ state: "pending", page: 1 });
  const [openId, setOpenId] = useState(null);
  const { data, error, loading, reload } = useAdminData(`/api/admin/doctors?${new URLSearchParams(filter)}`);
  const count = (state) => ({ pending: data?.waiting, changes: data?.changes_waiting })[state] || 0;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {openId ? <Application key={openId} userId={openId} onChanged={reload} onClose={() => setOpenId(null)} /> : (
        <section className={CARD}>
          <div role="group" aria-label={t("Status")} className="flex flex-wrap gap-2">
            {TABS.map((tab) => (
              <button
                key={tab.state}
                type="button"
                aria-pressed={filter.state === tab.state}
                onClick={() => setFilter({ state: tab.state, page: 1 })}
                className={`rounded-full px-4 py-2 text-xs font-semibold ${filter.state === tab.state ? "bg-[#111111] text-white" : "bg-[#F8F7F4] text-[#111111] hover:text-[#E9432E]"}`}
              >
                {t(tab.label)}{count(tab.state) > 0 && ` (${t("{0}", count(tab.state))})`}
              </button>
            ))}
          </div>
          <Notice>{te(error)}</Notice>
          {!data && loading && <Loading />}
          {data && (
            <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
              {!data.items.length && <p className="mt-5 text-sm text-[#666666]">{t("Nothing here.")}</p>}
              <ul className="mt-3 divide-y divide-black/10">
                {data.items.map((item) => (
                  <li key={item.user_id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                    <div>
                      <p data-source-text className="text-sm font-bold text-[#111111]">{item.full_name}</p>
                      <p className="text-xs text-[#666666]">{t(item.specialization)} · {t("Sent {0}", dateTime(item.submitted_at))}</p>
                    </div>
                    <button type="button" onClick={() => setOpenId(item.user_id)} aria-label={t("Open account {0}", item.user_id)} className={SECONDARY}>{t("Open")}</button>
                  </li>
                ))}
              </ul>
              <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((current) => ({ ...current, page }))} />
            </div>
          )}
        </section>
      )}
    </div>
  );
}
