"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Printer, RefreshCw } from "lucide-react";
import { Notice } from "@/components/AuthCard";
import { CARD, Loading, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { ModeNote, PaymentBadge, Taka } from "@/components/payments/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

const post = (path, body = {}) => apiFetch(path, { method: "POST", body: JSON.stringify(body) });

function DemoDesk({ item, onChanged }) {
  const { t, te } = useI18n();
  const { busy, error, run } = useSubmit(async (result) => {
    await post(`/api/payments/${item.id}/demo`, { result });
    onChanged();
  });
  return (
    <div className="mt-4 rounded-2xl border-2 border-dashed border-amber-500 bg-amber-50 p-4 text-sm text-amber-950">
      <p className="font-bold">{t("DEMO payment desk")}</p>
      <p className="mt-1">{t("Choose what should happen. A real payment company would decide this, and our server would ask it for proof.")}</p>
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => run("paid")} className={PRIMARY}>{t("Simulate success")}</button>
        <button type="button" disabled={busy} onClick={() => run("failed")} className={SECONDARY}>{t("Simulate failure")}</button>
        <button type="button" disabled={busy} onClick={() => run("cancelled")} className={SECONDARY}>{t("Simulate cancelling")}</button>
      </div>
    </div>
  );
}

function Item({ item, siteMode, marked, onChanged }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const check = useSubmit(async () => {
    await post(`/api/payments/${item.id}/check`);
    onChanged();
  });
  const demo = item.mode === "demo";
  function print() {
    const card = document.getElementById(`receipt-${item.id}`);
    document.body.classList.add("printing-receipt");
    card.classList.add("receipt-to-print");
    window.print();
    card.classList.remove("receipt-to-print");
    document.body.classList.remove("printing-receipt");
  }
  const rows = [
    ["Reference", item.reference], ["Appointment", t("{0}", item.visit_number)], ["Doctor", item.doctor_name],
    ["Appointment time", item.visit_at && dateTime(item.visit_at)], ["Started", dateTime(item.created_at)],
    [demo ? "Simulated on" : "Paid on", item.paid_at && dateTime(item.paid_at)], ["Paid with", !demo && item.method],
    ["Bank transaction number", item.transaction], ["Refunded on", item.refunded_at && dateTime(item.refunded_at)],
  ].filter(([, value]) => value);
  return (
    <li id={`receipt-${item.id}`} data-payment={item.reference} className={`rounded-2xl border p-5 ${marked ? "border-[#E9432E] ring-2 ring-[#E9432E]/20" : "border-black/10"}`}>
      <p className="receipt-head hidden text-xl font-bold">Medinexa AI</p>
      {demo && <p className="mb-3 rounded-xl bg-amber-100 px-3 py-2 text-xs font-bold text-amber-950">{t("DEMO. Not a receipt for real money.")}</p>}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-2xl font-extrabold text-[#111111]"><Taka amount={item.amount} /></p>
        <PaymentBadge payment={item} />
      </div>
      <dl className="mt-3 grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2">
        {rows.map(([label, value]) => <div key={label}><dt className="text-xs text-[#666666]">{t(label)}</dt><dd data-source-text className="break-all font-semibold text-[#111111]">{value}</dd></div>)}
      </dl>
      {item.needs_refund && <p className="mt-3 text-sm font-semibold text-amber-900">{demo ? t("The visit was cancelled. In a real payment an admin would now send the money back.") : t("The visit was cancelled. An admin will send your money back.")}</p>}
      {item.status === "review" && <p className="mt-3 text-sm text-[#444444]">{t("Your money arrived, but a person has to check this payment first. You do not need to pay again.")}</p>}
      <Notice>{te(check.error)}</Notice>
      <div className="mt-4 flex flex-wrap gap-2 print:hidden">
        {["paid", "refund_pending", "refunded"].includes(item.status) && <button type="button" onClick={print} className={SECONDARY}><Printer className="h-4 w-4" aria-hidden="true" />{demo ? t("Print DEMO summary") : t("Print receipt")}</button>}
        {!demo && item.mode === siteMode && ["pending", "failed", "cancelled"].includes(item.status) && <button type="button" disabled={check.busy} onClick={check.run} className={SECONDARY}><RefreshCw className="h-4 w-4" aria-hidden="true" />{t("Check again")}</button>}
      </div>
      {demo && siteMode === "demo" && item.status === "pending" && <DemoDesk item={item} onChanged={onChanged} />}
    </li>
  );
}

export default function PaymentsPage() {
  const { t, te } = useI18n();
  const { data, error, reload } = useAdminData("/api/payments");
  const [marked, setMarked] = useState("");
  useEffect(() => {
    // Set by our own redirect. It only highlights a card, it proves nothing.
    const reference = window.location.hash.slice(1);
    if (/^MDXD?[0-9A-F]{20}$/.test(reference)) queueMicrotask(() => setMarked(reference));
  }, []);
  const waiting = data?.items.some((i) => i.reference === marked && i.status === "pending" && i.mode !== "demo");
  useEffect(() => {
    if (!waiting) return undefined;
    // The payment company's own message can take a few seconds.
    const timers = [3000, 8000, 15000].map((ms) => setTimeout(reload, ms));
    return () => timers.forEach(clearTimeout);
  }, [waiting, reload]);
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const mode = data.mode === "off" && data.items.some((i) => i.mode === "demo") ? "demo" : data.mode;
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ModeNote mode={mode} />
      <section className={CARD}>
        <p className="text-sm text-[#666666]">{data.mode === "off" ? t("Online payment is not open right now. You can pay at the clinic.") : t("You can pay for a confirmed appointment on the Appointments page. Paying online is your choice.")}</p>
        <Link href="/dashboard/appointments" className={`mt-3 ${SECONDARY}`}>{t("Go to my appointments")}</Link>
      </section>
      <section className={CARD}>
        <h2 className="text-lg font-bold text-[#111111]">{t("My payments")}</h2>
        {waiting && <p role="status" className="mt-2 text-sm font-semibold text-[#444444]">{t("We are waiting for the payment company to confirm. Please do not pay again.")}</p>}
        {!data.items.length && <p className="mt-3 text-sm text-[#666666]">{t("You have no payments yet.")}</p>}
        <ul className="mt-4 space-y-4">{data.items.map((item) => <Item key={`${item.id}-${item.status}`} item={item} siteMode={data.mode} marked={item.reference === marked} onChanged={reload} />)}</ul>
      </section>
    </div>
  );
}
