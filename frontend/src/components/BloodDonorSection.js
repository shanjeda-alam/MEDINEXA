"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Droplet, MapPin } from "lucide-react";

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export default function BloodDonorSection() {
  const [selectedGroup, setSelectedGroup] = useState("O+");

  return (
    <section
      id="blood-donors"
      className="bg-[#F8F7F4] px-6 py-20 lg:px-12 lg:py-28"
    >
      <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-12">
        {/* Left Content */}
        <div className="lg:col-span-6">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">
            Blood Donor Search
          </p>
          <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-[#111111] sm:text-5xl">
            CONNECT WITH AVAILABLE
            <span className="block text-[#E9432E]">BLOOD DONORS FASTER.</span>
          </h2>
          <p className="mt-5 max-w-xl text-base leading-relaxed text-[#666666]">
            Search available blood donors by blood group, division, district,
            and local area so patients and families can locate support when
            every minute counts.
          </p>

          {/* Blood Group Selector Preview */}
          <div className="mt-7">
            <p className="mb-3 text-xs font-bold uppercase tracking-wider text-[#111111]">
              Select Blood Group
            </p>
            <div className="flex flex-wrap gap-2.5" role="group" aria-label="Blood group filter">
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
              <MapPin className="h-3.5 w-3.5 text-[#E9432E]" aria-hidden="true" />
              Filter by Division · District · Area
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFFFFF] px-3.5 py-1.5 ring-1 ring-black/5">
              <Droplet className="h-3.5 w-3.5 text-[#E9432E]" aria-hidden="true" />
              Selected Group: <strong className="text-[#111111]">{selectedGroup}</strong>
            </span>
          </div>

          <div className="mt-8">
            <Link
              href="#cta"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333]"
            >
              Find {selectedGroup} Donors
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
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
                alt="Compassionate blood donation scene in a bright modern clinic with attentive healthcare staff"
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
