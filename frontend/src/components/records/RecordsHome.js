"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import Tabs from "@/components/Tabs";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiBlob } from "@/lib/api";
import { CATEGORIES, saveFile } from "@/lib/records";
import RecordCard from "./RecordCard";
import RecordForm from "./RecordForm";
import { ShareForm, Shares } from "./Sharing";

const TABS = [{ key: "list", label: "My documents" }, { key: "sharing", label: "Sharing" }];
const EMPTY = { q: "", category: "", hospital: "", doctor: "", first: "", last: "" };

function Filters({ data, category, onSearch }) {
  const { t } = useI18n();
  const [form, setForm] = useState(EMPTY);
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  const pick = (key, label, options) => (
    <select aria-label={t(label)} value={form[key]} onChange={(e) => set({ [key]: e.target.value })} className={FIELD}>
      <option value="">{t(label)}</option>
      {options.map(([value, text, own]) => <option key={value} value={value} {...(own && { "data-source-text": true })}>{own ? text : t(text)}</option>)}
    </select>
  );
  return (
    <form className={CARD} onSubmit={(e) => { e.preventDefault(); onSearch(form); }}>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <input type="search" aria-label={t("Search your documents")} placeholder={t("Search your documents")} maxLength={100} value={form.q} onChange={(e) => set({ q: e.target.value })} className={FIELD} />
        {!category && pick("category", "All kinds", CATEGORIES)}
        {pick("hospital", "All hospitals and labs", data.hospitals.map((h) => [h, h, true]))}
        {pick("doctor", "All doctors", data.doctors.map((d) => [d, d, true]))}
        <label className="flex items-center gap-2 text-xs text-[#666666]"><span className="shrink-0">{t("From")}</span><input type="date" value={form.first} onChange={(e) => set({ first: e.target.value })} className={FIELD} /></label>
        <label className="flex items-center gap-2 text-xs text-[#666666]"><span className="shrink-0">{t("To")}</span><input type="date" value={form.last} onChange={(e) => set({ last: e.target.value })} className={FIELD} /></label>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="submit" className={PRIMARY}>{t("Search")}</button>
        <button type="button" onClick={() => { setForm(EMPTY); onSearch(EMPTY); }} className={SECONDARY}>{t("Show all")}</button>
      </div>
    </form>
  );
}

/** All documents, or only one kind. */
export default function RecordsHome({ category = "" }) {
  const { t, te } = useI18n();
  const [filter, setFilter] = useState({ ...EMPTY, page: 1 });
  const [view, setView] = useState("list");
  const [sharing, setSharing] = useState("");
  const [said, setSaid] = useState("");
  const query = Object.fromEntries(Object.entries({ ...filter, ...(category && { category }) }).filter(([, value]) => value));
  const { data, error, loading, reload } = useAdminData(`/api/records?${new URLSearchParams(query)}`);
  const all = useSubmit(async () => saveFile(await apiBlob("/api/records/all/files"), "medinexa-records.zip"));
  if (!data) return error ? <Notice>{te(error)}</Notice> : <Loading />;
  const ready = data.open && data.email_verified;
  const refresh = (message = "") => { setSaid(message); setView("list"); setSharing(""); reload(); };
  if (view === "add") return <div className="mx-auto max-w-5xl"><RecordForm category={category} onSaved={() => refresh("The document was added.")} onBack={() => setView("list")} /></div>;
  if (sharing) return <div className="mx-auto max-w-5xl"><ShareForm recordId={sharing} records={data.items} onDone={() => { refresh("Shared. You can stop sharing at any time."); setView("sharing"); }} onBack={() => setSharing("")} /></div>;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {!data.open && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t(data.used.records ? "New documents cannot be added right now. You can still view, download and delete yours." : "Medical records are not open right now.")}</p>}
      {data.open && !data.email_verified && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("Please confirm your email address first. You can do this on the My Profile page.")}</p>}
      {(data.open || data.used.records > 0) && (
        <section className={CARD}>
          <p className="text-sm text-[#444444]">{t("Your documents are stored encrypted. A doctor sees one only if you share it, and no admin page can open them.")}</p>
          <p className="mt-2 text-xs text-[#666666]">{t("Used: {0} of {1} documents, {2} of {3} MB", data.used.records, data.used.max_records, Math.ceil(data.used.bytes / 1048576), data.used.max_bytes / 1048576)}</p>
          <Notice>{te(all.error)}</Notice>
          <div className="mt-4 flex flex-wrap gap-2">
            {ready && <button type="button" onClick={() => { setSaid(""); setView("add"); }} className={PRIMARY}>{t("Add a document")}</button>}
            {data.used.records > 0 && !category && <button type="button" disabled={all.busy} onClick={all.run} className={SECONDARY}>{t("Download all my files")}</button>}
          </div>
        </section>
      )}
      <Tabs name="Medical Records" items={TABS} value={view} onChange={(key) => { setSaid(""); setView(key); }} />
      {said && <div className={`!p-5 ${CARD}`}><Notice kind="success">{t(said)}</Notice></div>}
      <Notice>{te(error)}</Notice>
      {view === "sharing" ? <Shares onChanged={reload} /> : (
        <>
          {data.used.records > 0 && <Filters data={data} category={category} onSearch={(form) => setFilter({ ...form, page: 1 })} />}
          <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
            {!data.items.length && <p className="text-sm font-semibold text-[#444444]">{t("There are no documents here.")}</p>}
            <ul className="space-y-5">{data.items.map((record) => <RecordCard key={record.id} record={record} onChanged={() => refresh()} onShare={data.open ? setSharing : null} />)}</ul>
            <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((old) => ({ ...old, page }))} />
          </div>
        </>
      )}
    </div>
  );
}
