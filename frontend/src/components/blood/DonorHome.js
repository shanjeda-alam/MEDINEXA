"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, PRIMARY, SECONDARY, useDates } from "@/components/admin/ui";
import { SelectField, TextField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { dhakaDay } from "@/lib/appointments";
import { ANSWER_STATUS, BLOOD_GROUPS } from "@/lib/blood";
import { Check, ConfirmButton, PhoneLink, PlaceFields, post, ReportForm, Where } from "./shared";

function DonorForm({ profile, onSaved, onBack }) {
  const { t, te } = useI18n();
  const p = profile || {};
  const [form, setForm] = useState({
    full_name: p.full_name || "", shown_name: p.shown_name || "", blood_group: p.blood_group || "", phone: p.phone || "",
    division: p.division || "", district: p.district || "", area: p.area || "", date_of_birth: p.date_of_birth || "",
    last_donation: p.last_donation || "", truthful: false, consent: false,
  });
  const [today] = useState(() => dhakaDay(Date.now()));
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  const { busy, error, run } = useSubmit(async () => {
    await apiFetch("/api/donor", { method: "PUT", body: JSON.stringify({ ...form, area: form.area || null, last_donation: form.last_donation || null }) });
    onSaved();
  });
  return (
    <form className={`space-y-5 ${CARD}`} onSubmit={(e) => { e.preventDefault(); run(); }}>
      <h2 className="text-base font-bold text-[#111111]">{t(profile ? "Edit donor details" : "Become a volunteer donor")}</h2>
      <p className="text-sm text-[#666666]">{t("You decide about every request. You can pause or leave at any time.")}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField id="donor-shown" label="Name shown to others" hint="A first name or nickname is enough." value={form.shown_name} onChange={(v) => set({ shown_name: v })} maxLength={40} />
        <TextField id="donor-name" label="Full name" hint="Private until you accept a request." value={form.full_name} onChange={(v) => set({ full_name: v })} maxLength={150} autoComplete="name" />
        <TextField id="donor-phone" label="Mobile number" hint="Private until you accept a request." type="tel" autoComplete="tel" placeholder="01712345678" value={form.phone} onChange={(v) => set({ phone: v })} maxLength={30} />
        <TextField id="donor-birth" label="Date of birth" hint="Used only to check your age (18 to 60). Never shown." type="date" max={today} value={form.date_of_birth} onChange={(v) => set({ date_of_birth: v })} />
        <SelectField id="donor-group" label="Blood Group" value={form.blood_group} onChange={(v) => set({ blood_group: v })} options={BLOOD_GROUPS.map((g) => [g, g])} />
        <TextField id="donor-last" label="Last blood donation" hint="Leave empty if you have never donated." optional type="date" max={today} value={form.last_donation} onChange={(v) => set({ last_donation: v })} />
        <PlaceFields id="donor" form={form} set={set} />
      </div>
      <Check checked={form.truthful} onChange={(v) => set({ truthful: v })}>{t("These details are true. I know that the hospital will check my health and decide if I can donate.")}</Check>
      <Check checked={form.consent} onChange={(v) => set({ consent: v })}>{t("I agree that signed-in users can see my shown name, blood group, area and availability, and can ask me for blood through Medinexa.")}</Check>
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={PRIMARY}>{t(profile ? "Save" : "Join the donor list")}</button>
        {onBack && <button type="button" onClick={onBack} className={SECONDARY}>{t("Back")}</button>}
      </div>
    </form>
  );
}

function Ask({ ask, onChanged }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const [accepting, setAccepting] = useState(false);
  const { busy, error, run } = useSubmit(async (action, body) => {
    await post(`/api/donor/asks/${ask.id}/${action}`, body);
    onChanged();
  });
  const live = ask.request_status === "open";
  const status = ANSWER_STATUS[!live && ask.status === "asked" ? "closed" : ask.status];
  return (
    <li className="py-5 text-sm" data-ask={ask.id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#111111]">{t("{0} · {1} bag(s)", ask.blood_group, ask.units)}</h3>
        <Badge tone={status.tone}>{t(status.label)}</Badge>
        {!live && ask.status === "accepted" && <Badge>{t("Request ended")}</Badge>}
      </div>
      <p className="mt-1 text-[#444444]"><span data-source-text>{ask.hospital}</span> · <Where {...ask} /></p>
      <p className="text-[#444444]">{t("Needed on {0}", date(`${ask.needed_on}T06:00:00Z`))}</p>
      {ask.note && <p data-source-text className="mt-2 rounded-2xl bg-[#F8F7F4] p-3 text-[#444444]">{ask.note}</p>}
      {ask.contact_phone && <PhoneLink name={ask.contact_name} phone={ask.contact_phone} />}
      <Notice>{te(error)}</Notice>
      {live && ask.status === "asked" && !accepting && (
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" onClick={() => setAccepting(true)} className={PRIMARY}>{t("I can help")}</button>
          <button type="button" disabled={busy} onClick={() => run("decline", {})} className={SECONDARY}>{t("Not this time")}</button>
          <button type="button" disabled={busy} onClick={() => run("decline", { never_again: true })} className={SECONDARY}>{t("Never ask me for this person")}</button>
        </div>
      )}
      {live && ask.status === "asked" && accepting && (
        <div className="mt-3 space-y-3 rounded-2xl border border-black/10 bg-white p-4">
          <p className="text-[#444444]">{t("Your full name and phone number will be shown to this person, and theirs to you, until the request ends or you stop sharing.")}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => run("accept", { share: true })} className={PRIMARY}>{t("Accept and share my number")}</button>
            <button type="button" onClick={() => setAccepting(false)} className={SECONDARY}>{t("Back")}</button>
          </div>
        </div>
      )}
      {ask.status === "accepted" && (
        <div className="mt-3 flex flex-wrap gap-2">
          <ConfirmButton label="I donated" note="This saves today as your last donation, so you are not asked for the next 120 days." busy={busy} onConfirm={() => run("donated")} />
          {live && <button type="button" disabled={busy} onClick={() => run("stop")} className={SECONDARY}>{t("Stop sharing my number")}</button>}
        </div>
      )}
      <div className="mt-3"><ReportForm contactId={ask.id} /></div>
    </li>
  );
}

function Status({ profile, open, onChanged, onLeft, onEdit }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const pause = useSubmit(async (paused) => { await post("/api/donor/pause", { paused }); onChanged(); });
  const leave = useSubmit(async () => { await apiFetch("/api/donor", { method: "DELETE" }); onLeft(); });
  const problem = profile.blocked_reason ? "An admin has stopped your donor profile."
    : !open ? "The blood donor service is not open right now."
      : !profile.age_ok ? "You are outside the donor age limits (18 to 60), so you are not listed."
        : profile.paused ? "You are paused. Nobody can find or ask you."
          : profile.needs_confirming ? "Please confirm that you are still available. Until then you are not listed." : "";
  return (
    <section className={CARD}>
      <div className="flex flex-wrap items-center gap-2">
        <h2 data-source-text className="text-base font-bold text-[#111111]">{profile.shown_name}</h2>
        <Badge tone="dark">{profile.blood_group}</Badge>
        <Badge tone={problem ? "bad" : "good"}>{t(problem ? "Not listed" : "Listed")}</Badge>
      </div>
      <p className="mt-1 text-sm text-[#444444]"><Where {...profile} /></p>
      {problem && <p className="mt-3 text-sm font-semibold text-[#A52A1C]">{t(problem)}</p>}
      {profile.blocked_reason && <p className="text-sm text-[#444444]">{t("Reason")}: <span data-source-text>{profile.blocked_reason}</span></p>}
      {profile.resting_until && <p className="mt-3 text-sm text-[#444444]">{t("You donated recently. You will not be asked before {0}.", date(`${profile.resting_until}T06:00:00Z`))}</p>}
      <Notice>{te(pause.error || leave.error)}</Notice>
      <div className="mt-4 flex flex-wrap gap-2">
        {open && <button type="button" onClick={onEdit} className={SECONDARY}>{t("Edit donor details")}</button>}
        {(profile.paused || profile.needs_confirming)
          ? <button type="button" disabled={pause.busy} onClick={() => pause.run(false)} className={PRIMARY}>{t("I am available")}</button>
          : <button type="button" disabled={pause.busy} onClick={() => pause.run(true)} className={SECONDARY}>{t("Pause")}</button>}
        <ConfirmButton label="Leave the donor list" note="Your donor details are deleted and nobody can see your number any more. This cannot be undone, but you can join again later." busy={leave.busy} onConfirm={leave.run} />
      </div>
    </section>
  );
}

export default function DonorHome({ data, onChanged }) {
  const { t } = useI18n();
  const [editing, setEditing] = useState(false);
  const [left, setLeft] = useState(false);
  const ready = data.open && data.email_verified;
  return (
    <div className="space-y-6">
      {left && !data.profile && <div className={`!p-5 ${CARD}`}><Notice kind="success">{t("You are no longer on the donor list. Your donor details have been deleted.")}</Notice></div>}
      {ready && (editing || !data.profile)
        ? <DonorForm profile={data.profile} onSaved={() => { setEditing(false); onChanged(); }} onBack={data.profile ? () => setEditing(false) : null} />
        : data.profile && <Status profile={data.profile} open={data.open} onChanged={onChanged} onLeft={() => { setLeft(true); onChanged(); }} onEdit={() => setEditing(true)} />}
      {(data.profile || data.asks.length > 0) && (
        <section className={CARD}>
          <h2 className="text-base font-bold text-[#111111]">{t("Requests for you")}</h2>
          {!data.asks.length && <p className="mt-3 text-sm text-[#666666]">{t("Nobody has asked you yet.")}</p>}
          <ul className="divide-y divide-black/10">{data.asks.map((ask) => <Ask key={`${ask.id}-${ask.status}`} ask={ask} onChanged={onChanged} />)}</ul>
        </section>
      )}
    </div>
  );
}
