import Image from "next/image";
import Link from "next/link";
import { ArrowRight, HeartHandshake } from "lucide-react";

export default function HealthcareFeatureSection() {
  return (
    <section
      id="healthcare-feature"
      className="bg-[#FFFFFF] px-6 py-20 lg:px-12 lg:py-28"
    >
      <div className="mx-auto grid max-w-7xl items-center gap-14 lg:grid-cols-12">
        {/* Left: Organic Circular Photo + Accent Circle */}
        <div className="relative flex justify-center lg:col-span-6">
          <div className="relative h-[330px] w-[330px] sm:h-[420px] sm:w-[420px]">
            <div
              aria-hidden="true"
              className="absolute -bottom-4 -left-4 h-[86%] w-[86%] rounded-full bg-[#E9432E]"
            />
            <div className="relative z-10 h-full w-full overflow-hidden rounded-full border-8 border-[#F8F7F4] bg-[#F8F7F4] shadow-xl">
              <Image
                src="/images/healthcare-feature.png"
                alt="Doctor consulting warmly with a patient in a bright modern clinic"
                fill
                sizes="(max-width: 640px) 330px, 420px"
                className="object-cover"
              />
            </div>

            {/* Floating Label */}
            <div className="absolute -right-2 bottom-8 z-20 inline-flex items-center gap-2 rounded-full bg-[#FFFFFF] px-4 py-2.5 shadow-lg ring-1 ring-black/5 sm:-right-6">
              <HeartHandshake className="h-4 w-4 text-[#E9432E]" aria-hidden="true" />
              <span className="text-xs font-bold uppercase tracking-wider text-[#111111]">
                Care That Starts With You
              </span>
            </div>
          </div>
        </div>

        {/* Right: Editorial Copy */}
        <div className="lg:col-span-6">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#E9432E]">
            Human-Centered Design
          </p>
          <h2 className="font-editorial mt-3 text-4xl font-extrabold uppercase leading-[0.98] text-[#111111] sm:text-5xl lg:text-6xl">
            HEALTHCARE BUILT
            <span className="block text-[#E9432E]">AROUND REAL PATIENTS.</span>
          </h2>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-[#666666]">
            Healthcare tools shouldn&apos;t feel cold or overwhelming. Doctor
            SphareAi brings AI-assisted health information, local doctor
            discovery, and blood donor search together in a warm, accessible
            experience designed for everyday people.
          </p>

          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link
              href="#ai-assistant"
              className="inline-flex items-center gap-2 rounded-full bg-[#E9432E] px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-[#FF6333]"
            >
              Explore Services
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
