"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { FIELD, Loading, PRIMARY, SECONDARY, useAdminData } from "@/components/admin/ui";
import { useDashboardUser } from "@/components/dashboard/DashboardContext";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

const ACTIONS = {
  suspend: { label: "Suspend account", note: "They will be signed out and cannot sign in again until reactivated. Their data is kept.", field: "reason", fieldLabel: "Reason (only admins see this)" },
  reactivate: { label: "Reactivate account", note: "They will be able to sign in again." },
  "end-sessions": { label: "Sign out everywhere", note: "They will be signed out on every device and can sign in again." },
  promote: { label: "Make admin", path: "role", role: "admin", note: "An admin can suspend accounts, hide listings and make other admins.", field: "password", fieldLabel: "Your own password" },
  demote: { label: "Remove admin role", path: "role", role: "patient", note: "They will lose access to this panel at once.", field: "password", fieldLabel: "Your own password" },
};

function actionsFor(account) {
  if (account.role === "admin") return ["end-sessions", "demote"];
  const list = [account.suspended ? "reactivate" : "suspend", "end-sessions"];
  if (account.role === "patient" && account.email_verified && !account.suspended) list.push("promote");
  return list;
}

function ActionForm({ account, name, onDone, onCancel }) {
  const { t, te } = useI18n();
  const action = ACTIONS[name];
  const [value, setValue] = useState("");
  const { busy, error, run } = useSubmit(async () => {
    const body = action.field ? { [action.field]: value } : {};
    if (action.role) body.role = action.role;
    onDone(await apiFetch(`/api/admin/users/${account.id}/${action.path || name}`, { method: "POST", body: JSON.stringify(body) }));
  });
  return (
    <form
      className="mt-4 space-y-3 rounded-2xl border border-black/10 bg-white p-4"
      onSubmit={(e) => {
        e.preventDefault();
        run();
      }}
    >
      <p className="text-sm font-bold text-[#111111]">{t(action.label)}</p>
      <p className="text-sm text-[#444444]">{t(action.note)}</p>
      {action.field && (
        <label className="block text-xs font-semibold text-[#111111]">
          {t(action.fieldLabel)}
          <input
            type={action.field === "password" ? "password" : "text"}
            autoComplete={action.field === "password" ? "current-password" : "off"}
            maxLength={action.field === "password" ? 128 : 500}
            required
            value={value}
            onChange={(e) => setValue(e.target.value)}
            className={`mt-1.5 max-w-md ${FIELD}`}
          />
        </label>
      )}
      <Notice>{te(error)}</Notice>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy || (action.field && !value.trim())} className={PRIMARY}>{t("Confirm")}</button>
        <button type="button" onClick={onCancel} className={SECONDARY}>{t("Cancel")}</button>
      </div>
    </form>
  );
}

/** One account and what an admin can do with it. Opening it is recorded. */
export default function AccountDetail({ id, onChanged }) {
  const { t, te } = useI18n();
  const { user: me } = useDashboardUser();
  const { data, error } = useAdminData(`/api/admin/users/${id}`);
  const [changed, setChanged] = useState(null);
  const [action, setAction] = useState("");
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const account = changed || data;
  return (
    <div className="mt-4 rounded-2xl bg-[#F8F7F4] p-4">
      <p data-source-text className="break-all text-sm font-semibold text-[#111111]">{account.email}</p>
      {account.suspended_reason && (
        <p className="mt-1 text-sm text-[#A52A1C]">{t("Reason for suspension: {0}", account.suspended_reason)}</p>
      )}
      <p className="mt-1 text-xs text-[#666666]">{t("Opening an account is recorded in the audit log.")}</p>
      {changed && !action && <Notice kind="success">{t("Done.")}</Notice>}
      {account.id === me.id ? (
        <p className="mt-3 text-sm text-[#444444]">{t("This is your own account. Another admin must make changes to it.")}</p>
      ) : action ? (
        <ActionForm
          key={action}
          account={account}
          name={action}
          onCancel={() => setAction("")}
          onDone={(next) => {
            setChanged(next);
            setAction("");
            onChanged();
          }}
        />
      ) : (
        <div className="mt-4 flex flex-wrap gap-2">
          {actionsFor(account).map((name) => (
            <button key={name} type="button" className={SECONDARY} onClick={() => setAction(name)}>{t(ACTIONS[name].label)}</button>
          ))}
        </div>
      )}
    </div>
  );
}
