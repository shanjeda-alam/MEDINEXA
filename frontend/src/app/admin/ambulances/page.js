"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { ConfirmButton } from "@/components/blood/shared";
import { SelectField, TextField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { CHECKED_HOW, PROVIDER_STATE } from "@/lib/ambulance";

const EMPTY = { name: "", phone: "", service_area: "", division: "", district: "", area: "", address: "", latitude: "", longitude: "" };
const number = (value) => (String(value).trim() === "" ? null : Number(value));

function ProviderForm({ item, onDone, onClose }) {
  const { t, te } = useI18n();
  const { data: places } = useAdminData("/api/ambulances/places");
  const [form, setForm] = useState(() => Object.fromEntries(Object.keys(EMPTY).map((k) => [k, item?.[k] ?? ""])));
  const set = (next) => setForm((current) => ({ ...current, ...next }));
  const names = (list) => list.map((name) => [name, name]);
  const { busy, error, run } = useSubmit(async () => {
    const body = { ...form, latitude: number(form.latitude), longitude: number(form.longitude), ...(item && { version: item.version }) };
    await apiFetch(`/api/admin/ambulances${item ? `/${item.id}` : ""}`, { method: item ? "PUT" : "POST", body: JSON.stringify(body) });
    onDone();
  });
  return (
    <form noValidate className="space-y-4 rounded-2xl border border-black/10 p-4" onSubmit={(e) => { e.preventDefault(); run(); }}>
      {item && <p className="text-sm font-semibold text-amber-900">{t("After any change the service is hidden from patients until you check it again.")}</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="p-name" label="Name of the ambulance service" value={form.name} onChange={(name) => set({ name })} maxLength={150} />
        <TextField id="p-phone" label="Phone number" hint="A mobile, a landline with its area code, or a short number." type="tel" value={form.phone} onChange={(phone) => set({ phone })} maxLength={30} />
        <SelectField id="p-division" label="Division" value={form.division} onChange={(division) => set({ division, district: "" })} options={names(Object.keys(places || {}))} />
        <SelectField id="p-district" label="District" value={form.district} onChange={(district) => set({ district })} options={names(places?.[form.division] || [])} />
        <TextField id="p-serves" label="Service area" hint="Where they drive, as they told you." value={form.service_area} onChange={(service_area) => set({ service_area })} maxLength={300} />
        <TextField id="p-area" label="Area" optional value={form.area} onChange={(area) => set({ area })} maxLength={100} />
        <TextField id="p-address" label="Address of their base" optional value={form.address} onChange={(address) => set({ address })} maxLength={300} />
        <div className="grid grid-cols-2 gap-3">
          <TextField id="p-lat" label="Latitude" optional inputMode="decimal" value={form.latitude} onChange={(latitude) => set({ latitude })} maxLength={12} />
          <TextField id="p-lon" label="Longitude" optional inputMode="decimal" value={form.longitude} onChange={(longitude) => set({ longitude })} maxLength={12} />
        </div>
      </div>
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={PRIMARY}>{item ? t("Save changes") : t("Add this service")}</button>
        <button type="button" onClick={onClose} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}

function CheckForm({ item, onDone, onClose }) {
  const { t, te } = useI18n();
  const [how, setHow] = useState("");
  const [sure, setSure] = useState(false);
  const { busy, error, run } = useSubmit(async () => {
    await apiFetch(`/api/admin/ambulances/${item.id}/verify`, { method: "POST", body: JSON.stringify({ version: item.version, how, confirmed: sure }) });
    onDone();
  });
  return (
    <form noValidate className="space-y-3 rounded-2xl border border-black/10 p-4" onSubmit={(e) => { e.preventDefault(); run(); }}>
      <SelectField id={`how-${item.id}`} label="How did you check it?" value={how} onChange={setHow} options={Object.entries(CHECKED_HOW)} />
      <label className="flex gap-3 text-sm text-[#333333]">
        <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[#E9432E]" />
        {t("I checked today that this service exists, that the number reaches it, and that it agrees to be listed here.")}
      </label>
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy || !how || !sure} className={PRIMARY}>{t("Show it to patients")}</button>
        <button type="button" onClick={onClose} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}

function Provider({ item, onChanged }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const [open, setOpen] = useState("");
  const { busy, error, run } = useSubmit(async (what) => {
    if (what === "remove") await apiFetch(`/api/admin/ambulances/${item.id}`, { method: "DELETE" });
    else await apiFetch(`/api/admin/ambulances/${item.id}/unverify`, { method: "POST", body: JSON.stringify({ version: item.version }) });
    onChanged();
  });
  const state = PROVIDER_STATE[item.state];
  const close = () => setOpen("");
  return (
    <li data-provider={item.id} className="py-5 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <p data-source-text className="text-base font-bold text-[#111111]">{item.name}</p>
        <Badge tone={state.tone}>{t(state.label)}</Badge>
      </div>
      <p className="mt-1 text-[#444444]">{item.phone && <><span data-source-text className="font-semibold">{item.phone}</span> · </>}{t(item.district)} · {item.state === "demo" ? t(item.service_area) : <span data-source-text>{item.service_area}</span>}</p>
      {item.verified_at && <p className="mt-1 text-xs text-[#666666]">{t("Last checked")}: {date(item.verified_at)} · {t(CHECKED_HOW[item.verified_how])}</p>}
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        {item.state !== "demo" && !open && <button type="button" onClick={() => setOpen("check")} className={item.verified_at ? SECONDARY : PRIMARY}>{item.verified_at ? t("Check again") : t("Check and show")}</button>}
        {item.state !== "demo" && !open && <button type="button" onClick={() => setOpen("edit")} className={SECONDARY}>{t("Edit")}</button>}
        {item.verified_at && !open && <button type="button" disabled={busy} onClick={() => run("hide")} className={SECONDARY}>{t("Hide from patients")}</button>}
        {!open && <ConfirmButton label="Remove" note="This service is removed from the list for good." busy={busy} onConfirm={() => run("remove")} />}
      </div>
      {open === "check" && <CheckForm item={item} onDone={onChanged} onClose={close} />}
      {open === "edit" && <ProviderForm item={item} onDone={onChanged} onClose={close} />}
    </li>
  );
}

export default function AdminAmbulancesPage() {
  const { t, te } = useI18n();
  const [draft, setDraft] = useState("");
  const [filter, setFilter] = useState({ q: "", state: "", page: 1 });
  const [adding, setAdding] = useState(false);
  const { data, error, loading, reload } = useAdminData(`/api/admin/ambulances?${new URLSearchParams(filter)}`);
  const demo = useSubmit(async () => {
    const answer = await apiFetch(`/api/admin/ambulances/demo/${data.counts.demo ? "off" : "on"}`, { method: "PUT" });
    reload();
    return answer;
  });
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <section className={CARD}>
        <h2 className="text-base font-bold text-[#111111]">{t("Ambulance services")}</h2>
        <p className="mt-1 text-sm text-[#666666]">{t("Add only real services that you checked yourself. A wrong number costs time in an emergency. Patients see a service only while its check is less than 180 days old. After 90 days a new check is due.")}</p>
        <div className="mt-4">{adding ? <ProviderForm onDone={() => { setAdding(false); reload(); }} onClose={() => setAdding(false)} /> : <button type="button" onClick={() => setAdding(true)} className={PRIMARY}>{t("Add a service")}</button>}</div>
      </section>
      <section className="rounded-[2rem] border-2 border-dashed border-amber-500 bg-amber-50 p-5 text-sm text-amber-950 sm:p-7">
        <h2 className="text-base font-bold">{t("DEMO examples")}</h2>
        <p className="mt-1">{t("For a presentation only. They are marked DEMO, stand apart from real services, and have no phone number. Remove them before real people use the site.")}</p>
        <button type="button" disabled={demo.busy} onClick={demo.run} className={`mt-3 ${SECONDARY}`}>{data.counts.demo ? t("Remove the DEMO examples") : t("Show DEMO examples")}</button>
        <Notice>{te(demo.error)}</Notice>
      </section>
      <section className={CARD}>
        <form className="grid gap-3 sm:grid-cols-[1fr_auto_auto]" onSubmit={(e) => { e.preventDefault(); setFilter({ ...filter, q: draft, page: 1 }); }}>
          <input type="search" value={draft} maxLength={100} onChange={(e) => setDraft(e.target.value)} aria-label={t("Search by name, number or place")} placeholder={t("Search by name, number or place")} className={FIELD} />
          <select aria-label={t("Status")} value={filter.state} onChange={(e) => setFilter({ ...filter, state: e.target.value, page: 1 })} className={FIELD}>
            <option value="">{t("Any status")}</option>
            {Object.entries(PROVIDER_STATE).map(([key, { label }]) => <option key={key} value={key}>{t(label)} ({t("{0}", data.counts[key])})</option>)}
          </select>
          <button type="submit" className={SECONDARY}>{t("Search")}</button>
        </form>
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          {!data.items.length && <p className="mt-5 text-sm text-[#666666]">{t("Nothing here.")}</p>}
          <ul className="mt-2 divide-y divide-black/10">{data.items.map((item) => <Provider key={`${item.id}-${item.version}`} item={item} onChanged={reload} />)}</ul>
          <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((current) => ({ ...current, page }))} />
        </div>
      </section>
    </div>
  );
}
