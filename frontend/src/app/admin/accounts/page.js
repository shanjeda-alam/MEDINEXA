"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import AccountDetail from "@/components/admin/AccountDetail";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, FIELD, Loading, Pager, PRIMARY, SECONDARY, useAdminData, useDates } from "@/components/admin/ui";
import { useI18n } from "@/i18n/I18nProvider";

const ROLES = { patient: "Patient", doctor: "Doctor", admin: "Admin" };

export default function AdminAccountsPage() {
  const { t, te } = useI18n();
  const { date } = useDates();
  const [draft, setDraft] = useState("");
  const [filters, setFilters] = useState({ q: "", role: "", state: "", page: 1 });
  const [openId, setOpenId] = useState(null);
  const { data, error, loading, reload } = useAdminData(`/api/admin/users?${new URLSearchParams(filters)}`);

  function change(next) {
    setOpenId(null);
    setFilters((current) => ({ ...current, page: 1, ...next }));
  }

  return (
    <section className={`mx-auto max-w-5xl ${CARD}`}>
      <form
        className="grid gap-3 sm:grid-cols-[1fr_auto_auto_auto]"
        onSubmit={(e) => {
          e.preventDefault();
          change({ q: draft });
        }}
      >
        <input type="search" value={draft} maxLength={100} onChange={(e) => setDraft(e.target.value)} aria-label={t("Search by name or email")} placeholder={t("Search by name or email")} className={FIELD} />
        <select aria-label={t("Role")} value={filters.role} onChange={(e) => change({ role: e.target.value })} className={FIELD}>
          <option value="">{t("All roles")}</option>
          {Object.entries(ROLES).map(([value, label]) => <option key={value} value={value}>{t(label)}</option>)}
        </select>
        <select aria-label={t("Status")} value={filters.state} onChange={(e) => change({ state: e.target.value })} className={FIELD}>
          <option value="">{t("Any status")}</option>
          <option value="active">{t("Active")}</option>
          <option value="suspended">{t("Suspended")}</option>
        </select>
        <button type="submit" className={PRIMARY}>{t("Search")}</button>
      </form>

      <Notice>{te(error)}</Notice>
      {!data && loading && <Loading />}
      {data && (
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          <p role="status" className="mt-5 text-xs text-[#666666]">{data.total ? t("Accounts found: {0}", data.total) : t("No accounts matched.")}</p>
          <ul className="mt-2 divide-y divide-black/10">
            {data.items.map((account) => (
              <li key={account.id} className="py-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p data-source-text className="break-words text-sm font-bold text-[#111111]">{account.full_name}</p>
                    <p className="text-xs text-[#666666]">
                      <span data-source-text className="break-all">{account.email}</span> · {t("Joined {0}", date(account.created_at))}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <Badge tone={account.role === "admin" ? "dark" : "plain"}>{t(ROLES[account.role])}</Badge>
                      <Badge tone={account.suspended ? "bad" : "good"}>{account.suspended ? t("Suspended") : t("Active")}</Badge>
                      {!account.email_verified && <Badge>{t("Email not confirmed")}</Badge>}
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-expanded={openId === account.id}
                    aria-label={openId === account.id ? t("Close") : t("Open account {0}", account.id)}
                    onClick={() => setOpenId(openId === account.id ? null : account.id)}
                    className={SECONDARY}
                  >
                    {openId === account.id ? t("Close") : t("Open")}
                    <ChevronDown className={`h-4 w-4 transition-transform ${openId === account.id ? "rotate-180" : ""}`} aria-hidden="true" />
                  </button>
                </div>
                {openId === account.id && <AccountDetail id={account.id} onChanged={reload} />}
              </li>
            ))}
          </ul>
          <Pager page={data.page} totalPages={data.total_pages} onChange={(page) => change({ page })} />
        </div>
      )}
    </section>
  );
}
