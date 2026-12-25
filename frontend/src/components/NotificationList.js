"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, Loading, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { NOTIFICATION_TEXT, notificationPage } from "@/lib/doctor";

const tellMenu = () => window.dispatchEvent(new Event("medinexa:notifications"));

function Item({ item, area, onRead }) {
  const { t } = useI18n();
  const { dateTime } = useDates();
  const [seen, setSeen] = useState(item.read);
  const page = notificationPage(item.kind, area);
  const { run } = useSubmit(async () => {
    await apiFetch("/api/notifications/read", { method: "POST", body: JSON.stringify({ ids: [item.id] }) });
    setSeen(true);
    onRead();
  });
  return (
    <li data-notification={item.id} className="flex flex-wrap items-start justify-between gap-3 py-4 text-sm">
      <div className="min-w-0 flex-1 basis-64">
        <p className={seen ? "text-[#444444]" : "font-bold text-[#111111]"}>
          {t(NOTIFICATION_TEXT[item.kind] || "There is something new in your account.")} {!seen && <Badge tone="bad">{t("New")}</Badge>}
        </p>
        {item.visit_at && <p className="mt-1 text-xs font-semibold text-[#444444]">{t("Appointment time: {0}", dateTime(item.visit_at))}</p>}
        <p className="mt-1 text-xs text-[#666666]">{dateTime(item.created_at)}</p>
      </div>
      <div className="flex items-center gap-4 text-xs font-semibold">
        {page && <Link href={page} onClick={() => !seen && run()} className="text-[#E9432E] underline">{t("Open")}</Link>}
        {!seen && <button type="button" onClick={run} className="text-[#444444] underline hover:text-[#E9432E]">{t("Mark as read")}</button>}
      </div>
    </li>
  );
}

export default function NotificationList() {
  const { t, te } = useI18n();
  const area = usePathname().startsWith("/doctor") ? "doctor" : "patient";
  const { data, error, reload } = useAdminData("/api/notifications");
  const [older, setOlder] = useState({ items: [], next: undefined });
  const [read, setRead] = useState(0);
  const mark = useSubmit(async () => {
    await apiFetch("/api/notifications/read", { method: "POST" });
    tellMenu();
    setOlder({ items: [], next: undefined });
    setRead(0);
    reload();
  });
  const next = older.next === undefined ? data?.next_before : older.next;
  const more = useSubmit(async () => {
    const page = await apiFetch(`/api/notifications?before=${next}`);
    setOlder((current) => ({ items: [...current.items, ...page.items], next: page.next_before }));
  });
  useEffect(() => {
    // Someone who comes back to this tab sees what is new.
    const again = () => { if (document.visibilityState === "visible") { setRead(0); reload(); } };
    document.addEventListener("visibilitychange", again);
    return () => document.removeEventListener("visibilitychange", again);
  }, [reload]);
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const unread = Math.max(0, data.unread - read);
  const first = new Set(data.items.map((i) => i.id));
  const items = [...data.items, ...older.items.filter((i) => !first.has(i.id))];
  return (
    <section className={`mx-auto max-w-3xl ${CARD}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-[#666666]">{t("New notifications: {0}", unread)}</p>
        {unread > 0 && <button type="button" disabled={mark.busy} onClick={() => mark.run()} className={SECONDARY}>{t("Mark all as read")}</button>}
      </div>
      <Notice>{te(mark.error || more.error)}</Notice>
      <ul className="mt-3 divide-y divide-black/10">
        {!items.length && <li className="py-4 text-sm text-[#666666]">{t("No notifications yet.")}</li>}
        {items.map((item) => <Item key={`${item.id}-${item.read}`} item={item} area={area} onRead={() => { setRead((n) => n + 1); tellMenu(); }} />)}
      </ul>
      {next && <button type="button" disabled={more.busy} onClick={() => more.run()} className={`mt-4 ${SECONDARY}`}>{t("Show older notifications")}</button>}
    </section>
  );
}
