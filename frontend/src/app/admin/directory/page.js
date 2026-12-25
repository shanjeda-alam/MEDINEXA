"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

function VisibilityCard({ summary, onChanged }) {
  const { t, te } = useI18n();
  const { busy, error, run } = useSubmit(async () => {
    await apiFetch("/api/admin/listings/visibility", { method: "PUT", body: JSON.stringify({ visible: !summary.visible }) });
    onChanged();
  });
  return (
    <section className={CARD}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl">
          <h2 className="text-base font-bold text-[#111111]">{t("Show doctor listings to patients")}</h2>
          <p className="mt-1 text-sm text-[#666666]">{t("These listings were imported from doctorsindhaka.com and are not verified. Keep them off until you have permission to publish them.")}</p>
          <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#666666]">
            <Badge tone={summary.visible ? "good" : "bad"}>
              {summary.visible ? t("Patients can see the listings") : t("Patients cannot see any doctor listing")}
            </Badge>
            {t("{0} listings, {1} hidden one by one", summary.total, summary.hidden)}
          </p>
        </div>
        <button type="button" disabled={busy} onClick={run} className={summary.visible ? SECONDARY : PRIMARY}>
          {summary.visible ? t("Hide all listings") : t("Show listings")}
        </button>
      </div>
      <Notice>{te(error)}</Notice>
    </section>
  );
}

function Listing({ item, onChanged }) {
  const { t, te } = useI18n();
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const { busy, error, run } = useSubmit(async () => {
    const options = { method: "POST", body: JSON.stringify(item.hidden ? {} : { reason }) };
    await apiFetch(`/api/admin/listings/${encodeURIComponent(item.external_key)}/${item.hidden ? "restore" : "hide"}`, options);
    setAsking(false);
    setReason("");
    onChanged();
  });
  return (
    <li className="py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1 basis-60">
          <p data-source-text className="text-sm font-bold text-[#111111]">{item.name}</p>
          <p className="text-xs text-[#666666]">{t(item.specialization)}</p>
          <p data-source-text className="text-xs text-[#666666]">{item.hospital}</p>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
            <Badge tone={item.hidden ? "bad" : "good"}>{item.hidden ? t("Hidden") : t("Shown")}</Badge>
            {item.source_url && (
              <a href={item.source_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-[#E9432E] underline">{t("Source")}</a>
            )}
          </div>
          {item.reason && <p className="mt-2 text-xs text-[#A52A1C]">{t("Hidden because: {0}", item.reason)}</p>}
        </div>
        {!asking && (
          <button type="button" disabled={busy} onClick={() => (item.hidden ? run() : setAsking(true))} className={SECONDARY}>
            {item.hidden ? t("Restore") : t("Hide")}
          </button>
        )}
      </div>
      {asking && (
        <form
          className="mt-3 flex flex-wrap items-end gap-2 rounded-2xl bg-[#F8F7F4] p-4"
          onSubmit={(e) => {
            e.preventDefault();
            run();
          }}
        >
          <label className="flex-1 basis-60 text-xs font-semibold text-[#111111]">
            {t("Reason for hiding")}
            <input type="text" required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} className={`mt-1.5 bg-white ${FIELD}`} />
          </label>
          <button type="submit" disabled={busy || !reason.trim()} className={PRIMARY}>{t("Hide")}</button>
          <button type="button" onClick={() => setAsking(false)} className={SECONDARY}>{t("Cancel")}</button>
        </form>
      )}
      <Notice>{te(error)}</Notice>
    </li>
  );
}

export default function AdminDirectoryPage() {
  const { t, te } = useI18n();
  const [draft, setDraft] = useState("");
  const [filters, setFilters] = useState({ q: "", state: "", page: 1 });
  const { data, error, loading, reload } = useAdminData(`/api/admin/listings?${new URLSearchParams(filters)}`);
  const change = (next) => setFilters((current) => ({ ...current, page: 1, ...next }));

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Notice>{te(error)}</Notice>
      {!data && loading && <Loading />}
      {data && <VisibilityCard summary={data.summary} onChanged={reload} />}
      <section className={CARD}>
        <form
          className="grid gap-3 sm:grid-cols-[1fr_auto_auto]"
          onSubmit={(e) => {
            e.preventDefault();
            change({ q: draft });
          }}
        >
          <input type="search" value={draft} maxLength={100} onChange={(e) => setDraft(e.target.value)} aria-label={t("Search by doctor, hospital or specialty")} placeholder={t("Search by doctor, hospital or specialty")} className={FIELD} />
          <select aria-label={t("Status")} value={filters.state} onChange={(e) => change({ state: e.target.value })} className={FIELD}>
            <option value="">{t("Any status")}</option>
            <option value="shown">{t("Shown")}</option>
            <option value="hidden">{t("Hidden")}</option>
          </select>
          <button type="submit" className={PRIMARY}>{t("Search")}</button>
        </form>
        {data && (
          <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
            {!data.total && <p role="status" className="mt-5 text-sm text-[#666666]">{t("No listings matched.")}</p>}
            <ul className="mt-2 divide-y divide-black/10">
              {data.items.map((item) => <Listing key={item.external_key} item={item} onChanged={reload} />)}
            </ul>
            <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => change({ page })} />
          </div>
        )}
      </section>
    </div>
  );
}
