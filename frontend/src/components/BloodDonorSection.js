"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Droplet, MapPin } from "lucide-react";
import { useI18n } from "@/i18n/I18nProvider";
import { useSiteOptions } from "@/lib/options";

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export default function BloodDonorSection() {
  const { t } = useI18n();
  const real = useSiteOptions()?.blood === true;
  const [selectedGroup, setSelectedGroup] = useState("O+");

  return (
    <section
      id="blood-donors"
      className="bg-[#F8F7F4] px-6 py-20 lg:px-12 lg:py-28"
    >
      <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-12">
        {/* Left Content */}
        <div className="lg:col-span-6">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">{t("Blood Donor Search")}</p>
          <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-[#111111] sm:text-5xl">{real ? t("ASK A VOLUNTEER") : t("PREVIEW OUR DEMO")}<span className="block text-[#E9432E]">{real ? t("BLOOD DONOR.") : t("BLOOD DONOR SEARCH.")}</span>
          </h2>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-[#666666]">{real ? t("Volunteer donors decide whether to answer you and share their number. We cannot promise that blood will be found, and the hospital must test all blood. In an emergency, call 999.") : t("Preview our blood donor search with sample records. These are demo entries, not real donors, and nobody will respond. For real blood needs, contact a hospital blood bank. In an emergency, call 999.")}</p>

          {/* Blood Group Selector Preview */}
          <div className="mt-7">
            <p className="mb-3 text-xs font-bold uppercase tracking-wider text-[#111111]">{t("Select Blood Group")}</p>
            <div className="flex flex-wrap gap-2.5" role="group" aria-label={t("Blood group filter")}>
              {BLOOD_GROUPS.map((group) => {
                const active = selectedGroup === group;
                return (
                  <button
                    key={group}
                    type="button"
                    onClick={() => setSelectedGroup(group)}
                    aria-pressed={active}
                    className={`rounded-full px-4 py-2 text-sm font-bold transition-all ${
                      active
                        ? "bg-[#E9432E] text-white shadow-sm"
                        : "bg-[#FFFFFF] text-[#111111] ring-1 ring-black/10 hover:ring-[#E9432E]"
                    }`}
                  >
                    {group}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-3 text-xs text-[#666666]">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFFFFF] px-3.5 py-1.5 ring-1 ring-black/5">
              <MapPin className="h-3.5 w-3.5 text-[#E9432E]" aria-hidden="true" />{t("Filter by Division · District · Area")}</span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFFFFF] px-3.5 py-1.5 ring-1 ring-black/5">
              <Droplet className="h-3.5 w-3.5 text-[#E9432E]" aria-hidden="true" />{t("Selected Group:")}{" "}<strong className="text-[#111111]">{selectedGroup}</strong>
            </span>
          </div>

          <div className="mt-8">
            <Link
              href="#cta"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333]"
            >{real ? t("Find {0} Donors", selectedGroup) : t("View {0} Demo Records", selectedGroup)}<ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>

        {/* Right Image Composition */}
        <div className="relative flex justify-center lg:col-span-6">
          <div className="relative h-[320px] w-[320px] sm:h-[400px] sm:w-[400px]">
            <div
              aria-hidden="true"
              className="absolute -right-5 -top-4 h-[86%] w-[86%] rounded-full bg-gradient-to-br from-[#E9432E] to-[#FF6333]"
            />
            <div className="relative z-10 h-full w-full overflow-hidden rounded-full border-8 border-[#FFFFFF] bg-[#FFFFFF] shadow-xl">
              <Image
                src="/images/blood-donation.png"
                alt={t("Compassionate blood donation scene in a bright modern clinic with attentive healthcare staff")}
                fill
                sizes="(max-width: 640px) 320px, 400px"
                className="object-cover"
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
