"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { BadgeCheck, Loader2, Navigation, Phone } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, PRIMARY, SECONDARY, useDates } from "@/components/admin/ui";
import { SelectField } from "@/components/doctor/fields";
import { Call999 } from "@/components/PublicPage";
import { useI18n } from "@/i18n/I18nProvider";
import { apiFetch } from "@/lib/api";
import { CHECKED_HOW, PROVIDER_STATE } from "@/lib/ambulance";
import { askLocation, directionsLink, mapLink } from "@/lib/location";

const HospitalMap = dynamic(() => import("@/components/dashboard/HospitalMap"), { ssr: false });

function Provider({ item }) {
  const { t } = useI18n();
  const { date } = useDates();
  const state = PROVIDER_STATE[item.state];
  return (
    <li className="py-5" data-provider={item.id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 data-source-text className="text-base font-bold text-[#111111]">{item.name}</h3>
        <Badge tone={state.tone}>{t(state.label)}</Badge>
        {item.distance_km !== null && <span className="text-xs font-semibold text-[#444444]">{t("{0} km away, straight line", item.distance_km)}</span>}
      </div>
      <dl className="mt-2 space-y-1 text-sm text-[#444444]">
        <div><dt className="inline font-semibold">{t("Service area")}: </dt><dd data-source-text className="inline">{item.service_area}</dd></div>
        <div><dt className="inline font-semibold">{t("Based in")}: </dt><dd className="inline">{item.area && <><span data-source-text>{item.area}</span>, </>}{t(item.district)}{item.address && <> · <span data-source-text>{item.address}</span></>}</dd></div>
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-[#666666]"><BadgeCheck className="h-4 w-4 text-emerald-700" aria-hidden="true" /><dt className="font-semibold">{t("Last checked")}:</dt><dd>{date(item.verified_at)} · {t(CHECKED_HOW[item.verified_how])}</dd></div>
      </dl>
      <div className="mt-3 flex flex-wrap gap-2">
        <a href={`tel:${item.phone}`} className={PRIMARY}><Phone className="h-4 w-4" aria-hidden="true" /><span>{t("Call")} <span data-source-text>{item.phone}</span></span></a>
        {item.latitude !== null && <a href={directionsLink(item)} target="_blank" rel="noreferrer" className={SECONDARY}>{t("Directions to their base")}</a>}
      </div>
    </li>
  );
}

function Examples({ items }) {
  const { t } = useI18n();
  return (
    <section data-demo-list className="rounded-[2rem] border-2 border-dashed border-amber-500 bg-amber-50 p-5 sm:p-7">
      <h2 className="text-lg font-bold text-amber-950">{t("DEMO examples. These are not real.")}</h2>
      <p className="mt-1 text-sm text-amber-950">{t("They only show how the list looks. They have no phone number and nobody will come. In an emergency, call 999.")}</p>
      <ul className="mt-3 divide-y divide-amber-900/15">
        {items.map((item) => (
          <li key={item.id} className="py-3 text-sm text-amber-950">
            <strong data-source-text>{item.name}</strong> <Badge tone="dark">{t("DEMO")}</Badge>
            <span className="block text-xs">{t("Service area")}: {t(item.service_area)} · {t(item.district)} · {t("No number, not checked")}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function AmbulanceSearch() {
  const { t, te } = useI18n();
  const [places, setPlaces] = useState(null);
  const [form, setForm] = useState({ division: "", district: "", area: "" });
  const [here, setHere] = useState(null);
  const [state, setState] = useState({ busy: true, error: "", data: null });
  const [locating, setLocating] = useState(false);
  const [selected, setSelected] = useState(null);
  const set = (next) => setForm((current) => ({ ...current, ...next }));

  const search = useCallback(async (query) => {
    setState((s) => ({ ...s, busy: true, error: "" }));
    try {
      const data = await apiFetch("/api/ambulances/search", { method: "POST", body: JSON.stringify(query) });
      setState({ busy: false, error: "", data });
    } catch (err) {
      setState({ busy: false, error: err.message, data: null });
    }
  }, []);
  useEffect(() => {
    let active = true;
    apiFetch("/api/ambulances/places").then((data) => active && setPlaces(data)).catch(() => {});
    apiFetch("/api/ambulances/search", { method: "POST", body: "{}" })
      .then((data) => active && setState({ busy: false, error: "", data }))
      .catch((err) => active && setState({ busy: false, error: err.message, data: null }));
    return () => { active = false; };
  }, []);

  async function useMyLocation() {
    setLocating(true);
    setState((s) => ({ ...s, error: "" }));
    try {
      const place = await askLocation();
      setHere(place);
      await search({ latitude: place.latitude, longitude: place.longitude });
    } catch (err) {
      setState((s) => ({ ...s, busy: false, error: err.message }));
    } finally {
      setLocating(false);
    }
  }
  const data = state.data;
  const names = (list) => list.map((name) => [name, name]);
  // Kept the same between renders: a new list would move the map back while someone is using it.
  const onMap = useMemo(() => (here ? (data?.items || []).filter((i) => i.latitude !== null) : []).map((i) => ({
    id: i.id, name: i.name, address: i.address, latitude: i.latitude, longitude: i.longitude,
    distance_meters: i.distance_km * 1000, google_directions_url: directionsLink(i), osm_url: mapLink(i),
  })), [here, data]);
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Call999 compact />
      <section className={CARD}>
        <h2 className="text-lg font-bold text-[#111111]">{t("Find an ambulance service")}</h2>
        <p className="mt-1 text-sm text-[#666666]">{t("Every service here was checked by a person at Medinexa on the date shown. We do not know whether an ambulance is free now, how long it takes or what it costs. Phone and ask.")}</p>
        <button type="button" disabled={locating} onClick={useMyLocation} className={`mt-4 ${PRIMARY}`}>
          {locating ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Navigation className="h-4 w-4" aria-hidden="true" />}{locating ? t("Finding your location...") : t("Use my location")}
        </button>
        <p className="mt-2 text-xs text-[#666666]">{t("Your location is used only for this search and is not stored.")}</p>
        <form className="mt-5 grid items-end gap-3 border-t border-black/10 pt-5 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); setHere(null); search(form); }}>
          <SelectField id="amb-division" label="Division" value={form.division} onChange={(division) => set({ division, district: "" })} options={names(Object.keys(places || {}))} />
          <SelectField id="amb-district" label="District" value={form.district} onChange={(district) => set({ district })} options={names(places?.[form.division] || [])} />
          <label className="block text-xs font-bold text-[#111111]">{t("Area")} <span className="font-normal text-[#666666]">{t("(optional)")}</span>
            <input id="amb-area" type="text" maxLength={60} value={form.area} onChange={(e) => set({ area: e.target.value })} className={`mt-1.5 ${FIELD}`} />
          </label>
          <div className="flex flex-wrap gap-2 sm:col-span-3">
            <button type="submit" disabled={state.busy} className={SECONDARY}>{t("Search this place")}</button>
            <button type="button" onClick={() => { setHere(null); setForm({ division: "", district: "", area: "" }); search({}); }} className={SECONDARY}>{t("Show all")}</button>
          </div>
        </form>
        <Notice>{te(state.error)}</Notice>
      </section>
      <section className={CARD} aria-live="polite" aria-busy={state.busy}>
        <h2 className="text-lg font-bold text-[#111111]">{here ? t("Checked services within 100 km") : t("Checked services")}</h2>
        {state.busy && !data && <Loading />}
        {data && !data.items.length && (
          <div className="mt-3 rounded-2xl bg-[#F8F7F4] p-5 text-sm text-[#444444]">
            <p className="font-bold text-[#111111]">{data.listed_total ? t("No checked service was found for this place.") : t("There is no checked ambulance service in our list yet.")}</p>
            <p className="mt-1">{t("Call 999, or phone the nearest hospital and ask for an ambulance.")}</p>
            {here && <a href={mapLink(here)} target="_blank" rel="noreferrer" className="mt-2 inline-block font-semibold text-[#E9432E] underline">{t("Show my place on a map")}</a>}
          </div>
        )}
        {data?.items.length > 0 && <ul className="divide-y divide-black/10">{data.items.map((item) => <Provider key={item.id} item={item} />)}</ul>}
        {onMap.length > 0 && (
          <div className="mt-4">
            <HospitalMap center={here} label="Map of ambulance services" selectedHospitalId={selected} onSelectHospital={setSelected} hospitals={onMap} />
            <p className="mt-2 text-xs text-[#666666]">{t("The map shows where a service is based, not where an ambulance is now.")}</p>
          </div>
        )}
      </section>
      {data?.demo.length > 0 && <Examples items={data.demo} />}
    </div>
  );
}
