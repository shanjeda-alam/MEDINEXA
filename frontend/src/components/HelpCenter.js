"use client";

import { useState } from "react";
import Link from "next/link";
import { CARD, FIELD } from "@/components/admin/ui";
import { CONTACT_EMAIL } from "@/components/AuthCard";
import { ContactEmail } from "@/components/LegalPage";
import { useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

// `needs` names a service that can be closed. Then the answer says so, instead of describing something that is not there.
const TOPICS = [
  { title: "Emergencies", items: [
    { title: "What do I do in an emergency?", description: "Call 999 first. The Emergency SOS page has a big call button, shows your location so you can say it on the phone, and lists first steps. It works without an account.", href: "/emergency", link: "Emergency SOS" },
    { title: "How do I find an ambulance?", description: "Open the Ambulance page, use your location or choose a district, and phone a service. We show when each one was checked. We do not know whether an ambulance is free, so always ask on the phone.", href: "/ambulance", link: "Ambulance" },
  ] },
  { title: "Your account", items: [
    { title: "The confirmation email did not come. What now?", description: "Look in the spam folder. You can ask for a new email with the button at the top of your dashboard. Wait a few minutes between tries." },
    { title: "I forgot my password.", description: "Press Forgot your password on the sign-in page. The link in the email works once, for 30 minutes.", href: "/forgot-password", link: "Reset your password" },
    { title: "How do I change the language?", description: "Press the language button at the top of any page. Your choice stays on this device." },
    { title: "How do I download or delete my data?", description: "Open My Profile. You can download a copy of everything, or delete the account. Deleting cannot be undone, so download first.", href: "/dashboard/profile", link: "My Profile" },
  ] },
  { title: "AI assistant and photos", items: [
    { title: "Can the AI tell me what illness I have?", description: "No. It gives general information and can be wrong. It cannot diagnose or prescribe. Please see a doctor about your own case.", href: "/dashboard/chatbot", link: "AI Chatbot" },
    { title: "How do I have a photo reviewed?", description: "Open Medical Image Analysis, choose a clear photo of an injury or a skin problem, agree to send it, and press Analyze Image. JPEG, PNG and WebP work. Large phone photos are made smaller by themselves.", href: "/dashboard/image-analysis", link: "Medical Image Analysis" },
    { title: "Why does it say that the AI is busy?", description: "Each person has a daily limit, and the AI company can be slow. Wait a little and try again. Advice for emergencies always works." },
  ] },
  { title: "Doctors and visits", items: [
    { needs: "booking", title: "How do I book a doctor?", description: "Confirm your email, open Appointments, choose a doctor and a free time, and send the request. The doctor has to accept it. You get a notification and an email.", href: "/dashboard/appointments", link: "Appointments" },
    { needs: "booking", title: "How do I change or cancel a visit?", description: "Open Appointments. You can change the time or cancel until 2 hours before the visit starts.", href: "/dashboard/appointments", link: "Appointments" },
    { needs: "payments", title: "How do I pay for a visit?", description: "After the doctor accepts, the visit shows a payment button if the doctor set a fee. You can always pay at the clinic instead. If a page says DEMO or TEST, no real money moves.", href: "/dashboard/payments", link: "Payments" },
    { needs: "doctor_registration", title: "I am a doctor. How do I join?", description: "Send an application with your BMDC number and documents. An admin checks them by hand. You are told by email and in the app.", href: "/doctor-register", link: "Doctor registration" },
  ] },
  { title: "Health documents and blood", items: [
    { needs: "records", title: "Who can see my medical records?", description: "Only you, and a doctor while you share a document with them. You can stop at any time and see when it was opened. No admin page can open them.", href: "/dashboard/records", link: "Medical Records" },
    { needs: "lab_ai", title: "How are lab reports explained?", description: "Upload the report, agree, and compare the values with your paper. The app compares them only with the range on your own report. It does not say what illness you have.", href: "/dashboard/lab-reports", link: "Lab Reports" },
    { needs: "blood", title: "How do I ask for blood or become a donor?", description: "Open the Blood Bank page. Donors decide whether to share their number. In an emergency, phone a hospital blood bank first.", href: "/dashboard/blood-bank", link: "Blood Bank" },
  ] },
];

export default function HelpCenter() {
  const { t } = useI18n();
  const options = useSiteOptions();
  const [query, setQuery] = useState("");
  const wanted = query.trim().toLocaleLowerCase();
  const closed = (item) => item.needs && options && (!options[item.needs] || options[item.needs] === "off");
  const topics = TOPICS.map((topic) => ({
    ...topic, items: topic.items.filter((item) => !wanted || `${t(item.title)} ${t(item.description)} ${t(topic.title)}`.toLocaleLowerCase().includes(wanted)),
  })).filter((topic) => topic.items.length);
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <section className={CARD}>
        <p className="text-sm text-[#444444]">{t("Short answers to common questions. In an emergency, do not read here: call 999.")}</p>
        <input type="search" value={query} maxLength={80} onChange={(e) => setQuery(e.target.value)} aria-label={t("Search the answers")} placeholder={t("Search the answers")} className={`mt-4 ${FIELD}`} />
      </section>
      <div aria-live="polite" className="space-y-6">
        {!topics.length && <section className={CARD}><p className="text-sm text-[#444444]">{t("No answer was found. Try another word, or write to us.")}</p></section>}
        {topics.map((topic) => (
          <section key={topic.title} className={CARD}>
            <h2 className="text-lg font-bold text-[#111111]">{t(topic.title)}</h2>
            <div className="mt-3 divide-y divide-black/10">
              {topic.items.map((item) => (
                <details key={item.title} open={Boolean(wanted) || undefined} className="py-3">
                  <summary className="cursor-pointer text-sm font-semibold text-[#111111]">{t(item.title)}</summary>
                  <p className="mt-2 text-sm leading-relaxed text-[#444444]">{closed(item) ? t("This service is not open right now.") : t(item.description)}</p>
                  {item.href && !closed(item) && <Link href={item.href} className="mt-2 inline-block text-sm font-semibold text-[#E9432E] underline">{t(item.link)}</Link>}
                </details>
              ))}
            </div>
          </section>
        ))}
      </div>
      <section className={CARD}>
        <h2 className="text-lg font-bold text-[#111111]">{t("Write to us")}</h2>
        {CONTACT_EMAIL
          ? <p className="mt-1 text-sm text-[#444444]">{t("A person reads this address:")} <ContactEmail />. {t("Say which page you were on and what happened. Do not send passwords, health details or photos.")}</p>
          : <p className="mt-1 text-sm text-[#444444]">{t("The contact address is not set yet.")}</p>}
      </section>
    </div>
  );
}
