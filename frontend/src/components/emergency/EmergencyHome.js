"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Ambulance, Loader2, MapPin, MessageSquare, Navigation, Phone, Trash2 } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { CARD, FIELD, PRIMARY, SECONDARY } from "@/components/admin/ui";
import { Call999 } from "@/components/PublicPage";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { askLocation, mapLink } from "@/lib/location";

// Short first steps from NHS, British Red Cross, HSE and WHO first aid pages. A clinician must review them.
const STEPS = [
  { title: "Not awake and not breathing normally", steps: ["Call 999. Put the phone on speaker.", "Push hard and fast in the middle of the chest, about 2 pushes each second.", "Do not stop until help comes or the person breathes normally."] },
  { title: "Heavy bleeding", steps: ["Press hard on the wound with a clean cloth.", "Keep pressing. If blood comes through, put more cloth on top.", "Do not pull out anything that is stuck in the wound."] },
  { title: "Chest pain", steps: ["Call 999. Let the person sit down and rest.", "Do not let them walk around or drive.", "If they stop breathing normally, push on the chest as described above."] },
  { title: "Possible stroke", steps: ["Look for a drooping face, a weak arm or unclear speech.", "Call 999 at once and note the time when it began.", "Give nothing to eat or drink."] },
  { title: "Burn", steps: ["Cool it under cool running water for 20 minutes.", "Take off rings and loose clothes near the burn. Leave anything that sticks to the skin.", "Do not use ice, toothpaste, oil or egg."] },
  { title: "Seizure", steps: ["Move hard things away. Do not hold the person down.", "Put nothing in the mouth.", "Call 999 if it lasts longer than 5 minutes, comes again, or is the first one."] },
  { title: "Snake bite", steps: ["Keep the person and the bitten arm or leg still. Take off rings.", "Do not cut, suck or tie it.", "Go to a hospital at once. Do not go to a healer first."] },
];

function Location() {
  const { t, te, language } = useI18n();
  const [place, setPlace] = useState(null);
  const { busy, error, run } = useSubmit(async () => setPlace(await askLocation()));
  return (
    <section className={CARD} data-sos-location>
      <h2 className="text-lg font-bold text-[#111111]">{t("Where are you?")}</h2>
      <p className="mt-1 text-sm text-[#666666]">{t("999 will ask for your address. Say the area, the road and a place that everybody knows. Your location can help too. It is not sent to Medinexa.")}</p>
      <button type="button" disabled={busy} onClick={run} className={`mt-4 ${PRIMARY}`}>
        {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Navigation className="h-4 w-4" aria-hidden="true" />}{busy ? t("Finding your location...") : t("Show my location")}
      </button>
      <Notice>{te(error)}</Notice>
      {place && (
        <div role="status" className="mt-4 rounded-2xl bg-[#F8F7F4] p-4 text-sm">
          <p className="text-xs text-[#666666]">{t("Your location, correct to about {0} meters", place.accuracy)}</p>
          <p data-source-text className="mt-1 text-xl font-bold tracking-wide text-[#111111]">{place.latitude}, {place.longitude}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a href={mapLink(place)} target="_blank" rel="noreferrer" className={SECONDARY}><MapPin className="h-4 w-4" aria-hidden="true" />{t("Show on a map")}</a>
            <a href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(`hospital near ${place.latitude},${place.longitude}`)}`} target="_blank" rel="noreferrer" className={SECONDARY}>{t("Hospitals near me on a map")}</a>
          </div>
        </div>
      )}
      <Contacts place={place} language={language} />
    </section>
  );
}

function Contacts({ place, language }) {
  const { t, te } = useI18n();
  const [data, setData] = useState(null); // null: not known yet, or not signed in
  const [form, setForm] = useState({ name: "", phone: "" });
  const [open, setOpen] = useState(false);
  const load = useCallback(() => apiFetch("/api/emergency-contacts").then(setData).catch(() => setData(null)), []);
  useEffect(() => { load(); }, [load]);
  const { busy, error, run } = useSubmit(async (remove) => {
    if (remove) setData(await apiFetch(`/api/emergency-contacts/${remove}`, { method: "DELETE" }));
    else {
      setData(await apiFetch("/api/emergency-contacts", { method: "POST", body: JSON.stringify(form) }));
      setForm({ name: "", phone: "" });
      setOpen(false);
    }
  });
  const words = place
    ? (language === "bn" ? `আমার জরুরি সাহায্য দরকার। আমি এখানে আছি: ${mapLink(place)}` : `I need urgent help. I am here: ${mapLink(place)}`)
    : (language === "bn" ? "আমার জরুরি সাহায্য দরকার। আমাকে এখনই ফোন করুন।" : "I need urgent help. Please call me now.");
  return (
    <div className="mt-6 border-t border-black/10 pt-5">
      <h3 className="text-base font-bold text-[#111111]">{t("My emergency contacts")}</h3>
      {!data ? <p className="mt-1 text-sm text-[#666666]">{t("Sign in to save up to 3 people whom you can call or text from here.")}</p> : (
        <>
          <p className="mt-1 text-sm text-[#666666]">{t("Only you can see them. The text message opens in your phone's own app, and you press send. Medinexa sends nothing.")}</p>
          <ul className="mt-3 space-y-2">
            {data.items.map((c) => (
              <li key={c.id} data-contact={c.id} className="flex flex-wrap items-center gap-2 rounded-2xl bg-[#F8F7F4] p-3 text-sm">
                <span className="min-w-32 flex-1"><strong data-source-text>{c.name}</strong><span data-source-text className="block text-xs text-[#666666]">{c.phone}</span></span>
                <a href={`tel:${c.phone}`} className={PRIMARY}><Phone className="h-4 w-4" aria-hidden="true" />{t("Call")}</a>
                <a href={`sms:${c.phone}?body=${encodeURIComponent(words)}`} className={SECONDARY}><MessageSquare className="h-4 w-4" aria-hidden="true" />{place ? t("Text my location") : t("Text for help")}</a>
                <button type="button" disabled={busy} onClick={() => run(c.id)} aria-label={t("Remove this contact")} className="rounded-full p-2.5 text-[#666666] hover:text-[#E9432E]"><Trash2 className="h-4 w-4" aria-hidden="true" /></button>
              </li>
            ))}
          </ul>
          {data.items.length < data.most && !open && <button type="button" onClick={() => setOpen(true)} className={`mt-3 ${SECONDARY}`}>{t("Add a contact")}</button>}
          {open && (
            <form noValidate className="mt-3 grid gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={(e) => { e.preventDefault(); run(); }}>
              <input id="contact-name" aria-label={t("Name")} placeholder={t("Name")} maxLength={80} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className={FIELD} />
              <input id="contact-phone" type="tel" aria-label={t("Mobile number")} placeholder={t("Mobile number")} maxLength={30} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className={FIELD} />
              <button type="submit" disabled={busy || !form.name.trim() || !form.phone.trim()} className={PRIMARY}>{t("Save contact")}</button>
            </form>
          )}
          <Notice>{te(error)}</Notice>
        </>
      )}
    </div>
  );
}

export default function EmergencyHome({ ambulanceHref = "/ambulance" }) {
  const { t } = useI18n();
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Call999 />
      <Location />
      <section className={CARD}>
        <h2 className="text-lg font-bold text-[#111111]">{t("While you wait for help")}</h2>
        <p className="mt-1 text-sm text-[#666666]">{t("Call 999 first. The person on the phone can guide you. These steps are general first aid, not treatment.")}</p>
        <div className="mt-4 grid items-start gap-3 md:grid-cols-2">
          {STEPS.map((item) => (
            <details key={item.title} className="group rounded-2xl border border-black/10 bg-[#F8F7F4] p-4">
              <summary className="cursor-pointer text-sm font-bold text-[#111111]">{t(item.title)}</summary>
              <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-sm text-[#333333]">{item.steps.map((step) => <li key={step}>{t(step)}</li>)}</ol>
            </details>
          ))}
        </div>
        <p className="mt-4 text-xs text-[#666666]">{t("Based on first aid advice from the NHS, the British Red Cross and the World Health Organization.")}</p>
      </section>
      <section className={`${CARD} flex flex-wrap items-center justify-between gap-4`}>
        <div className="max-w-xl">
          <h2 className="text-lg font-bold text-[#111111]">{t("More numbers")}</h2>
          <p className="mt-1 text-sm text-[#666666]">{t("16263 is the government health line, Shasthyo Batayon. Doctors give advice there. It is not for emergencies, and it does not always answer.")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href="tel:16263" className={SECONDARY}><Phone className="h-4 w-4" aria-hidden="true" />{t("Call 16263")}</a>
          <Link href={ambulanceHref} className={SECONDARY}><Ambulance className="h-4 w-4" aria-hidden="true" />{t("Find an ambulance")}</Link>
        </div>
      </section>
    </div>
  );
}
