"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Droplet, Sparkles } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

export default function HeroSection() {
  const { t } = useI18n();
  const options = useSiteOptions();
  const closed = options?.doctor_listings === false;
  return (
    <section
      id="home"
      className="relative overflow-hidden bg-[#F8F7F4] px-6 pb-20 pt-14 lg:px-12 lg:pb-28 lg:pt-20"
    >
      <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-12 lg:gap-10">
        {/* Left Column */}
        <div className="lg:col-span-6">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full bg-[#F4D8CC]/70 px-4 py-1.5 text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">{t("Your Health, Reimagined")}</p>

          <h1 className="font-editorial text-5xl font-extrabold uppercase leading-[0.95] tracking-tight text-[#111111] sm:text-6xl lg:text-[4.5rem]">{t("SMARTER HEALTHCARE.")}<span className="mt-1 block text-[#E9432E]">{t("RIGHT WHEN YOU NEED IT.")}</span>
          </h1>

          <p className="mt-6 max-w-xl text-base leading-relaxed text-[#666666] sm:text-lg">{options?.blood ? t("Explore healthcare information, find care near you, and ask volunteer blood donors for help with Medinexa AI.") : closed ? t("Explore healthcare information, find hospitals near you, and preview our demo blood donor search with Medinexa AI.") : t("Explore healthcare information, discover doctors near you, and preview our demo blood donor search with Medinexa AI.")}</p>

          <div className="mt-9 flex flex-wrap items-center gap-4">
            <Link
              href="#ai-assistant"
              className="inline-flex items-center gap-2.5 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333] hover:shadow-md active:scale-[0.98]"
            >{t("Explore AI Assistant")}<ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>

            <Link
              href="#doctor-search"
              className="inline-flex items-center gap-2 rounded-full border border-[#111111]/20 bg-[#FFFFFF] px-7 py-3.5 text-sm font-semibold text-[#111111] transition-all hover:border-[#E9432E] hover:text-[#E9432E]"
            >{closed ? t("Find Hospitals") : t("Find a Doctor")}</Link>
          </div>

          <p className="mt-6 max-w-md text-xs leading-relaxed text-[#666666]">{closed ? t("Built to help patients access clear healthcare information and browse hospitals in one place.") : t("Built to help patients access clear healthcare information and browse a doctor directory in one place.")}</p>
        </div>

        {/* Right Column — Asymmetric Circular Composition */}
        <div className="relative flex items-center justify-center lg:col-span-6">
          <div className="relative h-[270px] w-[270px] sm:h-[430px] sm:w-[430px] lg:h-[470px] lg:w-[470px]">
            {/* Oversized Orange-Red CSS Abstract Circle */}
            <div
              aria-hidden="true"
              className="absolute -right-3 -top-3 sm:-right-4 sm:-top-4 h-[88%] w-[88%] rounded-full bg-gradient-to-br from-[#E9432E] to-[#FF6333] shadow-lg"
            />

            {/* Soft Peach Secondary Accent Ring */}
            <div
              aria-hidden="true"
              className="absolute -bottom-3 -left-3 h-28 w-28 sm:h-36 sm:w-36 rounded-full bg-[#F4D8CC]"
            />

            {/* Organic Circular Photo Container */}
            <div className="card-3d-hover relative z-10 h-full w-full overflow-hidden rounded-full border-[8px] sm:border-[10px] border-[#FFFFFF] bg-[#FFFFFF] shadow-xl">
              <Image
                src="/images/hero-doctor.png"
                alt={t("Friendly South Asian doctor in a white coat inside a modern healthcare clinic")}
                fill
                priority
                sizes="(max-width: 640px) 270px, (max-width: 1024px) 430px, 470px"
                className="object-cover object-top"
              />
            </div>

            {/* Floating Card: AI Healthcare Assistant */}
            <div className="animate-float-slow absolute left-0 bottom-4 sm:-left-8 sm:bottom-10 z-20 flex items-center gap-2.5 sm:gap-3 rounded-2xl bg-[#FFFFFF] px-3 py-2 sm:px-4 sm:py-3 shadow-lg ring-1 ring-black/5">
              <span className="flex h-8 w-8 sm:h-10 sm:w-10 items-center justify-center rounded-full bg-[#F4D8CC] text-[#E9432E]">
                <Sparkles className="h-4 w-4 sm:h-5 sm:w-5" aria-hidden="true" />
              </span>
              <div>
                <p className="text-[10px] sm:text-xs font-bold uppercase tracking-wider text-[#E9432E]">{t("24/7 Guidance")}</p>
                <p className="text-xs sm:text-sm font-semibold text-[#111111]">{t("AI Healthcare Assistant")}</p>
              </div>
            </div>

            {/* Floating Card: Blood Drop Icon */}
            <div className="animate-float-slow absolute right-0 top-4 sm:-right-4 sm:top-10 z-20 flex items-center gap-2 sm:gap-2.5 rounded-full bg-[#FFFFFF] px-3 py-2 sm:px-4 sm:py-2.5 shadow-lg ring-1 ring-black/5 [animation-delay:1.2s]">
              <span className="flex h-7 w-7 sm:h-8 sm:w-8 items-center justify-center rounded-full bg-[#E9432E] text-white">
                <Droplet className="h-3.5 w-3.5 sm:h-4 sm:w-4" aria-hidden="true" />
              </span>
              <span className="text-[11px] sm:text-xs font-semibold text-[#111111]">{options?.blood ? t("Volunteer Blood Donors") : t("Blood Donor Demo")}</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
