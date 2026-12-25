"use client";

import { useState } from "react";
import AccountDetail from "@/components/admin/AccountDetail";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { post } from "@/components/blood/shared";
import ReasonForm from "@/components/ReasonForm";
import Tabs from "@/components/Tabs";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";
import { REPORT_KINDS, REPORT_STATUS, REQUEST_STATUS } from "@/lib/blood";

const TABS = [{ key: "reports", label: "Reports" }, { key: "requests", label: "Blood requests" }, { key: "donors", label: "Donors" }];

/** "Account #5" as a button that opens the account right here. */
function Account({ label, id, onChanged }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-2">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="text-xs font-semibold underline hover:text-[#E9432E]">{t(label, id)}</button>
      {open && <AccountDetail id={id} onChanged={onChanged} />}
    </div>
  );
}

function Switch({ data, onChanged }) {
  const { t, te } = useI18n();
  const { busy, error, run } = useSubmit(async () => {
    await apiFetch("/api/admin/blood/switch", { method: "PUT", body: JSON.stringify({ open: !data.open }) });
    onChanged();
  });
  return (
    <section className={CARD}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl">
          <h2 className="text-base font-bold text-[#111111]">{t("Blood donor service")}</h2>
          <p className="mt-1 text-sm text-[#666666]">{t("Open it only after legal and medical review, when a person reads new reports every day. Opening it removes all sample donors from the site. Closing it stops new donors, searches and requests.")}</p>
          <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-[#666666]">
            <Badge tone={data.open ? "good" : "bad"}>{data.open ? t("Open now") : t("Closed")}</Badge>
            {t("Donors: {0}. Listed now: {1}. Open requests: {2}.", data.donors, data.listed, data.requests_open)}
          </p>
        </div>
        <button type="button" disabled={busy} onClick={run} className={data.open ? SECONDARY : PRIMARY}>{data.open ? t("Close the service") : t("Open the service")}</button>
      </div>
      <Notice>{te(error)}</Notice>
    </section>
  );
}

function Report({ item, onChanged }) {
  const { t, te } = useI18n();
  const { dateTime } = useDates();
  const { busy, error, run } = useSubmit(async (result) => {
    await post(`/api/admin/blood/reports/${item.id}/handle`, { result });
    onChanged();
  });
  return (
    <li className="py-5 text-sm" data-report={item.id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#111111]">{t(REPORT_KINDS.find(([key]) => key === item.kind)[1])}</h3>
        {item.people_reporting > 1 && <Badge tone="bad">{t("Reported by {0} people", item.people_reporting)}</Badge>}
        {item.about_suspended && <Badge tone="dark">{t("Account suspended")}</Badge>}
        <span className="text-xs text-[#666666]">{dateTime(item.created_at)}</span>
      </div>
      <p data-source-text className="mt-2 rounded-2xl bg-[#F8F7F4] p-3 text-[#444444]">{item.details}</p>
      {item.request_note && <p className="mt-2 text-[#444444]">{t("Note on the request")}: <span data-source-text>{item.request_note}</span></p>}
      {item.request_id && <p className="mt-2 text-xs text-[#666666]">{t("Blood request #{0}", item.request_id)}</p>}
      <Account label="About account #{0}" id={item.about_id} onChanged={onChanged} />
      {item.reporter_id && <Account label="Reported by account #{0}" id={item.reporter_id} onChanged={onChanged} />}
      <Notice>{te(error)}</Notice>
      {item.involves_me && <p className="mt-2 text-xs font-semibold text-[#A52A1C]">{t("You are part of this case. Another admin must handle it.")}</p>}
      {item.status === "open" && !item.involves_me && (
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" disabled={busy} onClick={() => run("acted")} className={SECONDARY}>{t("Action taken")}</button>
          <button type="button" disabled={busy} onClick={() => run("dismissed")} className={SECONDARY}>{t("No action needed")}</button>
        </div>
      )}
    </li>
  );
}

function BloodRequest({ item, onChanged }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const [account, setAccount] = useState(null);
  const { busy, error, run } = useSubmit(async (path, body) => {
    const answer = await post(`/api/admin/blood/requests/${item.id}/${path}`, body);
    if (answer.account_id) setAccount(answer.account_id);
    else onChanged();
  });
  const status = REQUEST_STATUS[item.status];
  return (
    <li className="py-5 text-sm" data-request={item.id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#111111]">{t("Blood request #{0}", item.id)} · {t("{0} · {1} bag(s)", item.blood_group, item.units)}</h3>
        <Badge tone={status.tone}>{t(status.label)}</Badge>
      </div>
      <p className="mt-1 text-[#444444]"><span data-source-text>{item.hospital}</span> · {t(item.district)} · {t("Needed on {0}", date(`${item.needed_on}T06:00:00Z`))}</p>
      <p className="text-xs text-[#666666]">{t("Donors asked: {0}", item.asked)} · {t("Accepted: {0}", item.accepted)}</p>
      {account && <Account label="Requester: account #{0}" id={account} onChanged={onChanged} />}
      <Notice>{te(error)}</Notice>
      <div className="mt-3 flex flex-wrap gap-2">
        {item.status === "open" && <ReasonForm label="Remove request" note="The request ends at once and phone numbers stop being shown." reasonLabel="Reason (the requester will see this)" busy={busy} onSend={(reason) => run("remove", { reason })} />}
        {!account && <button type="button" disabled={busy} onClick={() => run("account", {})} className={SECONDARY}>{t("Find requester account")}</button>}
      </div>
    </li>
  );
}

function Donor({ item, onChanged }) {
  const { t, te } = useI18n();
  const { busy, error, run } = useSubmit(async (path, body) => { await post(`/api/admin/blood/donors/${item.account_id}/${path}`, body); onChanged(); });
  const state = item.stopped_reason ? "Stopped" : item.paused ? "Paused" : item.listed ? "Listed" : "Not listed";
  return (
    <li className="py-5 text-sm" data-donor={item.account_id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#111111]">{item.shown_name ? <span data-source-text>{item.shown_name}</span> : t("Left the donor list")}</h3>
        {item.blood_group && <Badge tone="dark">{item.blood_group}</Badge>}
        <Badge tone={state === "Listed" ? "good" : state === "Stopped" ? "bad" : "plain"}>{t(state)}</Badge>
      </div>
      {item.district && <p className="mt-1 text-xs text-[#666666]">{t(item.district)}</p>}
      {item.stopped_reason && <p className="mt-1 text-[#444444]">{t("Reason")}: <span data-source-text>{item.stopped_reason}</span></p>}
      <Account label="Account #{0}" id={item.account_id} onChanged={onChanged} />
      <Notice>{te(error)}</Notice>
      <div className="mt-3">
        {item.stopped_reason
          ? <button type="button" disabled={busy} onClick={() => run("allow", {})} className={SECONDARY}>{t("Allow this donor again")}</button>
          : <ReasonForm label="Stop this donor" note="The donor is hidden and can no longer be asked. The account stays open." reasonLabel="Reason (the donor will see this)" busy={busy} onSend={(reason) => run("stop", { reason })} />}
      </div>
    </li>
  );
}

const LISTS = {
  reports: { Row: Report, first: "open", states: REPORT_STATUS },
  requests: { Row: BloodRequest, first: "", states: [["", "Any status"], ...Object.entries(REQUEST_STATUS).map(([key, { label }]) => [key, label])] },
  donors: { Row: Donor, first: "", states: [["", "All donors"], ["listed", "Listed"], ["paused", "Paused"], ["stopped", "Stopped"]] },
};

function List({ kind, onChanged }) {
  const { t, te } = useI18n();
  const { Row, first, states } = LISTS[kind];
  const [filter, setFilter] = useState({ state: first, page: 1 });
  const { data, error, loading, reload } = useAdminData(`/api/admin/blood/${kind}?${new URLSearchParams(filter)}`);
  const refresh = () => { reload(); onChanged(); };
  return (
    <>
      <select aria-label={t("Status")} value={filter.state} onChange={(e) => setFilter({ state: e.target.value, page: 1 })} className={`mt-4 sm:w-auto ${FIELD}`}>
        {states.map(([key, label]) => <option key={key} value={key}>{t(label)}</option>)}
      </select>
      <Notice>{te(error)}</Notice>
      {!data && loading && <Loading />}
      {data && (
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          {!data.items.length && <p className="mt-5 text-sm text-[#666666]">{t("Nothing here.")}</p>}
          <ul className="mt-2 divide-y divide-black/10">{data.items.map((item) => <Row key={JSON.stringify([item.id || item.account_id, item.status, item.stopped_reason])} item={item} onChanged={refresh} />)}</ul>
          <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => setFilter((old) => ({ ...old, page }))} />
        </div>
      )}
    </>
  );
}

export default function AdminBloodPage() {
  const { t, te } = useI18n();
  const { data, error, reload } = useAdminData("/api/admin/blood");
  const [tab, setTab] = useState("reports");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Switch data={data} onChanged={reload} />
      <section className={CARD}>
        <Tabs name="Blood Bank" items={TABS} value={tab} counts={{ reports: data.reports_open }} onChange={setTab} />
        <p className="mt-4 text-sm text-[#666666]">{t("Phone numbers, full names and birth dates are not shown here. Looking up a requester's account is recorded in the audit log.")}</p>
        <List key={tab} kind={tab} onChanged={reload} />
      </section>
    </div>
  );
}
