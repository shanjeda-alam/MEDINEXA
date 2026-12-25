"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { CARD, PRIMARY, SECONDARY } from "@/components/admin/ui";
import { SelectField, TextField } from "@/components/doctor/fields";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch, uploadWithProgress } from "@/lib/api";
import { dhakaDay } from "@/lib/appointments";
import { CATEGORIES } from "@/lib/records";

const LARGEST = 5 * 1024 * 1024;

/** Adds a document, or changes the description of one. */
export default function RecordForm({ record, category, onSaved, onBack }) {
  const { t, te } = useI18n();
  const r = record || {};
  const [form, setForm] = useState({
    category: r.category || category || "", title: r.title || "", record_date: r.record_date || "", hospital: r.hospital || "", doctor: r.doctor || "", note: r.note || "",
  });
  const [file, setFile] = useState(null);
  const [progress, setProgress] = useState(0);
  const [today] = useState(() => dhakaDay(Date.now()));
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  const { busy, error, run } = useSubmit(async () => {
    if (record) {
      await apiFetch(`/api/records/${record.id}`, { method: "PUT", body: JSON.stringify(form) });
    } else {
      if (!file) throw new Error("Please choose a file.");
      if (file.size > LARGEST) throw new Error("The file is larger than 5 MB.");
      const body = new FormData();
      Object.entries(form).forEach(([key, value]) => body.append(key, value));
      body.append("file", file);
      await uploadWithProgress("/api/records", body, setProgress);
    }
    onSaved();
  });
  return (
    <form className={record ? "mt-4 space-y-4 rounded-2xl border border-black/10 bg-white p-4" : `space-y-5 ${CARD}`} onSubmit={(e) => { e.preventDefault(); run(); }}>
      <h2 className="text-base font-bold text-[#111111]">{t(record ? "Change the description" : "Add a document")}</h2>
      {!record && (
        <div>
          <label htmlFor="record-file" className="block text-xs font-bold text-[#111111]">{t("File")}</label>
          <input id="record-file" type="file" required accept="application/pdf,image/jpeg,image/png,image/webp" onChange={(e) => setFile(e.target.files?.[0] || null)} className="mt-1.5 block w-full text-sm text-[#444444] file:mr-3 file:rounded-full file:border-0 file:bg-[#111111] file:px-4 file:py-2 file:text-sm file:font-semibold file:text-white" />
          <p className="mt-1 text-xs text-[#666666]">{t("PDF, JPEG, PNG or WebP, up to 5 MB and 30 pages. The file is stored encrypted.")}</p>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField id="record-category" label="Kind of document" value={form.category} onChange={(v) => set({ category: v })} options={CATEGORIES} />
        <TextField id="record-date" label="Date on the document" type="date" max={today} value={form.record_date} onChange={(v) => set({ record_date: v })} />
        <TextField id="record-title" label="Title" hint="For example: Blood test before surgery" value={form.title} onChange={(v) => set({ title: v })} maxLength={120} />
        <TextField id="record-hospital" label="Hospital or lab" optional value={form.hospital} onChange={(v) => set({ hospital: v })} maxLength={150} />
        <TextField id="record-doctor" label="Doctor on the document" optional value={form.doctor} onChange={(v) => set({ doctor: v })} maxLength={150} />
      </div>
      <TextField id="record-note" label="Private note" hint="Only you can see this note, also when you share the document." optional area value={form.note} onChange={(v) => set({ note: v })} maxLength={500} />
      <Notice>{te(error)}</Notice>
      {busy && !record && <p role="status" className="text-sm text-[#666666]">{progress < 100 ? t("Uploading: {0}%", progress) : t("Checking the file. This can take a moment.")}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={PRIMARY}>{t(record ? "Save" : "Add document")}</button>
        <button type="button" disabled={busy} onClick={onBack} className={SECONDARY}>{t("Back")}</button>
      </div>
    </form>
  );
}
