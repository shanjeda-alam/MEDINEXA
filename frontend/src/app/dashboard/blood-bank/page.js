"use client";

import { useState } from "react";
import { Notice } from "@/components/AuthCard";
import { Loading, useAdminData } from "@/components/admin/ui";
import DemoBloodBank from "@/components/blood/DemoBloodBank";
import DonorHome from "@/components/blood/DonorHome";
import FindDonors from "@/components/blood/FindDonors";
import MyRequests from "@/components/blood/MyRequests";
import { SafetyNote } from "@/components/blood/shared";
import Tabs from "@/components/Tabs";
import { useI18n } from "@/i18n/I18nProvider";

const TABS = [{ key: "need", label: "I need blood" }, { key: "find", label: "Find donors" }, { key: "give", label: "I am a donor" }];

export default function BloodBankPage() {
  const { t, te } = useI18n();
  const { data, error, reload } = useAdminData("/api/donor");
  const [chosen, setChosen] = useState("");
  if (!data) return error ? <Notice>{te(error)}</Notice> : <Loading />;
  // While closed, people who already joined can still see, change and delete what they gave.
  if (!data.open && !data.profile && !data.has_requests) return <DemoBloodBank />;
  const waiting = data.asks.filter((ask) => ask.status === "asked" && ask.request_status === "open").length;
  const tab = chosen || (waiting || (data.profile && !data.has_requests) ? "give" : "need");
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <SafetyNote />
      {!data.open && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("The blood donor service is not open right now.")}</p>}
      {data.open && !data.email_verified && <p role="note" className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm font-semibold text-amber-900">{t("To protect donors, please confirm your email address first. You can do this on the My Profile page.")}</p>}
      <Tabs name="Blood Bank" items={TABS} value={tab} counts={{ give: waiting }} onChange={setChosen} />
      {tab === "need" && <MyRequests onChanged={reload} onFind={() => setChosen("find")} />}
      {tab === "find" && <FindDonors ready={data.open && data.email_verified} onNeed={() => setChosen("need")} />}
      {tab === "give" && <DonorHome data={data} onChanged={() => { setChosen("give"); reload(); }} />}
    </div>
  );
}
