"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Badge, Loading, PRIMARY, useAdminData } from "@/components/admin/ui";
import { Check, ConfirmButton, post } from "@/components/blood/shared";
import { useAiProvider } from "@/components/AiProvider";
import { useI18n } from "@/i18n/I18nProvider";
import { useSubmit } from "@/lib/account";
import { apiFetch } from "@/lib/api";

const LEVEL = {
  low: { label: "Below the range on your report", tone: "bad" },
  high: { label: "Above the range on your report", tone: "bad" },
  within: { label: "Within the range on your report", tone: "good" },
};

function Urgent() {
  const { t } = useI18n();
  return (
    <div role="alert" className="rounded-2xl border-2 border-[#E9432E] bg-[#E9432E]/10 p-4 text-sm text-[#A52A1C]">
      <p className="font-bold">{t("At least one value here may need quick attention. Contact a doctor or hospital today and show them this report.")}</p>
      <p className="mt-1">{t("If you feel very ill, have chest pain, trouble breathing, confusion, fainting or heavy bleeding, call 999 now. Do not wait for an explanation here.")}</p>
    </div>
  );
}

function Values({ reading, chosen, onChoose }) {
  const { t } = useI18n();
  return (
    <ul className="divide-y divide-black/10 rounded-2xl border border-black/10 bg-white px-4">
      {reading.rows.map((row, i) => (
        <li key={i} className="flex gap-3 py-3 text-sm" data-result={i}>
          {chosen && <input type="checkbox" aria-label={t("This result matches my report")} checked={chosen.has(i)} onChange={() => onChoose(i)} className="mt-0.5 h-5 w-5 shrink-0 accent-[#E9432E]" />}
          <div className="min-w-0">
            <p className="break-words"><span data-source-text className="font-bold text-[#111111]">{row.test}</span>: <span data-source-text className="font-bold">{row.value} {row.unit}</span>{row.flag && <span data-source-text className="text-[#A52A1C]"> ({row.flag})</span>}</p>
            <p className="text-xs text-[#666666]">{row.range ? <>{t("Range on your report")}: <span data-source-text>{row.range}</span></> : t("Your report shows no range for this test.")}</p>
            <p className="mt-1 flex flex-wrap gap-1.5">
              {row.level ? <Badge tone={LEVEL[row.level].tone}>{t(LEVEL[row.level].label)}</Badge> : row.range && <Badge>{t("Cannot be compared automatically")}</Badge>}
              {row.urgent && <Badge tone="dark">{t("Show a doctor today")}</Badge>}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

function Explanation({ reading, text }) {
  const { t } = useI18n();
  return (
    <div className="space-y-4 rounded-2xl bg-[#F8F7F4] p-4 text-sm text-[#444444]">
      <p className="font-bold text-[#111111]">{t("AI explanation. This is not a diagnosis, a prescription or a doctor's opinion.")}</p>
      {text.summary && <p data-source-text>{text.summary}</p>}
      <ul className="space-y-3">
        {reading.rows.map((row, i) => (
          <li key={i}>
            <p data-source-text className="font-bold text-[#111111]">{row.test}</p>
            {text.tests[i]?.about || text.tests[i]?.meaning
              ? <p data-source-text>{text.tests[i].about} {text.tests[i].meaning}</p>
              : <p>{t("No safe explanation could be made for this test. Please ask your doctor.")}</p>}
          </li>
        ))}
      </ul>
      {text.questions.length > 0 && (
        <div>
          <p className="font-bold text-[#111111]">{t("Questions you can ask your doctor")}</p>
          <ul data-source-text className="mt-1 list-disc pl-5">{text.questions.map((q, i) => <li key={i}>{q}</li>)}</ul>
        </div>
      )}
      <div className="border-t border-black/10 pt-3">
        <p className="font-bold text-[#111111]">{t("What this cannot know")}</p>
        <ul className="mt-1 list-disc space-y-1 pl-5">
          <li>{t("Your age, symptoms, other illnesses, medicines and earlier results. They can change what a result means.")}</li>
          <li>{t("Ranges differ between labs. A value outside a range is not always an illness, and a value inside it does not rule one out.")}</li>
          <li>{t("Do not start, stop or change any medicine because of this text. Ask your doctor first.")}</li>
        </ul>
      </div>
    </div>
  );
}

export default function LabPanel({ record }) {
  const { t, te, language } = useI18n();
  const provider = useAiProvider();
  const path = `/api/records/${record.id}/lab`;
  const { data, error, reload } = useAdminData(path);
  const [consent, setConsent] = useState(false);
  const [left, setLeft] = useState(() => new Set());
  const act = useSubmit(async (what, body) => { await post(`${path}/${what}`, body); reload(); });
  const drop = useSubmit(async () => { await apiFetch(path, { method: "DELETE" }); setConsent(false); setLeft(new Set()); reload(); });
  if (error) return <Notice>{te(error)}</Notice>;
  if (!data) return <Loading />;
  const reading = data.reading;
  const closed = !data.open && <p role="note" className="text-sm font-semibold text-amber-900">{t("Explaining lab reports is not open right now.")}</p>;
  if (reading && !reading.readable) return <Notice>{te("This record cannot be opened right now. Please contact support.")}</Notice>;
  if (!reading) {
    return (
      <div className="mt-4 space-y-4 rounded-2xl border border-black/10 bg-white p-4">
        {closed}
        {data.open && (
          <>
            <p className="text-sm text-[#444444]">{t("We can read the values in this report and explain the words in simple language. We do not say what illness you have or which medicine to take.")}</p>
            <Check checked={consent} onChange={setConsent}>{t("I agree to send this report to our AI provider, {0}, once. From a PDF with text we first remove lines with names, phone numbers and IDs. A photo or scan is sent as it is, so everything visible on it is sent.", provider)}</Check>
            <Notice>{te(act.error)}</Notice>
            {act.busy && <p role="status" className="text-sm text-[#666666]">{t("Reading the report. This can take a minute.")}</p>}
            <button type="button" disabled={!consent || act.busy} onClick={() => act.run("read", { consent: true })} className={PRIMARY}>{t("Read my report")}</button>
          </>
        )}
      </div>
    );
  }
  const urgent = reading.rows.some((row) => row.urgent);
  const text = reading.explanations[language];
  const kept = reading.rows.map((_, i) => i).filter((i) => !left.has(i));
  const toggle = (i) => setLeft((old) => { const next = new Set(old); if (!next.delete(i)) next.add(i); return next; });
  return (
    <div className="mt-4 space-y-4">
      {urgent && <Urgent />}
      {!reading.confirmed && (
        <div className="space-y-2 text-sm text-[#444444]">
          <p className="font-bold text-[#111111]">{t("Please compare each value, unit and range with your report. Untick every one that is wrong.")}</p>
          {reading.source === "picture" && <p>{t("These were read from a picture by AI. Mistakes are possible, so look carefully.")}</p>}
        </div>
      )}
      <Values reading={reading} chosen={reading.confirmed ? null : new Set(kept)} onChoose={toggle} />
      {!urgent && <p className="text-xs text-[#666666]">{t("Not every serious result can be recognized here. If your lab or doctor called a result urgent, or you feel very ill, get medical help now.")}</p>}
      {closed}
      <Notice>{te(act.error || drop.error)}</Notice>
      {reading.confirmed && text && <Explanation reading={reading} text={text} />}
      {act.busy && <p role="status" className="text-sm text-[#666666]">{t("Working. This can take a minute.")}</p>}
      <div className="flex flex-wrap gap-2">
        {!reading.confirmed && <button type="button" disabled={act.busy || !kept.length} onClick={() => act.run("confirm", { keep: kept, correct: true })} className={PRIMARY}>{t("The ticked values match my report")}</button>}
        {reading.confirmed && !text && data.open && <button type="button" disabled={act.busy} onClick={() => act.run("explain", { language })} className={PRIMARY}>{t("Explain in simple words")}</button>}
        <ConfirmButton label="Delete values and explanation" note="Your uploaded report stays. Only what was read from it is deleted." busy={drop.busy} onConfirm={drop.run} />
      </div>
    </div>
  );
}
