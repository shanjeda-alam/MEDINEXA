"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, CARD, SECONDARY, useDates } from "@/components/admin/ui";
import { ConfirmButton } from "@/components/blood/shared";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiBlob, apiFetch } from "@/lib/api";
import { CATEGORIES, labelOf, saveFile } from "@/lib/records";
import LabPanel from "./LabPanel";
import RecordForm from "./RecordForm";
import Viewer from "./Viewer";

export default function RecordCard({ record, onChanged, onShare }) {
  const { t, te } = useI18n();
  const { date } = useDates();
  const [open, setOpen] = useState("");
  const path = `/api/records/${record.id}`;
  const download = useSubmit(async () => saveFile(await apiBlob(`${path}/file`), record.file_name));
  const remove = useSubmit(async () => { await apiFetch(path, { method: "DELETE" }); onChanged(); });
  const toggle = (what) => setOpen(open === what ? "" : what);
  const button = (what, label) => <button type="button" aria-expanded={open === what} onClick={() => toggle(what)} className={SECONDARY}>{t(open === what ? "Close" : label)}</button>;
  return (
    <li className={CARD} data-record={record.id}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="min-w-0 break-words font-bold text-[#111111]">{record.readable ? <span data-source-text>{record.title}</span> : t("This record cannot be opened right now.")}</h3>
        <Badge>{t(labelOf(CATEGORIES, record.category))}</Badge>
        {record.shared_with > 0 && <Badge tone="dark">{t("Shared with {0}", record.shared_with)}</Badge>}
      </div>
      {record.readable && (
        <dl className="mt-2 grid gap-x-6 gap-y-1 text-sm text-[#444444] sm:grid-cols-2">
          <div><dt className="inline text-[#666666]">{t("Date on the document")}: </dt><dd className="inline">{date(`${record.record_date}T06:00:00Z`)}</dd></div>
          <div><dt className="inline text-[#666666]">{t("Uploaded")}: </dt><dd className="inline">{date(record.uploaded_at)}</dd></div>
          {record.hospital && <div><dt className="inline text-[#666666]">{t("Hospital or lab")}: </dt><dd data-source-text className="inline">{record.hospital}</dd></div>}
          {record.doctor && <div><dt className="inline text-[#666666]">{t("Doctor")}: </dt><dd data-source-text className="inline">{record.doctor}</dd></div>}
          <div className="min-w-0"><dt className="inline text-[#666666]">{t("File")}: </dt><dd className="inline break-all"><span data-source-text>{record.file_name}</span> ({t("{0} page(s)", record.pages)})</dd></div>
        </dl>
      )}
      {record.note && <p data-source-text className="mt-2 whitespace-pre-wrap rounded-2xl bg-[#F8F7F4] p-3 text-sm text-[#444444]">{record.note}</p>}
      <Notice>{te(download.error || remove.error)}</Notice>
      <div className="mt-4 flex flex-wrap gap-2">
        {record.readable && (
          <>
            {button("view", "View")}
            <button type="button" disabled={download.busy} onClick={download.run} className={SECONDARY}>{t("Download")}</button>
            {record.category === "lab_report" && button("lab", record.has_reading ? "Values and explanation" : "Explain this report")}
            {onShare && <button type="button" onClick={() => onShare(record.id)} className={SECONDARY}>{t("Share with a doctor")}</button>}
            {button("edit", "Edit")}
          </>
        )}
        <ConfirmButton label="Delete" note="The document, its shares, values and explanations are deleted for good. Download it first if you need it." busy={remove.busy} onConfirm={remove.run} />
      </div>
      {open === "view" && <Viewer path={path} pages={record.pages} title={record.title} />}
      {open === "lab" && <LabPanel record={record} />}
      {open === "edit" && <RecordForm record={record} onSaved={() => { setOpen(""); onChanged(); }} onBack={() => setOpen("")} />}
    </li>
  );
}
