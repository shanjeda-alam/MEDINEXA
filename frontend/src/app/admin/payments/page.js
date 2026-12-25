"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { ModeNote, PaymentBadge, Taka } from "@/components/payments/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { VISIT_STATUS } from "@/lib/appointments";
import { PAYMENT_STATUS, REVIEW_REASON } from "@/lib/payments";

const MODES = { off: "Switched off on the server", demo: "DEMO: simulated, no money", sandbox: "TEST: the gateway's test system", live: "Real money" };

function PasswordAction({ id, label, note, busy, onSend }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  if (!open) return <button type="button" onClick={() => setOpen(true)} className={SECONDARY}>{t(label)}</button>;
  return (
    <form className="w-full space-y-3 rounded-2xl border border-black/10 bg-white p-4" onSubmit={(e) => { e.preventDefault(); onSend(password); setPassword(""); }}>
      <p className="text-sm text-[#444444]">{t(note)}</p>
      <label className="block max-w-sm text-xs font-bold text-[#111111]">{t("Your password")}
        <input id={id} type="password" autoComplete="current-password" maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} className={`mt-1.5 ${FIELD}`} />
      </label>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy || !password} className={PRIMARY}>{t(label)}</button>
        <button type="button" onClick={() => setOpen(false)} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}

function Item({ item, onChanged }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const { busy, error, run } = useSubmit(async (what, password) => {
    await apiFetch(`/api/admin/payments/${item.id}/${what}`, { method: "POST", body: JSON.stringify({ password }) });
    onChanged();
  });
  const demo = item.mode === "demo";
  const back = item.status === "refund_pending" ? "Check the refund" : demo ? "Simulate refund" : "Send the money back";
  return (
    <li data-payment={item.reference} className="py-5 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-base font-bold text-[#111111]"><Taka amount={item.amount} /></p>
        <PaymentBadge payment={item} />
        {item.needs_refund && <Badge tone="bad">{t("Refund needed")}</Badge>}
      </div>
      <p className="mt-1 text-[#444444]">{t("Appointment #{0}", item.visit_number)} · {item.visit_status ? t(VISIT_STATUS[item.visit_status].label) : t("No longer exists")}</p>
      <p className="mt-1 text-xs text-[#666666]"><span data-source-text>{item.reference}</span> · {dateTime(item.created_at)}{item.transaction && <> · <span data-source-text>{item.transaction}</span></>}</p>
      {item.review_reason && <p className="mt-2 text-[#A52A1C]">{t(REVIEW_REASON[item.review_reason])}</p>}
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        {item.status === "review" && item.review_reason === "risk" && <PasswordAction id={`accept-${item.id}`} label="Accept this payment" note="First check it in the payment company's own panel." busy={busy} onSend={(password) => run("accept", password)} />}
        {["paid", "review", "refund_pending"].includes(item.status) && <PasswordAction id={`refund-${item.id}`} label={back} note={demo ? "No money moves. The demo is marked as refunded." : "The whole amount goes back to the patient. This cannot be undone."} busy={busy} onSend={(password) => run("refund", password)} />}
      </div>
    </li>
  );
}

export default function AdminPaymentsPage() {
  const { t, te } = useI18n();
  const [filter, setFilter] = useState({ state: "", page: 1 });
  const { data, error, loading, reload } = useAdminData(`/api/admin/payments?${new URLSearchParams(filter)}`);
  const turn = useSubmit(async () => {
    await apiFetch("/api/admin/payments/switch", { method: "PUT", body: JSON.stringify({ open: !data.open }) });
    reload();
  });
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <ModeNote mode={data.mode} />
      <section className={CARD}>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <h2 className="flex flex-wrap items-center gap-2 text-base font-bold text-[#111111]">{t("Online payment for appointments")} <Badge tone={data.open ? "good" : "bad"}>{data.open ? t("Open now") : t("Closed")}</Badge></h2>
            <p className="mt-1 text-sm text-[#666666]">{t("Mode on the server")}: <strong>{t(MODES[data.mode])}</strong>. {t("Closing it stops new payments. Payments already made and refunds stay.")}</p>
          </div>
          <button type="button" disabled={turn.busy || (!data.open && data.mode === "off")} onClick={turn.run} className={data.open ? SECONDARY : PRIMARY}>{data.open ? t("Close the service") : t("Open the service")}</button>
        </div>
        <Notice>{te(turn.error)}</Notice>
        <dl className="mt-4 grid gap-4 sm:grid-cols-3">
          <div><dt className="text-xs text-[#666666]">{t("Waiting for an admin")}</dt><dd className="text-2xl font-bold text-[#111111]">{t("{0}", data.waiting)}</dd></div>
          {Object.entries(data.paid).map(([mode, sum]) => <div key={mode}><dt className="text-xs text-[#666666]">{t(MODES[mode])}</dt><dd className="text-2xl font-bold text-[#111111]"><Taka amount={sum.amount} /></dd></div>)}
        </dl>
      </section>
      <section className={CARD}>
        <p className="text-sm text-[#666666]">{t("Patients' names, emails and phone numbers are not shown here.")}</p>
        <select aria-label={t("Status")} value={filter.state} onChange={(e) => setFilter({ state: e.target.value, page: 1 })} className={`mt-4 sm:w-auto ${FIELD}`}>
          <option value="">{t("Any status")}</option>
          <option value="waiting">{t("Waiting for an admin")}</option>
          {Object.entries(PAYMENT_STATUS).map(([key, { label }]) => <option key={key} value={key}>{t(label)}</option>)}
        </select>
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          {!data.items.length && <p className="mt-5 text-sm text-[#666666]">{t("Nothing here.")}</p>}
          <ul className="mt-2 divide-y divide-black/10">{data.items.map((item) => <Item key={`${item.id}-${item.status}`} item={item} onChanged={reload} />)}</ul>
          <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((current) => ({ ...current, page }))} />
        </div>
      </section>
    </div>
  );
}
