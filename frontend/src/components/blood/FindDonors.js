"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { BLOOD_GROUPS } from "@/lib/blood";
import { post, Where } from "./shared";

function Donor({ donor, request, onNeed }) {
  const { t, te } = useI18n();
  const asked = useSubmit(() => post(`/api/blood/requests/${request.id}/ask`, { donor_id: donor.id }));
  return (
    <li className="rounded-3xl bg-[#F8F7F4] p-5 text-sm" data-donor={donor.id}>
      <div className="flex flex-wrap items-center gap-2">
        <span data-source-text className="font-bold text-[#111111]">{donor.shown_name}</span>
        <Badge tone="dark">{donor.blood_group}</Badge>
        {donor.near && <Badge tone="good">{t("Same area")}</Badge>}
      </div>
      <p className="mt-1 text-[#444444]"><Where {...donor} /></p>
      <p className="mt-1 text-xs text-[#666666]">{donor.resting ? t("Donated recently. Cannot be asked yet.") : t("Says they are available")}</p>
      {!donor.resting && (
        <div className="mt-3">
          {asked.done
            ? <Notice kind="success">{t("Asked. We will tell you if this donor accepts.")}</Notice>
            : request
              ? <button type="button" disabled={asked.busy} onClick={asked.run} className={SECONDARY}>{t("Ask this donor")}</button>
              : <button type="button" onClick={onNeed} className={SECONDARY}>{t("Make a request first")}</button>}
          <Notice>{te(asked.error)}</Notice>
        </div>
      )}
    </li>
  );
}

function Results({ query, setQuery, onNeed }) {
  const { t, te } = useI18n();
  const { data, error, loading } = useAdminData(`/api/blood/donors?${new URLSearchParams(query)}`);
  const mine = useAdminData("/api/blood/requests");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const request = mine.data?.items.find((r) => r.status === "open" && r.blood_group === query.blood_group);
  return (
    <div aria-busy={loading} className={`mt-6 ${loading ? "opacity-60" : ""}`}>
      <p role="status" className="text-sm font-semibold text-[#444444]">{data.total ? t("Donors found: {0}", data.total) : t("No donor found for this search. Please contact a hospital blood bank.")}</p>
      <ul className="mt-4 grid gap-4 md:grid-cols-2">{data.items.map((donor) => <Donor key={donor.id} donor={donor} request={request} onNeed={onNeed} />)}</ul>
      <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setQuery({ ...query, page })} />
    </div>
  );
}

export default function FindDonors({ ready, onNeed }) {
  const { t, te } = useI18n();
  const places = useAdminData("/api/blood/places");
  const [form, setForm] = useState({ blood_group: "", division: "", district: "", area: "", available: "now" });
  const [query, setQuery] = useState(null);
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  if (places.error) return <Notice>{te(places.error)}</Notice>;
  if (!places.data) return <Loading />;
  const select = (key, label, first, names, props) => (
    <select aria-label={t(label)} value={form[key]} onChange={(e) => set({ [key]: e.target.value, ...(key === "division" && { district: "" }) })} className={FIELD} {...props}>
      <option value="">{t(first)}</option>
      {names.map((name) => <option key={name} value={name}>{t(name)}</option>)}
    </select>
  );
  return (
    <section className={CARD}>
      <h2 className="text-base font-bold text-[#111111]">{t("Find donors")}</h2>
      <p className="mt-1 text-sm text-[#666666]">{t("Only donors who agreed to be listed are shown. Phone numbers are never shown here: a donor shares theirs only after accepting your request.")}</p>
      <form className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3" onSubmit={(e) => { e.preventDefault(); setQuery({ ...form, page: 1 }); }}>
        {select("blood_group", "Blood Group", "Blood Group", BLOOD_GROUPS, { required: true })}
        {select("division", "Division", "Division", Object.keys(places.data), { required: true })}
        {select("district", "District", "All Districts", places.data[form.division] || [], { disabled: !form.division })}
        <input type="text" aria-label={t("Area")} placeholder={t("Area")} maxLength={60} value={form.area} onChange={(e) => set({ area: e.target.value })} className={FIELD} />
        <select aria-label={t("Availability")} value={form.available} onChange={(e) => set({ available: e.target.value })} className={FIELD}>
          <option value="now">{t("Available now")}</option>
          <option value="all">{t("Also show recent donors")}</option>
        </select>
        <button type="submit" disabled={!ready} className={PRIMARY}>{t("Search")}</button>
      </form>
      {query && <Results query={query} setQuery={setQuery} onNeed={onNeed} />}
    </section>
  );
}
