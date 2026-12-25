"use client";

import Link from "next/link";
import { ArrowRight, Plus } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

export default function CtaAndFooter() {
  const { t } = useI18n();
  const options = useSiteOptions();
  const closed = options?.doctor_listings === false;
  return (
    <>
      {/* Patient-Focused Call-To-Action */}
      <section id="cta" className="bg-[#F8F7F4] px-6 py-20 lg:px-12">
        <div className="mx-auto max-w-7xl overflow-hidden rounded-[2.5rem] bg-[#111111] px-8 py-14 text-white shadow-xl sm:px-14 lg:flex lg:items-center lg:justify-between lg:py-16">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#FF6333]">{t("Ready When You Are")}</p>
            <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-white sm:text-5xl">{t("TAKE THE NEXT STEP TOWARD")}<span className="block text-[#FF6333]">{t("INFORMED CARE TODAY.")}</span>
            </h2>
            <p className="mt-4 text-sm leading-relaxed text-white/75 sm:text-base">{options?.blood ? t("Start with our AI Healthcare Assistant, find care near you, or ask volunteer blood donors for help.") : closed ? t("Start with our AI Healthcare Assistant, find hospitals near you, or preview the blood donor search demo.") : t("Start with our AI Healthcare Assistant, search doctors by specialty and location, or preview the blood donor search demo.")}</p>
          </div>

          <div className="mt-8 flex flex-wrap gap-4 lg:mt-0 lg:shrink-0">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white transition-all hover:bg-[#FF6333]"
            >{t("Get Started")}<ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link
              href="/login"
              className="inline-flex items-center rounded-full border border-white/25 px-7 py-3.5 text-sm font-semibold text-white transition-colors hover:border-white hover:bg-white/10"
            >{t("Patient Login")}</Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-black/5 bg-[#FFFFFF] px-6 py-14 lg:px-12">
        <div className="mx-auto max-w-7xl">
          <div className="grid gap-10 md:grid-cols-12">
            <div className="md:col-span-5">
              <Link href="#home" className="inline-flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#E9432E] text-white">
                  <Plus className="h-4 w-4 stroke-[2.75]" aria-hidden="true" />
                </span>
                <span className="font-editorial text-2xl font-extrabold tracking-tight text-[#111111]">Medinexa{" "}<span className="text-[#E9432E]">AI</span>
                </span>
              </Link>
              <p className="mt-4 max-w-sm text-sm leading-relaxed text-[#666666]">{options?.blood ? t("Helping patients explore healthcare information, find care near them, and reach volunteer blood donors.") : closed ? t("Helping patients explore healthcare information, find hospitals near them, and preview a demo blood donor search.") : t("Helping patients explore healthcare information, discover doctors near them, and preview a demo blood donor search.")}</p>
            </div>

            <div className="md:col-span-3">
              <h3 className="text-xs font-bold uppercase tracking-[0.16em] text-[#111111]">{t("Services")}</h3>
              <ul className="mt-4 space-y-2.5 text-sm text-[#666666]">
                <li>
                  <Link href="#ai-assistant" className="hover:text-[#E9432E]">{t("AI Healthcare Assistant")}</Link>
                </li>
                <li>
                  <Link href="#doctor-search" className="hover:text-[#E9432E]">{t("Find a Doctor")}</Link>
                </li>
                <li>
                  <Link href="#blood-donors" className="hover:text-[#E9432E]">{t("Blood Donor Search")}</Link>
                </li>
                <li>
                  <Link href="/emergency" className="hover:text-[#E9432E]">{t("Emergency SOS")}</Link>
                </li>
                <li>
                  <Link href="/ambulance" className="hover:text-[#E9432E]">{t("Ambulance")}</Link>
                </li>
              </ul>
            </div>

            <div className="md:col-span-4">
              <h3 className="text-xs font-bold uppercase tracking-[0.16em] text-[#111111]">{t("Platform Note")}</h3>
              <p className="mt-4 text-xs leading-relaxed text-[#666666]">{t("Medinexa AI provides general healthcare information and service discovery tools. In case of a medical emergency, please call 999 or visit the nearest hospital.")}</p>
            </div>
          </div>

          <div className="mt-12 flex flex-col items-start justify-between gap-4 border-t border-black/5 pt-6 text-xs text-[#666666] sm:flex-row sm:items-center">
            <p>{t("© 2026 Medinexa AI. All rights reserved.")}</p>
            <div className="flex flex-wrap gap-x-6 gap-y-2">
              <Link href="#home" className="hover:text-[#E9432E]">{t("Home")}</Link>
              <Link href="#healthcare-feature" className="hover:text-[#E9432E]">{t("About")}</Link>
              <Link href="/help" className="hover:text-[#E9432E]">{t("Help Center")}</Link>
              <Link href="/privacy" className="hover:text-[#E9432E]">{t("Privacy")}</Link>
              <Link href="/terms" className="hover:text-[#E9432E]">{t("Terms")}</Link>
              <Link href="#cta" className="hover:text-[#E9432E]">{t("Get Started")}</Link>
            </div>
          </div>
        </div>
      </footer>
    </>
  );
}
